# Skills

Each folder is one skill. A skill is:

- **`SKILL.md`** (required) — YAML frontmatter with `name`, `description`, and
  regex `triggers`, followed by markdown instructions. Only the frontmatter is
  loaded at startup; the body loads when the skill fires.
- **`handler.py`** (optional) — `def run(args: str, ctx: SkillContext) -> str`.
  Without a handler, the SKILL.md body is handed to the brain as instructions —
  pure-prompt skills need zero code.

The `ctx` object gives handlers the vault, the wikilink graph, the report
writer, `ctx.speak()` for mid-task speech, and `ctx.brain(prompt)` when the
Claude API is available.

Trigger regexes may capture a named group `(?P<args>...)` to pass just the
payload to the handler; otherwise the full utterance is passed.

To add a skill: copy a folder, edit the frontmatter, restart Jarvis (or hit
"Reload skills" in the V.A.U.L.T. dashboard).
