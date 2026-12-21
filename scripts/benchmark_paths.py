# Copyright (c) 2026 Trent Nelson
# SPDX-License-Identifier: Apache-2.0
"""Sanitize paths in runner arguments, compiler commands and version strings."""
import re

# Consume the entire profile component, including spaces and punctuation.
# An adjacent Windows drive can start another option in a compiler command.
PROFILE_ROOT = r"(?:[a-z]:)?[\\/]+(?:users|home)[\\/]+"
_NAME = r'[^\\/"\r\n]+?(?=$|[\\/"\r\n]|(?:;|\s+(?:[-/][a-z-]*)?)[a-z]:[\\/])'
_PROFILE = re.compile(PROFILE_ROOT + _NAME, re.I)
_MOUNT = re.compile(r'/mnt/[^/"\r\n]+/' + _NAME, re.I)


def sanitize_path_str(text: str, replacements: list[tuple[str, str]]) -> str:
    out = str(text)
    for src, dst in sorted(replacements, key=lambda kv: len(kv[0]), reverse=True):
        if src:
            out = out.replace(src, dst)
            out = out.replace(src.replace("\\", "/"), dst)
    out = _PROFILE.sub("<profile>", out)
    return _MOUNT.sub("<mnt_workspace>", out)
