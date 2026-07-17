<!-- TRELLIS:START -->
# Trellis Instructions

These instructions are for AI assistants working in this project.

This project is managed by Trellis. The working knowledge you need lives under `.trellis/`:

- `.trellis/workflow.md` — development phases, when to create tasks, skill routing
- `.trellis/spec/` — package- and layer-scoped coding guidelines (read before writing code in a given layer)
- `.trellis/workspace/` — per-developer journals and session traces
- `.trellis/tasks/` — active and archived tasks (PRDs, research, jsonl context)

If a Trellis command is available on your platform (e.g. `/trellis:finish-work`, `/trellis:continue`), prefer it over manual steps. Not every platform exposes every command.

If you're using Codex or another agent-capable tool, additional project-scoped helpers may live in:
- `.agents/skills/` — reusable Trellis skills
- `.codex/agents/` — optional custom subagents

Managed by Trellis. Edits outside this block are preserved; edits inside may be overwritten by a future `trellis update`.

<!-- TRELLIS:END -->

---

<!-- SP_FLOW:START -->
# sp flow (Superpowers flow)

When the **task**, **PR**, or **user** mentions **"sp flow"**, **"use Superpowers flow"**, or **"follow Superpowers"**:

1. **Read** `@/.trellis/spec/guides/superpowers-trellis-integration.md` (detailed rules and mandatory compliance are in that file).
2. **Strictly follow** the mandatory `sp flow` workflow in that guide; do not skip steps or substitute a written summary for the actual dialogue.
<!-- SP_FLOW:END -->

<!-- CUSTOM_GUIDE:START -->
# Custom guide (Trellis workflow)

For this repository: **read** `@/.trellis/spec/guides/custom-guide.md` **immediately** — **mandatory**; read the file itself, do not substitute a paraphrase.
<!-- CUSTOM_GUIDE:END -->
