"""Native, non-destructive comment folding for Sublime Text 4."""

import sublime
import sublime_plugin

from . import scheme_renderer
from .core.intervals import normalize, reconcile, without_overlap
from .core.schemes import comment_selector

SETTINGS = "HideComments.sublime-settings"
OWNED = "hide_comments.owned.v1"
STATUS = "hide_comments.status"
OVERRIDE = "hide_comments.enabled"
LISTENER = "hide_comments.settings"
_pending = {}
_scan_cache = {}
_active = False
_cleanup_token = None


def preferences():
    return sublime.load_settings(SETTINGS)


def option(view, key, default):
    return view.settings().get("hide_comments." + key, preferences().get(key, default))


def spans(regions):
    return [(r.begin(), r.end()) for r in regions if not r.empty()]


def regions(items):
    return [sublime.Region(a, b) for a, b in items]


def eligible(view):
    if not view.is_valid() or view.is_loading() or view.is_scratch():
        return False
    if view.element() is not None:
        return False
    syntax = view.syntax()
    return syntax is not None and syntax.name not in option(
        view, "excluded_syntaxes", ["Plain Text", "Markdown"]
    )


def enabled(view):
    return bool(option(view, "enabled", False))


def mode(view):
    value = option(view, "mode", "invisible")
    return value if value in ("invisible", "dim", "fold") else "invisible"


def scan(view):
    """Cache syntax-engine results until the buffer, syntax or options change."""
    selector = option(view, "comment_selector", "comment")
    if option(view, "include_docstrings", False):
        selector += ", string.quoted.docstring, comment.block.documentation"
    excluded = option(view, "exclude_selector", "comment.line.shebang")
    merge_lines = option(view, "merge_comment_lines", True)
    key = (view.change_count(), view.syntax().path, selector, excluded, merge_lines)
    cached = _scan_cache.get(view.id())
    if cached is not None and cached[0] == key:
        return cached[1]
    raw = normalize(spans(view.find_by_selector(selector)), merge_touching=True)
    if excluded:
        raw = without_overlap(raw, spans(view.find_by_selector(excluded)))
    result = []
    for a, b in raw:
        # Syntaxes may include the final newline in line-comment scopes.
        # Preserve that newline so an inline comment cannot join adjacent code.
        while b > a and view.substr(b - 1) in ("\n", "\r"):
            b -= 1
        if b > a:
            result.append((a, b))
    if merge_lines:
        merged = []
        for a, b in result:
            if merged:
                previous_a, previous_b = merged[-1]
                gap = view.substr(sublime.Region(previous_b, a))
                # Merge consecutive standalone comment lines only.
                if (
                    gap.count("\n") == 1
                    and not gap.strip()
                    and not view.substr(sublime.Region(view.line(previous_a).begin(), previous_a)).strip()
                    and not view.substr(sublime.Region(view.line(a).begin(), a)).strip()
                ):
                    merged[-1] = (previous_a, b)
                    continue
            merged.append((a, b))
        result = merged
    _scan_cache[view.id()] = (key, result)
    return result


def desired(view):
    result = scan(view)
    if option(view, "auto_reveal_on_cursor", True):
        selected_lines = []
        for selection in view.sel():
            line = view.full_line(selection)
            selected_lines.append((line.begin(), max(line.end(), line.begin() + 1)))
        result = without_overlap(result, selected_lines)
    return result


def refresh(view, force_off=False):
    if not view.is_valid():
        return
    tracked = spans(view.get_regions(OWNED))
    current = spans(view.folded_regions())
    active = not force_off and eligible(view) and enabled(view)
    if not active:
        _scan_cache.pop(view.id(), None)
    selected_mode = mode(view) if active else None
    target = desired(view) if selected_mode == "fold" else []
    remove, keep, add = reconcile(current, tracked, target)
    if remove:
        view.unfold(regions(remove))
    # Recheck after unfolding; avoid overlapping user folds.
    actual = set(spans(view.folded_regions()))
    kept = set(keep) & actual
    add = without_overlap(add, actual)
    if add:
        view.fold(regions(add))
    actual = set(spans(view.folded_regions()))
    owned = (kept | set(add)) & actual
    if owned:
        view.add_regions(OWNED, regions(sorted(owned)), "", "", sublime.HIDDEN)
    else:
        view.erase_regions(OWNED)
    if selected_mode in ("invisible", "dim"):
        try:
            selector = comment_selector(
                option(view, "comment_selector", "comment"),
                option(view, "exclude_selector", "comment.line.shebang"),
                option(view, "include_docstrings", False),
            )
            opacity = float(option(view, "dim_opacity", 0.15))
            scheme_renderer.apply(view, selector, selected_mode, opacity)
        except (OSError, ValueError, TypeError, RuntimeError) as exc:
            scheme_renderer.restore(view)
            view.set_status(STATUS, "Comments: color mode unavailable; try Fold")
            print("HideComments:", exc)
            return
    else:
        scheme_renderer.restore(view)
    if active and option(view, "show_status", True):
        label = selected_mode
        if selected_mode == "fold":
            label += " ({})".format(len(owned))
        view.set_status(STATUS, "Comments: " + label)
    else:
        view.erase_status(STATUS)


def schedule(view, delay=None):
    if not _active or not view.is_valid():
        return
    key = view.id()
    token = object()
    _pending[key] = token

    def run():
        if _pending.get(key) is token:
            _pending.pop(key, None)
            if _active and view.is_valid():
                refresh(view)

    if delay is None:
        delay = max(0, min(2000, int(option(view, "debounce_ms", 180))))
    sublime.set_timeout(run, delay)


def all_views():
    for window in sublime.windows():
        yield from window.views(include_transient=True)


def settings_changed():
    scheme_renderer.invalidate()
    for view in all_views():
        schedule(view, 0)


def collect_cache(manual=False, unload=False):
    settings = preferences()
    if not manual and not settings.get("auto_cleanup_cache", True):
        return
    try:
        age = 0 if manual or unload else max(1, int(settings.get("cache_retention_days", 7)))
    except (TypeError, ValueError, OverflowError):
        age = 7
    removed, errors = scheme_renderer.cleanup(age)
    for error in errors:
        print("HideComments cache:", error)
    if manual:
        message = "Hide Comments: removed {} unused cache file(s)".format(len(removed))
        if errors:
            message += "; {} error(s), see console".format(len(errors))
        sublime.status_message(message)


def start_cache_collection():
    global _cleanup_token
    token = object()
    _cleanup_token = token

    def run():
        if _active and _cleanup_token is token:
            collect_cache()
            sublime.set_timeout(run, 24 * 60 * 60 * 1000)

    # Give session restoration and initial view activation time to complete.
    sublime.set_timeout(run, 5000)


def plugin_loaded():
    global _active
    _active = True
    settings = preferences()
    settings.clear_on_change(LISTENER)
    settings.add_on_change(LISTENER, settings_changed)
    global_settings = sublime.load_settings("Preferences.sublime-settings")
    global_settings.clear_on_change(LISTENER)
    global_settings.add_on_change(LISTENER, settings_changed)
    settings_changed()
    start_cache_collection()


def plugin_unloaded():
    global _active, _cleanup_token
    _active = False
    _cleanup_token = None
    _pending.clear()
    _scan_cache.clear()
    preferences().clear_on_change(LISTENER)
    sublime.load_settings("Preferences.sublime-settings").clear_on_change(LISTENER)
    scheme_renderer.invalidate()
    # During host shutdown there may be no usable window snapshot. Leave the
    # disk cache intact in that case so restored sessions can still load it.
    if sublime.windows():
        for view in all_views():
            refresh(view, force_off=True)
        if preferences().get("cleanup_cache_on_unload", True):
            collect_cache(unload=True)


class HideCommentsClearCacheCommand(sublime_plugin.ApplicationCommand):
    def run(self):
        collect_cache(manual=True)


class HideCommentsCommand(sublime_plugin.TextCommand):
    """Set or toggle the current view's visibility override."""

    def run(self, edit, action="toggle", display_mode=None):
        if display_mode in ("invisible", "dim", "fold"):
            self.view.settings().set("hide_comments.mode", display_mode)
            self.view.settings().set(OVERRIDE, True)
        elif action == "reset":
            self.view.settings().erase(OVERRIDE)
            self.view.settings().erase("hide_comments.mode")
        elif action in ("toggle", "hide", "show"):
            value = not enabled(self.view) if action == "toggle" else action == "hide"
            self.view.settings().set(OVERRIDE, value)
        else:
            return
        _pending.pop(self.view.id(), None)
        refresh(self.view)

    def is_enabled(self, action="toggle", display_mode=None):
        return eligible(self.view)


class HideCommentsGlobalCommand(sublime_plugin.WindowCommand):
    """Set the default for all views and clear per-view overrides."""

    def run(self, action="toggle"):
        settings = preferences()
        if action not in ("toggle", "hide", "show"):
            return
        value = not settings.get("enabled", False) if action == "toggle" else action == "hide"
        settings.set("enabled", value)
        sublime.save_settings(SETTINGS)
        for view in all_views():
            view.settings().erase(OVERRIDE)
            view.settings().erase("hide_comments.mode")
            schedule(view, 0)


class HideCommentsEvents(sublime_plugin.EventListener):
    def on_load(self, view):
        schedule(view, 0)

    def on_activated(self, view):
        schedule(view, 0)

    def on_modified(self, view):
        if (enabled(view) and mode(view) == "fold") or view.get_regions(OWNED):
            schedule(view)

    def on_selection_modified(self, view):
        if enabled(view) and mode(view) == "fold" and option(view, "auto_reveal_on_cursor", True):
            schedule(view)

    def on_close(self, view):
        _pending.pop(view.id(), None)
        _scan_cache.pop(view.id(), None)
