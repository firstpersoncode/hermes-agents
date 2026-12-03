#!/usr/bin/env python3
"""Unified helper CLI: agents profile|start|board|tasks|status"""

import argparse
import curses
import json
import os
from pathlib import Path
import shutil
import re
import subprocess
import sys


def run(cmd, check=True, capture=True):
    if capture:
        r = subprocess.run(cmd, capture_output=True, text=True)
        if check and r.returncode != 0:
            raise RuntimeError(r.stderr.strip() or r.stdout.strip() or f"command failed: {' '.join(cmd)}")
        return r.stdout, r.returncode
    else:
        r = subprocess.run(cmd)
        if check and r.returncode != 0:
            raise RuntimeError(f"command failed: {' '.join(cmd)}")
        return "", r.returncode


def slugify(name):
    s = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")
    return s or "board"


def get_hermes_home():
    return os.path.expanduser(os.environ.get("HERMES_HOME") or "~/.hermes")


def profile_home(name):
    home = get_hermes_home()
    if name == "default":
        return home
    return os.path.join(home, "profiles", name)


def list_profiles():
    names = ["default"]
    pdir = os.path.join(get_hermes_home(), "profiles")
    if os.path.isdir(pdir):
        for n in sorted(os.listdir(pdir)):
            if os.path.isdir(os.path.join(pdir, n)) and not n.startswith("."):
                names.append(n)
    # de-dupe
    seen = set()
    out = []
    for n in names:
        if n not in seen:
            seen.add(n)
            out.append(n)
    return out


def infer_provider(base_url):
    u = (base_url or "").lower()
    if "openrouter" in u:
        return "openrouter"
    if "opencode" in u:
        if "/go/" in u or "opencode.ai/zen/go" in u:
            return "opencode-go"
        return "opencode-zen"
    return "openai"


def infer_provider_from_model(model):
    m = (model or "").lower()
    if "opencode" in m:
        return "opencode-go" if "go" in m else "opencode-zen"
    if m.startswith(("gpt", "o1", "o3", "o4")):
        return "openai"
    if m.startswith("claude"):
        return "anthropic"
    if "/" in m:
        return "openrouter"
    return "openai"



def global_skills_dir():
    return os.path.join(get_hermes_home(), "skills")


def discover_skills(profile):
    home = profile_home(profile)
    root = os.path.join(home, "skills")
    seen = set()
    if os.path.isdir(root):
        for skill_md in Path(root).rglob("SKILL.md"):
            seen.add(skill_md.parent.name)
    return sorted(seen)



def get_disabled_skills(profile):
    home = profile_home(profile)
    py, env = find_hermes_python()
    env = dict(env)
    env["HERMES_HOME"] = home
    code = ("import hermes_cli.config as c\n"
            "from hermes_cli import skills_config as sc\n"
            "cfg = c.load_config()\n"
            "print(repr(sorted(sc.get_disabled_skills(cfg))))")
    r = subprocess.run([py, "-c", code], env=env, capture_output=True, text=True, check=True)
    import ast
    return set(ast.literal_eval(r.stdout.strip() or "[]"))



def ensure_global_skills_visible(profile):
    """Make the global Hermes skills dir visible to a named profile via external_dirs."""
    if profile == "default":
        return
    home = profile_home(profile)
    py, env = find_hermes_python()
    env = dict(env)
    env["HERMES_HOME"] = home
    global_dir = global_skills_dir()
    code = (
        "import hermes_cli.config as c\n"
        "cfg = c.load_config()\n"
        "cfg.setdefault('skills', {})\n"
        "dirs = cfg['skills'].get('external_dirs') or []\n"
        "if not isinstance(dirs, list):\n"
        "    dirs = [dirs]\n"
        "if " + repr(global_dir) + " not in dirs:\n"
        "    dirs.append(" + repr(global_dir) + ")\n"
        "cfg['skills']['external_dirs'] = dirs\n"
        "c.save_config(cfg)\n"
    )
    subprocess.run([py, "-c", code], env=env, check=True, capture_output=True, text=True)


def sync_mcp_servers(profile):
    """Copy MCP server definitions from the default/root profile into *profile*.

    Hermes has no live inheritance between profiles, so this is an explicit
    merge: servers that already exist in the target profile are left untouched,
    missing ones (and the env vars they reference) are added from the default
    profile. Prints a short summary.
    """
    if not profile or profile == "default":
        print("Nothing to sync: default profile is the source.")
        return
    home = profile_home(profile)
    if not os.path.isdir(home):
        raise RuntimeError(f"profile not found: {profile}")
    source_home = get_hermes_home()
    target_home = home
    py, env = find_hermes_python()
    env = dict(env)
    env["HERMES_HOME"] = target_home
    code = (
        "import os, sys, re\n"
        "import hermes_cli.config as c\n"
        "sys.path.insert(0, os.path.dirname(os.path.dirname(c.__file__)))\n"
        "import hermes_yaml\n"
        "src_path = " + repr(os.path.join(source_home, "config.yaml")) + "\n"
        "with open(src_path) as _f:\n"
        "    src = hermes_yaml.safe_load(_f) or {}\n"
        "src_mcps = src.get('mcp_servers') or {}\n"
        "if not isinstance(src_mcps, dict):\n"
        "    src_mcps = {}\n"
        "cfg = c.load_config()\n"
        "tgt = cfg.get('mcp_servers')\n"
        "if not isinstance(tgt, dict):\n"
        "    tgt = {}\n"
        "added = []\n"
        "ref_vars = set()\n"
        "for name, entry in src_mcps.items():\n"
        "    if name not in tgt:\n"
        "        tgt[name] = entry\n"
        "        added.append(name)\n"
        "        def _collect(obj):\n"
        "            if isinstance(obj, str):\n"
        "                for m in re.finditer(r'\\$\\{([A-Za-z_][A-Za-z0-9_]*)\\}', obj):\n"
        "                    ref_vars.add(m.group(1))\n"
        "            elif isinstance(obj, dict):\n"
        "                for v in obj.values(): _collect(v)\n"
        "            elif isinstance(obj, list):\n"
        "                for v in obj: _collect(v)\n"
        "        _collect(entry)\n"
        "if added:\n"
        "    cfg['mcp_servers'] = tgt\n"
        "    c.save_config(cfg)\n"
        "def _parse_env(path):\n"
        "    out = {}\n"
        "    if os.path.isfile(path):\n"
        "        with open(path) as _f:\n"
        "            for line in _f:\n"
        "                line = line.strip()\n"
        "                if not line or line.startswith('#') or '=' not in line:\n"
        "                    continue\n"
        "                k, v = line.split('=', 1)\n"
        "                out[k.strip()] = v\n"
        "    return out\n"
        "src_env = _parse_env(" + repr(os.path.join(source_home, ".env")) + ")\n"
        "tgt_env_path = " + repr(os.path.join(target_home, ".env")) + "\n"
        "tgt_env = _parse_env(tgt_env_path)\n"
        "env_added = []\n"
        "for var in sorted(ref_vars):\n"
        "    if var not in tgt_env and var in src_env:\n"
        "        tgt_env[var] = src_env[var]\n"
        "        env_added.append(var)\n"
        "if env_added:\n"
        "    with open(tgt_env_path, 'a') as _f:\n"
        "        try:\n"
        "            if os.path.getsize(tgt_env_path) > 0:\n"
        "                with open(tgt_env_path, 'rb') as _r:\n"
        "                    data = _r.read()\n"
        "                if data and not data.endswith(b'\\n'):\n"
        "                    _f.write('\\n')\n"
        "        except OSError:\n"
        "            pass\n"
        "        for var in env_added:\n"
        "            _f.write(var + '=' + tgt_env[var] + '\\n')\n"
        "    try:\n"
        "        os.chmod(tgt_env_path, 0o600)\n"
        "    except OSError:\n"
        "        pass\n"
        "print('added=' + ','.join(added))\n"
        "print('total=' + str(len(tgt)))\n"
        "print('env_added=' + ','.join(env_added))\n"
    )
    r = subprocess.run([py, "-c", code], env=env, capture_output=True, text=True)
    if r.returncode != 0:
        raise RuntimeError(r.stderr.strip() or r.stdout.strip() or "sync failed")
    added_line = ""
    total = ""
    env_line = ""
    for line in r.stdout.splitlines():
        if line.startswith("added="):
            added_line = line
        elif line.startswith("total="):
            total = line.split("=", 1)[1]
        elif line.startswith("env_added="):
            env_line = line.split("=", 1)[1]
    added_names = [x for x in added_line.split("=", 1)[1].split(",") if x] if "=" in added_line else []
    if added_names:
        print("Synced MCP servers from default: " + ", ".join(added_names))
    else:
        print("No new MCP servers to sync (already present).")
    if total:
        print(f"Profile now has {total} MCP server(s).")
    env_names = [x for x in env_line.split(",") if x]
    if env_names:
        print("Synced env vars: " + ", ".join(env_names))


sync_mcps = sync_mcp_servers


def sync_profile_local_skills(profile, enabled):
    """Copy the selected local skills from the global skills dir into *profile*'s own
    skills/ folder, removing any local skills that are no longer selected. Also disables
    external_dirs so the profile relies on its own skill files."""
    if profile == "default":
        print("Default profile already contains all skills; nothing to sync.")
        return
    enabled = set(enabled or ())
    available = set(discover_local_skills("default"))
    invalid = [s for s in enabled if s not in available]
    if invalid:
        raise RuntimeError("Unknown skills: " + ", ".join(invalid))

    home = profile_home(profile)
    profile_skills = os.path.join(home, "skills")
    os.makedirs(profile_skills, exist_ok=True)

    global_root = global_skills_dir()
    bundled = _bundled_skill_names()

    src_map = {}
    if os.path.isdir(global_root):
        for skill_md in Path(global_root).rglob("SKILL.md"):
            name = skill_md.parent.name
            if name in bundled:
                continue
            if name in available:
                src_map[name] = str(skill_md.parent)

    for name in enabled:
        src = src_map.get(name)
        if not src:
            continue
        dst = os.path.join(profile_skills, name)
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        shutil.copytree(src, dst, dirs_exist_ok=True)

    for name in available:
        if name in enabled:
            continue
        dst = os.path.join(profile_skills, name)
        if os.path.lexists(dst):
            if os.path.isdir(dst) and not os.path.islink(dst):
                shutil.rmtree(dst)
            else:
                os.remove(dst)

    # Remove empty category dirs left behind.
    for dirpath, dirnames, filenames in os.walk(profile_skills, topdown=False):
        if dirpath == profile_skills:
            continue
        try:
            if not os.listdir(dirpath):
                os.rmdir(dirpath)
        except OSError:
            pass

    # Stop sharing global skills via external_dirs.
    py, env = find_hermes_python()
    env = dict(env)
    env["HERMES_HOME"] = home
    code = (
        "import hermes_cli.config as c\n"
        "cfg = c.load_config()\n"
        "skills = cfg.setdefault('skills', {})\n"
        "skills['external_dirs'] = []\n"
        "c.save_config(cfg)\n"
        "print('ok')\n"
    )
    r = subprocess.run([py, "-c", code], env=env, capture_output=True, text=True)
    if r.returncode != 0:
        raise RuntimeError(r.stderr.strip() or r.stdout.strip() or "failed to update config")

    marker = os.path.join(home, ".no-bundled-skills")
    if os.path.exists(marker):
        os.remove(marker)

    # Keep disabled-skill state in sync with the selected local skills.
    current_disabled = get_disabled_skills(profile)
    save_disabled_skills(profile, {d for d in current_disabled if d not in available})

    print(f"Synced {len(enabled)} skill(s) into {profile}'s profile folder.")


def _bundled_skill_names():
    bundled = set()
    manifest = os.path.join(global_skills_dir(), ".bundled_manifest")
    if os.path.isfile(manifest):
        with open(manifest) as f:
            for line in f:
                line = line.strip()
                if line and ":" in line:
                    bundled.add(line.split(":", 1)[0].strip())
    return bundled
def discover_builtin_skills(profile=None):
    """Built-in (bundled) skill names available in the global skills dir."""
    bundled = _bundled_skill_names()
    global_root = global_skills_dir()
    found = set()
    if os.path.isdir(global_root):
        for skill_md in Path(global_root).rglob("SKILL.md"):
            name = skill_md.parent.name
            if name in bundled:
                found.add(name)
    return sorted(found)


def sync_profile_builtin_skills(profile, enabled):
    """Copy selected built-in skills from the global skills dir into *profile*'s own
    skills/ folder, removing any built-in skills that are no longer selected."""
    if profile == "default":
        print("Default profile already contains all skills; nothing to sync.")
        return
    enabled = set(enabled or ())
    available = set(discover_builtin_skills())
    invalid = [s for s in enabled if s not in available]
    if invalid:
        raise RuntimeError("Unknown skills: " + ", ".join(invalid))

    home = profile_home(profile)
    profile_skills = os.path.join(home, "skills")
    os.makedirs(profile_skills, exist_ok=True)

    global_root = global_skills_dir()
    bundled = _bundled_skill_names()

    src_map = {}
    if os.path.isdir(global_root):
        for skill_md in Path(global_root).rglob("SKILL.md"):
            name = skill_md.parent.name
            if name in bundled and name in available:
                src_map[name] = str(skill_md.parent)

    for name in enabled:
        src = src_map.get(name)
        if not src:
            continue
        dst = os.path.join(profile_skills, name)
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        shutil.copytree(src, dst, dirs_exist_ok=True)

    for name in available:
        if name in enabled:
            continue
        dst = os.path.join(profile_skills, name)
        if os.path.lexists(dst):
            if os.path.isdir(dst) and not os.path.islink(dst):
                shutil.rmtree(dst)
            else:
                os.remove(dst)

    for dirpath, dirnames, filenames in os.walk(profile_skills, topdown=False):
        if dirpath == profile_skills:
            continue
        try:
            if not os.listdir(dirpath):
                os.rmdir(dirpath)
        except OSError:
            pass

    current_disabled = get_disabled_skills(profile)
    save_disabled_skills(profile, {d for d in current_disabled if d not in available})

    print(f"Synced {len(enabled)} built-in skill(s) into {profile}'s profile folder.")


def refresh_profile_skills(profile):
    """Refresh all skills already present in *profile* from the global skills dir,
    adding missing files and replacing existing files without removing anything."""
    if profile == "default":
        print("Default profile already contains all skills; nothing to sync.")
        return
    home = profile_home(profile)
    profile_skills = os.path.join(home, "skills")
    os.makedirs(profile_skills, exist_ok=True)

    present = []
    for name in discover_local_skills(profile):
        if os.path.isdir(os.path.join(profile_skills, name)):
            present.append(name)
    for name in discover_builtin_skills():
        if os.path.isdir(os.path.join(profile_skills, name)):
            present.append(name)
    present = sorted(set(present))

    src_map = {}
    for name in discover_local_skills("default"):
        # find source path via rglob
        pass
    global_root = global_skills_dir()
    for skill_md in Path(global_root).rglob("SKILL.md"):
        name = skill_md.parent.name
        if name in present:
            src_map[name] = str(skill_md.parent)

    updated = []
    for name in present:
        src = src_map.get(name)
        if not src:
            continue
        dst = os.path.join(profile_skills, name)
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        shutil.copytree(src, dst, dirs_exist_ok=True)
        updated.append(name)

    current_disabled = get_disabled_skills(profile)
    save_disabled_skills(profile, {d for d in current_disabled if d not in present})

    print(f"Refreshed {len(updated)} skill(s) in {profile}'s profile folder.")
def discover_local_skills(profile):
    """Local (non-built-in) skills: all skills not listed in Hermes' bundled manifest."""
    bundled = _bundled_skill_names()
    home = profile_home(profile)
    root = os.path.join(home, "skills")
    found = set()
    if os.path.isdir(root):
        for skill_md in Path(root).rglob("SKILL.md"):
            name = skill_md.parent.name
            if name not in bundled:
                found.add(name)
    return sorted(found)


def selected_local_skills(profile):
    available = discover_local_skills(profile)
    disabled = get_disabled_skills(profile)
    return [skill for skill in available if skill not in disabled]


def hermes_chat_command(profile, prompt=None):
    cmd = ["hermes", "-p", profile, "chat", "--cli"]
    enabled = selected_local_skills(profile)
    if enabled:
        cmd += ["--skills", ",".join(enabled)]
    if prompt:
        cmd += ["-q", prompt]
    return cmd


def launch_hermes_profile(profile, prompt=None):
    env = os.environ.copy()
    env["HERDR_AGENT"] = "hermes"
    os.execvpe(
        "hermes",
        hermes_chat_command(profile, prompt),
        env,
    )


def find_hermes_python():
    import glob

    home = get_hermes_home()
    patterns = [
        os.path.join(home, "installs", "*", "environments", "*", "venv", "bin", "python3"),
        os.path.join(home, "environments", "*", "venv", "bin", "python3"),
    ]
    for pattern in patterns:
        for py in glob.glob(pattern):
            env = os.environ.copy()
            env.pop("PYTHONHOME", None)
            env.pop("PYTHONPATH", None)
            env["HERMES_HOME"] = home
            try:
                subprocess.run([py, "-c", "import hermes_cli.config, hermes_cli.skills_config"],
                               env=env, check=True, capture_output=True, timeout=10)
                return py, env
            except Exception:
                continue
    raise RuntimeError("Hermes Python environment not found")


def save_disabled_skills(profile, disabled):
    home = profile_home(profile)
    py, env = find_hermes_python()
    env = dict(env)
    env["HERMES_HOME"] = home
    code = (
        "import hermes_cli.config as c\n"
        "from hermes_cli import skills_config as sc\n"
        "cfg = c.load_config()\n"
        "sc.save_disabled_skills(cfg, set({disabled}), None)\n"
    ).format(disabled=repr(sorted(disabled)))
    subprocess.run([py, "-c", code], env=env, check=True, capture_output=True, text=True)


def save_disabled_local_skills(profile, available, enabled):
    home = profile_home(profile)
    py, env = find_hermes_python()
    env = dict(env)
    env["HERMES_HOME"] = home
    code = (
        "import hermes_cli.config as c\n"
        "from hermes_cli import skills_config as sc\n"
        "cfg = c.load_config()\n"
        "current = sc.get_disabled_skills(cfg)\n"
        "available = set(" + repr(sorted(available)) + ")\n"
        "enabled = set(" + repr(sorted(enabled)) + ")\n"
        "current = {d for d in current if d not in available}\n"
        "disabled = current | (available - enabled)\n"
        "sc.save_disabled_skills(cfg, disabled, None)\n"
    )
    subprocess.run([py, "-c", code], env=env, check=True, capture_output=True, text=True)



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
            stdscr.addstr(0, 0, "Select a task (Up/Down, Enter, q)"[: w - 1])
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
        raw = input("Select task number (or q to quit): ").strip()
        if raw.lower() in ("q", "quit", ""):
            return None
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


def show_task_details(task):
    print("\n--- Task Details ---")
    for key in ("id", "title", "status", "assignee", "priority", "created_by", "created_at"):
        print(f"{key}: {task.get(key)}")
    body = task.get("body")
    if body:
        print(f"body: {body}")
    print("--------------------\n")



def find_agent_session(profile, workspace):
    """Best-effort: most recent session for profile whose workspace matches."""
    if not workspace:
        return None
    needle = os.path.basename(workspace.rstrip("/"))
    out, rc = run(["hermes", "-p", profile, "sessions", "list", "--workspace", needle, "--limit", "5"], check=False)
    for line in out.splitlines():
        line = line.strip()
        if not line or line.startswith("Title") or line.startswith("─") or line.startswith("…"):
            continue
        parts = line.split()
        if len(parts) >= 4 and parts[-1].startswith("local-"):
            return parts[-1]
    return None


def current_board_slug():
    out, rc = run(["hermes", "kanban", "boards", "show"], check=False)
    for line in out.splitlines():
        if "Current board" in line or "Active board" in line:
            # e.g. "Current board: default"
            parts = line.split(":")
            if len(parts) >= 2:
                return parts[-1].strip()
    return "default"


