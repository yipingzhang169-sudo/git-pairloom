# Git Pairloom

**Which file might you have missed?** Review a staged change against your own Git history. Inspect examples where two files changed together, see exceptions, then test the ranking on earlier commits.

[Try the interactive sample](https://yipingzhang169-sudo.github.io/git-pairloom/) · [简体中文](README.zh-CN.md) · [Scoring and replay](METHOD.md)

[![Pairloom review of a fictional transit app, showing 17 co-edits in 18 fare changes](assets/review.svg)](https://yipingzhang169-sudo.github.io/git-pairloom/)

## Run in a minute

Python 3.10+ and Git 2.35+ are sufficient for a local checkout. The demo runs without Git. There are no third-party runtime packages.

```sh
git clone https://github.com/yipingzhang169-sudo/git-pairloom.git
cd git-pairloom
python -m pairloom demo --html sample.html
```

Open `sample.html` and select `fixtures/zones.json`. Drag the history cursor. The first row marks the input file, the second its suggested companion. Both rows use the same commit order.

To use the command in other projects, install from this checkout in a virtual environment with `python -m pip install .`. This installs both `pairloom` and `git pairloom`.

```sh
git pairloom review                         # staged changes
pairloom review --working                   # tracked changes vs HEAD
pairloom review src/fares.py --top 3        # what if I edit this path?
pairloom review --repo ../app --json
pairloom replay --repo ../app --last 80 --top 3 --html check.html
```

Explicit paths start at the repository root. Run from the project you want to review or pass `--repo`. The default review reads the index, so stage a change first. Untracked files are outside the model.

Both staged and `--working` reviews stop on unresolved merges. Resolve each conflict and mark it with `git add` or `git rm` before retrying.

## Why believe a suggestion?

In the fictional transit example, a test changed alongside the fare engine **17 of 18** times. Across all eligible commits, that test changed **17 of 72** times. A conservative estimate of the first rate minus the second gives a **+59.5 percentage point** score. The report also shows `sample-28`, an edit that broke the pattern.

- **Review** shows each candidate once, with the strongest input, supporting commit IDs and counterexamples. Use `git show <id>` on a real repository to judge the context.
- **Replay** hides one modified path at a time, trains only on earlier first-parent history and compares top-k recovery with recommending the most frequently edited paths. Abstentions stay in the denominator.
- **Silence is valid.** The defaults require three co-edits, a positive score, and at most 18 changed paths per eligible commit. Initial snapshots, empty commits and larger sweeps contribute no votes. Renames still update file identities.

| Option | Default | Effect |
| --- | ---: | --- |
| `--window` | 500 | Maximum first-parent commits read, including excluded ones |
| `--min-joint` | 3 | Minimum co-edits per pair |
| `--max-files` | 18 | Ignore wider commits when learning |
| `--top` | 5 | Candidates per review or replay trial |
| `replay --last` | 60 | Evaluate only the tail of the history window |

Review and replay results are advisory. Shared team habits, squash merges, generated artifacts and small histories can distort results. A successful command exits with 0, including when nothing qualifies. Invalid input and read/write errors exit with 2.

## Local data

The CLI requests paths, status codes and commit identifiers from local Git. It does not send reports to a service or modify the index. Use a trusted, complete local clone. Git's rename detection can examine local file contents. HTML and JSON can contain private paths and commit IDs. Review the output before sharing it. The published report is generated solely from [invented data](pairloom/demo.py).

## Development

```sh
python -m unittest discover -s tests -v
python -m pairloom demo --html docs/index.html --force
```

The suite exercises real disposable Git repositories and checks that the published example matches the CLI. [MIT license](LICENSE).
