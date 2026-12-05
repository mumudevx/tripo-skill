# Install

Done once per machine. The skill writes nothing here on its own.

1. Link the skill:
   `ln -s <path to this repo> ~/.claude/skills/tripo-game-assets`
2. Seed the general lessons (user-private, gitignored): copy `lessons/general.example.md` to `lessons/general.md`, then add the K16 seed lesson in the block format of `references/lessons-system.md` (`cli: any`, `model: any`, `source: user (K16)`).
3. Browser: the chrome-live MCP server and its skill (`~/.claude/skills/chrome-live/SKILL.md`) must be installed. Sign in to `https://studio.tripo3d.ai` in that browser once; the skill stops and asks when it finds the page signed out.
4. Check: in a session, ask "Tripo kredim ne kadar?". The skill opens its own Studio tab, runs `scripts/studio/state.js` and reports the balance without clicking anything.

Upgrading from the tripo-cli version: the credit-lock hook (`scripts/hooks/tripo_guard.py`) is gone. Remove its entry from the `PreToolUse` group in `~/.claude/settings.json` if it is still there (it exits 0 when the file is missing, so it is harmless but useless). Old profiles still load; re-run `profile.py init <project> --answers '<json>' --force` to get the new `pinned` values and the `credits` section (default `per_step`).
