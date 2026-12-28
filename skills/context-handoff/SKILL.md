---
name: context-handoff
description: >-
  Create a short, Git-verified handoff brief when switching threads, changing AI
  coding agents, pausing work, or preventing context rot and token waste in long
  sessions. Use whenever the user asks for a handoff, session checkpoint, thread
  reset, or summary to continue work in a fresh chat.
---

# Context Handoff (Git-Verified)

Produce a compact, factual handoff brief so a fresh session or another AI agent can continue immediately without re-reading the entire conversation or guessing repository state.

## When to use

- Switching from one agent/model to another (e.g., planner/architect to implementer or reviewer).
- Starting a **fresh thread** when a conversation gets long (>20–30 steps) or changes subtask, to avoid context rot and prompt-cache bloat.
- Pausing in-progress work to resume later with zero ambiguity.

## Step 1 — Capture real repository state (never from memory)

Run the bundled read-only snapshot script from the repository root:

```bash
python3 scripts/git_snapshot.py
```

If Python is unavailable, run:

```bash
git branch --show-current && git rev-parse --short HEAD && git status -sb && git diff --stat
```

Always distinguish between **already committed work** (branch + `HEAD` SHA) and **uncommitted local changes**.

## Step 2 — Write the handoff using the minimal template

Fill [templates/handoff-template.md](templates/handoff-template.md) with concrete facts only (keep the entire handoff under ~30 lines unless multiple subsystems are touched):

1. **Goal:** What problem is being solved (1–2 lines).
2. **Verified Git state:** Branch, `HEAD`, committed vs. uncommitted files.
3. **Done & verified:** Modified files and exact commands/tests that were actually executed and passed (never claim unverified tests passed).
4. **Active constraints & decisions:** Architectural boundaries, scope limits, or user preferences the next agent must preserve.
5. **Next exact step & acceptance criteria:** The immediate next action and how to verify completion.
6. **Suggested effort/model profile:** `fast/mechanical` | `standard implementation` | `complex debugging` | `UI/visual`.

## Guardrails

- **Zero secrets:** Never include API keys, tokens, passwords, `.env` values, or private URLs.
- **No unrequested Git mutations:** Do not switch branches, commit, or push during a handoff unless explicitly asked.
- **Relative paths only:** Use repository-relative file paths and verified command outputs rather than narrative recaps.
