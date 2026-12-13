# Contributing

Start with an issue describing the behavior you want to change. Bug fixes and reproducible research improvements are welcome.

## Development

Use Python 3.12 and an editable checkout:

```sh
python -m venv .venv
# Activate .venv using your shell, then:
python -m pip install -e .
python -m unittest discover -s tests -v
python -m unittest discover -s ui_checks -v
```

These suites use test fixtures and fake broker clients; they require no account credentials. Keep `.env`, local databases, broker snapshots, logs, and third-party datasets out of commits.

## Research changes

Declare a hypothesis and evaluation rules before inspecting new outcomes. Preserve rejected experiments. Keep historical research, exploratory forward trials, and validated performance claims distinct. Specify when each observation became available, model execution delay and costs, and report missing coverage.

## Execution changes

Preserve the hard-coded paper endpoint, explicit arming, order idempotency, quantity accounting, and reconciliation checks. Add a regression that demonstrates a concrete failure when changing these behaviors. Never introduce a live-money execution path as part of an unrelated change.

Open a focused pull request with the problem, resulting behavior, and verification evidence. Use synthetic fixtures for public examples.
