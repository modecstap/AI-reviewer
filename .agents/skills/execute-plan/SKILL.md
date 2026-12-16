---
name: execute-plan
description: Execute a plan's tasks one by one with commit and review between each.
disable-model-invocation: true
type: flow
license: MIT
metadata:
  version: "0.1"
---

# Execute a plan

Parent orchestrates only — never implements, never reviews. One task at a time.

Needs `execute-plan-tasks` on subagents; missing → stop.

Invocation: `/execute-plan <plan-path> [model]`

Model: composer 2.5 unless the invocation names another; every spawn this run uses it. Runtime cannot pin a model → spawn anyway and state the intended one.

## Start

Missing or ambiguous plan path → ask. Read `## Tasks`; several sections → ask which. None → stop (handoff `/split-plan-tasks` when available).

Unrelated dirty paths → ask before the first spawn. Never stage them.

Done when plan path, task section, model, and tree state are stated.

## Per task

Next unticked task in order whose dependencies are ticked. None left → plan is done. A blocked task stops the loop.

Do not spawn the next execute until this task's review has finished — and any accepted fixes are committed.

### Execute

Spawn one subagent: `/execute-plan-tasks <plan-path> <task-id>` at the run's model. Ignore its next-task launch commands.

Blocked, failed verification, or empty diff → do not commit, do not review, stop. Leave checkboxes as the subagent left them.

Done when the task is ticked, or a blocker is reported.

### Commit

Commit only the subagent's paths (code, plan ticks, decisions log). Subject: the task's *Commit* line, else the project's commit style (`.agents/docs/commits.md` when present). Never empty-commit, never push, never open a PR.

Done when `HEAD` is that commit and no task paths remain unstaged.

### Review

Spawn one **new** subagent at the run's model. Brief:

- changeset: the task commit (`git show HEAD`; range `HEAD~1..HEAD` when `HEAD~1` exists)
- intent: this task's steps, *Done when*, *Satisfies*; plan conventions and overrides
- later: still-unticked tasks — do not flag work they cover
- mandate: correctness, regressions, contradictions with surrounding code and project docs
- write nothing (not the plan, not the tree); return a numbered fix list (path, problem, change) or empty

Empty → tell the user review was clean; next task.

Non-empty → show the list and wait. Apply nothing until the user answers.

Done when the list is empty and the next task is named, or the user has answered.

### Fixes

Resume **that same** review subagent with the user's accept/reject/amend per item. Cannot resume → spawn one carrying the list, the decisions, and `HEAD`; it applies only accepted items, not the plan, no extra scope.

Nothing accepted → next task, no second commit.

Else it applies only accepted items and reports touched files. Then commit those paths (project commit style; subject is the review fixes). No second review unless the user asks.

Done when accepted fixes are committed or none were accepted, and the next task (or plan-complete) is named.
