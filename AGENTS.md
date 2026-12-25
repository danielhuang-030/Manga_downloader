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

Only when the **task**, **PR**, or **user** explicitly asks to **use or follow sp flow** (for example **"use sp flow"**, **"use Superpowers flow"**, or **"follow Superpowers"**):

1. Mere discussion, maintenance, or mention of `sp-flow` does **not** activate it; keep the existing personal → team → global workflow resolution unchanged.
2. If there is no active task, first obtain Trellis task-creation consent; after consent create it with `task.py create ... --workflow sp-flow`.
3. If the active task is still `planning`, run `task.py workflow sp-flow`; if it is already `in_progress`, do not switch mid-task—create a separate task and start from planning.
4. After pinning, query phase context again, read `@/.trellis/spec/guides/superpowers-trellis-integration.md`, and strictly follow the resolved `sp-flow` variant. Do not set project, team, or personal defaults.
5. If the user explicitly selects another working directory, resolve the active task in that target directory. Treat a conflicting workflow-state injected from the original working directory as stale. Do not create a duplicate task from the original `no_task` breadcrumb.
<!-- SP_FLOW:END -->

<!-- CUSTOM_GUIDE:START -->
# Custom guide (Trellis workflow)

For this repository: **read** `@/.trellis/spec/guides/custom-guide.md` **immediately** — **mandatory**; read the file itself, do not substitute a paraphrase.
<!-- CUSTOM_GUIDE:END -->

<!-- HELPER_PLUGINS:START -->
## Helper 共用擴充

開始處理 Trellis 任務時，讀取 `.trellis/spec/guides/plugins/index.md`，再依使用條件載入相關指引。
<!-- HELPER_PLUGINS:END -->
