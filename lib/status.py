from profile import cmd_profile, delete_profile
from common import *
def choose_skills_curses(available, enabled):
    enabled = set(enabled)

    def _draw(stdscr):
        curses.curs_set(0)
        idx = 0
        while True:
            stdscr.clear()
            h, w = stdscr.getmaxyx()
            stdscr.addstr(0, 0, "Toggle skills: Space=toggle, a=all, n=none, Enter=confirm, q=cancel"[: w - 1])
            for i, skill in enumerate(available):
                row = i + 2
                if row >= h - 1:
                    break
                mark = "x" if skill in enabled else " "
                line = f"[{mark}] {skill}"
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
                idx = min(len(available) - 1, idx + 1)
            elif key == ord(" "):
                skill = available[idx]
                if skill in enabled:
                    enabled.discard(skill)
                else:
                    enabled.add(skill)
            elif key in (ord("a"), ord("A")):
                enabled.update(available)
            elif key in (ord("n"), ord("N")):
                enabled.clear()
            elif key in (10, 13, curses.KEY_ENTER):
                return set(enabled)
            elif key in (ord("q"), ord("Q"), 27):
                return None

    return curses.wrapper(_draw)


def select_enabled_skills(available, initial_enabled=None, allow_cancel=True, blank_all=True):
    available = list(available)
    if not available:
        print("No local skills available.")
        return set()
    initial_enabled = set(initial_enabled or ())

    if sys.stdin.isatty() and sys.stdout.isatty():
        try:
            result = choose_skills_curses(available, initial_enabled)
            if result is None and allow_cancel:
                return None
            if result is None:
                return set()
            return result
        except curses.error:
            pass

    print("Local skills:")
    print(", ".join(available))
    raw = input("Enabled local skills (comma-separated; blank=all; 'none'=none): ").strip()
    if raw.lower() == "none":
        return set()
    if raw.lower() == "all":
        return set(available)
    if raw == "":
        return set(available) if blank_all else set()
    return {x.strip() for x in raw.split(",") if x.strip()}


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
    desc, _ = run(["hermes", "profile", "describe", profile], check=False)
    desc = desc.strip()
    print("description:", desc if desc else "N/A")
    # skills
    available = discover_local_skills(profile)
    disabled = get_disabled_skills(profile)
    disabled_local = [s for s in available if s in disabled]
    print("Local skills:", ", ".join(available) if available else "(none)")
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
        print("\nActions: [1] chat  [2] force stop  [3] set skills  [4] set model  [5] sync MCPs  [6] auto-describe  [7] delete  [0] back")
        choice = input("Choose: ").strip()
        if choice == "0":
            return
        if choice == "1":
            prompt = input("Initial prompt (optional): ").strip()
            if not prompt:
                skills = selected_local_skills(profile)
                if skills:
                    from pathlib import Path
                    desc, _ = run(["hermes", "profile", "describe", profile], check=False)
                    desc = (desc or "").strip()
                    template_path = Path(__file__).resolve().parent / "initial_prompt_template.txt"
                    prompt = template_path.read_text().replace("{profile-name}", profile).replace("{profile-description}", desc).replace("{skills}", "\n".join(f"- {skill}" for skill in skills))
            launch_hermes_profile(profile, prompt or None)
        elif choice == "2":
            print(f"Stopping processes for {profile}...")
            subprocess.run(["pkill", "-f", f"hermes -p {profile}"], check=False)
            print("Done.")
        elif choice == "3":
            if profile == "default":
                print("Default profile already contains all skills.")
                continue
            while True:
                print("\nSet skills: [1] local  [2] built-in  [0] back")
                sub = input("Choose: ").strip()
                if sub == "0":
                    break
                if sub == "1":
                    available = discover_local_skills("default")
                elif sub == "2":
                    available = discover_builtin_skills()
                else:
                    print("Unknown option.")
                    continue
                profile_skills_root = os.path.join(profile_home(profile), "skills")
                disabled = get_disabled_skills(profile)
                present = [name for name in available if os.path.isdir(os.path.join(profile_skills_root, name)) and name not in disabled]
                selected = select_enabled_skills(available, present)
                if selected is None:
                    print("Cancelled.")
                    continue
                invalid = [s for s in selected if s not in available]
                if invalid:
                    print("Unknown skills: " + ", ".join(invalid))
                    continue
                try:
                    if sub == "1":
                        sync_profile_local_skills(profile, selected)
                    else:
                        sync_profile_builtin_skills(profile, selected)
                except Exception as e:
                    print(f"ERROR: {e}")
            continue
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
        elif choice == "6":
            try:
                run(["hermes", "profile", "describe", profile, "--auto"], capture=False, check=False)
                out, _ = run(["hermes", "profile", "describe", profile], check=False)
                if out.strip():
                    print("Description:", out.strip())
            except Exception as e:
                print(f"ERROR: {e}")
            continue
        elif choice == "7":
            confirm = input(f"Delete profile {profile}? (y/N): ").strip().lower()
            if confirm == "y":
                try:
                    delete_profile(profile, yes=True)
                except Exception as e:
                    print(f"ERROR: {e}")
            return
        elif choice == "5":
            try:
                sync_mcp_servers(profile)
            except Exception as e:
                print(f"ERROR: {e}")
            continue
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
            print("Skills can be selected later via profile details -> [3] change skills.")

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


