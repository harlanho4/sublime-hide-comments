import os

from HideComments.core.cache import PREFIX, collect, generated_name, protected_names

NOW = 2_000_000_000
DAY = 86400


def name(character):
    return PREFIX + character * 20 + ".sublime-color-scheme"


def create(directory, character, age):
    path = directory / name(character)
    path.write_text("{}", encoding="utf-8")
    os.utime(path, (NOW - age * DAY, NOW - age * DAY))
    return path


def test_retention_and_active_references(tmp_path):
    expired = create(tmp_path, "a", 8)
    recent = create(tmp_path, "b", 2)
    active = create(tmp_path, "c", 30)
    boundary = create(tmp_path, "d", 7)
    removed, errors = collect(tmp_path, {active.name}, 7, NOW)
    assert removed == [expired.name]
    assert not errors
    assert recent.exists() and active.exists() and boundary.exists()


def test_manual_cleanup_keeps_references_and_unrelated_files(tmp_path):
    recent = create(tmp_path, "a", 0)
    active = create(tmp_path, "b", 0)
    unrelated = tmp_path / "MyTheme.sublime-color-scheme"
    unrelated.touch()
    bad_name = tmp_path / (PREFIX + "junk.sublime-color-scheme")
    bad_name.touch()
    directory = tmp_path / name("c")
    directory.mkdir()
    removed, errors = collect(tmp_path, {active.name}, 0, NOW)
    assert removed == [recent.name]
    assert not errors
    assert active.exists() and unrelated.exists() and bad_name.exists() and directory.is_dir()


def test_reference_paths_and_backups():
    a, b = name("a"), name("b")
    assert generated_name("Packages/User/HideCommentsGenerated/" + a) == a
    assert generated_name("other.sublime-color-scheme") is None
    assert protected_names([a, {"value": "Packages/User/" + b}, None, "auto"]) == {a, b}


def test_symlink_is_never_removed(tmp_path):
    target = tmp_path / "original"
    target.touch()
    link = tmp_path / name("a")
    try:
        link.symlink_to(target)
    except OSError:
        return  # Windows runners may lack permission to create symlinks.
    removed, errors = collect(tmp_path, set(), 0, NOW)
    assert removed == [] and not errors
    assert link.is_symlink() and target.exists()


def test_missing_cache_directory(tmp_path):
    assert collect(tmp_path / "missing", set(), 0, NOW) == ([], [])
