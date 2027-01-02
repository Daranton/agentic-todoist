---
name: triage
description: List all tasks and help prioritize or clean up interactively. Use when the user wants to review, clean up, or prioritize their task list.
disable-model-invocation: true
---

Help the user triage their task list.

Steps:
1. Fetch all tasks using mcp__todoist__list_tasks
2. Display them grouped by a quick assessment, using each task's `priority` and `due_date` where set:
   - **Do now** — high priority, overdue or due within a few days, or blocked on you
   - **Do later** — important but not urgent
   - **Maybe/unclear** — vague or possibly outdated
3. For each "maybe/unclear" task, briefly ask if it should be kept, deleted, or reworded
4. Act on the user's responses:
   - **change only what the user asked for**. If you think a task needs a priority, a due date or any other edit they didn't mention, suggest it and wait for a yes before saving it
   - reword, reprioritise or reschedule with mcp__todoist__update_task (priority is high, medium or low; due_date is YYYY-MM-DD)
   - mark finished tasks done with mcp__todoist__complete_task
   - **before deleting anything**, list the exact tasks (ID and title) you are about to delete and wait for the user to confirm. Delete only those, with mcp__todoist__delete_task. Never delete a task the user didn't confirm.
5. End with a clean summary of what remains

Be direct. Don't pad responses. If the list is empty, say so.
