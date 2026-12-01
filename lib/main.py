from profile import cmd_profile, cmd_delete_profile
from board import cmd_board
from tasks import cmd_tasks
from status import cmd_status
from common import *
def build_parser():
    parser = argparse.ArgumentParser(
        prog="agents",
        description="Hermes helper CLI",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""Examples:
  agents
      Interactive list of agents.
  agents engineer
      Show details/actions for the 'engineer' profile.
  agents profile -n engineer -m anthropic/claude-sonnet-4 -key sk-... -url https://openrouter.ai/api/v1
      Create or update a profile.
  agents board
      List/select boards interactively.
  agents board my-project
      Create or switch to a board.
  agents tasks my-project
      List all tasks on a board.
  agents tasks my-project todo
      List tasks with status 'todo'.

See USAGE.md for full documentation.
""",
    )
    sub = parser.add_subparsers(dest="cmd", required=True)

    p = sub.add_parser("profile", help="Create or update a profile", description="Create or update a Hermes profile. Only -n is required; other fields are optional and update only when provided.")
    p.add_argument("-n", "--name", "--profile", required=True, dest="name", help="Profile name (required)")
    p.add_argument("-m", "--model", "--default-model", dest="model", default=None, help="Default model id")
    p.add_argument("-key", "--key", "--api-key", dest="api_key", default=None, help="API key")
    p.add_argument("-url", "--url", "--base-url", dest="base_url", default=None, help="Base URL")
    p.add_argument("-p", "--provider", dest="provider", default=None, help="Provider id (optional; inferred from base URL if omitted)")
    p.add_argument("-d", "--delete", action="store_true", help="Delete the named profile")
    p.add_argument("-y", "--yes", action="store_true", help="Skip confirmation (with --delete)")
    p.set_defaults(func=cmd_profile)

    d = sub.add_parser("delete", help="Delete a profile", description="Delete a Hermes profile.")
    d.add_argument("name", nargs="?", help="Profile name (optional if -n provided)")
    d.add_argument("-n", "--name", "--profile", dest="name", help="Profile name")
    d.add_argument("-y", "--yes", action="store_true", help="Skip confirmation")
    d.set_defaults(func=cmd_delete_profile)

    b = sub.add_parser("board", help="List/create/switch boards", description="With no name, lists boards for selection (c=create). With a name, creates if missing (workspace defaults to current dir), otherwise switches.")
    b.add_argument("name", nargs="?", help="Board name (optional)")
    b.add_argument("workspace", nargs="?", help="Default workspace path (optional; defaults to current directory)")
    b.set_defaults(func=cmd_board)

    t = sub.add_parser("tasks", help="List tasks on a board", description="Lists tasks on a board. If status is omitted, lists all tasks.")
    t.add_argument("board", help="Board name")
    t.add_argument("status", nargs="?", help="Task status filter (optional)")
    t.set_defaults(func=cmd_tasks)

    return parser


def main():
    if len(sys.argv) == 1:
        cmd_status(argparse.Namespace(profile=None))
        return
    if sys.argv[1] in ("--help", "-h", "help"):
        build_parser().print_help()
        return
    if sys.argv[1] not in ("profile", "board", "tasks", "delete"):
        cmd_status(argparse.Namespace(profile=sys.argv[1]))
        return

    parser = build_parser()
    args = parser.parse_args()
    try:
        args.func(args)
    except KeyboardInterrupt:
        print("\nCancelled.")
        sys.exit(130)
    except Exception as e:
        print(f"ERROR: {e}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
