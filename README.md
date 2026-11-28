# Hide Comments for Sublime Text

A lightweight, native comment visibility toggle for Sublime Text 4. No runtime dependencies.

## Features

- Invisible mode (default when toggled): transparent comment foreground, no fold marker.
- Dim mode: configurable opacity, preserving line layout.
- Fold mode: native folding with optional cursor reveal.

- Toggle, hide, or show comments without changing the buffer or undo history.
- Language-aware detection through Sublime syntax scopes.
- Single-line, inline, and block comments; optional grouping of adjacent standalone comments.
- Conservative ownership tracking preserves existing code folds.
- Reveal comments on selected lines, then fold again when moving away.
- Global defaults, per-view overrides, configurable exclusions and debounce.

## Installation

Use Sublime Text 4 (build 4107 or later; current Python 3.14 plugin host is the primary target). The package's 3.8 marker selects the 3.14 host from build 4205 onward.

Clone this repository, then build with uv:

```sh
uv sync
uv run python scripts/build.py
```

In Sublime, open Preferences > Browse Packages, go up one directory, and copy dist/HideComments.sublime-package to Installed Packages. Restart Sublime if necessary. For source development, symlink plugin/HideComments into the Packages directory instead.

## Usage

Command Palette: Hide Comments: Toggle, Hide, Show, Invisible (No Fold Marker), Dim, Fold, Reset View Override, or Toggle Globally. Set mode to invisible, dim, or fold and dim_opacity to a number between 0 and 1.

Default shortcut: Cmd+Option+/ (macOS), Ctrl+Alt+/ (Windows/Linux). The context menu also offers a toggle.

Preferences > Package Settings > Hide Comments > Settings exposes configuration. Set enabled to true to default to hidden comments. Global commands update that default and clear view overrides. Per-syntax/project overrides may use hide_comments.enabled and other hide_comments.* keys in view settings.

The default exclusion preserves shebangs. Add syntax-specific selectors for pragmas or other comments that should stay visible. Docstring support depends on syntax scopes and is opt-in.

## Generated scheme cache

Generated schemes are content-addressed and reused under `Packages/User/HideCommentsGenerated/`. Showing comments restores the original scheme and keeps the cache for quick reuse. Last use is recorded via file modification times.

- On startup (after a short grace period) and every 24 hours, unused cache files older than seven days are removed.
- Run **Hide Comments: Clear Cache** to remove all currently unused generated schemes immediately. Active schemes are preserved.
- On plugin unload, views are restored first, then unused cache files are removed when an editor window snapshot is available. On abnormal exit, the next startup handles cleanup.
- Only regular files matching the plugin's exact generated filename format are eligible; unrelated files and symbolic links are skipped.

Settings: `auto_cleanup_cache` (default true), `cache_retention_days` (default 7, minimum 1), and `cleanup_cache_on_unload` (default true). Manual cleanup works even when automatic cleanup is disabled. Protection covers live views in the current Sublime application instance, including transient previews, and known preference/project references. Separate simultaneous Sublime processes and closed external workspaces cannot be fully inspected.

## Development

```sh
uv sync
uv run ruff check .
uv run pytest
uv run python scripts/build.py
```

Python 3.14 is used for development; runtime source targets Python 3.8 syntax. uv manages development dependencies only. Sublime supplies its own embedded interpreter. Type checking of the editor adapter requires Sublime API stubs.

## Limitations

Native folding retains a fold marker. Single standalone comment lines retain one display line; contiguous comment lines can collapse to one marker. Sublime exposes no public API to remove arbitrary text from layout entirely. Existing or merged user folds are conservatively left intact, including when they contain comments. Invisible and dim modes generate separate modern .sublime-color-scheme resources under Packages/User/HideCommentsGenerated; original resources are untouched. Legacy .tmTheme schemes currently require Fold mode. Invisible/dim preserve layout and do not reveal on cursor. Transparent foreground behavior, nested scope precedence, automatic appearance switching, and resource discovery timing require real-editor verification. Selection and theme-specific backgrounds may affect the visual result. Generated schemes are managed automatically as described above.

Unit tests exercise interval reconciliation, scheme derivation and a simulated editor adapter outside the editor. Real-editor validation, including fold tracking across edits and cloned views, is required before a stable release.

## License

MIT.
