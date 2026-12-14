"""Rented GPU pod of the monthly run (#105): always deleted, also when it stalls."""
import unittest
from decimal import Decimal
from pathlib import Path

from app.batch.pod import CommandFailedError
from app.batch.pod import PodInfoError
from app.batch.pod import PodLease
from app.batch.pod import PodNotDeletedError
from app.batch.pod import PodNotReadyError
from app.batch.pod import PodSpec
from app.batch.pod import PodStalledError
from app.batch.pod import RunpodCli

SPEC = PodSpec(name="luxdem-2027-01", image="ghcr.io/luxdem/pod@sha256:abc",
               gpu_id="NVIDIA GeForce RTX 4090")
# The shape `runpodctl pod create --wait -o json` prints (runpodctl 3.1, as `pod get`)
CREATED = {"id": "p1", "costPerHr": 0.69, "ports": ["22/tcp"],
           "ssh": {"id": "p1", "ip": "1.2.3.4", "port": 4022,
                   "ssh_key": {"path": "/home/d/.runpod/ssh/runpodctl-ssh-key", "exists": True}}}
# runpodctl's error when `--wait` gives up: the pod is kept and billed
NOT_READY = ("error: timed out after 15m0s; pod p3 was created: 'runpodctl pod get p3' to inspect "
             "it, 'runpodctl pod delete p3' if it is still running (pods bill by the second)")


class FakeClock:
    def __init__(self) -> None:
        self.now = 0.0

    def __call__(self) -> float:
        return self.now


class FakeControl:
    """Records calls like the RunPod CLI would see them."""

    def __init__(self, created: dict | None = None, delete_fails: bool = False) -> None:
        self.created = CREATED if created is None else created
        self.delete_fails = delete_fails
        self.deleted: list[str] = []
        self.create_error: Exception | None = None
        self.on_create = lambda: None

    def create(self, spec: PodSpec) -> dict:
        self.on_create()
        if self.create_error:
            raise self.create_error
        return self.created

    def delete(self, pod_id: str) -> None:
        if self.delete_fails:
            raise OSError("network down")
        self.deleted.append(pod_id)


class PodLeaseTest(unittest.TestCase):

    def setUp(self) -> None:
        self.clock = FakeClock()
        self.control = FakeControl()

    def _lease(self) -> PodLease:
        return PodLease(self.control, SPEC, idle_limit_s=1200, clock=self.clock, poll_s=None)

    def test_pod_is_deleted_after_the_run_with_its_time_and_cost(self) -> None:
        lease = self._lease()
        with lease as pod:
            self.assertEqual((pod.ssh_host, pod.ssh_port), ("1.2.3.4", 4022))
            self.assertEqual(pod.ssh_key, Path("/home/d/.runpod/ssh/runpodctl-ssh-key"))
            self.clock.now = 3600
        self.assertEqual(self.control.deleted, ["p1"])
        self.assertEqual((lease.seconds, lease.cost), (3600, Decimal("0.69")))

    def test_pod_is_deleted_when_a_step_fails(self) -> None:
        with self.assertRaises(RuntimeError):
            with self._lease():
                raise RuntimeError("rsync failed")
        self.assertEqual(self.control.deleted, ["p1"])

    def test_pod_without_progress_for_20_min_is_deleted(self) -> None:
        lease = self._lease()
        with self.assertRaises(PodStalledError):
            with lease:
                self.clock.now = 600
                lease.progress()
                self.clock.now = 600 + 1199
                lease.watch_once()
                self.assertEqual(self.control.deleted, [])
                self.clock.now = 600 + 1201
                lease.watch_once()
                self.assertEqual(self.control.deleted, ["p1"])
                lease.progress()  # the next step learns the pod is gone
        self.assertEqual(self.control.deleted, ["p1"])  # deleted once

    def test_failed_delete_is_loud_and_names_the_pod(self) -> None:
        self.control.delete_fails = True
        with self.assertRaises(PodNotDeletedError) as raised:
            with self._lease():
                pass
        self.assertEqual(raised.exception.pod_id, "p1")

    def test_unexpected_pod_details_still_delete_the_pod(self) -> None:
        self.control.created = {"id": "p2", "costPerHr": 0.69}
        with self.assertRaises(PodInfoError):
            with self._lease():
                pass
        self.assertEqual(self.control.deleted, ["p2"])

    def test_pod_without_public_ssh_is_deleted_with_runpodctls_reason(self) -> None:
        self.control.created = {"id": "p2", "costPerHr": 0.69, "ssh": {
            "error": "pod not ready: port 22 is mapped but not publicly routable", "id": "p2"}}
        with self.assertRaises(PodInfoError) as raised:
            with self._lease():
                pass
        self.assertIn("not publicly routable", raised.exception.reason)
        self.assertEqual(self.control.deleted, ["p2"])

    def test_pod_the_wait_gave_up_on_is_deleted(self) -> None:
        self.control.create_error = PodNotReadyError("p3", "timed out")
        with self.assertRaises(PodNotReadyError):
            with self._lease():
                pass
        self.assertEqual(self.control.deleted, ["p3"])

    def test_cost_counts_the_wait_for_the_pod_to_start(self) -> None:
        def boot() -> None:
            self.clock.now += 600
        self.control.on_create = boot
        lease = self._lease()
        with lease:
            self.clock.now += 3000
        self.assertEqual((lease.seconds, lease.cost), (3600, Decimal("0.69")))


class RunpodCliTest(unittest.TestCase):

    def test_create_runs_the_pinned_image_and_waits_for_ssh(self) -> None:
        calls: list[list[str]] = []

        def run(argv: list[str]) -> str:
            calls.append(argv)
            return '{"id": "p1"}'

        self.assertEqual(RunpodCli(run).create(SPEC), {"id": "p1"})
        RunpodCli(run).delete("p1")
        create, delete = calls
        self.assertEqual(create[:3], ["runpodctl", "pod", "create"])
        self.assertIn("--wait", create)
        self.assertEqual(create[create.index("--image") + 1], SPEC.image)
        self.assertEqual(delete, ["runpodctl", "pod", "delete", "p1"])

    def test_create_names_the_pod_runpodctl_kept_after_a_failed_wait(self) -> None:
        def run(argv: list[str]) -> str:
            raise CommandFailedError(argv, 1, NOT_READY)

        with self.assertRaises(PodNotReadyError) as raised:
            RunpodCli(run).create(SPEC)
        self.assertEqual(raised.exception.pod_id, "p3")

    def test_create_failing_before_a_pod_exists_is_a_plain_command_failure(self) -> None:
        def run(argv: list[str]) -> str:
            raise CommandFailedError(argv, 1, "error: no 4090 available")

        with self.assertRaises(CommandFailedError):
            RunpodCli(run).create(SPEC)


if __name__ == "__main__":
    unittest.main()
