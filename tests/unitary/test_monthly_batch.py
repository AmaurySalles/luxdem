"""Monthly run on the rented pod (#105): steps in order, pod deleted, failures recorded."""
import contextlib
import unittest
from collections.abc import Callable
from collections.abc import Iterator
from decimal import Decimal

from app.batch.monthly import _ssh
from app.batch.monthly import ChatModel
from app.batch.monthly import chat_steps
from app.batch.monthly import POD_DIR
from app.batch.monthly import POD_SECRETS
from app.batch.monthly import pod_steps
from app.batch.monthly import Step
from app.batch.monthly import run_on_pod
from app.batch.pod import CommandFailedError
from app.batch.pod import PodInfo
from app.batch.pod import PodLease
from tests.unitary.test_pod_lease import SPEC
from tests.unitary.test_pod_lease import FakeClock
from tests.unitary.test_pod_lease import FakeControl


class RunOnPodTest(unittest.TestCase):

    def setUp(self) -> None:
        self.clock = FakeClock()
        self.control = FakeControl()
        self.lease = PodLease(self.control, SPEC, clock=self.clock, poll_s=None)
        self.log: list[str] = []

    def _stream(self, argv: list[str], progress: Callable[[], None]) -> None:
        self.log.append(argv[0])
        progress()
        self.clock.now += 600
        if argv[0] == "parse" and self.parse_fails:
            raise CommandFailedError(argv, 1, "out of memory")

    @contextlib.contextmanager
    def _tunnel(self, pod: PodInfo) -> Iterator[None]:
        self.log.append(f"tunnel to {pod.ssh_host}")
        yield
        self.log.append("tunnel closed")

    def _run(self):
        return run_on_pod(
            self.lease,
            pod_steps=lambda pod: [Step("push", ["push", pod.ssh_host]), Step("parse", ["parse"])],
            chat_steps=lambda pod: [Step("summarize", ["summarize"])],
            stream=self._stream, tunnel=self._tunnel)

    def test_steps_run_in_order_with_the_tunnel_around_chat_steps(self) -> None:
        self.parse_fails = False
        outcome = self._run()
        self.assertEqual(self.log, ["push", "parse", "tunnel to 1.2.3.4", "summarize",
                                    "tunnel closed"])
        self.assertEqual(self.control.deleted, ["p1"])
        self.assertEqual((outcome.errors, outcome.pod_seconds, outcome.pod_cost),
                         ([], 1800, Decimal("0.35")))

    def test_failed_step_stops_the_run_and_is_recorded(self) -> None:
        self.parse_fails = True
        outcome = self._run()
        self.assertEqual(self.log, ["push", "parse"])
        self.assertEqual(self.control.deleted, ["p1"])
        self.assertEqual(len(outcome.errors), 1)
        self.assertTrue(outcome.errors[0].startswith("parse: "))

    def test_stalled_pod_is_recorded_as_an_error(self) -> None:
        def stall(argv: list[str], progress: Callable[[], None]) -> None:
            self.clock.now += 1201
            self.lease.watch_once()
            progress()

        outcome = run_on_pod(self.lease, pod_steps=lambda pod: [Step("parse", ["parse"])],
                             chat_steps=lambda pod: [], stream=stall, tunnel=self._tunnel)
        self.assertEqual(self.control.deleted, ["p1"])
        self.assertEqual(outcome.errors, ["pod: no progress for 20 min: pod p1 deleted"])

    def test_ssh_offers_only_the_key_runpodctl_registered(self) -> None:
        with self.lease as pod:
            argv = _ssh(pod)
        self.assertEqual(argv[argv.index("-i") + 1], "/home/d/.runpod/ssh/runpodctl-ssh-key")
        self.assertIn("IdentitiesOnly=yes", argv)
        self.assertEqual(argv[-1], "root@1.2.3.4")

    def test_pushes_do_not_keep_owners_the_pod_volume_refuses(self) -> None:
        build = pod_steps("2027-01", [], ChatModel(name="m:1", digest="abc"))
        with self.lease as pod:
            rsyncs = [step.argv for step in build(pod) if step.argv[0] == "rsync"]
        self.assertTrue(rsyncs)
        for argv in rsyncs:
            self.assertIn("--no-owner", argv)
            self.assertIn("--no-group", argv)

    def test_depot_step_reads_only_the_run_dossiers_when_given(self) -> None:
        chat_model = ChatModel(name="m:1", digest="abc")
        with self.lease as pod:
            scoped = pod_steps("2027-01", ["8786"], chat_model, ["8786", "8073"])(pod)
            unscoped = pod_steps("2027-01", ["8786"], chat_model)(pod)
        depot = next(step.argv for step in scoped if step.name == "embed dépôts")
        self.assertEqual(depot[-2:], ["8786", "8073"])
        depot = next(step.argv for step in unscoped if step.name == "embed dépôts")
        self.assertEqual(depot[-1], "insert-dossier-embedings-command")

    def test_law_summaries_read_only_the_run_dossiers_when_given(self) -> None:
        with self.lease as pod:
            scoped = chat_steps(["8786"], ["8786", "8073"])(pod)
            unscoped = chat_steps(["8786"])(pod)
        laws = next(step.argv for step in scoped if step.name == "summarize laws")
        self.assertEqual(laws[-2:], ["8786", "8073"])
        laws = next(step.argv for step in unscoped if step.name == "summarize laws")
        self.assertEqual(laws[-2:], ["--workers", "4"])

    def test_document_step_never_runs_without_dossier_numbers(self) -> None:
        chat_model = ChatModel(name="m:1", digest="abc")
        with self.lease as pod:
            from_manifest = pod_steps("2027-01", ["8786"], chat_model, ["8786", "8073"])(pod)
            from_scope = pod_steps("2027-01", [], chat_model, ["8786", "8073"])(pod)
            unscoped = pod_steps("2027-01", [], chat_model)(pod)

        def numbers(steps: list[Step]) -> list[str] | None:
            argv = next((s.argv for s in steps if s.name == "embed documents"), None)
            return None if argv is None else argv[argv.index("embed-chd-documents-command") + 1:]
        self.assertEqual(numbers(from_manifest), ["8786"])
        self.assertEqual(numbers(from_scope), ["8786", "8073"])
        self.assertIsNone(numbers(unscoped))

    def test_manifest_push_does_not_rely_on_the_relative_marker_openrsync_ignores(self) -> None:
        build = pod_steps("2027-01", [], ChatModel(name="m:1", digest="abc"))
        with self.lease as pod:
            push = next(step.argv for step in build(pod) if step.name == "push manifest")
        self.assertNotIn("/./", " ".join(push))
        self.assertEqual(push[-1], f"root@1.2.3.4:{POD_DIR}/data/")

    def test_parse_reads_settings_from_the_pushed_code_with_placeholder_secrets(self) -> None:
        build = pod_steps("2027-01", [], ChatModel(name="m:1", digest="abc"))
        with self.lease as pod:
            parse = next(step.argv[-1] for step in build(pod) if step.name == "parse")
        self.assertIn(f"base_path={POD_DIR} ", parse)
        self.assertIn("> secrets/local.yaml", parse)
        self.assertIn("mkdir -p secrets data/parse_cache", parse)  # pulled back even when empty
        self.assertIn("db_password: none", POD_SECRETS)


class ServerOwnedTablesTest(unittest.TestCase):

    def test_publish_dump_leaves_out_the_tables_the_bundle_leaves_out(self) -> None:
        try:
            from app.methodo.beta_bundle import SERVER_OWNED_TABLES
        except ImportError:  # the host Python has no app dependencies; the container checks
            self.skipTest("app dependencies not installed")
        from app.batch import monthly
        self.assertEqual(monthly.SERVER_OWNED_TABLES, SERVER_OWNED_TABLES)


if __name__ == "__main__":
    unittest.main()
