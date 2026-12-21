# Copyright (c) 2026 Trent Nelson
# SPDX-License-Identifier: Apache-2.0
"""Read benchmark driver output with file and line diagnostics."""
from collections.abc import Iterator
import json
from pathlib import Path


def raw_measurements(raw_dir: Path) -> Iterator[tuple[str, str, dict]]:
    for name in ("aot.jsonl", "online.jsonl", "extra.jsonl"):
        path = raw_dir / name
        if not path.is_file():
            continue
        with path.open() as stream:
            for number, line in enumerate(stream, 1):
                if not line.strip():
                    continue
                where = f"{name}:{number}"
                try:
                    row = json.loads(line)
                except json.JSONDecodeError as exc:
                    raise ValueError(f"{where} invalid JSON: {exc}") from exc
                if not isinstance(row, dict):
                    raise ValueError(f"{where} expected a JSON object")
                yield name, where, row
