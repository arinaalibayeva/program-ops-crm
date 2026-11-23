"""Creates an account, or sets a new password for an existing one.

    python -m app.create_user you@example.edu --name "Your Name"
    python -m app.create_user you@example.edu --name "Your Name" --org org-acme --org-name "Acme"

New accounts join the demo organization unless --org names another one; a new
organization also needs --org-name.

You're asked for the password, so it never appears in your shell history.
"""

import argparse
import getpass
import sys

from . import models as m
from .auth import MIN_PASSWORD, find_user, hash_password
from .db import SessionLocal
from .services.actions import EMAIL, new_id


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("email")
    parser.add_argument("--name", help="Full name (required for a new account)")
    parser.add_argument("--role", choices=["manager", "admin", "participant"], help="Default: admin for new accounts")
    parser.add_argument("--org", default=m.DEMO_ORG_ID, help=f"Organization id for a new account. Default: {m.DEMO_ORG_ID}")
    parser.add_argument("--org-name", help="Name for the organization, if --org doesn't exist yet")
    args = parser.parse_args()

    email = args.email.strip()
    if not EMAIL.match(email):
        sys.exit("That doesn't look like an email address.")
    password = getpass.getpass("Password: ")
    if len(password) < MIN_PASSWORD:
        sys.exit(f"Use at least {MIN_PASSWORD} characters.")
    if getpass.getpass("Same password again: ") != password:
        sys.exit("The passwords don't match.")

    with SessionLocal() as session:
        user = find_user(session, email)
        if user is None:
            if not args.name:
                sys.exit("New account: add --name \"Your Name\".")
            if session.get(m.Organization, args.org) is None:
                if not args.org_name:
                    sys.exit(f"There's no organization {args.org} yet. Add --org-name to create it.")
                session.add(m.Organization(id=args.org, name=args.org_name.strip()))
            user = m.User(
                id=new_id("user"), organization_id=args.org, name=args.name.strip(), email=email,
                role=args.role or "admin",
            )
            session.add(user)
            action = "Created"
        else:
            action = "Updated the password for"
            if args.name:
                user.name = args.name.strip()
            user.role = args.role or user.role
        user.password_hash = hash_password(password)
        session.commit()
    print(f"{action} {email}.")


if __name__ == "__main__":
    main()
