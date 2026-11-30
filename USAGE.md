# agents — Hermes helper CLI

Unified wrapper around Hermes profiles, skills, Kanban boards, tasks, and agent status.

## Installation

The `agents` executable is installed at `~/.local/bin/agents` and is on `PATH`.

```sh
agents --help
```

## Commands

### profile — create or update a profile

```sh
agents profile -n <profile-name> [-m <default model>] [-key <api key>] [-url <base url>] [-p <provider>]
```

- `-n` / `--name` is required.
- The other fields are optional.
- `-p` / `--provider` sets the provider id; if omitted, it is inferred from the base URL, else defaults to `openai`.
- Creates the profile if it does not exist (model required for new profiles); otherwise updates only the provided fields.

Example:

```sh
agents profile -n engineer -m anthropic/claude-sonnet-4 -key sk-... -url https://openrouter.ai/api/v1
```

### board — list, create, or switch boards

```sh
agents board [board name] [workspace path] [--profiles PROFILES]...
```

- With no name: lists boards for selection; Enter opens board details; `c` creates a new board (prompts for workspace; blank uses current directory).
- With a name: creates the board if missing (workspace defaults to the given path or current directory), otherwise switches to it, then opens board details.
- `--profiles` sets the board's allowed agent profiles when creating it. The option is repeatable and each value accepts comma-separated names.
- Interactive board creation also prompts for allowed profiles: blank leaves the board unrestricted; `none` creates an empty allowlist that denies every profile.
- `--profiles` is creation-only. Using it for an existing board is rejected rather than silently changing or ignoring the policy.
- Board details include the current profile policy, configured allowlist, and eligible profiles.
- Board details actions:
  - `t` — opens the task list for that board (same as `agents tasks`).
  - `d` — deletes the board (with confirmation).
  - `b` — back.

Example:

```sh
agents board "my-project"
agents board "my-project" ~/Projects/my-project --profiles engineer,reviewer
agents board "secure-project" --profiles security --profiles lead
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
  - `3` change skills — set enabled skills via comma-separated list (blank = all, 'none' = none; unknown skills error).
  - `4` update — interactively updates model, API key, or base URL.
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
