import sys

from app.cli import catalogue, create_superuser, import_content

COMMANDS = {
    "import-content": import_content.main,
    "create-superuser": create_superuser.main,
    "build-catalogue": catalogue.build,
    "export-content": catalogue.export,
    "index-users": catalogue.index_users,
}


def main(argv: list[str] | None = None) -> int:
    arguments = list(sys.argv[1:] if argv is None else argv)
    if not arguments or arguments[0] not in COMMANDS:
        print("Available commands:", ", ".join(sorted(COMMANDS)))
        return 1
    return COMMANDS[arguments[0]](arguments[1:])


if __name__ == "__main__":
    sys.exit(main())
