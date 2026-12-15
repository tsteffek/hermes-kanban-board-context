# kanban-board-context

A [Hermes Agent](https://github.com/NousResearch/hermes-agent) plugin that
surfaces the **active Kanban board** in every non-worker session's system
prompt, so a profile session knows which board its `kanban_*` tool calls will
resolve to without a `hermes project show` / `hermes kanban boards list`
round-trip.

## What it renders

One short section (`register_system_prompt_section`, position `after_memory`,
capped at 900 chars):

- The active board slug and **where it resolved from** (env pin, current-board
  pointer file, or `default` fallback).
- When the session cwd belongs to a registered Hermes project: the project
  slug and its bound board (or an explicit "NO bound board" note).
- A reminder that `project=` never selects a board — only `board=` or the
  ambient resolution chain does.

Dispatcher-owned workers are skipped entirely: they carry `HERMES_KANBAN_TASK`,
their board is pinned by the spawn environment, and core's `KANBAN_GUIDANCE`
block already describes it. A duplicate/stale section would only add tokens.

## Resolution chain (mirrors core's `get_current_board()`)

Root: `HERMES_KANBAN_HOME` else `get_default_hermes_root()` — the shared
Kanban root, deliberately not the active profile home (core shares boards
across profiles by design). Then:

1. `HERMES_KANBAN_BOARD` env var (slug-validated, must exist, not archived)
2. `HERMES_KANBAN_DB` env var (slug extracted from a `/boards/<slug>/` path,
   same validation)
3. `<root>/kanban/current` pointer file (slug-validated, must exist)
4. `default`

A malformed or stale candidate falls through instead of being reported,
exactly like core. The value is frozen at session start, which matches the
session-scoped resolution semantics of the core plugin anchor.

## Install

```bash
# from a git URL (until listed in the catalog)
hermes plugins install https://github.com/tsteffek/hermes-kanban-board-context
hermes plugins enable kanban-board-context

# once listed in the catalog
hermes plugins install kanban-board-context
```

## Configuration

All toggles live in the plugin's settings (`config_schema` in `plugin.yaml`,
read at render time so a change applies to the next session start without a
gateway restart):

| Key | Default | Controls |
|---|---|---|
| `include_board` | `true` | the "Active Kanban board: … (resolved from …)" line |
| `include_project` | `true` | the "Session cwd belongs to project …" line (turning it off also skips the `projects_db` lookup entirely) |
| `include_hint` | `true` | the "Passing `project=` does not select a board …" hint |

```bash
hermes plugins config kanban-board-context
# or in config.yaml under plugins.entries.kanban-board-context.settings:
#   include_board: false
```

Nothing else is configurable; the plugin stores nothing.

## Disclosures (catalog rule 13)

- **No network calls.** Nothing leaves the machine; no telemetry, no usage
  reporting, no remote fetches, no self-updater.
- **No shell commands, no background processes.**
- **No credentials.** Nothing is read from `.env`, `auth.json`, or any
  credential store; no `requires_env`.
- **Reads outside its own data (all read-only, all local):**
  - `HERMES_KANBAN_BOARD`, `HERMES_KANBAN_DB`, `HERMES_KANBAN_TASK` env vars
    (presence check on the third — used only to skip workers),
  - the `<hermes_home>/kanban/current` pointer file,
  - a read-only query of Hermes' projects database via
    `hermes_cli.projects_db` (`connect_closing`, `find_by_primary_path`) to
    name the project owning the session cwd.
- **Writes nothing** except its own `__pycache__` if Python creates one.

### Known limitation

`hermes plugins validate` warns on the `hermes_cli.projects_db` import (rule
9: undocumented core module). The call is read-only and wrapped in
`try/except` — if `projects_db` is unreachable or renamed, the project line is
simply omitted and everything else renders. A public `ctx` seam for
project-binding lookups would replace this import; the rest of the plugin uses
only the documented `ctx.register_system_prompt_section` API.

## Compatibility

`requires_hermes: ">=0.23.1"` — `ctx.register_system_prompt_section`
(`hermes_cli/plugins_context.py`) first shipped in v0.23.1 (verified against
the hermes-agent git history: absent at `v0.23.0`, present at the first tag
containing its introduction commit).

## Validation

`hermes plugins validate .` passes on Hermes v0.23.6 (all checks green; the
single `private core imports` warning above is disclosed in the entry's
`known_issues`).

## License

MIT
