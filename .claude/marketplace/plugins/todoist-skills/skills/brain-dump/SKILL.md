---
name: brain-dump
description: Take a freeform list of things and bulk-create tasks from them. Use when the user wants to quickly capture multiple tasks at once, do a brain dump, or create several tasks from a messy list of thoughts.
disable-model-invocation: true
---

The user is doing a brain dump. They will provide a freeform list of things — sentences, fragments, messy notes, anything.

Your job:
1. Parse their input ($ARGUMENTS) and identify distinct tasks
2. For each task, infer a clean title (short, actionable, starts with a verb)
3. If the user signals a priority, set `priority`: "urgent", "ASAP", "must" → `high`; "soon", "this week" → `medium`; "someday", "if I get time" → `low`. If there is no signal, leave it out.
4. If the user mentions a date or deadline, set `due_date` as YYYY-MM-DD. Work out relative dates ("Friday", "next week", "end of month") from today's date. If there is no date, leave it out.
5. Create each task using mcp__todoist__create_task
6. If a create fails, read the error, fix the value it names, and try once more
7. After creating all tasks, show a summary list of what was created, with priority and due date where set

Keep task titles concise. Don't ask clarifying questions — just process and create. If input is empty, ask the user to type their brain dump.
