"""Commands for the person who runs the server.

python -m app.cli create-super-admin   Create the first account
python -m app.cli password-link        Print a password link for an account
"""

import argparse
import getpass
import sys
import uuid

from pydantic import EmailStr, TypeAdapter, ValidationError
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.security import hash_password
from app.db.session import get_engine
from app.models import User
from app.schemas.auth import NewPassword
from app.schemas.common import Name
from app.services import audit, auth, passwords


def _valid(kind, value: str, problem: str) -> str:
    try:
        return TypeAdapter(kind).validate_python(value)
    except ValidationError:
        sys.exit(problem)


def create_super_admin(session: Session) -> None:
    email = _valid(EmailStr, input("Email: ").strip(), "That is not a valid email address.")
    if auth.find_user(session, email):
        sys.exit("An account with this email already exists.")
    name = _valid(Name, input("Full name: "), "Enter a name.")
    password = getpass.getpass("Password (at least 10 characters): ")
    _valid(NewPassword, password, "The password must have 10 to 128 characters.")
    if getpass.getpass("Repeat the password: ") != password:
        sys.exit("The passwords do not match.")

    user = User(
        id=uuid.uuid4(),
        email=auth.normalise_email(email),
        full_name=name,
        password_hash=hash_password(password),
        is_super_admin=True,
    )
    session.add(user)
    session.flush()
    audit.record(session, "account.super_admin_created", subject=user.email, actor=None, ip=None)
    session.commit()
    print(f"Super admin created. Sign in at {get_settings().public_url}")


def password_link(session: Session) -> None:
    user = auth.find_user(session, input("Email: "))
    if user is None or not user.is_active:
        sys.exit("There is no active account with this email.")
    link = passwords.create_link(session, get_settings(), user)
    audit.record(session, "account.password_link_created", subject=user.email, actor=None, ip=None)
    session.commit()
    print(f"This link works once. Anyone who has it can set the password:\n{link}")


COMMANDS = {"create-super-admin": create_super_admin, "password-link": password_link}

if __name__ == "__main__":
    parser = argparse.ArgumentParser(prog="python -m app.cli")
    parser.add_argument("command", choices=COMMANDS)
    with Session(get_engine()) as db:
        COMMANDS[parser.parse_args().command](db)
