"""Command-line entry points for pairloom and git pairloom."""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

from . import __version__, demo, git, output
from .model import learn


def _between(lo: int, hi: int):
    def number(value: str) -> int:
        n = int(value)
        if lo <= n <= hi:
            return n
        raise argparse.ArgumentTypeError(f"choose a value between {lo} and {hi}")

    return number


def parser() -> argparse.ArgumentParser:
    top = argparse.ArgumentParser(
        prog="pairloom", description="Find change companions in local Git history."
    )
    top.add_argument("--version", action="version", version=__version__)
    subs = top.add_subparsers(dest="command", required=True)
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument(
        "--top", type=_between(1, 30), default=5, help="maximum results (default 5)"
    )
    common.add_argument(
        "--min-joint",
        type=_between(1, 5000),
        default=3,
        help="minimum co-edits (default 3)",
    )
    common.add_argument(
        "--max-files",
        type=_between(2, 60),
        default=18,
        help="skip larger commits (default 18)",
    )
    common.add_argument("--json", action="store_true", help="emit JSON on stdout")
    common.add_argument(
        "--html", type=Path, metavar="FILE", help="also write a standalone HTML report"
    )
    common.add_argument(
        "--force", action="store_true", help="allow replacing an existing report"
    )
    repo = argparse.ArgumentParser(add_help=False, parents=[common])
    repo.add_argument(
        "--repo", type=Path, default=Path.cwd(), help="local checkout (default: here)"
    )
    repo.add_argument(
        "--window",
        type=_between(1, 5000),
        default=500,
        help="first-parent commits to read",
    )
    rev = subs.add_parser(
        "review", parents=[repo], help="review staged changes or explicit paths"
    )
    rev.add_argument(
        "paths", nargs="*", help="repository-relative paths, overriding the index"
    )
    rev.add_argument(
        "--working",
        action="store_true",
        help="compare tracked files to HEAD, including staged edits",
    )
    replay = subs.add_parser(
        "replay", parents=[repo], help="hide files and test suggestions on past edits"
    )
    replay.add_argument(
        "--last",
        type=_between(1, 500),
        default=60,
        help="evaluate this many recent commits",
    )
    subs.add_parser(
        "demo", parents=[common], help="try a synthetic transit project without Git"
    )
    return top


def run(args: argparse.Namespace) -> dict:
    mode = args.command
    paths: set[str] = set()
    holdout = 0
    if mode == "demo":
        commits, paths, holdout = demo.sample(), set(demo.SEEDS), 36
    else:
        commits = git.history(args.repo, args.window)
        if mode == "replay":
            holdout = args.last
        elif args.paths:
            if args.working:
                raise ValueError("Choose explicit paths or --working.")
            mode = "paths"
            paths = {p.replace(os.sep, "/").removeprefix("./") for p in args.paths}
        else:
            mode = "working" if args.working else "staged"
            changes = git.pending(args.repo, args.working)
            paths = {c.before for c in changes}
            if not paths:
                detail = "tracked changes" if args.working else "staged changes"
                raise ValueError(
                    f"No {detail}. Pass repository-relative file paths to try a review."
                )
    model, check = learn(
        commits,
        min_joint=args.min_joint,
        max_files=args.max_files,
        k=args.top,
        holdout=holdout,
    )
    return output.report(model, paths, check, mode)


def main(argv: list[str] | None = None) -> int:
    args = parser().parse_args(argv)
    try:
        data = run(args)
        if args.html:
            if args.html.suffix.lower() not in {".html", ".htm"}:
                raise ValueError("Use an .html or .htm report filename.")
            page = output.html(data)
            with args.html.open(
                "w" if args.force else "x", encoding="utf-8", newline="\n"
            ) as stream:
                stream.write(page)
        print(
            json.dumps(data, ensure_ascii=True, indent=2)
            if args.json
            else output.text(data)
        )
    except FileExistsError:
        print(
            "pairloom: report already exists. Choose a new filename or pass --force.",
            file=sys.stderr,
        )
        return 2
    except (git.GitError, ValueError, OSError) as exc:
        print(f"pairloom: {ascii(str(exc))}", file=sys.stderr)
        return 2
    return 0
