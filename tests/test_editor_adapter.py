"""Test the editor adapter with a small fake of the documented API."""

import importlib
import sys
from dataclasses import dataclass
from types import ModuleType, SimpleNamespace

import pytest


@dataclass(frozen=True)
class Region:
    a: int
    b: int

    def begin(self):
        return min(self.a, self.b)

    def end(self):
        return max(self.a, self.b)

    def empty(self):
        return self.a == self.b


class FakeView:
    def __init__(self):
        self.text = "# one\n# two\nx = 1 # inline\ny = 2\n"
        self.comments = [Region(0, 6), Region(6, 12), Region(18, 27)]
        self.folds = []
        self.tracked = {}
        self.prefs = {"hide_comments.enabled": True, "hide_comments.mode": "fold"}
        self.selection = [Region(29, 29)]
        self.status = {}
        self.scans = 0
        self.revision = 0

    def id(self):
        return 1

    def settings(self):
        return self.prefs

    def is_valid(self):
        return True

    def is_loading(self):
        return False

    def is_scratch(self):
        return False

    def element(self):
        return None

    def syntax(self):
        return SimpleNamespace(name="Python", path="Python.sublime-syntax")

    def change_count(self):
        return self.revision

    def find_by_selector(self, selector):
        self.scans += 1
        return self.comments if selector == "comment" else []

    def substr(self, item):
        if isinstance(item, int):
            return self.text[item:item + 1]
        return self.text[item.begin():item.end()]

    def line(self, point):
        start = self.text.rfind("\n", 0, point) + 1
        end = self.text.find("\n", point)
        return Region(start, len(self.text) if end == -1 else end)

    def full_line(self, region):
        a = self.line(region.begin()).begin()
        b = self.line(region.end()).end()
        return Region(a, min(len(self.text), b + 1))

    def sel(self):
        return self.selection

    def folded_regions(self):
        return list(self.folds)

    def get_regions(self, key):
        return self.tracked.get(key, [])

    def add_regions(self, key, items, *_args):
        self.tracked[key] = list(items)

    def erase_regions(self, key):
        self.tracked.pop(key, None)

    def fold(self, items):
        self.folds.extend(items)
        return True

    def unfold(self, items):
        self.folds = [r for r in self.folds if r not in items]

    def set_status(self, key, value):
        self.status[key] = value

    def erase_status(self, key):
        self.status.pop(key, None)


@pytest.fixture
def plugin(monkeypatch):
    sublime = ModuleType("sublime")
    sublime.Region = Region
    sublime.HIDDEN = 128
    sublime.load_settings = lambda _: {}
    api = ModuleType("sublime_plugin")
    api.ApplicationCommand = type("ApplicationCommand", (), {})
    api.TextCommand = type("TextCommand", (), {})
    api.WindowCommand = type("WindowCommand", (), {})
    api.EventListener = type("EventListener", (), {})
    monkeypatch.setitem(sys.modules, "sublime", sublime)
    monkeypatch.setitem(sys.modules, "sublime_plugin", api)
    sys.modules.pop("HideComments.hide_comments", None)
    sys.modules.pop("HideComments.scheme_renderer", None)
    module = importlib.import_module("HideComments.hide_comments")
    monkeypatch.setattr(module.scheme_renderer, "restore", lambda view: None)
    yield module
    sys.modules.pop("HideComments.hide_comments", None)


def test_toggle_does_not_touch_buffer_or_user_fold(plugin):
    view = FakeView()
    user_fold = Region(28, 32)
    view.folds = [user_fold]
    before = view.text
    plugin.refresh(view)
    assert Region(0, 11) in view.folds
    assert Region(18, 26) in view.folds
    plugin.refresh(view, force_off=True)
    assert view.folds == [user_fold]
    assert view.text == before


def test_cursor_reveal_and_scan_cache(plugin):
    view = FakeView()
    plugin.refresh(view)
    count = view.scans
    view.selection = [Region(2, 2)]
    plugin.refresh(view)
    assert Region(0, 11) not in view.folds
    assert view.scans == count
    view.selection = [Region(29, 29)]
    plugin.refresh(view)
    assert Region(0, 11) in view.folds
    view.revision += 1
    plugin.refresh(view)
    assert view.scans > count
