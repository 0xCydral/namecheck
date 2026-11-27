## Summary

<!-- The smallest view that shows the change: a short paragraph, plus pseudocode, a call tree or a `diff` if it helps. -->

## Evidence

<!-- A before and an after. For a rule or check change: the failing test, then the passing one. Paste `./verify.sh --offline` and its RESULT line. -->

## Merge Danger

- **Door**: one-way or two-way? One-way means a revert needs more than a plain revert, for example a changed report format that other tools read.
- **Blast radius**: what breaks if this is wrong, and who sees it? For example, a verdict that flips for names that were `CLEAR`.
