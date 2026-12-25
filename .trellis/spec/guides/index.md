# Thinking Guides

> **Purpose**: Expand your thinking to catch things you might not have considered.

---

## Why Thinking Guides?

**Most bugs and tech debt come from "didn't think of that"**, not from lack of skill:

- Didn't think about what happens at layer boundaries → cross-layer bugs
- Didn't think about code patterns repeating → duplicated code everywhere
- Didn't think about edge cases → runtime errors
- Didn't think about future maintainers → unreadable code

These guides help you **ask the right questions before coding**.

---

## Available Guides

| Guide | Purpose | When to Use |
|-------|---------|-------------|
| [Code Reuse Thinking Guide](./code-reuse-thinking-guide.md) | Identify patterns and reduce duplication | When you notice repeated patterns |
| [Cross-Layer Thinking Guide](./cross-layer-thinking-guide.md) | Think through data flow across layers | Features spanning multiple layers |
| [Cross-Platform Thinking Guide](./cross-platform-thinking-guide.md) | Catch platform-specific assumptions | Scripts, paths, commands |
| [Superpowers–Trellis Integration](./superpowers-trellis-integration.md) | Detailed rules and tool guidance for opt-in sp flow | After reading the sp flow workflow entrypoint |
| [Custom Guide](./custom-guide.md) | Project-specific notes, conventions, and custom skill references | When working on project-specific patterns not covered by other guides |
| [sp flow](../../workflows/sp-flow.md) | Selected sp flow workflow and gate order | When the active task pins `task.json.workflow` to `sp-flow` |
---

## Quick Reference: Thinking Triggers

### When to Think About Cross-Layer Issues

- [ ] Feature touches 3+ layers (API, Service, Component, Database)
- [ ] Data format changes between layers
- [ ] Multiple consumers need the same data
- [ ] You're not sure where to put some logic

→ Read [Cross-Layer Thinking Guide](./cross-layer-thinking-guide.md)

### When to Think About Code Reuse

- [ ] You're writing similar code to something that exists
- [ ] You see the same pattern repeated 3+ times
- [ ] You're adding a new field to multiple places
- [ ] **You're modifying any constant or config**
- [ ] **You're creating a new utility/helper function** ← Search first!

→ Read [Code Reuse Thinking Guide](./code-reuse-thinking-guide.md)

### When to Think About Cross-Platform Issues

- [ ] Writing scripts that users will run directly
- [ ] Adding usage examples or help text
- [ ] Working with file paths or commands
- [ ] **Migrating from shell scripts to Python**

→ Read [Cross-Platform Thinking Guide](./cross-platform-thinking-guide.md)

---

### When to Use Superpowers + Trellis

- [ ] You are already following [sp flow](../../workflows/sp-flow.md) and need detailed gate rules, Superpowers skill mapping, or failure conditions.

→ Read [Superpowers–Trellis Integration](./superpowers-trellis-integration.md)

### When to Use Custom Guide

- [ ] **After Trellis start** (start skill Step 3; slash command trellis-start): read [Custom Guide](./custom-guide.md) and [AGENTS.md](../../../AGENTS.md) automatically as part of session initialization—before other project-specific work
## Pre-Modification Rule (CRITICAL)

> **Before changing ANY value, ALWAYS search first!**

```bash
# Search for the value you're about to change
grep -r "value_to_change" .
```

This single habit prevents most "forgot to update X" bugs.

---

## How to Use This Directory

1. **Before coding**: Skim the relevant thinking guide
2. **During coding**: If something feels repetitive or complex, check the guides
3. **After bugs**: Add new insights to the relevant guide (learn from mistakes)

---

## Contributing

Found a new "didn't think of that" moment? Add it to the relevant guide.

---

**Core Principle**: 30 minutes of thinking saves 3 hours of debugging.

<!-- HELPER_PLUGINS:START -->
## Helper 共用擴充

處理 Trellis 任務時，先閱讀 [Helper 擴充索引](./plugins/index.md)，再依使用條件載入相關指引。
<!-- HELPER_PLUGINS:END -->
