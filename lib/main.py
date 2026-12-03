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
    if sys.argv[1] not in ("board", "tasks"):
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
