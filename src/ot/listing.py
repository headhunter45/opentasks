"""Shared sorting and filtering for list-style commands (`task list`, `task find`, `meeting list`, ...).

Each command declares its sortable fields as `SortField`s. `--sort` takes
comma-separated (or repeated) field names, each optionally prefixed with `-`
for descending order; `--reverse` flips the whole result. Sorting is stable,
so items that compare equal keep their default order.
"""

from __future__ import annotations

import argparse
from dataclasses import dataclass, field
from typing import Any, Callable, Dict, Iterable, List, Optional, Sequence, Tuple


class ListOptionError(ValueError):
    """Raised for an unknown sort field or a malformed list option."""


@dataclass
class SortField:
    """A sortable column: `key(item)` returns a comparable value, or None (always sorted last)."""

    name: str
    key: Callable[[Any], Any]
    aliases: Tuple[str, ...] = field(default_factory=tuple)


def split_values(values: Optional[Iterable[str]]) -> List[str]:
    """Flatten repeatable, comma-separated option values into a list of stripped tokens."""
    tokens: List[str] = []
    for value in values or []:
        tokens.extend(t.strip() for t in str(value).split(",") if t.strip())
    return tokens


def ordered_key(order: Sequence[str]) -> Callable[[Optional[str]], Any]:
    """Return a key ranking values by their position in `order` (e.g. configured statuses).

    Values not in `order` follow, alphabetically.
    """
    rank = {str(v).lower().replace("-", "_"): i for i, v in enumerate(order)}

    def key(value: Optional[str]) -> Any:
        if value is None or value == "":
            return None
        norm = str(value).lower().replace("-", "_")
        return (0, rank[norm], "") if norm in rank else (1, 0, norm)

    return key


def _lookup(fields: Sequence[SortField], name: str) -> SortField:
    wanted = name.lower().replace("-", "_")
    for f in fields:
        if wanted == f.name or wanted in f.aliases:
            return f
    allowed = ", ".join(f.name for f in fields)
    raise ListOptionError(f"Unknown sort field '{name}'. Allowed: {allowed}")


def join_sort_values(args: List[str]) -> List[str]:
    """Rewrite `--sort -field` as `--sort=-field` so argparse doesn't read `-field` as an option."""
    out: List[str] = []
    i = 0
    while i < len(args):
        arg = args[i]
        if arg == "--sort" and i + 1 < len(args) and args[i + 1].startswith("-") and args[i + 1][1:2].isalpha():
            out.append(f"--sort={args[i + 1]}")
            i += 2
            continue
        out.append(arg)
        i += 1
    return out


def parse_sort(values: Optional[Iterable[str]], fields: Sequence[SortField]) -> List[Tuple[SortField, bool]]:
    """Parse `--sort` tokens into (field, descending) pairs; raises ListOptionError on unknown fields."""
    spec = []
    for token in split_values(values):
        descending = token.startswith("-")
        name = token.lstrip("-+")
        if ":" in name:
            name, direction = name.rsplit(":", 1)
            if direction.lower() not in ("asc", "desc"):
                raise ListOptionError(f"Invalid sort direction in '{token}' (use :asc or :desc).")
            descending = direction.lower() == "desc"
        if not name:
            raise ListOptionError(f"Invalid sort field '{token}'.")
        spec.append((_lookup(fields, name), descending))
    return spec


def sort_items(
    items: Sequence[Any],
    sort_values: Optional[Iterable[str]],
    fields: Sequence[SortField],
    reverse: bool = False,
) -> List[Any]:
    """Sort `items` by `--sort` fields (stable; None values last in either direction)."""
    result = list(items)
    for f, descending in reversed(parse_sort(sort_values, fields)):
        present = [i for i in result if f.key(i) is not None]
        missing = [i for i in result if f.key(i) is None]
        present.sort(key=f.key, reverse=descending)
        result = present + missing
    if reverse:
        result.reverse()
    return result


def add_sort_arguments(parser: argparse.ArgumentParser, names: Sequence[str]) -> None:
    """Add `--sort` and `--reverse` to a list-style command."""
    names = ", ".join(names)
    parser.add_argument(
        "--sort",
        action="append",
        metavar="FIELD",
        help=f"Sort by comma-separated fields; '-field' or 'field:desc' for descending ({names})",
    )
    parser.add_argument("--reverse", "-r", action="store_true", help="Reverse the output order")


def add_presence_filter(parser: argparse.ArgumentParser, name: str, noun: str) -> None:
    """Add `--has-<name>` / `--no-<name>` (dest `has_<name>`: True, False or None)."""
    grp = parser.add_mutually_exclusive_group()
    dest = f"has_{name.replace('-', '_')}"
    grp.add_argument(f"--has-{name}", dest=dest, action="store_const", const=True, help=f"Only items with {noun}")
    grp.add_argument(f"--no-{name}", dest=dest, action="store_const", const=False, help=f"Only items without {noun}")
    parser.set_defaults(**{dest: None})


def filter_presence(items: Sequence[Any], wanted: Optional[bool], count: Callable[[Any], int]) -> List[Any]:
    """Keep items where `count(item) > 0` equals `wanted` (no-op when `wanted` is None)."""
    if wanted is None:
        return list(items)
    return [i for i in items if (count(i) > 0) == wanted]


def matches_any(value: Optional[str], tokens: Sequence[str], mode: str = "prefix") -> bool:
    """Case-insensitive match of `value` against any token (`prefix`, `contains` or `exact`)."""
    if not tokens:
        return True
    v = (value or "").lower().replace("-", "_")
    for t in tokens:
        t = t.lower().replace("-", "_")
        if (mode == "prefix" and v.startswith(t)) or (mode == "contains" and t in v) or (mode == "exact" and v == t):
            return True
    return False


def task_sort_fields(index: Any, config: Any) -> List[SortField]:
    """Sortable WorkItem fields for `ot task list` / `ot task find`."""
    status_key = ordered_key(list(config.work_item_statuses or {}))
    type_key = ordered_key(list(config.work_item_types or {}))
    size_key = ordered_key(list(config.work_item_sizes or {}))
    return [
        SortField("id", lambda i: index.get_short_id(i.id).lower()),
        SortField("title", lambda i: (i.title or "").lower()),
        SortField("type", lambda i: type_key(i.type)),
        SortField("status", lambda i: status_key(i.status)),
        SortField("size", lambda i: size_key(i.meta.size)),
        SortField("created", lambda i: i.meta.created_at or None, ("created_date", "created_at")),
        SortField("updated", lambda i: i.meta.updated_at or None, ("updated_date", "updated_at")),
        SortField("comments", lambda i: len(i.comments), ("comment_count",)),
        SortField("dependencies", lambda i: len(i.meta.dependencies or []), ("dependency_count", "deps")),
    ]


def meeting_sort_fields(config: Any) -> List[SortField]:
    """Sortable Meeting fields for `ot meeting list`."""
    type_key = ordered_key(list(config.get("meeting.types", {}) or {}))
    status_key = ordered_key(["active", "ended"])
    return [
        SortField("id", lambda m: m.id.lower()),
        SortField("type", lambda m: type_key(m.type)),
        SortField("status", lambda m: status_key(m.status)),
        SortField("started", lambda m: m.started_at or None, ("started_at", "created", "created_date")),
        SortField("ended", lambda m: m.ended_at or None, ("ended_at",)),
    ]


ATTACHMENT_SORT_FIELDS: List[SortField] = [
    SortField("name", lambda e: e["filename"].lower(), ("filename",)),
    SortField("size", lambda e: e["size"]),
    SortField("exists", lambda e: not e["exists"]),
    SortField("referenced", lambda e: not e["referenced"]),
]


# Field names for help text (the parser is built before a project is loaded).
TASK_SORT_NAMES = ("id", "title", "type", "status", "size", "created", "updated", "comments", "dependencies")
MEETING_SORT_NAMES = ("id", "type", "status", "started", "ended")
ATTACHMENT_SORT_NAMES = tuple(f.name for f in ATTACHMENT_SORT_FIELDS)
