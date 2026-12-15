"""
`monthly-run` and `publish` (#105), on the Mac with the system Python:

    python3 -m app.batch.monthly run --image <pinned image> --gpu-id "NVIDIA GeForce RTX 4090"
    python3 -m app.batch.monthly publish --server deploy@beta.example.eu

`run` (after Stop 1, a clean `monthly-scrape-report-command`):
1. export the manifest of pending documents (container);
2. start the pod, pull the pinned chat model there (stop unless its digest is the pinned
   one), push the files and the code, parse there, pull the parse cache back;
3. embed on the Mac (container, pinned arctic);
4. open an ssh tunnel to the pod's Ollama (port 11435, `ollama.chat_base_url`), summarize and
   write verdicts with the pinned chat model (container);
5. delete the pod (also on failure, and after 20 min without progress);
6. record the run stage (#106). Then Stop 2: review with `review-queue-command`.

`publish` (after Stop 2): dump the published tables, build the beta bundle, send it to the
server and check it there, back up the master database, record the publish stage.

Every DB-bound step runs as `docker exec luxdem_backend python3 -m app.typer_app …`.
"""
import argparse
import contextlib
import json
import shlex
import signal
import subprocess
import sys
from collections.abc import Callable
from collections.abc import Iterator
from dataclasses import dataclass
from dataclasses import field
from datetime import datetime
from datetime import timezone
from decimal import Decimal
from pathlib import Path

from app.batch.pod import CommandFailedError
from app.batch.pod import PodInfo
from app.batch.pod import PodLease
from app.batch.pod import PodSpec
from app.batch.pod import PodStalledError
from app.batch.pod import RunpodCli
from app.batch.pod import run_command

REPO_DIR = Path(__file__).resolve().parents[2]
DATA_DIR = REPO_DIR / "data"
POD_DIR = "/workspace/luxdem"
TUNNEL_PORT = 11435  # `ollama.chat_base_url` points here (secrets)
# ecodev_core reads `<base_path>/config` and `secrets` at import and needs a `database`
# section with a password. The pod parses only and never opens the DB: placeholders, no secrets
POD_SECRETS = ("database:\n  db_host: none\n  db_name: none\n  db_username: none\n"
               "  db_password: none\n")
BACKEND = ["docker", "exec", "luxdem_backend", "python3", "-m", "app.typer_app"]
DB_DUMP = ["docker", "exec", "luxdem_db", "pg_dump", "-Fc", "-U", "luxdem_admin", "-d",
           "luxdem_db"]
# Tables only the beta server writes (testers, sessions, feedback). A copy of
# `beta_bundle.SERVER_OWNED_TABLES`, which this stdlib-only module cannot import
# (checked by test_monthly_batch)
SERVER_OWNED_TABLES = ("app_user", "app_right", "app_activity", "token_banlist",
                       "verdict_feedback", "site_feedback")
SUMMARY_WORKERS = 4  # the pod image sets OLLAMA_NUM_PARALLEL=4
# The chat model pin of the backend's config, read at run time (this module can't import it)
_CHAT_MODEL_QUERY = ("from app.methodo.local_llm import LOCAL_LLM_MODEL, CHAT_MODEL_DIGEST; "
                     "print('CHAT_MODEL', LOCAL_LLM_MODEL, CHAT_MODEL_DIGEST)")


@dataclass(frozen=True)
class Step:
    name: str
    argv: list[str]


@dataclass(frozen=True)
class ChatModel:
    name: str  # Ollama tag, e.g. mistral-small3.2:24b
    digest: str  # 12-character prefix, as `ollama list` prints it


@dataclass
class RunOutcome:
    started_at: datetime
    pod_seconds: int = 0
    pod_cost: Decimal = Decimal(0)
    errors: list[str] = field(default_factory=list)


Stream = Callable[[list[str], Callable[[], None]], None]


def stream(argv: list[str], progress: Callable[[], None]) -> None:
    """
    Run a command, echoing and counting each output line as progress.

    Raises:
        CommandFailedError: the command exited non-zero.
    """
    print(f"$ {' '.join(argv)}", flush=True)
    tail: list[str] = []
    with subprocess.Popen(argv, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                          text=True) as process:
        for line in process.stdout:
            print(line, end="", flush=True)
            tail = [*tail[-19:], line]
            progress()
    if process.returncode != 0:
        raise CommandFailedError(argv, process.returncode, "".join(tail)[-500:])


def _ssh(pod: PodInfo) -> list[str]:
    # keepalives: once the watchdog deletes a stalled pod, the step's ssh exits within 2 min
    return ["ssh", "-p", str(pod.ssh_port), "-i", str(pod.ssh_key), "-o", "IdentitiesOnly=yes",
            "-o", "StrictHostKeyChecking=accept-new",
            "-o", "ServerAliveInterval=30", "-o", "ServerAliveCountMax=4",
            f"root@{pod.ssh_host}"]


@contextlib.contextmanager
def ssh_tunnel(pod: PodInfo) -> Iterator[None]:
    """The pod's Ollama on localhost:11435 while the chat steps run."""
    with subprocess.Popen([*_ssh(pod), "-N", "-L", f"{TUNNEL_PORT}:localhost:11434"]) as tunnel:
        try:
            yield
        finally:
            tunnel.terminate()


def run_on_pod(lease: PodLease,
               pod_steps: Callable[[PodInfo], list[Step]],
               chat_steps: Callable[[PodInfo], list[Step]],
               stream: Stream,
               tunnel: Callable[[PodInfo], contextlib.AbstractContextManager[None]],
               ) -> RunOutcome:
    """
    Run the steps while the pod is leased, the chat steps through the tunnel; stop at the
    first failure. The pod is deleted on the way out in every case.

    Purpose: `run` of this module (#105).

    Returns:
        Pod time and cost, and the failed step (as '<step>: <error>', or 'pod: …' when the pod
        stalled and was deleted) if any.

    Raises:
        PodNotDeletedError: the pod is still billed (never swallowed).
    """
    outcome = RunOutcome(started_at=datetime.now(timezone.utc))
    try:
        with lease as pod:
            step = None
            try:
                for step in pod_steps(pod):
                    stream(step.argv, lease.progress)
                with tunnel(pod):
                    for step in chat_steps(pod):
                        stream(step.argv, lease.progress)
            except CommandFailedError as error:
                print(f"STEP FAILED: {step.name}: {error}", flush=True)
                outcome.errors.append(f"{step.name}: {error}")
    except PodStalledError as error:  # the pod is already deleted: record it, stop the run
        print(f"POD STALLED: {error}", flush=True)
        outcome.errors.append(f"pod: {error}")
    finally:
        outcome.pod_seconds, outcome.pod_cost = lease.seconds, lease.cost
    return outcome


def _month_dir(month: str) -> tuple[str, Path]:
    relative = f"data/monthly/{month}"
    return relative, REPO_DIR / relative


def pinned_chat_model() -> ChatModel:
    """The chat model and digest the backend's config pins (`ollama.chat_model*`)."""
    output = run_command(["docker", "exec", "luxdem_backend", "python3", "-c",
                          _CHAT_MODEL_QUERY])
    # the backend logs to stdout too: the tagged line is the answer
    [line] = [line for line in output.splitlines() if line.startswith("CHAT_MODEL ")]
    _, name, digest = line.split()
    return ChatModel(name=name, digest=digest)


def pull_chat_model(model: ChatModel) -> str:
    """
    Shell command, run on the pod: pull the chat model, exit non-zero unless `ollama list`
    shows the pinned digest.

    NOTE: the model is not in the pod image (~15 GB); the digest check stops a moved tag here,
    before the parse, rather than at the first chat call (`get_local_llm_client`).
    """
    name, digest = shlex.quote(model.name), shlex.quote(model.digest)
    check = (f"ollama list | awk -v m={name} -v d={digest} "
             "'$1 == m && index($2, d) == 1 {found = 1} END {exit !found}'")
    return (f"ollama pull {name} && {{ {check} || {{ echo 'chat model {model.name} is not at "
            f"digest {model.digest}'; ollama list; exit 1; }}; }}")


def pod_steps(month: str, dossiers: list[str], chat_model: ChatModel,
              scope: list[str] | None = None) -> Callable[[PodInfo], list[Step]]:
    """
    Pull the chat model, push, parse on the pod, pull the parse cache, embed on the Mac.

    NOTE: `scope` (the run's `--dossiers`) limits the dépôt step. Without it the step reads
    every dossier's dépôt on the Mac CPU (OCR) while the pod waits, billed. The document step
    gets the manifest's dossiers, else `scope`, else is left out: with no numbers the command
    reads every dossier, i.e. the whole unparsed backlog.
    """
    relative, _ = _month_dir(month)
    embedded = dossiers or scope or []

    def build(pod: PodInfo) -> list[Step]:
        # no owners: the pod's /workspace volume refuses chown (rsync exits 23)
        rsync = ["rsync", "-a", "--no-owner", "--no-group", "-e", " ".join(_ssh(pod)[:-1])]
        remote = f"root@{pod.ssh_host}:{POD_DIR}"
        steps = [
            Step("pull chat model", [*_ssh(pod), pull_chat_model(chat_model)]),
            Step("push code", [*rsync, "--exclude", "__pycache__", f"{REPO_DIR}/app",
                               f"{REPO_DIR}/config", f"{remote}/"]),
            Step("push documents", [*rsync, "--relative", "--files-from",
                                    f"{REPO_DIR}/{relative}/files.txt", f"{DATA_DIR}/./",
                                    f"{remote}/data/"]),
            # not `--relative` with `/./`: macOS openrsync ignores the marker and copies the
            # whole absolute path, so the manifest lands outside data/monthly on the pod
            Step("push manifest", [*rsync, f"{DATA_DIR}/monthly", f"{remote}/data/"]),
            # the worker creates the cache only when it parses: an empty manifest left no
            # data/parse_cache and the pull below failed (rsync exits 23)
            Step("parse", [*_ssh(pod), f"cd {POD_DIR} && mkdir -p secrets data/parse_cache && "
                           f"printf %s "
                           f"{shlex.quote(POD_SECRETS)} > secrets/local.yaml && "
                           f"environment=local base_path={POD_DIR} python3 -m "
                           f"app.methodo.parse_worker supervise --manifest "
                           f"{relative}/manifest.jsonl --data-dir data "
                           f"--cache-dir data/parse_cache"]),
            Step("pull parse cache", [*rsync, f"{remote}/data/parse_cache/",
                                      f"{DATA_DIR}/parse_cache/"]),
        ]
        if embedded:
            steps.append(Step("embed documents",
                              [*BACKEND, "embed-chd-documents-command", *embedded]))
        steps.append(Step("embed dépôts",
                          [*BACKEND, "insert-dossier-embedings-command", *(scope or [])]))
        return steps
    return build


def chat_steps(analyse: list[str],
               scope: list[str] | None = None) -> Callable[[PodInfo], list[Step]]:
    """
    Summaries, then per-law verdicts, with the pinned chat model on the pod.

    NOTE: `scope` (the run's `--dossiers`) limits the law summaries. Without it every dossier
    lacking a summary is summarized, including new ones with nothing embedded yet.
    """
    def build(pod: PodInfo) -> list[Step]:
        steps = [Step("summarize laws", [*BACKEND, "summarize-laws-command",
                                         "--workers", str(SUMMARY_WORKERS), *(scope or [])]),
                 Step("summarize ONH", [*BACKEND, "summarize-onh-command",
                                        "--workers", str(SUMMARY_WORKERS)])]
        if analyse:
            steps.append(Step("verdicts", [*BACKEND, "analyze-dossiers-command", *analyse]))
        return steps
    return build


def monthly_run(args: argparse.Namespace) -> int:
    """`run`: returns the exit code (non-zero if a step failed)."""
    month = args.month or f"{datetime.now(timezone.utc):%Y-%m}"
    relative, month_dir = _month_dir(month)
    only = [arg for number in args.dossiers or [] for arg in ("--dossier", number)]
    stream([*BACKEND, "export-monthly-manifest-command", relative,
            "--missing-files", args.missing_files, *only], lambda: None)
    dossiers = json.loads((month_dir / "dossiers.json").read_text())
    analyse = args.analyse if args.analyse is not None else dossiers
    chat_model = pinned_chat_model()
    lease = PodLease(RunpodCli(), PodSpec(name=f"luxdem-{month}", image=args.image,
                                          gpu_id=args.gpu_id))
    outcome = run_on_pod(lease, pod_steps(month, dossiers, chat_model, args.dossiers),
                         chat_steps(analyse, args.dossiers),
                         stream, ssh_tunnel)
    record = [*BACKEND, "record-monthly-run-command", relative,
              "--started-at", f"{outcome.started_at:%Y-%m-%dT%H:%M:%S}",
              "--pod-seconds", str(outcome.pod_seconds), "--pod-cost", str(outcome.pod_cost)]
    record += [arg for number in analyse for arg in ("--analysed", number)]
    record += [arg for error in outcome.errors for arg in ("--error", error)]
    stream(record, lambda: None)
    print(f"POD DELETED after {outcome.pod_seconds // 60} min, ${outcome.pod_cost}. "
          f"Next (Stop 2): review-queue-command, then publish.")
    return 1 if outcome.errors else 0


def publish(args: argparse.Namespace) -> int:
    """
    `publish`: dump, bundle, send and check on the server, back up, record.

    NOTE: activating the bundle on the server (switching `beta.bundle_dir`) is the server's
    own deployment (#152).
    """
    started_at = datetime.now(timezone.utc)
    stamp = f"{started_at:%Y%m%dT%H%M%S}"
    bundles, backups = DATA_DIR / "beta_bundles", DATA_DIR / "backups"
    bundles.mkdir(parents=True, exist_ok=True)
    backups.mkdir(parents=True, exist_ok=True)
    excluded = [f"--exclude-table={table}" for table in SERVER_OWNED_TABLES]
    _dump([*DB_DUMP, *excluded], bundles / f"{stamp}.dump")
    stream([*BACKEND, "build-beta-bundle-command", f"data/beta_bundles/{stamp}.dump",
            f"data/beta_bundles/{stamp}"], lambda: None)
    remote = f"{args.server_bundles}/{stamp}"
    stream(["rsync", "-a", f"{bundles / stamp}/", f"{args.server}:{remote}/"], lambda: None)
    stream(["ssh", args.server, args.server_verify.format(bundle=remote)], lambda: None)
    backup = backups / f"{stamp}.dump"
    _dump(DB_DUMP, backup)
    stream([*BACKEND, "record-publish-command", "--started-at",
            f"{started_at:%Y-%m-%dT%H:%M:%S}", "--published", f"bundle {stamp} to {args.server}",
            "--backup", f"{backup} (full database), {bundles / stamp} (stores)"], lambda: None)
    print(f"PUBLISHED bundle {stamp}: activate it on the server, then run run-report-command.")
    return 0


def _dump(argv: list[str], out: Path) -> None:
    """A `pg_dump -Fc` from the database container into `out`."""
    print(f"$ {' '.join(argv)} > {out}", flush=True)
    with out.open("wb") as file:
        result = subprocess.run(argv, stdout=file, stderr=subprocess.PIPE)
    if result.returncode != 0:
        raise CommandFailedError(argv, result.returncode, result.stderr.decode()[-500:])


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="python3 -m app.batch.monthly")
    commands = parser.add_subparsers(dest="command", required=True)
    run = commands.add_parser("run", help="Stage 2: parse, embed, summarize, verdicts")
    run.add_argument("--image", required=True, help="Pod image pinned by digest")
    run.add_argument("--gpu-id", required=True, help="From `runpodctl gpu list`")
    run.add_argument("--month", help="YYYY-MM (default: this month)")
    run.add_argument("--analyse", nargs="*", help="Dossiers to write verdicts for "
                                                  "(default: every dossier with new documents)")
    run.add_argument("--dossiers", nargs="+", help="Only these dossiers (first run: the "
                                                   "housing dossiers, Darius 2026-12-13)")
    run.add_argument("--missing-files", choices=["refuse", "skip"], default="refuse",
                     help="skip: run without documents nobody could download or supply")
    run.set_defaults(handler=monthly_run)
    pub = commands.add_parser("publish", help="Stage 3: send approved verdicts and chunks")
    pub.add_argument("--server", required=True, help="ssh target, e.g. deploy@beta.example.eu")
    pub.add_argument("--server-bundles", default="/srv/luxdem/data/beta_bundles")
    pub.add_argument("--server-verify", default="docker exec luxdem_backend python3 -m "
                     "app.typer_app verify-beta-bundle-command {bundle}",
                     help="Remote check command; {bundle} is the remote bundle path")
    pub.set_defaults(handler=publish)
    return parser


def main() -> int:
    # `kill` must delete the pod too: SIGTERM unwinds like Ctrl-C, through the lease's exit
    signal.signal(signal.SIGTERM, lambda signum, frame: sys.exit(143))
    args = _parser().parse_args()
    return args.handler(args)


if __name__ == "__main__":
    sys.exit(main())
