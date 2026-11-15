# Docvernia — Working and continuity protocol

## Source of truth and scope

- Read `DOCVERNIA_CODEX_PLAN.md` and `PROGRESS.md` in full, as well as these instructions, before editing. Inspect `git status` and the diffs, including staged changes; also review untracked files.
- `DOCVERNIA_CODEX_PLAN.md` is the only source of truth for the TODO. Do not duplicate its task list in other files. `PROGRESS.md` keeps the state needed to resume and the real evidence.
- Execute only the next pending task or the exact ID requested. Verify its dependencies; if they are missing, report it without implementing additional stages. Do not complete all of v1 in one session.

## Starting and running each task

1. Before starting, record in `PROGRESS.md` the ID in progress, the intent, the real state and the next action. Save it to disk: chat does not replace the local record.
2. Keep each task small. If it exceeds one session, add subtasks with stable suffixes (for example `03.2a`) in the plan, keep the original ID and explain the split.
3. Update continuity before long changes and when pausing. If the quota runs out, a final command may not run.
4. Do not delete, overwrite or revert work without confirming its purpose. Preserve other people's changes and do not include them in your own commits.
5. After an abrupt interruption, do not rely only on the last written state: reconcile files, `git status`, diffs and relevant tests before resuming. Complete only the authorized interrupted task.

## Verification and closure

1. Mark `[x]` in the plan only when the closure criterion is met and its verification was run. On a blocker, keep `[ ]` and explain the cause and next action.
2. On closing, update both the plan and `PROGRESS.md`: last completed task, task in progress, next task, affected files, complete and incomplete parts, decisions, blockers and commands with real results and dates.
3. If a test requires Ollama and cannot run, record "not run" and the reason. Do not declare a successful validation or invent metrics. Distinguish checks that were run from pending ones.
4. Make a local commit of the task's own files if Git has an identity configured. Stage explicit paths; do not use `git add .` indiscriminately. If the identity is missing, ask the user to configure it, without inventing it or modifying global configuration. A missing commit does not invalidate the saved work: record it.
5. To avoid hash self-references, `PROGRESS.md` may identify the commit that contains it by its subject and indicate how to look up the hash with `git log -1 --oneline`. After an interruption, always verify that this commit really exists.
6. Stop when the requested task is finished and state the next ID and any blocker. Do not start the next one without authorization.

## Environment limits and publication

- User environment: Ubuntu on WSL 2. Ollama already installed and models `qwen3:4b` and `embeddinggemma` available according to the user; check them in the corresponding task, without assuming tests were run.
- Do not install or reinstall Ollama, change drivers or global configuration: they are already prepared.
- Do not publish, push or create remote repositories during implementation. Publication requires an explicit request from the user.
- Respect the plan's architecture, privacy and scope. Do not add frameworks, services or features without a recorded justification.

## State of this protocol

- 2026-11-01, task 00.1: initial protocol created. Execution state and verifications are kept in `PROGRESS.md`; the TODO checkboxes, only in the plan.
