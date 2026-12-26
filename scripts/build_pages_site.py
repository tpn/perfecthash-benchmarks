#!/usr/bin/env python3
# Copyright (c) 2026 Trent Nelson
# SPDX-License-Identifier: Apache-2.0
"""Build the Pages artifact and check its links and saved notebook outputs."""
import argparse
from html import escape
from html.parser import HTMLParser
import json
from pathlib import Path
import re
import shutil
from string import Template
from urllib.parse import quote, unquote, urlsplit

from rebuild_leaderboard import ROOT, display_cpu, kernel_label

CPU = "companions/paper1-cpu.html"
GPU = "companions/paper2-gpu.html"
PLOTLY_URL = "https://cdn.plot.ly/plotly-4.1.1.min.js"
PLOTLY_SRI = "sha256-O24V1F27f8pb0glCkelh3cVHLNiHAJ5gCaVtq2aNch8="
REPO = "https://github.com/tpn/perfecthash-benchmarks"


def kernel_cell(run: dict, metric: str) -> str:
    ns = run[f"{metric}_ns"]
    if ns is None:
        return "—"
    return f"{ns:.3f}<small>{escape(kernel_label(run, metric))}</small>"


def row(rank: int, run: dict) -> str:
    url = f"{REPO}/tree/main/{quote(run['rel_path'])}"
    memory = [run["memory_summary"]] if run.get("memory_summary") else []
    if count := run.get("memory_populated_dimms"):
        memory.append(f"{count:d} module" if count == 1 else f"{count:d} modules")
    details = ""
    if memory:
        details = f"<small>RAM · {escape(' · '.join(memory))}</small>"
    if l3 := run.get("l3_summary"):
        details += f"<small>L3 · {escape(l3)}</small>"
    return f"""<tr>
            <td>{rank}</td>
            <th scope="row"><a href="{url}">{escape(display_cpu(run))}</a>{details}</th>
            <td>{escape(run['os'])}<small>{escape(run['arch'])}</small></td>
            <td class="value"><strong>{run['best_ns']:.3f}</strong></td>
            <td class="value">{run['best_gkeys_s']:.2f}</td>
            <td>{escape(run['best_hash'])}<small>{escape(run['best_tier'])}</small>
                <small>{escape(run['winning_compiler'])}</small></td>
            <td class="value">{kernel_cell(run, 'hk_best')}</td>
            <td class="value">{kernel_cell(run, 'pilot_31k')}</td>
          </tr>"""


class Page(HTMLParser):
    def __init__(self, path: Path):
        super().__init__()
        self.ids = set()
        self.links = []
        self.scripts = []
        self.libraries = []
        self.in_script = False
        self.feed(path.read_text(encoding="utf-8"))
        self.close()

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if "id" in attrs:
            if attrs["id"] in self.ids:
                raise ValueError(f"Duplicate id: {attrs['id']}")
            self.ids.add(attrs["id"])
        for name in ("href", "src"):
            if name in attrs:
                self.links.append(attrs[name])
        if tag == "script":
            self.in_script = True
            if "src" in attrs:
                self.libraries.append((attrs["src"], attrs.get("integrity"), attrs.get("crossorigin")))

    def handle_endtag(self, tag):
        if tag == "script":
            self.in_script = False

    def handle_data(self, data):
        if self.in_script and data.strip():
            self.scripts.append(data)


def check_plots(cpu: Page, gpu: Page):
    for page in (cpu, gpu):
        if page.libraries != [(PLOTLY_URL, PLOTLY_SRI, "anonymous")]:
            raise ValueError("Expected the pinned Plotly runtime")

    # Paper 1 calls a panel function with a saved [id, data, controls] tuple.
    panels = set()
    for script in cpu.scripts:
        if "Plotly.react(" in script:
            payload = script.partition("})(...")[2].strip()
            if not payload.endswith(");"):
                raise ValueError("Incomplete CPU panel")
            key, data, controls = json.loads(payload[:-2])
            if key in panels or not data or not controls or f"ph-{key}" not in cpu.ids:
                raise ValueError(f"Missing CPU panel or data for {key}")
            panels.add(key)
    if len(panels) != 24:
        raise ValueError(f"Expected 24 CPU panels, found {len(panels)}")

    # Paper 2 passes Plotly specs directly to newPlot.
    figures = set()
    for script in gpu.scripts:
        if "lib.newPlot(" in script:
            target = re.search(r'lib\.newPlot\("([^"]+)"', script)[1]
            spec = json.loads(script.partition("const spec = ")[2].split(";\n", 1)[0])
            if (target in figures or target not in gpu.ids or
                    not spec["data"] or not spec["layout"]["updatemenus"]):
                raise ValueError(f"Missing GPU plot, traces or controls for {target}")
            figures.add(target)
    if len(figures) != 12:
        raise ValueError(f"Expected 12 GPU figures, found {len(figures)}")


def check_site(site: Path):
    pages = {site / name: Page(site / name) for name in ("index.html", CPU, GPU)}
    index = pages[site / "index.html"]
    if not {CPU, GPU}.issubset(index.links) or "leaderboard" not in index.ids:
        raise ValueError("Missing leaderboard or companion links")
    check_plots(pages[site / CPU], pages[site / GPU])
    for source, page in pages.items():
        for link in page.links:
            url = urlsplit(link)
            if url.scheme == "https" and url.netloc in {"github.com", "cdn.plot.ly"}:
                continue
            target = (source.parent / unquote(url.path)).resolve() if url.path else source
            if url.scheme or url.netloc or not target.is_relative_to(site) or not target.is_file():
                raise ValueError(f"{source}: invalid local link {link}")
            if url.fragment and (target not in pages or unquote(url.fragment) not in pages[target].ids):
                raise ValueError(f"{source}: missing fragment {link}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=ROOT / "_site")
    site = parser.parse_args().output.resolve()
    leaders = json.loads((ROOT / "data/leaderboard.json").read_text(encoding="utf-8"))
    if not leaders:
        raise ValueError("Empty leaderboard")
    template = Template((ROOT / "pages/index.html").read_text(encoding="utf-8"))
    rows = "\n          ".join(row(i, run) for i, run in enumerate(leaders, 1))
    # Never upload stray files or follow links left by an earlier build.
    allowed = {"index.html", "site.css", "companions", CPU, GPU}
    for entry in site.rglob("*"):
        if entry.is_symlink() or entry.relative_to(site).as_posix() not in allowed:
            raise ValueError(f"Unexpected file in output directory: {entry}")
    (site / "companions").mkdir(parents=True, exist_ok=True)
    (site / "index.html").write_text(template.substitute(rows=rows), encoding="utf-8")
    shutil.copyfile(ROOT / "pages/site.css", site / "site.css")
    for name in (CPU, GPU):
        shutil.copyfile(ROOT / name, site / name)
    check_site(site)
    print(f"Verified {len(leaders)} leaders, 24 CPU panels, 12 GPU figures and all local links.")


if __name__ == "__main__":
    main()
