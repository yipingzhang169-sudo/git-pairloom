# Contributing to Git Pairloom

Thanks for your interest. Pairloom is a small, dependency-free Python CLI;
contributions that keep it that way are the most welcome.

## Run the tests

```sh
python -m unittest discover -s tests -v
```

Python 3.10+ and Git 2.35+ are enough. There are no third-party runtime
dependencies, and please do not add any without discussing it first in an
issue.

## Before you open a pull request

- Add or update a test for any behavior change. The test suite exercises
  real repositories, packaging, and the demo, on Linux and Windows in CI.
- Keep the tool offline: no network calls, no telemetry, no uploading of
  repository contents.
- Keep output deterministic and script-friendly: `--json` output must stay
  parseable, and exit codes are part of the interface.
- If you change scoring or replay behavior, update `METHOD.md` in the same
  pull request so the documented method matches the code.

## Reporting bugs

Include your OS, Python and Git versions, the exact command you ran, and
what you expected versus what happened. If you can, reproduce it in a
small public repository or with `pairloom demo` so maintainers can see the
same result. Never paste private repository contents into an issue.
