from tasks import cmd_tasks
from common import *


def set_board_profiles(profiles):
    names = []
    for value in profiles or []:
        for name in str(value).split(","):
            name = name.strip()
            if name and name not in names:
                names.append(name)
    if not names:
        return
    if any(name.lower() == "none" for name in names):
        if len(names) != 1:
            raise RuntimeError("'none' cannot be combined with profile names")
        names = ["--none"]
    run(["hermes", "kanban", "profiles", "set", *names], capture=False)


def ensure_board(board_name):
    slug = slugify(board_name)
    # try create
    out, rc = run(["hermes", "kanban", "boards", "create", slug, "--name", board_name, "--switch"], check=False)
    if rc != 0:
        # already exists or other; switch
        run(["hermes", "kanban", "boards", "switch", slug], check=False)
    return slug


def fetch_boards(include_archived=False):
    cmd = ["hermes", "kanban", "boards", "list", "--json"]
    if include_archived:
        cmd.append("--all")
    out, _ = run(cmd)
    return json.loads(out)


def choose_board_curses(boards):
    def _draw(stdscr):
        curses.curs_set(0)
        idx = 0
        while True:
            stdscr.clear()
            h, w = stdscr.getmaxyx()
            stdscr.addstr(0, 0, "Select a board (Up/Down, Enter, q, c=create)"[: w - 1])
            for i, b in enumerate(boards):
                row = i + 2
                if row >= h - 1:
                    break
                line = f"{i + 1}. {b.get('name') or b['slug']}  [{b['slug']}]  tasks={b.get('total', 0)}"
                if i == idx:
                    stdscr.attron(curses.A_REVERSE)
                    stdscr.addstr(row, 0, line[: w - 1])
                    stdscr.attroff(curses.A_REVERSE)
                else:
                    stdscr.addstr(row, 0, line[: w - 1])
            stdscr.refresh()
            key = stdscr.getch()
            if key == curses.KEY_UP:
                idx = max(0, idx - 1)
            elif key == curses.KEY_DOWN:
                idx = min(len(boards) - 1, idx + 1)
            elif key in (10, 13, curses.KEY_ENTER):
                return boards[idx]
            elif key in (ord("q"), ord("Q"), 27):
                return None
            elif key in (ord("c"), ord("C")):
                return "__create__"
    return curses.wrapper(_draw)


def choose_board_plain(boards):
    print("Boards:")
    for i, b in enumerate(boards, 1):
        print(f"  {i}. {b.get('name') or b['slug']}  [{b['slug']}]  tasks={b.get('total', 0)}")
    while True:
        raw = input("Select board number, 'c' to create, or q to quit: ").strip()
        if raw.lower() in ("q", "quit", ""):
            return None
        if raw.lower() == "c":
            return "__create__"
        if raw.isdigit() and 1 <= int(raw) <= len(boards):
            return boards[int(raw) - 1]
        print("Invalid selection.")


def select_board(boards):
    if sys.stdin.isatty() and sys.stdout.isatty():
        try:
            return choose_board_curses(boards)
        except curses.error:
            return choose_board_plain(boards)
    return choose_board_plain(boards)


def board_details(slug):
    run(["hermes", "kanban", "boards", "switch", slug], check=False)
    out, _ = run(["hermes", "kanban", "boards", "show"], check=False)
    print(out.strip())
    policy, _ = run(["hermes", "kanban", "profiles", "show"], check=False)
    print(policy.strip())
    return slug


def cmd_board(args):
    name = args.name
    workspace = args.workspace or os.getcwd()
    profiles = getattr(args, "profiles", None)
    if not name:
        boards = fetch_boards()
        if not boards:
            print("No boards found.")
            return
        board = select_board(boards)
        if board == "__create__":
            name = input("Board name: ").strip()
            if not name:
                return
            ws = input(f"Default workspace (blank = {os.getcwd()}): ").strip() or os.getcwd()
            slug = slugify(name)
            run(["hermes", "kanban", "boards", "create", slug, "--name", name, "--default-workdir", ws, "--switch"])
            print(f"Created board: {slug} (workspace: {ws})")
            if profiles is None:
                profiles = [input("Allowed profiles (comma-separated; blank=all; none=deny all): ").strip()]
            set_board_profiles(profiles)
        elif board is None:
            return
        else:
            slug = board["slug"]
            if profiles is not None:
                raise RuntimeError(f"Board {slug!r} already exists; --profiles applies only when creating a board")
    else:
        slug = slugify(name)
        boards = fetch_boards()
        exists = any(b["slug"] == slug for b in boards)
        if not exists:
            ws = workspace or os.getcwd()
            run(["hermes", "kanban", "boards", "create", slug, "--name", name, "--default-workdir", ws, "--switch"])
            print(f"Created board: {slug} (workspace: {ws})")
            set_board_profiles(profiles)
        else:
            if profiles is not None:
                raise RuntimeError(f"Board {slug!r} already exists; --profiles applies only when creating a board")
            run(["hermes", "kanban", "boards", "switch", slug], check=False)
    while True:
        board_details(slug)
        action = input("Action [t]ask list [c]reate task [d]elete board [b]ack: ").strip().lower()
        if action in ("b", "back", ""):
            return
        if action in ("c", "create"):
            from tasks import create_task_interactive
            create_task_interactive(slug)
            continue
        if action in ("t", "tasks"):
            cmd_tasks(argparse.Namespace(board=slug, status=None))
            continue
        if action in ("d", "delete"):
            confirm = input(f"Delete board {slug}? (y/N): ").strip().lower()
            if confirm == "y":
                run(["hermes", "kanban", "boards", "rm", slug, "--delete"], check=False)
                print(f"Deleted board: {slug}")
            return
        print("Unknown action.")


