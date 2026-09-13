import sys

from app.cli import create_superuser, import_content

COMMANDS = {
    "import-content": import_content.main,
    "create-superuser": create_superuser.main,
}


def main(argv: list[str] | None = None) -> int:
    arguments = list(sys.argv[1:] if argv is None else argv)
    if not arguments or arguments[0] not in COMMANDS:
        print("Comandos disponibles:", ", ".join(sorted(COMMANDS)))
        return 1
    return COMMANDS[arguments[0]](arguments[1:])


if __name__ == "__main__":
    sys.exit(main())
