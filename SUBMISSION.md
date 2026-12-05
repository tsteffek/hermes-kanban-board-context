# Catalog submission checklist — kanban-board-context

Target: one-file PR adding `plugin-catalog/kanban-board-context.yaml` to
[NousResearch/hermes-agent](https://github.com/NousResearch/hermes-agent).
Guidelines: docs `developer-guide/plugins/catalog-submission` (mirrors
`plugin-catalog/README.md`).

## Status

- [x] Plugin loads; `hermes plugins validate .` passes on Hermes v0.23.6
      (run from a checkout, no `--install-deps` needed — no Python deps).
- [x] `config_schema` (include_board / include_project / include_hint, all
      bool default true) validates "shape valid"; probe unaffected; all flag
      combinations smoke-tested. Note: the static private-import warning is
      NOT removed by the flags or the try/except — the lint walks the whole
      AST (guarded imports and literal `importlib.import_module` strings are
      still seen), so the disclosure stands regardless.
- [x] `requires_hermes: ">=0.23.1"` verified against hermes-agent history
      (`register_system_prompt_section` absent at `v0.23.0`; first stable tag
      containing its introduction commit is v0.23.1; current release 0.23.6).
- [x] Capabilities block matches the validator's probe (all empty —
      `register_system_prompt_section` registers no tool/hook/middleware/env).
- [x] Rule-by-rule pass (below).
- [ ] **Push this repo to a public GitHub repository** (owner TBD: tsteffek
      vs willbohn — fix `repo`/`homepage`/`docs_url` accordingly).
- [ ] Fill the entry's `sha` with the full 40-hex commit of that push.
- [ ] Open the PR against NousResearch/hermes-agent with ONLY
      `plugin-catalog/kanban-board-context.yaml` added.
- [ ] Wait for catalog CI green, then maintainer review.

## Rule pass (submission guidelines)

| Rule | Status |
|---|---|
| 01 human-merged PR | N/A — the PR itself |
| 02 exact 40-hex sha | TODO after push (placeholder now) |
| 03 no self-updating code | pass — no updater, no fetch |
| 04 sha bumps are new PRs | N/A (first submission) |
| 05 owner submission | pass — tsteffek authored the plugin |
| 06 capabilities match reality | pass — validator's probe registers nothing; entry declares nothing |
| 07 install scanner | pass — `security scan — safe` |
| 08 desktop SDK surface | N/A — no desktop half |
| 09 no core overrides | pass (no rebinds) — one **warning**: private import `hermes_cli.projects_db`; disclosed in entry `known_issues` + PR body |
| 10 dependency policy | N/A — zero Python deps |
| 11 credentials via Hermes | pass — no credentials read or needed |
| 12 approvals/unattended | pass — nothing blocking, no children spawned |
| 13 risky behaviour disclosed | pass — README + entry description carry the disclosure (local reads only) |
| 14 compatibility truthful | pass — `>=0.23.1` verified, quoted; current release 0.23.6 |
| 15 not a bundled-plugin fork | pass — no bundled plugin does this |
| 16 one listing per lineage | pass — no existing catalog entry registers a system prompt section this way |
| 17 no unscannable payloads | pass — pure Python source; .pyc excluded via .gitignore |
| 18 password manager | N/A |
| 19 no infringing content | N/A |
| 20 no coin/token promotion | N/A |

## PR body draft

> **Plugin:** kanban-board-context
>
> Injects the active Kanban board (slug + resolution source) into non-worker
> session prompts using the documented `ctx.register_system_prompt_section`
> anchor (position `after_memory`, 900-char cap), so profile sessions know
> which board their kanban tool calls resolve to without a CLI round-trip.
> Also names the registered project owning the session cwd and its bound
> board. Dispatcher-owned workers (HERMES_KANBAN_TASK set) are skipped.
>
> **Surfaces used:** Python agent plugin only (no desktop, no dashboard, no
> tools, no middleware, no commands). One system prompt section with three
> boolean settings (include_board / include_project / include_hint, default
> on) read through ctx.get_config.
>
> **Disclosures (rule 13):**
> - No network calls, no shell commands, no background processes, no
>   telemetry, no stored credentials, no self-updater.
> - Reads: `HERMES_KANBAN_BOARD` / `HERMES_KANBAN_DB` / `HERMES_KANBAN_TASK`
>   env vars, the `<hermes_home>/kanban/current` pointer file, and a
>   read-only `hermes_cli.projects_db` lookup (`connect_closing` +
>   `find_by_primary_path`) to map cwd -> project binding.
> - Writes nothing.
>
> **Known validate warning (disclosed per household-tiers precedent):**
> `private core imports — __init__.py:55 hermes_cli.projects_db`. The call is
> read-only and wrapped in `try/except`; if the module is unavailable the
> project line is omitted and everything else still renders. Happy to drop the
> project line entirely or swap in a `ctx` seam if one is added (see
> "Asking for a hook").
>
> **Validation:** `hermes plugins validate` passes on Hermes v0.23.6
> (all checks green; the one warning above). `requires_hermes: ">=0.23.1"`
> matches the first release containing `register_system_prompt_section`.
>
> Entry file: `plugin-catalog/kanban-board-context.yaml` (only file added).

## Notes

- Optional polish before push: a 1200×600 banner (`image:`) and screenshots —
  only possible after the repo exists (URLs must be pinned to the entry sha
  on githubusercontent). Skipping unless desired.
- If a `ctx` seam for project lookups existed, the rule-9 warning disappears;
  worth an upstream issue but not required for admission (warnings pass).
