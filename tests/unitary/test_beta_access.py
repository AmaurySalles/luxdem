"""Invite login for the beta (#108): testers, the login gate, no indexing."""
import unittest

from ecodev_core import AppRight
from ecodev_core import AppUser
from flask import Flask
from sqlmodel import create_engine
from sqlmodel import Session
from sqlmodel import SQLModel

from app.methodo.beta_access import authenticate_tester
from app.methodo.beta_access import invite_tester
from app.methodo.beta_access import revoke_tester
from app.pages.common.beta_gate import install_beta_gate


def _session() -> Session:
    engine = create_engine("sqlite://")
    SQLModel.metadata.create_all(engine, tables=[AppUser.__table__, AppRight.__table__])
    return Session(engine)


class TesterAccessTest(unittest.TestCase):
    def setUp(self) -> None:
        self.session = _session()

    def tearDown(self) -> None:
        self.session.close()

    def test_invited_tester_logs_in_with_the_given_password(self) -> None:
        password = invite_tester(self.session, "Tester@Example.lu")
        self.assertTrue(authenticate_tester(self.session, "tester@example.lu", password))

    def test_wrong_password_is_refused(self) -> None:
        invite_tester(self.session, "tester@example.lu")
        self.assertFalse(authenticate_tester(self.session, "tester@example.lu", "guess"))

    def test_unknown_tester_is_refused(self) -> None:
        self.assertFalse(authenticate_tester(self.session, "nobody@example.lu", "guess"))

    def test_reinvite_replaces_the_password(self) -> None:
        first = invite_tester(self.session, "tester@example.lu")
        second = invite_tester(self.session, "tester@example.lu")
        self.assertFalse(authenticate_tester(self.session, "tester@example.lu", first))
        self.assertTrue(authenticate_tester(self.session, "tester@example.lu", second))

    def test_revoked_tester_is_refused(self) -> None:
        password = invite_tester(self.session, "tester@example.lu")
        revoke_tester(self.session, "tester@example.lu")
        self.assertFalse(authenticate_tester(self.session, "tester@example.lu", password))


class BetaGateTest(unittest.TestCase):
    def setUp(self) -> None:
        server = Flask(__name__)
        server.add_url_rule("/", "home", lambda: "verdicts")
        server.add_url_rule("/_dash-update-component", "dash", lambda: "{}",
                            methods=["POST"])
        server.add_url_rule("/verdicts", "verdicts", lambda: "verdicts")
        install_beta_gate(server, "test-secret",
                          lambda email, password: (email, password) == ("t@x.lu", "pw"),
                          home_path="/verdicts")
        self.client = server.test_client()

    def _login(self, password: str = "pw") -> object:
        return self.client.post("/connexion", data={"email": "t@x.lu", "password": password})

    def test_anonymous_page_load_goes_to_login(self) -> None:
        response = self.client.get("/")
        self.assertEqual(302, response.status_code)
        self.assertTrue(response.location.startswith("/connexion"))

    def test_anonymous_callback_is_refused(self) -> None:
        self.assertEqual(401, self.client.post("/_dash-update-component").status_code)

    def test_logged_in_tester_sees_the_site(self) -> None:
        self.assertEqual(302, self._login().status_code)
        self.assertEqual(b"verdicts", self.client.get("/verdicts").data)

    def test_root_leads_to_the_beta_home(self) -> None:
        self._login()
        self.assertEqual("/verdicts", self.client.get("/").location)

    def test_wrong_password_stays_on_login(self) -> None:
        self.assertEqual(401, self._login("nope").status_code)
        self.assertEqual(302, self.client.get("/").status_code)

    def test_logout_ends_the_session(self) -> None:
        self._login()
        self.client.get("/deconnexion")
        self.assertEqual(302, self.client.get("/").status_code)

    def test_robots_disallow_everything_without_login(self) -> None:
        response = self.client.get("/robots.txt")
        self.assertEqual(200, response.status_code)
        self.assertIn(b"Disallow: /", response.data)

    def test_every_response_says_noindex(self) -> None:
        for response in (self.client.get("/"), self.client.get("/connexion"),
                         self.client.get("/robots.txt")):
            self.assertIn("noindex", response.headers["X-Robots-Tag"])

    def test_login_redirect_stays_on_the_site(self) -> None:
        response = self.client.post("/connexion?next=https://evil.example/",
                                    data={"email": "t@x.lu", "password": "pw"})
        self.assertEqual("/verdicts", response.location)


if __name__ == "__main__":
    unittest.main()
