"""Shell tab completion for Open Tasks (bash and zsh).

`ot completion bash|zsh` prints a small setup script meant for
``eval "$(ot completion zsh)"`` in a shell rc file. The script forwards every
completion request to the hidden ``ot __complete <shell> -- <words...>``
command, whose last word is the (possibly empty) word being completed.

Candidates are derived from the live argparse parser, the resolved project
configuration, and the WorkItem index. Because `ot` dispatches to the
project's configured version, completions always match the version actually
in use, and the setup script never needs regenerating after an upgrade.

Output protocol: one candidate per line as ``value<TAB>description``, or one of
the sentinels ``__files__`` / ``__dirs__`` asking the shell to complete paths.
"""

from __future__ import annotations

import argparse
import os
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Tuple

FILES = "__files__"
DIRS = "__dirs__"

Candidate = Tuple[str, str]

# Positional / option destinations that take WorkItem identifiers.
_WORK_ITEM_DESTS = {"id", "ids", "child", "dependency", "parent", "owner_id"}


def _subparsers_action(parser: argparse.ArgumentParser) -> Optional[argparse._SubParsersAction]:
    for action in parser._actions:
        if isinstance(action, argparse._SubParsersAction):
            return action
    return None


def _positionals(parser: argparse.ArgumentParser) -> List[argparse.Action]:
    return [
        a for a in parser._actions
        if not a.option_strings and not isinstance(a, argparse._SubParsersAction)
    ]


def _takes_value(action: argparse.Action) -> bool:
    return action.nargs != 0


class _State:
    def __init__(self, parser: argparse.ArgumentParser):
        self.parser = parser
        self.path: List[str] = []
        self.positional_count = 0
        self.pending: Optional[argparse.Action] = None


def _walk(parser: argparse.ArgumentParser, words: Sequence[str]) -> _State:
    """Replay the already-typed words to find the active parser and position."""
    state = _State(parser)
    after_ddash = False
    for word in words:
        if state.pending is not None:
            state.pending = None
            continue
        if not after_ddash and word == "--":
            after_ddash = True
            continue
        if not after_ddash and word.startswith("-") and word != "-":
            opt = word.split("=", 1)[0]
            action = state.parser._option_string_actions.get(opt)
            if action is None and not word.startswith("--"):
                # Short option with an attached value, e.g. -splanned
                action = state.parser._option_string_actions.get(word[:2])
                if action is not None and len(word) > 2:
                    continue
            if action is not None and _takes_value(action) and "=" not in word:
                state.pending = action
            continue
        sub = _subparsers_action(state.parser)
        if sub is not None and state.positional_count == 0 and word in sub.choices:
            state.parser = sub.choices[word]
            state.path.append(word)
            continue
        state.positional_count += 1
    return state


def _positional_at(parser: argparse.ArgumentParser, index: int) -> Optional[argparse.Action]:
    consumed = 0
    for action in _positionals(parser):
        if action.nargs in ("*", "+", argparse.REMAINDER):
            return action
        if index == consumed:
            return action
        consumed += 1
    return None


class _Context:
    """Lazily loaded project data used for value completion."""

    def __init__(self, project_dir: Optional[str]):
        self.project_dir = project_dir
        self._config = None
        self._index = None

    @property
    def config(self):
        if self._config is None:
            from ot.config import load_config
            self._config = load_config(self.project_dir)
        return self._config

    def config_values(self, key: str) -> List[Candidate]:
        values = self.config.get(key, {}) or {}
        out: List[Candidate] = []
        for name, meta in values.items():
            if isinstance(meta, dict):
                label = meta.get("label") or name
                desc = meta.get("description") or ""
                out.append((name, f"{label} - {desc}" if desc else label))
            else:
                out.append((name, ""))
        return out

    def work_items(self) -> List[Candidate]:
        if self.config.project_root is None:
            return []
        if self._index is None:
            from ot.scanner import load_index
            self._index = load_index(self.config.project_root)
        items = sorted(self._index.all(), key=lambda i: getattr(i, "created_at", "") or "")
        return [(self._index.get_short_id(i.id), i.title or "") for i in items]

    def config_keys(self) -> List[Candidate]:
        from ot.config import get_flattened_keys
        return [(k, "") for k in sorted(get_flattened_keys(self.config.raw))]


def _cached_versions() -> List[Candidate]:
    home = Path(os.getenv("OT_USER_HOME") or "~/.ot").expanduser() / "versions"
    if not home.is_dir():
        return []
    from ot.version import compare_versions, is_valid_version
    from functools import cmp_to_key

    versions = [p.name for p in home.iterdir() if (p / "ot.zipapp").is_file() and is_valid_version(p.name)]
    versions.sort(key=cmp_to_key(compare_versions), reverse=True)
    return [(v, "cached") for v in versions]


def _values_for(action: argparse.Action, path: List[str], ctx: _Context) -> List[Candidate] | str:
    """Return candidates (or a path sentinel) for an option/positional value."""
    dest = action.dest
    command = " ".join(path)

    if action.choices:
        return [(str(c), "") for c in action.choices]
    if dest == "status":
        if path[:1] == ["meeting"]:
            return [("active", "Meeting in progress"), ("ended", "Meeting finished")]
        return ctx.config_values("workItem.statuses")
    if dest == "type":
        if path[:1] == ["meeting"]:
            return ctx.config_values("meeting.types")
        return ctx.config_values("workItem.types")
    if dest == "size":
        return ctx.config_values("workItem.sizes")
    if dest in _WORK_ITEM_DESTS:
        return ctx.work_items()
    if dest == "key" and path[:1] == ["config"]:
        return ctx.config_keys()
    if dest == "target" and command == "schema":
        return [("all", ""), ("config", ""), ("work-item", ""), ("meeting", "")]
    if dest == "version" and path[:1] in (["init"], ["upgrade"]):
        return _cached_versions()
    if dest in ("directory", "mirror"):
        return DIRS
    if dest in ("file_path", "output"):
        return FILES
    return []


def _is_comma_list(action: argparse.Action) -> bool:
    return "comma" in (action.help or "")


def _filter(candidates: List[Candidate], cur: str, comma_list: bool) -> List[Candidate]:
    prefix = ""
    needle = cur
    if comma_list and "," in cur:
        prefix, needle = cur.rsplit(",", 1)
        prefix += ","
    needle_l = needle.lower()
    return [(prefix + v, d) for v, d in candidates if v.lower().startswith(needle_l)]


def complete(words: Sequence[str], parser: Optional[argparse.ArgumentParser] = None) -> List[Candidate] | str:
    """Return completion candidates for `words` (the last word is being completed)."""
    if parser is None:
        from ot.cli import build_parser
        parser = build_parser()
    words = list(words) or [""]
    *done, cur = words
    state = _walk(parser, done)

    project_dir = None
    for i, w in enumerate(done):
        if w in ("-C", "--project-dir") and i + 1 < len(done):
            project_dir = done[i + 1]
        elif w.startswith("--project-dir="):
            project_dir = w.split("=", 1)[1]
    ctx = _Context(project_dir)

    def values(action: argparse.Action, text: str) -> List[Candidate] | str:
        found = _values_for(action, state.path, ctx)
        if isinstance(found, str):
            return found
        return _filter(found, text, _is_comma_list(action))

    if state.pending is not None:
        return values(state.pending, cur)

    if cur.startswith("--") and "=" in cur:
        opt, text = cur.split("=", 1)
        action = state.parser._option_string_actions.get(opt)
        return values(action, text) if action is not None and _takes_value(action) else []

    if cur.startswith("-"):
        out: List[Candidate] = []
        seen = set()
        for action in state.parser._actions:
            if action.help == argparse.SUPPRESS:
                continue
            for opt in action.option_strings:
                if opt.startswith(cur) and opt not in seen:
                    seen.add(opt)
                    out.append((opt, action.help or ""))
        return sorted(out, key=lambda c: (not c[0].startswith("--"), c[0]))

    sub = _subparsers_action(state.parser)
    if sub is not None and state.positional_count == 0:
        helps: Dict[str, str] = {a.dest: (a.help or "") for a in sub._choices_actions}
        return [
            (name, helps.get(name, ""))
            for name in sub.choices
            if name.startswith(cur) and not name.startswith("_")
        ]

    action = _positional_at(state.parser, state.positional_count)
    return values(action, cur) if action is not None else []


def run_complete(argv: Sequence[str]) -> int:
    """Entry point for the hidden `ot __complete <shell> -- <words...>` command.

    Never raises or writes to stderr: a completion failure simply yields no candidates.
    """
    args = list(argv)
    if args and args[0] in ("bash", "zsh"):
        args = args[1:]
    if args and args[0] == "--":
        args = args[1:]
    try:
        result = complete(args)
    except Exception:
        return 0
    import sys
    if isinstance(result, str):
        sys.stdout.write(result + "\n")
        return 0
    for value, desc in result:
        desc = " ".join(desc.split())
        sys.stdout.write(f"{value}\t{desc}\n")
    return 0


BASH_SCRIPT = r'''# Open Tasks (ot) bash completion. Enable with:  eval "$(ot completion bash)"
_ot_completion() {
    local cur="${COMP_WORDS[COMP_CWORD]}"
    local -a words=()
    local i w n out line pre="" vcur
    # Re-join `--opt=value`, which bash splits on COMP_WORDBREAKS.
    for ((i = 1; i <= COMP_CWORD; i++)); do
        w="${COMP_WORDS[i]}"
        n=${#words[@]}
        if [[ $n -gt 0 && ${words[n-1]} == -* && ( $w == "=" || ${words[n-1]} == *= ) ]]; then
            words[n-1]="${words[n-1]}$w"
        else
            words+=("$w")
        fi
    done
    vcur="$cur"
    if [[ $cur == "=" ]]; then
        pre="="
        vcur=""
    fi
    out=$("${COMP_WORDS[0]}" __complete bash -- "${words[@]}" 2>/dev/null) || return 0
    COMPREPLY=()
    while IFS= read -r line; do
        case "$line" in
            "") ;;
            __files__|__dirs__)
                type compopt >/dev/null 2>&1 && compopt -o filenames
                local flag=-f
                [[ $line == __dirs__ ]] && flag=-d
                while IFS= read -r w; do
                    COMPREPLY+=("$pre$w")
                done < <(compgen $flag -- "$vcur")
                ;;
            *) COMPREPLY+=("$pre${line%%$'\t'*}") ;;
        esac
    done <<< "$out"
    return 0
}
complete -F _ot_completion ot oat
'''

ZSH_SCRIPT = r'''# Open Tasks (ot) zsh completion. Enable with:  eval "$(ot completion zsh)"
_ot() {
    local -a args lines cands
    local line out
    args=("${(@Q)words[2,CURRENT]}")
    out="$(${(Q)words[1]} __complete zsh -- "${args[@]}" 2>/dev/null)" || return 1
    lines=("${(@f)out}")
    [[ ${(Q)words[CURRENT]} == --*=* ]] && compset -P '*='
    for line in "${lines[@]}"; do
        case $line in
            "") ;;
            __files__) _files; return ;;
            __dirs__) _files -/; return ;;
            *) cands+=("${${line%%$'\t'*}//:/\\:}:${line#*$'\t'}") ;;
        esac
    done
    (( ${#cands} )) || return 1
    _describe -t values 'ot' cands
}
if ! (( $+functions[compdef] )); then
    autoload -Uz compinit && compinit
fi
compdef _ot ot oat
'''

SCRIPTS: Dict[str, str] = {"bash": BASH_SCRIPT, "zsh": ZSH_SCRIPT}
