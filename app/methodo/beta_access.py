"""
Beta testers (#108): invited by Darius, one account per email, a generated password he sends.
"""
import secrets

from ecodev_core import AppUser
from ecodev_core import Permission
from passlib.context import CryptContext
from sqlmodel import select
from sqlmodel import Session

_PASSWORDS = CryptContext(schemes=['bcrypt'], deprecated='auto')
# Compared against when the email is unknown, so a miss takes as long as a wrong password
_DUMMY_HASH = _PASSWORDS.hash('not a password')
_PASSWORD_BYTES = 12  # 16 url-safe characters


def invite_tester(session: Session, email: str) -> str:
    """
    Create the tester `email`, or reset their password, and return the new password.

    Purpose: `invite-tester-command`, run by Darius on the beta server; he sends the
    password to the tester. The password is stored hashed only.
    """
    user = _find(session, email) or AppUser(user=_normalise(email), password='')
    password = secrets.token_urlsafe(_PASSWORD_BYTES)
    user.password = _PASSWORDS.hash(password)
    user.permission = Permission.Client
    session.add(user)
    session.commit()
    return password


def revoke_tester(session: Session, email: str) -> None:
    """Close a tester's access; their feedback stays."""
    if (user := _find(session, email)) is not None:
        user.permission = Permission.DENIED_PERMISSION
        session.add(user)
        session.commit()


def authenticate_tester(session: Session, email: str, password: str) -> bool:
    """True when `email` is a tester (or reviewer) with access and `password` is theirs."""
    user = _find(session, email)
    matches = _PASSWORDS.verify(password, user.password if user else _DUMMY_HASH)
    return matches and user is not None and user.permission != Permission.DENIED_PERMISSION


def _find(session: Session, email: str) -> AppUser | None:
    return session.exec(select(AppUser).where(AppUser.user == _normalise(email))).first()


def _normalise(email: str) -> str:
    return email.strip().lower()
