"""Conservative, testable cleanup of generated color schemes."""

import re
import stat
import time

PREFIX = "HideComments-generated-"
PATTERN = re.compile(r"HideComments-generated-[0-9a-f]{20}\.sublime-color-scheme")
SECONDS_PER_DAY = 86400


def generated_name(value):
    """Recognize only our exact resource names, including resource paths."""
    if not isinstance(value, str):
        return None
    name = value.replace("\\", "/").rsplit("/", 1)[-1]
    return name if PATTERN.fullmatch(name) else None


def protected_names(values):
    """Collect references from settings values, including nested backups."""
    result = set()
    for value in values:
        if isinstance(value, dict):
            result.update(protected_names(value.values()))
        elif isinstance(value, (list, tuple)):
            result.update(protected_names(value))
        else:
            name = generated_name(value)
            if name:
                result.add(name)
    return result


def collect(directory, protected, max_age_days=7, now=None):
    """Delete unreferenced regular cache files; never follow symbolic links.

    A zero age explicitly requests immediate removal of unused files.
    Return deleted names and failures separately.
    """
    now = time.time() if now is None else now
    cutoff = now - max(0, float(max_age_days)) * SECONDS_PER_DAY
    removed, errors = [], []
    if directory.is_symlink() or not directory.is_dir():
        return removed, errors
    try:
        candidates = list(directory.iterdir())
    except OSError as exc:
        return removed, [str(exc)]
    for path in candidates:
        if not PATTERN.fullmatch(path.name) or path.name in protected:
            continue
        try:
            metadata = path.lstat()
            if not stat.S_ISREG(metadata.st_mode):
                continue
            if max_age_days != 0 and metadata.st_mtime >= cutoff:
                continue
            path.unlink()
            removed.append(path.name)
        except FileNotFoundError:
            continue
        except OSError as exc:
            errors.append("{}: {}".format(path.name, exc))
    return removed, errors
