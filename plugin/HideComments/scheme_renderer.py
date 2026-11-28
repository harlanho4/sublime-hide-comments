"""Per-view generated schemes; original resources remain untouched."""

import hashlib
import json
import os
import time
from pathlib import Path

import sublime

from .core.cache import PREFIX, collect, generated_name, protected_names
from .core.schemes import derive_scheme, merge_schemes

BACKUP = "hide_comments.scheme_backup"
APPLIED = "hide_comments.scheme_applied"
_cache = {}


def cache_directory():
    return Path(sublime.packages_path()) / "User" / "HideCommentsGenerated"


def touch(value, force=False):
    """Track last use without rewriting the scheme or touching unrelated files."""
    name = generated_name(value)
    if not name:
        return
    directory = cache_directory()
    path = directory / name
    try:
        if directory.is_symlink() or path.is_symlink() or not path.is_file():
            return
        if force or time.time() - path.stat().st_mtime >= 3600:
            os.utime(path, None)
    except OSError:
        # A failed timestamp update must not block the visibility command.
        pass


def references():
    """Snapshot current editor references, including transient previews."""
    values = []
    keys = ("color_scheme", "light_color_scheme", "dark_color_scheme", APPLIED, BACKUP)
    prefs = sublime.load_settings("Preferences.sublime-settings")
    values.extend(prefs.get(key) for key in keys)
    for window in sublime.windows():
        values.append(window.project_data())
        for view in window.views(include_transient=True):
            if view.is_valid():
                settings = view.settings()
                values.extend(settings.get(key) for key in keys)
    return protected_names(values)


def cleanup(max_age_days=7):
    """Run on the UI thread so local view changes cannot race the snapshot."""
    try:
        protected = references()
        removed, errors = collect(cache_directory(), protected, max_age_days)
    except (OSError, ValueError, TypeError, RuntimeError) as exc:
        return [], [str(exc)]
    if removed:
        removed_set = set(removed)
        for key, value in list(_cache.items()):
            if value in removed_set:
                _cache.pop(key, None)
    return removed, errors


def restore(view):
    settings = view.settings()
    applied = settings.get(APPLIED)
    backup = settings.get(BACKUP)
    if applied and settings.get("color_scheme") == applied:
        touch(applied, force=True)
        # Erase an inherited override so subsequent global changes still propagate.
        if backup and backup.get("inherited"):
            settings.erase("color_scheme")
        elif backup:
            settings.set("color_scheme", backup["value"])
        else:
            settings.erase("color_scheme")
    settings.erase(APPLIED)
    settings.erase(BACKUP)


def resolve_auto(view, value):
    if value != "auto":
        return value
    info = sublime.ui_info()
    system = info.get("system", {})
    appearance = str(system.get("theme", system.get("appearance", ""))).lower()
    if appearance not in ("light", "dark"):
        # The current base scheme background is a reliable initial fallback.
        background = view.style().get("background", "#202020").lstrip("#")
        try:
            rgb = [int(background[i:i + 2], 16) for i in (0, 2, 4)]
            appearance = "light" if sum(rgb) / 3 > 127 else "dark"
        except (ValueError, IndexError):
            appearance = "dark"
    prefs = sublime.load_settings("Preferences.sublime-settings")
    return view.settings().get(
        appearance + "_color_scheme", prefs.get(appearance + "_color_scheme")
    )


def load_scheme(value):
    if not isinstance(value, str) or not value.endswith(".sublime-color-scheme"):
        raise ValueError("A modern .sublime-color-scheme is required")
    basename = value.rsplit("/", 1)[-1]
    resources = sublime.find_resources(basename)
    if not resources:
        raise ValueError("Color scheme not found: " + basename)
    # Package/User customizations are merged last. Explicit package path, if
    # supplied, is preferred over unrelated duplicate base names.
    resources = sorted(resources, key=lambda p: (p.startswith("Packages/User/"), p))
    if value.startswith("Packages/") and value in resources:
        resources = [value] + [
            p for p in resources if p != value and p.startswith("Packages/User/")
        ]
    parts = [sublime.decode_value(sublime.load_resource(path)) for path in resources]
    if any(not isinstance(part, dict) for part in parts):
        raise ValueError("Invalid color scheme")
    return merge_schemes(parts)


def apply(view, selector, mode, opacity):
    settings = view.settings()
    current = settings.get("color_scheme")
    applied = settings.get(APPLIED)
    backup = settings.get(BACKUP)
    if current == applied and backup:
        original = backup["value"]
        # A global preference change should replace an inherited original.
        if backup.get("inherited"):
            original = sublime.load_settings("Preferences.sublime-settings").get(
                "color_scheme", original
            )
    else:
        original = current
        global_value = sublime.load_settings("Preferences.sublime-settings").get("color_scheme")
        backup = {"value": original, "inherited": original == global_value}
    if not original or (isinstance(original, str) and original.startswith(PREFIX)):
        raise ValueError("Cannot resolve the original color scheme")
    resolved = resolve_auto(view, original)
    key = (resolved, selector, mode, opacity)
    name = _cache.get(key)
    if not name or not (cache_directory() / name).is_file():
        base = load_scheme(resolved)
        derived = derive_scheme(base, selector, mode, opacity, "Hide Comments")
        serialized = json.dumps(derived, ensure_ascii=False, sort_keys=True, indent=2)
        digest = hashlib.sha256(serialized.encode("utf-8")).hexdigest()[:20]
        name = PREFIX + digest + ".sublime-color-scheme"
        directory = cache_directory()
        if directory.is_symlink():
            raise ValueError("Generated scheme directory must not be a symbolic link")
        directory.mkdir(parents=True, exist_ok=True)
        path = directory / name
        if path.is_symlink():
            raise ValueError("Generated scheme must not be a symbolic link")
        if not path.exists():
            temporary = path.with_suffix(".tmp")
            temporary.write_text(serialized + "\n", encoding="utf-8")
            temporary.replace(path)
        _cache[key] = name
    if current != name:
        touch(current, force=True)
        settings.set(BACKUP, backup)
        settings.set(APPLIED, name)
        settings.set("color_scheme", name)
    touch(name)
    return name


def invalidate():
    _cache.clear()
