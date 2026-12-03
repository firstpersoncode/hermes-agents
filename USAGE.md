# agents — Hermes helper CLI

Unified wrapper around Hermes profiles, skills, Kanban boards, tasks, and agent status.

## Installation

The `agents` executable is installed at `~/.local/bin/agents` and is on `PATH`.

```sh
agents --help
```

## Commands

### board — list, create, or switch boards

```sh
agents board [board name] [workspace path]
```

- With no name: lists boards for selection; Enter opens board details; `c` creates a new board (prompts for workspace; blank uses current directory).
- With a name: creates the board if missing (workspace defaults to the given path or current directory), otherwise switches to it, then opens board details.
- Board details actions:
  - `t` — opens the task list for that board (same as `agents tasks`).
  - `d` — deletes the board (with confirmation).
  - `b` — back.

Example:

```sh
agents board "my-project"
```

### tasks — list and act on tasks by status

```sh
agents tasks <board name> [task status]
```

- If status is omitted, lists all tasks.

- Lists tasks with the given status (ready, todo, blocked, review, done, etc.).
- Interactive arrow-key navigation; Enter opens task details; `c` creates a new task.
- Task details actions:
  - `a` / assign — prompts for a profile name and assigns the task.
  - `u` / unassign — unassigns the task.
  - `s` / status — updates task status (done, blocked, ready, review, reopen, unblock).
  - `o` / open — opens Hermes chat for the assigned agent (resumes task session if available), with that profile's enabled local skills preloaded.
  - `l` / log — prints the task's worker log (kanban events/output).
  - `x` / context — prints the full task context (body, history, comments).
  - `r` / remove — archives the task (only allowed when unassigned).
  - `b` / back — returns to the task list.

Example:

```sh
agents tasks my-project todo
```

### status (default command) — agent status and actions

```sh
agents [profile-name]
```

- With a profile name: shows profile details, model/provider, skills, assigned tasks, recent sessions, then offers actions:
  - `1` chat — prompts for an optional initial prompt, then opens an interactive Hermes chat with the profile's enabled local skills preloaded.
  - `2` force stop — stops running processes for that profile.
  - `3` set local skills — interactive checkbox selector; copies selected local skills into the profile folder.
  - `4` set built-in skills — interactive checkbox selector; copies selected built-in skills into the profile folder.
  - `5` set model — interactively updates model, API key, or base URL.
  - `6` sync MCPs — copies MCP server definitions (and needed env vars) from the default profile into this profile.
  - `7` delete — deletes the profile (with confirmation).
  - `0` back.
- Without a profile name: opens an interactive list of agents (arrow-key navigation) with `c` to create a new agent.

Examples:

```sh
agents
agents engineer
```

## Notes

- Hermes-backed state, including boards, is stored under the active Hermes home (`$HERMES_HOME`, default `~/.hermes`), not project-local directories.
- Profiles and skills are resolved from the active Hermes home (`$HERMES_HOME/profiles/<name>/skills` and `$HERMES_HOME/skills`).
- The `agents` command wraps underlying `hermes` commands; ensure `hermes` is on `PATH`.
