"""Create the first admin: python -m app.create_admin you@example.com"""

import getpass
import sys

from pydantic import ValidationError
from sqlalchemy.exc import IntegrityError

from app.db import SessionLocal
from app.models import User
from app.schemas import UserIn
from app.security import hasher


def main() -> None:
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    # Piped input lets scripts use this; a person gets a hidden prompt.
    if sys.stdin.isatty():
        password = getpass.getpass("Password (10+ characters): ")
    else:
        password = sys.stdin.readline().rstrip("\r\n")
    try:
        data = UserIn(email=sys.argv[1], password=password, role="admin")
    except ValidationError as error:
        sys.exit("\n".join(f"{e['loc'][0]}: {e['msg']}" for e in error.errors()))
    with SessionLocal() as db:
        db.add(User(email=data.email, password_hash=hasher.hash(data.password), role="admin"))
        try:
            db.commit()
        except IntegrityError:
            sys.exit("That email is already registered")
    print(f"Admin {data.email} created")


if __name__ == "__main__":
    main()
