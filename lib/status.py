from profile import cmd_profile, delete_profile
from common import *
def profile_details(profile):
    print(f"\n=== Agent: {profile} ===")
    out, _ = run(["hermes", "profile", "show", profile], check=False)
    for line in out.splitlines():
        if "Skills:" in line:
            continue
        print(line)
    home = profile_home(profile)
    out, _ = run(["hermes", "-p", profile, "config", "get", "model.provider"], check=False)
    print("provider:", out.strip())
    out, _ = run(["hermes", "-p", profile, "config", "get", "model.default"], check=False)
    print("model:   ", out.strip())
    # skills
    available = discover_local_skills(profile)
    disabled = get_disabled_skills(profile)
    enabled_local = [s for s in available if s not in disabled]
    print(f"Local skills: {len(enabled_local)} enabled / {len(available)} total")
    if enabled_local:
        print("Enabled local: " + ", ".join(enabled_local))
    disabled_local = [s for s in available if s in disabled]
    if disabled_local:
        print("Disabled local: " + ", ".join(disabled_local))
    # current tasks
    board = current_board_slug()
    print(f"\nCurrent board: {board}")
    try:
        tasks = fetch_tasks(board)
        mine = [t for t in tasks if t.get("assignee") == profile]
        if mine:
            print("Assigned tasks:")
            for t in mine[:10]:
                print(f"  - {t['id']} [{t.get('status')}] {truncate(t.get('title', ''), 50)}")
        else:
            print("No tasks assigned on this board.")
    except Exception as e:
        print(f"Could not fetch tasks: {e}")
    # sessions
    print("\nRecent sessions:")
    run(["hermes", "-p", profile, "sessions", "list", "--limit", "3"], capture=False, check=False)
    while True:
        print("\nActions: [1] chat  [2] force stop  [3] change skills  [4] update  [5] delete  [0] back")
        choice = input("Choose: ").strip()
        if choice == "0":
            return
        if choice == "1":
            prompt = input("Initial prompt (optional): ").strip()
            if not prompt:
                skills = selected_local_skills(profile)
                if skills:
                    prompt = "You have these enabled local skills: " + ", ".join(skills) + ". read each skill and understand your specialty. Read .hermes.md to understand how Hermes agents operate and collaborate, and read AGENTS.md to understand how agents work within the repository."
            launch_hermes_profile(profile, prompt or None)
        elif choice == "2":
            print(f"Stopping processes for {profile}...")
            subprocess.run(["pkill", "-f", f"hermes -p {profile}"], check=False)
            print("Done.")
        elif choice == "3":
            available = discover_local_skills(profile)
            print("Local skills:")
            print(", ".join(available) if available else "(none)")
            raw = input("Enabled local skills (comma-separated; blank=all; 'none'=none): ").strip()
            if raw.lower() == "none":
                enabled = set()
            elif raw == "":
                enabled = set(available)
            else:
                enabled = {s.strip() for s in raw.split(",") if s.strip()}
            invalid = [s for s in enabled if s not in available]
            if invalid:
                print("Unknown skills: " + ", ".join(invalid))
                continue
            try:
                save_disabled_local_skills(profile, available, enabled)
            except Exception as e:
                print(f"ERROR: {e}")
                continue
            print(f"Saved: {len(enabled)} enabled local, {len(available) - len(enabled)} disabled local. Built-in skills unchanged.")
        elif choice == "4":
            print("Leave blank to keep current value.")
            model = input("New default model: ").strip()
            api_key = input("New API key: ").strip()
            base_url = input("New base URL: ").strip()
            try:
                cmd_profile(argparse.Namespace(
                    name=profile,
                    model=model or None,
                    api_key=api_key or None,
                    base_url=base_url or None,
                ))
            except Exception as e:
                print(f"ERROR: {e}")
        elif choice == "5":
            confirm = input(f"Delete profile {profile}? (y/N): ").strip().lower()
            if confirm == "y":
                try:
                    delete_profile(profile, yes=True)
                except Exception as e:
                    print(f"ERROR: {e}")
            return
        else:
            print("Unknown action.")


def choose_profile_curses(profiles):
    def _draw(stdscr):
        curses.curs_set(0)
        idx = 0
        while True:
            stdscr.clear()
            h, w = stdscr.getmaxyx()
            stdscr.addstr(0, 0, "Select an agent (Up/Down, Enter, q, c=create)"[: w - 1])
            for i, p in enumerate(profiles):
                row = i + 2
                if row >= h - 1:
                    break
                if i == idx:
                    stdscr.attron(curses.A_REVERSE)
                    stdscr.addstr(row, 0, p[: w - 1])
                    stdscr.attroff(curses.A_REVERSE)
                else:
                    stdscr.addstr(row, 0, p[: w - 1])
            if h > 3:
                stdscr.addstr(h - 1, 0, "Up/Down select | Enter open | c create | q quit"[: w - 1])
            stdscr.refresh()
            key = stdscr.getch()
            if key == curses.KEY_UP:
                idx = max(0, idx - 1)
            elif key == curses.KEY_DOWN:
                idx = min(len(profiles) - 1, idx + 1)
            elif key in (10, 13, curses.KEY_ENTER):
                return profiles[idx]
            elif key in (ord("q"), ord("Q"), 27):
                return None
            elif key in (ord("c"), ord("C")):
                return "__create__"
    return curses.wrapper(_draw)


def cmd_status(args):
    if args.profile:
        profile_details(args.profile)
        return
    profiles = list_profiles()

    def create_interactive():
        name = input("Profile name: ").strip()
        if not name:
            print("Cancelled.")
            return
        model = input("Default model (required for new profile): ").strip()
        api_key = input("API key (optional): ").strip()
        base_url = input("Base URL (optional): ").strip()
        provider = input("Provider (optional): ").strip()
        try:
            cmd_profile(argparse.Namespace(
                name=name,
                model=model or None,
                api_key=api_key or None,
                base_url=base_url or None,
                provider=provider or None,
            ))
        except Exception as e:
            print(f"ERROR: {e}")
            return
        available = discover_local_skills(name)
        if available:
            print("Local skills:", ", ".join(available))
            raw = input("Enabled local skills (comma-separated; blank=none; 'all'=all; 'none'=none): ").strip()
            if raw == "" or raw.lower() == "none":
                enabled = set()
            elif raw.lower() == "all":
                enabled = set(available)
            else:
                enabled = {x.strip() for x in raw.split(",") if x.strip()}
            invalid = [x for x in enabled if x not in available]
            if invalid:
                print("Unknown skills: " + ", ".join(invalid))
            else:
                try:
                    save_disabled_local_skills(name, available, enabled)
                    print(f"Saved: {len(enabled)} enabled local, {len(available) - len(enabled)} disabled local.")
                except Exception as e:
                    print(f"ERROR: {e}")

    while True:
        profiles = list_profiles()
        if sys.stdin.isatty() and sys.stdout.isatty():
            try:
                sel = choose_profile_curses(profiles)
            except curses.error:
                sel = None
                print("Agents:")
                for i, p in enumerate(profiles, 1):
                    print(f"  {i}. {p}")
                print("  c. create new agent")
                raw = input("Select number, 'c' to create, or q to quit: ").strip()
                if raw.lower() == "c":
                    sel = "__create__"
                elif raw.isdigit() and 1 <= int(raw) <= len(profiles):
                    sel = profiles[int(raw) - 1]
                else:
                    sel = None
        else:
            print("Agents:")
            for i, p in enumerate(profiles, 1):
                print(f"  {i}. {p}")
            print("  c. create new agent")
            raw = input("Select number, 'c' to create, or q to quit: ").strip()
            if raw.lower() == "c":
                sel = "__create__"
            elif raw.isdigit() and 1 <= int(raw) <= len(profiles):
                sel = profiles[int(raw) - 1]
            else:
                sel = None

        if sel == "__create__":
            create_interactive()
            continue
        if not sel:
            return
        profile_details(sel)


