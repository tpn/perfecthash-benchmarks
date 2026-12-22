# Copyright (c) 2026 Trent Nelson
# SPDX-License-Identifier: Apache-2.0
"""Sanitize paths in runner arguments, compiler commands and version strings."""
from pathlib import Path, PureWindowsPath
import re

PROFILE_ROOT = r"(?:[a-z]:)?[\\/]+(?:users|home)[\\/]+"
MOUNT_ROOT = r"[\\/]mnt[\\/]"
_LOCAL = re.compile(PROFILE_ROOT + "|" + MOUNT_ROOT, re.I)
REDACTED = "<redacted-local-path>"


def sanitize_path_str(text: str, replacements: list[tuple[str, str]]) -> str:
    out = str(text)
    for src, dst in sorted(replacements, key=lambda kv: len(kv[0]), reverse=True):
        if src:
            out = out.replace(src, dst)
            out = out.replace(src.replace("\\", "/"), dst)
    # Preserve flags when the compiler lives under the current account.
    # Require a separator so a longer profile name cannot partially match.
    try:
        home = Path.home()
    except RuntimeError:
        home = None
    if home and home.anchor and home.name:
        # On POSIX a backslash can escape a space in another name.
        if isinstance(home, PureWindowsPath):
            out = out.replace(str(home) + "\\", "<profile>\\")
        out = out.replace(home.as_posix() + "/", "<profile>/")
        if str(home) in out or home.as_posix() in out:
            return REDACTED
        # A relative path may leave the profile and name another user.
        if "<profile>" in out and re.search(r"[\\/]\.\.(?:[\\/]|$)", out):
            return REDACTED
    # An unrecognized path can be quoted, escaped or part of a path list.
    # Withhold this argument or free-form command instead of guessing where
    # the sensitive part ends.
    return REDACTED if _LOCAL.search(out) else out
