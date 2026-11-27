# Contributing

The most useful contribution is a report on a verdict you think is wrong.

## Report a problem

- A wrong verdict: use the [wrong verdict form](https://github.com/0xCydral/namecheck/issues/new?template=wrong-verdict.yml). Attach the `--json` entry for the name.
- A crash or an error: use the [bug report form](https://github.com/0xCydral/namecheck/issues/new?template=bug-report.yml).

Check the [troubleshooting section](README.md#troubleshooting-and-faq) first. Rate limits and refused lookups are common and show up in the `unverified` list.

## Change the code

1. Keep a pull request to one change.
2. Add or update a test in `test_namecheck.py`. A change to a rule in `nclib/verdict.py` needs a test that shows the verdict it moves.
3. Run `./verify.sh --offline` and expect `RESULT pass`. It needs no network.
4. Tests do not use the network. Put recorded responses in `fixtures/`, and rebuild them with `python3 fixtures/build_fixtures.py`.
5. Use [Conventional Commits](https://www.conventionalcommits.org/), for example `fix: read a blocked page as blocked`.

namecheck has no language model by design. Rules stay fixed and listed, so each verdict can be traced to its evidence.

## Set up

```bash
python3 -m venv .venv
. .venv/bin/activate
python3 -m pip install .
./verify.sh --offline
```

The layout of `nclib/` is described in the [README](README.md#repository-layout).
