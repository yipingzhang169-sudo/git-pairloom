"""Serialize one review consistently for the terminal, JSON and offline HTML."""

from __future__ import annotations

import json
from dataclasses import asdict
from importlib.resources import files

from .model import Check, Model


def report(model: Model, paths: set[str], check: Check, mode: str) -> dict:
    ranked = model.rank(paths, check.k)
    return {
        "schema": 1,
        "mode": mode,
        "paths": sorted(paths),
        "unseen": sorted(p for p in paths if not model.count[model.by_path.get(p)]),
        "samples": len(model.events),
        "skipped": dict(model.skipped),
        "min_joint": model.min_joint,
        "max_files": model.max_files,
        "suggestions": [{**asdict(edge), **model.evidence(edge)} for edge in ranked],
        "replay": asdict(check),
    }


def html(data: dict) -> str:
    template = files("pairloom").joinpath("report.html").read_text(encoding="utf-8")
    # No path can close the script element, even with invalid UTF-8 in a file name.
    encoded = json.dumps(data, ensure_ascii=True, separators=(",", ":"))
    return template.replace("@@REPORT@@", encoded.replace("<", "\\u003c"))


def text(data: dict) -> str:
    lines = [f"Pairloom / {data['mode']} / {data['samples']} eligible commits"]
    if data["paths"]:
        lines.append("Changed  " + ", ".join(repr(p) for p in data["paths"]))
    if data["unseen"]:
        lines.append("No evidence yet  " + ", ".join(repr(p) for p in data["unseen"]))
    for i, row in enumerate(data["suggestions"], 1):
        joint, total = row["joint"], row["anchor_count"]
        lines += [
            "",
            f"{i}. {repr(row['path'])}  (+{row['score'] * 100:.1f} pp)",
            f"   With {repr(row['anchor'])} in {joint}/{total} edits."
            f" Background {row['peer_count']}/{row['samples']}.",
            "   Together: " + ", ".join(oid[:12] for oid in row["together"]),
            "   Anchor only: "
            + (", ".join(oid[:12] for oid in row["apart"]) or "none"),
        ]
    if data["mode"] != "replay" and not data["suggestions"]:
        lines.append("No suggestions cleared the evidence threshold.")
    stats = data["replay"]
    if stats["trials"]:
        lines += [
            "",
            f"Replay / top {stats['k']} / {stats['trials']} held-out files",
            f"Recovered {stats['hits']} vs {stats['frequent_hits']} by frequency."
            f" Made a suggestion in {stats['offered']} trials.",
        ]
    elif data["mode"] == "replay":
        lines.append("No qualifying multi-file edits in the evaluation window.")
    return "\n".join(lines)
