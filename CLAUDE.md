@AGENTS.md

## Claude Code

- `AGENTS.md` (imported above) is the canonical source of rules; this file only adds
  Claude-specific notes and never overrides it.
- Skills are in `.claude/skills`, which points to `.agents/skills`.
- Project commands are in `.claude/commands` (`/spec`, `/plan`, …).
- Model workflow: grill the user first (`grilling` skill, or the user's `/grill-me`), then a
  planning sub-agent on Opus (latest) plans the task and an implementation sub-agent on Sonnet
  (latest) implements it; then commit the task. Details in `AGENTS.md` (Working rules).
