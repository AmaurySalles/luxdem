"""
The rented GPU pod of the monthly run (#105). A forgotten pod cost ~$8 in one week, so the pod
is deleted when the run ends, fails or makes no progress for 20 minutes.
"""
import json
import re
import subprocess
import threading
import time
from collections.abc import Callable
from dataclasses import dataclass
from decimal import ROUND_UP
from decimal import Decimal
from pathlib import Path
from typing import Any  # pod JSON as runpodctl prints it
from typing import Protocol

IDLE_LIMIT_S = 20 * 60
_POLL_S = 30.0
# the id in `runpodctl pod create --wait`'s error when it gives up on a pod it created
_CREATED_POD = re.compile(r"\bpod ([a-z0-9]+) was created\b")


@dataclass(frozen=True)
class PodSpec:
    name: str
    image: str  # pinned by digest: Ollama 0.40.13, the pinned chat model, parse dependencies
    gpu_id: str  # from `runpodctl gpu list`
    volume_gb: int = 100
    container_disk_gb: int = 40


@dataclass(frozen=True)
class PodInfo:
    pod_id: str
    cost_per_hour: Decimal  # USD
    ssh_host: str
    ssh_port: int
    ssh_key: Path  # the local key runpodctl knows is on the account


class CommandFailedError(Exception):
    """An external command exited non-zero."""

    def __init__(self, argv: list[str], returncode: int, output_tail: str) -> None:
        self.argv = argv
        self.returncode = returncode
        self.output_tail = output_tail
        super().__init__(f"{' '.join(argv[:4])}… exited {returncode}: {output_tail}")


class PodInfoError(Exception):
    """The created pod's details lack what the run needs (the pod is deleted first)."""

    def __init__(self, pod_id: str, reason: str) -> None:
        self.pod_id = pod_id
        self.reason = reason
        super().__init__(f"pod {pod_id}: no ssh address in its details ({reason})")


class PodNotReadyError(Exception):
    """`runpodctl pod create --wait` gave up on a pod it had created (the lease deletes it)."""

    def __init__(self, pod_id: str, reason: str) -> None:
        self.pod_id = pod_id
        self.reason = reason
        super().__init__(f"pod {pod_id} created but not ready: {reason}")


class PodNotDeletedError(Exception):
    """Deleting the pod failed: it is still billed until deleted by hand."""

    def __init__(self, pod_id: str, reason: str) -> None:
        self.pod_id = pod_id
        self.reason = reason
        super().__init__(f"POD {pod_id} NOT DELETED ({reason}): run "
                         f"`runpodctl pod delete {pod_id}` now, it is billed until then")


class PodStalledError(Exception):
    """No progress for too long: the pod was deleted and the run stopped."""

    def __init__(self, pod_id: str, idle_s: float) -> None:
        self.pod_id = pod_id
        self.idle_s = idle_s
        super().__init__(f"no progress for {idle_s / 60:.0f} min: pod {pod_id} deleted")


class PodControl(Protocol):
    def create(self, spec: PodSpec) -> dict[str, Any]: ...

    def delete(self, pod_id: str) -> None: ...


def run_command(argv: list[str]) -> str:
    """Run a command, return its stdout. Raises CommandFailedError."""
    result = subprocess.run(argv, capture_output=True, text=True)
    if result.returncode != 0:
        raise CommandFailedError(argv, result.returncode, (result.stderr or result.stdout)[-500:])
    return result.stdout


class RunpodCli:
    """The pod through `runpodctl` (Darius's own API key, from `runpodctl doctor`)."""

    def __init__(self, run: Callable[[list[str]], str] = run_command) -> None:
        self._run = run

    def create(self, spec: PodSpec) -> dict[str, Any]:
        """
        Create the pod and wait until its ssh port answers; returns its details.

        Raises:
            PodNotReadyError: the wait gave up; runpodctl keeps the pod, still billed.
        """
        try:
            output = self._run([
                "runpodctl", "pod", "create", "--name", spec.name, "--image", spec.image,
                "--gpu-id", spec.gpu_id, "--volume-in-gb", str(spec.volume_gb),
                "--container-disk-in-gb", str(spec.container_disk_gb), "--ports", "22/tcp",
                "--wait", "--wait-timeout", "15m", "-o", "json"])
        except CommandFailedError as error:
            created = _CREATED_POD.search(error.output_tail)
            if created is None:
                raise
            raise PodNotReadyError(created.group(1), error.output_tail) from error
        return json.loads(output)

    def delete(self, pod_id: str) -> None:
        self._run(["runpodctl", "pod", "delete", pod_id])


def pod_info(details: dict[str, Any]) -> PodInfo:
    """
    The run's view of a created pod, from the `ssh` block of runpodctl 3.x.

    Raises:
        PodInfoError: no public ssh address (community cloud does not guarantee one), or no
            local key on the account (`runpodctl doctor`).
    """
    ssh = details.get("ssh") or {}
    key = (ssh.get("ssh_key") or {}).get("path")
    if not ssh.get("ip") or not ssh.get("port") or not key:
        raise PodInfoError(details["id"], ssh.get("error") or f"ssh block: {sorted(ssh)}")
    return PodInfo(pod_id=details["id"], cost_per_hour=Decimal(str(details["costPerHr"])),
                   ssh_host=ssh["ip"], ssh_port=int(ssh["port"]), ssh_key=Path(key))


class PodLease:
    """
    A pod for the length of a `with` block: deleted on exit, whatever happened, and by a
    watchdog thread after `idle_limit_s` without `progress()`.

    Purpose: `monthly-run` (#105); steps call `progress()` on each line of output.

    NOTE: a stalled pod is deleted from the watchdog thread; the running step then fails (its
    ssh connection drops) and the `with` block raises PodStalledError. If the laptop itself
    dies, nothing deletes the pod: check `runpodctl pod list` after a crash.
    """

    def __init__(self, control: PodControl, spec: PodSpec, idle_limit_s: float = IDLE_LIMIT_S,
                 clock: Callable[[], float] = time.monotonic,
                 poll_s: float | None = _POLL_S) -> None:
        self._control = control
        self._spec = spec
        self._idle_limit_s = idle_limit_s
        self._clock = clock
        self._poll_s = poll_s  # None: no thread, the caller drives `watch_once` (tests)
        self._lock = threading.Lock()
        self._stop = threading.Event()
        self._pod_id: str | None = None
        self._started = self._last = self._ended = 0.0
        self._released = False
        self._cost_per_hour = Decimal(0)
        self.stalled = False

    def __enter__(self) -> PodInfo:
        self._started = self._clock()  # billed from the create, not from ssh being up
        try:
            details = self._control.create(self._spec)
        except PodNotReadyError as error:
            self._pod_id = error.pod_id
            self._release()
            raise
        self._pod_id = details["id"]
        self._last = self._clock()
        try:
            info = pod_info(details)
        except PodInfoError:
            self._release()
            raise
        self._cost_per_hour = info.cost_per_hour
        if self._poll_s is not None:
            threading.Thread(target=self._watch, daemon=True).start()
        return info

    def __exit__(self, *exc_info: object) -> None:
        self._stop.set()
        self._release()
        if self.stalled:
            raise PodStalledError(self._pod_id, self._idle_limit_s) from exc_info[1]

    def progress(self) -> None:
        """Mark progress. Raises PodStalledError once the watchdog has deleted the pod."""
        if self.stalled:
            raise PodStalledError(self._pod_id, self._idle_limit_s)
        self._last = self._clock()

    def watch_once(self) -> None:
        """Delete the pod if it made no progress for too long."""
        if self._clock() - self._last > self._idle_limit_s and not self._released:
            self.stalled = True
            self._release()

    def _watch(self) -> None:
        while not self._stop.wait(self._poll_s):
            self.watch_once()

    def _release(self) -> None:
        with self._lock:
            if self._released:
                return
            self._released = True
            self._ended = self._clock()
            try:
                self._control.delete(self._pod_id)
            except (OSError, CommandFailedError) as error:
                raise PodNotDeletedError(self._pod_id, str(error)) from error

    @property
    def seconds(self) -> int:
        return round((self._ended if self._released else self._clock()) - self._started)

    @property
    def cost(self) -> Decimal:
        # rounded up: the trail never under-reports what the pod cost
        return (self._cost_per_hour * self.seconds / 3600).quantize(Decimal("0.01"), ROUND_UP)
