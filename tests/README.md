# Tests

Run the whole suite from the repo root (about 4 minutes; Blender and Godot tests skip when the binary is missing):

```
python3 -m unittest
```

## Tripo Studio in tests

Nothing in the suite opens a browser or spends credits. `tests/test_studio_plan.py` checks the planner's rules and
the price table; the chrome-live helpers in `scripts/studio/` are checked by hand against the live page
(`references/studio-ui.md` section 9), because Studio's markup changes without notice.

## Other binaries

- `BLENDER` (default `/opt/homebrew/bin/blender`) and `GODOT` (default the macOS app bundle) pick the binaries; tests
  that need a missing one skip.
- Fixtures are read-only paths in `tests/fixtures.json`; a test whose fixture is missing on this machine skips.

The end-to-end behaviour check (an agent run, 0 credits) is in `tests/e2e/README.md`.
