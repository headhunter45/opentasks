"""Configuration loading, resolution, and validation for Open Tasks."""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple

from ot.discovery import (
    find_project_root,
    find_vcs_root,
    get_git_editor,
    get_git_identity,
    get_hg_editor,
    get_hg_identity,
    get_system_editor,
    get_system_identity,
)

# Protected configuration keys that define shared project-level conventions.
# These should reside in .ot/config.json and not in local overrides (.ot/config.local.json).
PROTECTED_CONFIG_KEYS: Set[str] = {
    "system",
    "system.configSchemaVersion",
    "project",
    "project.name",
    "project.description",
    "paths",
    "paths.tasks",
    "paths.meetings",
    "paths.templates",
    "workItem.types",
    "workItem.statuses",
    "workItem.sizes",
    "meeting.types",
}

# The only protected keys allowed in the global ~/.ot/config.json. They use the
# same format as .ot/config.json; there `system.toolVersion` is the default
# Open Tasks version used outside a project.
GLOBAL_ALLOWED_KEYS: Set[str] = {"system.toolVersion", "system.configSchemaVersion"}

DEFAULT_CONFIG: Dict[str, Any] = {
    "system": {
        "configSchemaVersion": 1,
    },
    "project": {
        "name": "Open Tasks Project",
        "description": "",
    },
    "paths": {
        "tasks": ".ot/tasks",
        "meetings": ".ot/meetings",
        "templates": ".ot/templates",
    },
    "user": {
        "name": None,
        "email": None,
        "editor": None,
    },
    "workItem": {
        "types": {
            "task": {"label": "Task", "description": "Standard work unit"},
            "bug": {"label": "Bug", "description": "Defect requiring fix"},
            "feature": {"label": "Feature", "description": "New functionality"},
            "epic": {"label": "Epic", "description": "High level initiative"},
            "spike": {"label": "Spike", "description": "Time-boxed research"},
            "chore": {"label": "Chore", "description": "Maintenance or refactoring"},
        },
        "statuses": {
            "triage": {"label": "Triage", "description": "Needs review"},
            "planned": {"label": "Planned", "description": "Ready to work"},
            "in_progress": {"label": "In Progress", "description": "Currently active"},
            "blocked": {"label": "Blocked", "description": "Waiting on dependency"},
            "completed": {"label": "Completed", "description": "Work finished"},
            "closed": {"label": "Closed", "description": "Archived or cancelled"},
        },
        "sizes": {
            "small": {"label": "Small", "description": "1-2 days"},
            "medium": {"label": "Medium", "description": "1 week"},
            "large": {"label": "Large", "description": "Multi-week"},
        },
    },
    "meeting": {
        "types": {
            "grooming": {"label": "Grooming", "description": "Backlog refinement"},
            "planning": {"label": "Planning", "description": "Sprint planning"},
            "retrospective": {"label": "Retrospective", "description": "Sprint retro"},
            "ideation": {"label": "Ideation", "description": "Brainstorming"},
        }
    },
}


def load_json_file(path: Path | str) -> Dict[str, Any]:
    """Load and parse a JSON configuration file. Returns empty dict if file does not exist."""
    p = Path(path).expanduser()
    if not p.is_file():
        return {}
    try:
        content = p.read_text(encoding="utf-8").strip()
        if not content:
            return {}
        data = json.loads(content)
        if isinstance(data, dict):
            return data
        return {}
    except Exception as e:
        raise ValueError(f"Failed to parse JSON from {p}: {e}") from e


def deep_merge(base: Dict[str, Any], override: Dict[str, Any]) -> Dict[str, Any]:
    """Recursively merge override dictionary into base dictionary."""
    result = dict(base)
    for key, value in override.items():
        if key in result and isinstance(result[key], dict) and isinstance(value, dict):
            result[key] = deep_merge(result[key], value)
        else:
            result[key] = value
    return result


def get_flattened_keys(d: Dict[str, Any], prefix: str = "") -> Set[str]:
    """Get all flattened dot-notation keys from a nested dictionary."""
    keys = set()
    for k, v in d.items():
        full_key = f"{prefix}.{k}" if prefix else k
        keys.add(full_key)
        if isinstance(v, dict):
            keys.update(get_flattened_keys(v, full_key))
    return keys


def get_global_config_path() -> Path:
    """Return path to the user-level global configuration file (~/.ot/config.json or $OT_USER_HOME/config.json)."""
    user_home = os.getenv("OT_USER_HOME")
    if user_home:
        return Path(user_home).expanduser() / "config.json"
    return Path("~/.ot/config.json").expanduser()


def is_protected_key(key_path: str) -> bool:
    """Return True if key_path is a protected configuration key or nested within one."""
    if key_path in PROTECTED_CONFIG_KEYS:
        return True
    return any(key_path.startswith(f"{p}.") for p in PROTECTED_CONFIG_KEYS)


def find_protected_key_violations(local_config: Dict[str, Any]) -> List[str]:
    """Find any protected keys defined in a local or user override config."""
    violations = []
    flat_keys = get_flattened_keys(local_config)
    for protected in sorted(PROTECTED_CONFIG_KEYS):
        if protected in flat_keys:
            violations.append(protected)
    return violations


def find_global_key_violations(global_config: Dict[str, Any]) -> List[str]:
    """Find protected keys in the global config, allowing GLOBAL_ALLOWED_KEYS."""
    flat_keys = get_flattened_keys(global_config)
    system_keys = {k for k in flat_keys if k.startswith("system.")}
    system_ok = isinstance(global_config.get("system"), dict) and system_keys <= GLOBAL_ALLOWED_KEYS
    return [
        v for v in find_protected_key_violations(global_config)
        if v not in GLOBAL_ALLOWED_KEYS and not (v == "system" and system_ok)
    ]


def _without_tool_version(cfg: Dict[str, Any]) -> Dict[str, Any]:
    """Return a copy of `cfg` without system.toolVersion (a global default never applies to a project)."""
    import copy

    system = cfg.get("system")
    if not isinstance(system, dict) or "toolVersion" not in system:
        return cfg
    cfg = copy.deepcopy(cfg)
    cfg["system"].pop("toolVersion")
    if not cfg["system"]:
        cfg.pop("system")
    return cfg


def _pop_dotted_path(d: Dict[str, Any], key_path: str) -> Tuple[bool, Any]:
    """Pop a dotted key path from nested dict and prune empty parent dicts."""
    parts = key_path.split(".")
    if len(parts) == 1:
        if parts[0] in d:
            return True, d.pop(parts[0])
        return False, None

    head, tail = parts[0], ".".join(parts[1:])
    sub = d.get(head)
    if not isinstance(sub, dict):
        return False, None
    found, val = _pop_dotted_path(sub, tail)
    if found and not sub:
        d.pop(head, None)
    return found, val


def _set_dotted_merge(d: Dict[str, Any], key_path: str, value: Any) -> None:
    """Deep-merge or set value at dotted key path in nested dict."""
    parts = key_path.split(".")
    current = d
    for part in parts[:-1]:
        if part not in current or not isinstance(current[part], dict):
            current[part] = {}
        current = current[part]
    leaf = parts[-1]
    if leaf in current and isinstance(current[leaf], dict) and isinstance(value, dict):
        current[leaf] = deep_merge(current[leaf], value)
    else:
        current[leaf] = value


def relocate_protected_keys(
    local_data: Dict[str, Any], proj_data: Dict[str, Any]
) -> Tuple[Dict[str, Any], Dict[str, Any], List[str]]:
    """Move any protected keys from local_data into proj_data via deep-merge.

    Cleans up empty parent dictionaries in local_data and returns
    (updated_local_data, updated_proj_data, moved_key_paths).
    """
    import copy

    new_local = copy.deepcopy(local_data)
    new_proj = copy.deepcopy(proj_data)
    moved: List[str] = []

    # Process deeper paths first so specific subkeys (e.g. workItem.statuses, project.name)
    # are relocated and recorded before top-level containers (e.g. project, system).
    ordered_protected = sorted(PROTECTED_CONFIG_KEYS, key=lambda k: (-k.count("."), k))
    for key_path in ordered_protected:
        found, val = _pop_dotted_path(new_local, key_path)
        if found:
            _set_dotted_merge(new_proj, key_path, val)
            moved.append(key_path)

    return new_local, new_proj, moved


class Config:
    """Resolved configuration object for an Open Tasks project."""

    def __init__(
        self,
        data: Dict[str, Any],
        project_root: Optional[Path] = None,
        warnings: Optional[List[str]] = None,
        origins: Optional[Dict[str, str]] = None,
    ):
        self._data = data
        self.project_root = project_root
        self.warnings: List[str] = warnings or []
        self.origins: Dict[str, str] = origins or {}

    @property
    def raw(self) -> Dict[str, Any]:
        return self._data

    def get_origin(self, key_path: str) -> str:
        """Return the configuration layer that supplied `key_path`."""
        if key_path in self.origins:
            return self.origins[key_path]
        # Check parent keys if a whole dict was overridden
        parts = key_path.split(".")
        for i in range(len(parts) - 1, 0, -1):
            prefix = ".".join(parts[:i])
            if prefix in self.origins:
                return self.origins[prefix]
        return "default"

    def iter_leaf_items(self) -> List[Tuple[str, Any, str]]:
        """Return list of (dotted_key, value, origin) for all leaf configuration entries."""
        items: List[Tuple[str, Any, str]] = []

        def _walk(d: Dict[str, Any], prefix: str = "") -> None:
            for k in sorted(d.keys()):
                v = d[k]
                full_key = f"{prefix}.{k}" if prefix else k
                if isinstance(v, dict) and v:
                    _walk(v, full_key)
                else:
                    items.append((full_key, v, self.get_origin(full_key)))

        _walk(self._data)
        return items

    def get(self, key_path: str, default: Any = None) -> Any:
        """Retrieve a value using dot notation (e.g. 'workItem.types.bug.label')."""
        parts = key_path.split(".")
        current: Any = self._data
        for part in parts:
            if isinstance(current, dict) and part in current:
                current = current[part]
            else:
                return default
        return current if current is not None else default

    def __getitem__(self, key: str) -> Any:
        return self._data[key]

    def __contains__(self, key: str) -> bool:
        return key in self._data

    @property
    def user_name(self) -> str:
        return self.get("user.name") or "Anonymous"

    @property
    def user_email(self) -> Optional[str]:
        return self.get("user.email")

    @property
    def editor(self) -> str:
        return self.get("user.editor") or "nano"

    @property
    def output_width(self) -> Optional[int]:
        val = self.get("user.outputWidth") or self.get("output.width")
        if val is not None:
            try:
                return int(val)
            except (TypeError, ValueError):
                return None
        return None

    @property
    def work_item_types(self) -> Dict[str, Any]:
        return self.get("workItem.types", {})

    @property
    def work_item_statuses(self) -> Dict[str, Any]:
        return self.get("workItem.statuses", {})

    @property
    def work_item_sizes(self) -> Dict[str, Any]:
        return self.get("workItem.sizes", {})

    @property
    def tasks_rel_path(self) -> str:
        val = self.get("paths.tasks")
        return str(val) if isinstance(val, str) and val.strip() else ".ot/tasks"

    @property
    def meetings_rel_path(self) -> str:
        val = self.get("paths.meetings")
        return str(val) if isinstance(val, str) and val.strip() else ".ot/meetings"

    @property
    def templates_rel_path(self) -> str:
        val = self.get("paths.templates")
        return str(val) if isinstance(val, str) and val.strip() else ".ot/templates"

    def is_within_project_root(self, target: Path | str) -> bool:
        """Return True if target resolves inside self.project_root."""
        if not self.project_root:
            return True
        root_resolved = self.project_root.resolve()
        p = Path(target)
        if not p.is_absolute():
            p = self.project_root / p
        try:
            p.resolve().relative_to(root_resolved)
            return True
        except ValueError:
            return False

    @property
    def tasks_dir(self) -> Path:
        base = self.project_root or Path.cwd()
        candidate = base / self.tasks_rel_path
        if self.is_within_project_root(candidate):
            return candidate
        return base / ".ot" / "tasks"

    @property
    def meetings_dir(self) -> Path:
        base = self.project_root or Path.cwd()
        candidate = base / self.meetings_rel_path
        if self.is_within_project_root(candidate):
            return candidate
        return base / ".ot" / "meetings"

    @property
    def templates_dir(self) -> Path:
        base = self.project_root or Path.cwd()
        candidate = base / self.templates_rel_path
        if self.is_within_project_root(candidate):
            return candidate
        return base / ".ot" / "templates"


def parse_config_value(raw_val: str) -> Any:
    """Parse a CLI string value into JSON boolean/number/object/array, or keep as string."""
    stripped = raw_val.strip()
    if stripped in ("true", "false", "null") or (
        stripped and (stripped[0] in "{[\"" or stripped.lstrip("-").replace(".", "", 1).isdigit())
    ):
        try:
            return json.loads(stripped)
        except Exception:
            pass
    return raw_val


def set_config_key(
    project_root: Optional[Path],
    key_path: str,
    raw_val: str,
    scope: Optional[str] = None,
) -> Tuple[Path, Any, Optional[str]]:
    """Set a dot-notation configuration key in the target configuration file.

    `scope` may be 'local', 'project', 'global', or None (auto-route based on protected status).
    Returns (target_file_path, parsed_value, optional_warning).
    """
    protected = is_protected_key(key_path)
    warning: Optional[str] = None

    if key_path == "system.toolVersion":
        from ot.version import is_valid_version

        raw_val = raw_val.strip().lstrip("v")
        if not is_valid_version(raw_val):
            raise ValueError(f"'{raw_val}' is not a valid Open Tasks version.")

    if scope == "global":
        target_path = get_global_config_path()
        if protected and key_path not in GLOBAL_ALLOWED_KEYS:
            warning = (
                f"Warning: '{key_path}' is a protected project configuration key; "
                f"overriding it in global config ({target_path}) is discouraged."
            )
    elif scope == "local":
        if not project_root:
            raise FileNotFoundError("No Open Tasks project root (.ot) found.")
        target_path = project_root / ".ot" / "config.local.json"
        if protected:
            warning = (
                f"Warning: '{key_path}' is a protected project configuration key; "
                "placing it in .ot/config.local.json will be flagged by 'ot check'."
            )
    elif scope == "project":
        if not project_root:
            raise FileNotFoundError("No Open Tasks project root (.ot) found.")
        target_path = project_root / ".ot" / "config.json"
    else:
        if not project_root:
            raise FileNotFoundError("No Open Tasks project root (.ot) found.")
        target_path = (
            (project_root / ".ot" / "config.json")
            if protected
            else (project_root / ".ot" / "config.local.json")
        )

    parsed_val = parse_config_value(raw_val)
    data = load_json_file(target_path) if target_path.is_file() else {}
    _set_dotted_merge(data, key_path, parsed_val)
    target_path.parent.mkdir(parents=True, exist_ok=True)
    target_path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
    return target_path, parsed_val, warning


def load_config(start_dir: Optional[Path | str] = None) -> Config:
    """Load and resolve configuration according to the precedence rules:
    1. .ot/config.local.json
    2. .ot/config.json
    3. ~/.ot/config.json
    4. VCS (git config user.name, user.email, core.editor)
    5. Environment variables (OT_USER, USER, EMAIL, EDITOR, VISUAL)
    6. System Defaults
    """
    import copy

    project_root = find_project_root(start_dir)
    warnings: List[str] = []
    origins: Dict[str, str] = {}

    # 1. System defaults
    resolved = copy.deepcopy(DEFAULT_CONFIG)
    for k in get_flattened_keys(resolved):
        origins[k] = "default"

    # 2. Global user config (~/.ot/config.json or $OT_USER_HOME/config.json)
    global_config_path = get_global_config_path()
    global_config = load_json_file(global_config_path)
    if global_config:
        violations = find_global_key_violations(global_config)
        for v in violations:
            warnings.append(f"Protected configuration key '{v}' is improperly overridden in global config ({global_config_path})")
        if project_root:
            # The project's own system.toolVersion always decides; a project
            # without one must not inherit the global default.
            global_config = _without_tool_version(global_config)
        for k in get_flattened_keys(global_config):
            origins[k] = "~/.ot/config.json"
        resolved = deep_merge(resolved, global_config)

    # 3. Project config (.ot/config.json)
    if project_root:
        proj_config_path = project_root / ".ot" / "config.json"
        proj_config = load_json_file(proj_config_path)
        if proj_config:
            for k in get_flattened_keys(proj_config):
                origins[k] = ".ot/config.json"
            resolved = deep_merge(resolved, proj_config)

        # 4. Project local config (.ot/config.local.json)
        local_config_path = project_root / ".ot" / "config.local.json"
        local_config = load_json_file(local_config_path)
        if local_config:
            violations = find_protected_key_violations(local_config)
            for v in violations:
                warnings.append(f"Protected configuration key '{v}' is improperly overridden in {local_config_path.name}")
            for k in get_flattened_keys(local_config):
                origins[k] = ".ot/config.local.json"
            resolved = deep_merge(resolved, local_config)

    # 5. VCS & Environment fallbacks for user identity and editor
    user_dict = resolved.setdefault("user", {})
    vcs_type, _ = find_vcs_root(project_root)

    if not user_dict.get("name") or not user_dict.get("email"):
        if vcs_type == "hg":
            hg_name, hg_email = get_hg_identity(project_root)
            git_name, git_email = (None, None) if (hg_name and hg_email) else get_git_identity(project_root)
            primary_name, primary_email, primary_origin = hg_name, hg_email, "vcs (hg)"
            secondary_name, secondary_email, secondary_origin = git_name, git_email, "vcs (git)"
        else:
            git_name, git_email = get_git_identity(project_root)
            hg_name, hg_email = (None, None) if (git_name and git_email) else get_hg_identity(project_root)
            primary_name, primary_email, primary_origin = git_name, git_email, "vcs (git)"
            secondary_name, secondary_email, secondary_origin = hg_name, hg_email, "vcs (hg)"

        sys_name, sys_email = get_system_identity()
        if not user_dict.get("name"):
            if primary_name:
                user_dict["name"] = primary_name
                origins["user.name"] = primary_origin
            elif secondary_name:
                user_dict["name"] = secondary_name
                origins["user.name"] = secondary_origin
            else:
                user_dict["name"] = sys_name
                origins["user.name"] = "environment"
        if not user_dict.get("email"):
            if primary_email:
                user_dict["email"] = primary_email
                origins["user.email"] = primary_origin
            elif secondary_email:
                user_dict["email"] = secondary_email
                origins["user.email"] = secondary_origin
            else:
                user_dict["email"] = sys_email
                origins["user.email"] = "environment"

    if not user_dict.get("editor"):
        if vcs_type == "hg":
            hg_editor = get_hg_editor(project_root)
            git_editor = None if hg_editor else get_git_editor(project_root)
            primary_ed, primary_ed_origin = hg_editor, "vcs (hg)"
            secondary_ed, secondary_ed_origin = git_editor, "vcs (git)"
        else:
            git_editor = get_git_editor(project_root)
            hg_editor = None if git_editor else get_hg_editor(project_root)
            primary_ed, primary_ed_origin = git_editor, "vcs (git)"
            secondary_ed, secondary_ed_origin = hg_editor, "vcs (hg)"

        sys_editor = get_system_editor()
        if primary_ed:
            user_dict["editor"] = primary_ed
            origins["user.editor"] = primary_ed_origin
        elif secondary_ed:
            user_dict["editor"] = secondary_ed
            origins["user.editor"] = secondary_ed_origin
        else:
            user_dict["editor"] = sys_editor
            origins["user.editor"] = "environment"

    return Config(resolved, project_root=project_root, warnings=warnings, origins=origins)
