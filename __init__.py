"""kanban-board-context — surface the ACTIVE Kanban board in non-worker session prompts.

Why this exists: kanban tool calls resolve their board independently of any
project knowledge (explicit board arg -> env pins -> current-board pointer ->
default), but nothing in a normal profile session's system prompt says which
board that currently is. The default profile's routing rules then require a
`hermes project show` / `boards list` round-trip before every create. This
section makes the resolution result visible (frozen at session start, which
matches the session-scoped resolution semantics).

Scope:
- Registered via ctx.register_system_prompt_section (position after_memory,
  the only plugin anchor) — zero core changes, cache-safe freeze semantics.
- Dispatcher-owned workers are skipped: they carry HERMES_KANBAN_TASK, their
  board is pinned by the spawn env and described by the core KANBAN_GUIDANCE
  block, and a duplicate/stale section here would only add noise.
- Resolution mirrors core's get_current_board(): HERMES_KANBAN_HOME else
  get_default_hermes_root() as the shared Kanban root (NOT the active profile
  home), then HERMES_KANBAN_BOARD -> HERMES_KANBAN_DB (slug from
  /boards/<slug>/ path) -> <root>/kanban/current -> default, with the same
  validation core applies (slug shape, board existence, archived-tombstone
  check on env candidates); a failed candidate falls through.

Section toggles (config_schema, read at render time via ctx.get_config so a
settings change takes effect on the next session start):
- include_board (bool, default true): the active-board line.
- include_project (bool, default true): the project-owning-cwd line. The
  projects_db lookup is skipped entirely when off; when on it stays guarded by
  a try/except so a missing/unreachable projects_db just omits the line.
- include_hint (bool, default true): the project-doesn't-select-a-board hint.
"""
from __future__ import annotations

import json
import logging
import os
import re
from pathlib import Path
from typing import Any, Mapping, Optional, Tuple

logger = logging.getLogger(__name__)

SECTION_ID = "kanban-board-context"
_MAX_CHARS = 900
_BOARD_DIR_RE = re.compile(r"/boards/([^/]+)/")
# Mirrors core's _BOARD_SLUG_RE (kebab-safe, no traversal/separators).
_SLUG_RE = re.compile(r"^[a-z0-9][a-z0-9\-_]{0,63}$")

DEFAULT_FLAGS = {
    "include_board": True,
    "include_project": True,
    "include_hint": True,
}


def _flags(ctx) -> dict:
    """Resolve section toggles from plugin settings, falling back to defaults.
    Read at render time (not register time) so a settings change applies to
    sessions started after it without a gateway restart."""
    flags = {}
    for key, default in DEFAULT_FLAGS.items():
        try:
            value = ctx.get_config(key, default)
        except Exception:
            value = default
        flags[key] = default if value is None else bool(value)
    return flags


def _kanban_root() -> Path:
    """The shared Kanban root, mirroring core's kanban_home():
    HERMES_KANBAN_HOME else get_default_hermes_root() — deliberately NOT the
    active profile home, which would fork the board per profile."""
    override = os.environ.get("HERMES_KANBAN_HOME", "").strip()
    if override:
        return Path(override).expanduser()
    try:
        from hermes_constants import get_default_hermes_root
        return Path(get_default_hermes_root())
    except Exception:
        return Path.home() / ".hermes"


def _norm_slug(candidate: Any) -> Optional[str]:
    """Lowercase + strip; None when empty or malformed (mirrors core's
    _normalize_board_slug without the raise — malformed falls through)."""
    s = str(candidate).strip().lower() if candidate is not None else ""
    if not s:
        return None
    return s if _SLUG_RE.match(s) else None


def _board_dir(root: Path, slug: str) -> Path:
    return root / "kanban" / "boards" / slug


def _board_exists(root: Path, slug: str) -> bool:
    """A board has board.json on disk; default always exists (its DB is at
    <root>/kanban.db), mirroring core's board_exists()."""
    if slug == "default":
        return True
    return (_board_dir(root, slug) / "board.json").is_file()


def _board_archived(root: Path, slug: str) -> bool:
    """An archived board leaves a tombstone board.json with archived set.
    Core applies this tombstone check to the env candidates only."""
    if slug == "default":
        return False
    try:
        meta = json.loads((_board_dir(root, slug) / "board.json").read_text(encoding="utf-8-sig"))
        return bool(isinstance(meta, dict) and meta.get("archived"))
    except (OSError, ValueError):
        return False


def _project_binding_for_cwd(cwd: str) -> Optional[Tuple[str, Optional[str]]]:
    """(project slug, bound board or None) for the project owning *cwd*.

    Walks up from cwd (a `.worktrees/<id>` path resolves to its repo) and
    matches each ancestor against projects_db primary paths. Returns None when
    no project owns the cwd or projects_db is unreachable — the section then
    simply omits the project line."""
    if not cwd:
        return None
    try:
        from hermes_cli import projects_db
        with projects_db.connect_closing() as conn:
            p = Path(cwd).resolve()
            while str(p.parent) != str(p):
                proj = projects_db.find_by_primary_path(conn, str(p))
                if proj is not None:
                    return proj.slug, (getattr(proj, "board_slug", "") or None)
                p = p.parent
    except Exception:
        return None
    return None


def resolve_active_board() -> Tuple[str, str]:
    """Return (slug, source_label) for this session's effective board.

    Mirrors core's get_current_board(): HERMES_KANBAN_HOME/root, env pins and
    the pointer file are validated (slug shape, board existence, archived
    tombstone on env candidates) and a failed candidate falls through instead
    of being reported."""
    root = _kanban_root()
    env_pin = os.environ.get("HERMES_KANBAN_BOARD", "").strip()
    if env_pin:
        normed = _norm_slug(env_pin)
        if normed and _board_exists(root, normed) and not _board_archived(root, normed):
            return normed, "env HERMES_KANBAN_BOARD"
    db_pin = os.environ.get("HERMES_KANBAN_DB", "").strip()
    if db_pin:
        m = _BOARD_DIR_RE.search(db_pin)
        if m:
            normed = _norm_slug(m.group(1))
            if normed and _board_exists(root, normed) and not _board_archived(root, normed):
                return normed, f"env HERMES_KANBAN_DB, path {db_pin}"
        else:
            return "default", f"env HERMES_KANBAN_DB, legacy path {db_pin}"
    try:
        cur = root / "kanban" / "current"
        if cur.is_file():
            # utf-8-sig tolerates BOM-persisted current files (as core does).
            val = cur.read_text(encoding="utf-8-sig").strip()
            if val:
                normed = _norm_slug(val)
                if normed and _board_exists(root, normed):
                    return normed, f"current-board pointer ({cur})"
    except OSError:
        pass
    return "default", "fallback: no valid pin, no valid current pointer"


def render(session_info: Mapping[str, Any], ctx) -> str:
    # Workers: skip entirely (see module docstring). An empty render is skipped
    # by core with a debug-level note; it never lands in the prompt.
    if os.environ.get("HERMES_KANBAN_TASK", "").strip():
        return ""
    flags = _flags(ctx)
    parts = []
    if flags["include_board"]:
        slug, source = resolve_active_board()
        parts.append(f"Active Kanban board: `{slug}` (resolved from {source}).")
    if flags["include_project"]:
        binding = _project_binding_for_cwd(str((session_info or {}).get("cwd") or ""))
        if binding is not None:
            proj_slug, bound = binding
            if bound:
                parts.append(f"Session cwd belongs to project `{proj_slug}`, bound board: `{bound}`.")
            else:
                parts.append(f"Session cwd belongs to project `{proj_slug}`, which has NO bound board.")
    if flags["include_hint"]:
        parts.append(
            "Passing `project=` does not select a board — board resolution ignores "
            "it. Use `board=` explicitly to target a bound board; omitting it falls "
            "through the ambient resolution chain (env pin → current-board pointer → "
            "default)."
        )
    return " ".join(parts)


def register(ctx) -> None:
    ctx.register_system_prompt_section(
        SECTION_ID, lambda session_info: render(session_info, ctx), max_chars=_MAX_CHARS
    )
    logger.debug("kanban-board-context: registered system prompt section")
