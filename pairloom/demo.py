"""A fictional transit project. Nothing is collected from a working tree."""

from __future__ import annotations

from .git import Change, Commit

SEEDS = ("src/fares.py", "src/routes.py")


def sample() -> list[Commit]:
    a, b = SEEDS
    ta, tb = "tests/test_fares.py", "tests/test_routes.py"
    zones, spec = "fixtures/zones.json", "docs/tickets.md"
    other = ("web/map.css", "tools/build.py", "web/icons.svg", "README.md")
    rows: list[tuple[str, ...]] = []
    for i in range(6):
        rows.extend(
            [
                (a, ta, zones, spec),
                (other[i % 4],),
                (b, tb),
                (a, ta, zones) if i != 2 else (a,),
                ("src/clock.py", "tests/test_clock.py"),
                (other[(i + 1) % 4],),
                (a, ta, spec) if i % 2 == 0 else (a, ta),
                (other[0], other[2]),
                (b, tb) if i % 3 else (b,),
                ("docs/guide.md", other[1]) if i in (1, 4) else ("docs/guide.md",),
                (other[3], "docs/guide.md") if i == 5 else (other[3],),
                (zones,) if i % 2 else (spec,),
            ]
        )
    return [
        Commit(f"sample-{n:02d}", tuple(Change("M", path) for path in paths))
        for n, paths in enumerate(rows, 1)
    ]
