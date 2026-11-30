from common import *
def truncate(text, width=34):
    text = (text or "").replace("\n", " ")
    if len(text) <= width:
        return text
    return text[: width - 3] + "..."


def fetch_tasks(board, status=None):
    cmd = ["hermes", "kanban"]
    if board:
        cmd += ["--board", board]
    cmd += ["list", "--json"]
    if status:
        cmd += ["--status", status]
    out, _ = run(cmd)
    tasks = json.loads(out)
    return tasks


def choose_task_curses(tasks):
    def _draw(stdscr):
        curses.curs_set(0)
        idx = 0
        while True:
            stdscr.clear()
            h, w = stdscr.getmaxyx()
            stdscr.addstr(0, 0, "Select a task (Up/Down, Enter, q, c=create)"[: w - 1])
            for i, task in enumerate(tasks):
                assignee = task.get("assignee") or "unassigned"
                status = task.get("status") or ""
                line = f"{i + 1}. {truncate(task.get('title', ''), 30)}  [{task['id']}]  {status}  {assignee}"
                row = i + 2
                if row >= h - 1:
                    break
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
                idx = min(len(tasks) - 1, idx + 1)
            elif key in (10, 13, curses.KEY_ENTER):
                return tasks[idx]
            elif key in (ord("q"), ord("Q"), 27):
                return None
            elif key in (ord("c"), ord("C")):
                return "__create__"
    return curses.wrapper(_draw)


def choose_task_plain(tasks):
    print("Tasks:")
    for i, task in enumerate(tasks, 1):
        assignee = task.get("assignee") or "unassigned"
        status = task.get("status") or ""
        print(f"  {i}. {truncate(task.get('title', ''), 30)}  [{task['id']}]  {status}  {assignee}")
    while True:
        raw = input("Select task number, 'c' to create, or q to quit: ").strip()
        if raw.lower() in ("q", "quit", ""):
            return None
        if raw.lower() == "c":
            return "__create__"
        if raw.isdigit() and 1 <= int(raw) <= len(tasks):
            return tasks[int(raw) - 1]
        print("Invalid selection.")


def select_task(tasks):
    if sys.stdin.isatty() and sys.stdout.isatty():
        try:
            return choose_task_curses(tasks)
        except curses.error:
            return choose_task_plain(tasks)
    return choose_task_plain(tasks)


def show_task_details(task, board=None):
    if board:
        try:
            out, _ = run(["hermes", "kanban", "--board", board, "show", task["id"], "--json"])
            data = json.loads(out)
            task = data.get("task", task)
            # Recover session_id from events if the task field is null.
            if not task.get("session_id"):
                for e in data.get("events", []):
                    payload = e.get("payload") or {}
                    if isinstance(payload, dict) and payload.get("session_id"):
                        task["session_id"] = payload["session_id"]
                        break
        except Exception:
            pass
    print("\n--- Task Details ---")
    for key in ("id", "title", "status", "assignee", "session_id", "priority", "created_by", "created_at", "workspace_path"):
        val = task.get(key)
        if val is not None:
            print(f"{key}: {val}")
    body = task.get("body")
    if body:
        print(f"body: {body}")
    print("--------------------\n")
    return task



def create_task_interactive(board):
    title = input("Task title: ").strip()
    if not title:
        print("Cancelled.")
        return
    body = input("Task body (optional): ").strip()
    assignee = input("Assignee (optional): ").strip()
    status = input("Status (ready/blocked/running, default ready): ").strip().lower() or "ready"
    # Determine default workspace from board or cwd.
    default_ws = os.getcwd()
    try:
        from board import fetch_boards
        boards = fetch_boards()
        for b in boards:
            if b["slug"] == board and b.get("default_workdir"):
                default_ws = b["default_workdir"]
                break
    except Exception:
        pass
    ws = input(f"Workspace (blank = {default_ws}): ").strip() or default_ws
    cmd = ["hermes", "kanban", "--board", board, "create", title]
    if body:
        cmd += ["--body", body]
    if assignee:
        cmd += ["--assignee", assignee]
    if status in ("blocked", "running"):
        cmd += ["--initial-status", status]
    if ws:
        cmd += ["--workspace", f"dir:{ws}"]
    run(cmd)
    print(f"Created task on board {board} (workspace: {ws}).")


def cmd_tasks(args):
    from board import ensure_board
    board = ensure_board(args.board)
    status = args.status
    while True:
        tasks = fetch_tasks(board, status)
        if not tasks:
            if status:
                print(f"No tasks with status '{status}'.")
            else:
                print("No tasks found.")
            return
        task = select_task(tasks)
        if task == "__create__":
            create_task_interactive(board)
            continue
        if task is None:
            return
        task = show_task_details(task, board)
        while True:
            action = input("Action [a]ssign [u]nassign [s]tatus [o]pen chat [l]og [x]context [r]emove [b]ack: ").strip().lower()
            if action in ("b", "back", ""):
                break
            if action in ("a", "assign"):
                profile = input("Profile/agent name: ").strip()
                if profile:
                    run(["hermes", "kanban", "--board", board, "assign", task["id"], profile])
                    print(f"Assigned {task['id']} to {profile}")
                break
            elif action in ("u", "unassign"):
                run(["hermes", "kanban", "--board", board, "assign", task["id"], "none"])
                print(f"Unassigned {task['id']}")
                break
            elif action in ("s", "status"):
                new_status = input("New status (done/blocked/ready/review/reopen/unblock): ").strip().lower()
                tid = task["id"]
                if new_status in ("done", "complete"):
                    run(["hermes", "kanban", "--board", board, "complete", tid])
                elif new_status in ("blocked", "block"):
                    run(["hermes", "kanban", "--board", board, "block", tid])
                elif new_status in ("ready", "promote"):
                    run(["hermes", "kanban", "--board", board, "promote", tid])
                elif new_status in ("review",):
                    run(["hermes", "kanban", "--board", board, "request-review", tid])
                elif new_status in ("reopen",):
                    run(["hermes", "kanban", "--board", board, "reopen-review", tid])
                elif new_status in ("unblock",):
                    run(["hermes", "kanban", "--board", board, "unblock", tid])
                else:
                    print("Unsupported status. Use: done, blocked, ready, review, reopen, unblock.")
                    continue
                print(f"Updated {tid} -> {new_status}")
                break
            elif action in ("o", "open", "chat"):
                assignee = task.get("assignee")
                if not assignee:
                    print("No agent assigned to this task.")
                    continue
                title = task.get("title") or ""
                body = task.get("body") or ""
                workspace = task.get("workspace_path") or ""
                query = f"Task: {title}."
                if body:
                    query += f" Body: {body}."
                if workspace:
                    query += f" Workspace: {workspace}."
                query += " What are you working on and what is the status?"
                print(f"Opening chat for {assignee}...")
                os.execvp("hermes", ["hermes", "-p", assignee, "chat", "--cli", "-q", query])

            elif action in ("l", "log"):
                run(["hermes", "kanban", "--board", board, "log", task["id"]], capture=False, check=False)
                continue
            elif action in ("x", "context"):
                run(["hermes", "kanban", "--board", board, "context", task["id"]], capture=False, check=False)
                continue
            elif action in ("r", "remove"):
                # need unassigned first
                fresh = None
                for t in fetch_tasks(board, status):
                    if t["id"] == task["id"]:
                        fresh = t
                        break
                if fresh and fresh.get("assignee"):
                    print("Task must be unassigned before removal.")
                else:
                    run(["hermes", "kanban", "--board", board, "archive", task["id"]])
                    print(f"Removed (archived) {task['id']}")
                break
            else:
                print("Unknown action.")
        # loop back to list


