import argparse
import sys

from app.core.config import settings
from app.core.logging import logger
from app.core.security import verify_password
from app.repositories import users as users_repo


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="python -m app.cli create-superuser",
        description="Create or update the admin panel superuser",
    )
    parser.add_argument("--email", default=settings.superuser_email)
    parser.add_argument("--username", default=settings.superuser_username)
    parser.add_argument("--password", default=settings.superuser_password)
    args = parser.parse_args(argv)

    if not args.email or not args.password:
        logger.error("Faltan SUPERUSER_EMAIL o SUPERUSER_PASSWORD")
        return 1

    email = args.email.strip().lower()
    existing = users_repo.get_by_email(email)

    if existing:
        users_repo.update_user(
            existing["uuid"],
            {
                "is_superuser": True,
                "is_verified": True,
                "is_active": True,
            },
        )
        # Changing the password signs the admin out, so repeating the command does not.
        if not verify_password(args.password, existing.get("password_hash")):
            users_repo.set_password(existing["uuid"], args.password)
        users_repo.index_user(existing)
        logger.info("Superusuario actualizado: %s", email)
        return 0

    user = users_repo.create_user(
        email=email,
        password=args.password,
        username=args.username,
        is_verified=True,
        is_superuser=True,
    )
    logger.info("Superusuario creado: %s (%s)", user["email"], user["username"])
    return 0


if __name__ == "__main__":
    sys.exit(main())
