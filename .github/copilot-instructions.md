# Copilot instructions

[`AGENTS.md`](../AGENTS.md) is the canonical source of rules for quant-research; read it first. This
file is a thin adapter and never overrides it.

- Area rules: `.github/instructions/*.instructions.md` (applied by path).
- Skills: `.agents/skills/*/SKILL.md`.
- Prompt files: `.github/prompts/*.prompt.md` (`/spec`, `/plan`, …).
- Model workflow: grill the user first (`grilling` skill), then a planning sub-agent on Astra
  (latest) plans the task and an implementation sub-agent on Sol (latest) implements it; then
  commit the task. Details in `AGENTS.md` (Working rules).
