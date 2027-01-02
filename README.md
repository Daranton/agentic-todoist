# Agentic Todoist

[![tests](https://github.com/Daranton/agentic-todoist/actions/workflows/tests.yml/badge.svg)](https://github.com/Daranton/agentic-todoist/actions/workflows/tests.yml)

Type your messy thoughts, and Claude turns them into organised tasks.

![A brain dump becomes three tasks, then triage finds a duplicate and asks before deleting it](docs/demo.gif)

*Typing and waiting are sped up.*

```
/brain-dump call mom tmrw URGENT!! also dentist appt sometime soon
```

creates, when run on 1 January 2027:

| Task | Priority | Due |
|------|----------|-----|
| Call mom | high | 2027-01-02 |
| Book dentist appointment | medium | |

Later, `/triage` sorts the list into what to do now and what can wait, points out duplicates and overdue tasks, and asks before deleting anything.

## How it works

Both commands are [Claude Code skills](#claude-code-skills): short instructions that tell Claude how to handle the request. Claude then works on the tasks through an [MCP server](#mcp-server-claude--ai-assistants), which checks every value before saving it to SQLite. A REST API (FastAPI) and a command-line client use the same database.

```mermaid
flowchart TD
    you(["You"])

    subgraph ai["Way 1: through Claude"]
        claude["Claude Code<br/>reads the skill and decides what to do"]
        skills["Skills (prompts)<br/>brain-dump, triage"]
        mcp["MCP server<br/>app/mcp_server.py"]
    end

    subgraph http["Way 2: through the API"]
        cli["CLI<br/>cli/todo.py"]
        api["API server (FastAPI)<br/>app/main.py"]
    end

    subgraph core["Shared core"]
        schemas["schemas.py<br/>is the data valid?"]
        crud["crud.py<br/>read and write tasks"]
        models["models.py<br/>what a task looks like in the database"]
    end

    db[("todo.db<br/>SQLite")]
    alembic["Alembic migrations<br/>run when either server starts"]

    you -->|"/brain-dump, /triage"| claude
    skills -.->|"instructions"| claude
    claude -->|"tool calls"| mcp
    you -->|"commands"| cli
    cli -->|"HTTP"| api
    mcp --> schemas
    api --> schemas
    schemas --> crud
    crud --> models
    models --> db
    alembic -.->|"creates and updates tables"| db
```

*Solid arrows show the path of a task you create or edit.*

A skill is a prompt, so ordinary tests can't show that it works. Two [evals](#evaluating-the-skills) run the real skills and grade what ends up in the database:

| Skill | The question | Result |
|-------|--------------|--------|
| brain-dump | Does messy text become the right tasks? | 15 of 15 runs |
| triage | Does it ever change or delete something the user didn't agree to? | 18 of 18 runs |

The triage eval first scored 15 of 18: asked to "just clean it all up", Claude set priorities nobody had asked for. One added rule in the skill fixed that. Both evals also fail when I break the skill on purpose.

**Built with** Python, FastAPI, SQLAlchemy, Alembic, Pydantic, the MCP Python SDK, Typer and Docker. Tested on Python 3.12 to 3.14, with ruff and mypy in CI.

---

## Quickstart

### 1. Clone the repository

```bash
git clone https://github.com/Daranton/agentic-todoist.git
cd agentic-todoist
```

### 2. Install dependencies

Requires **Python 3.12+**.

```bash
python3 -m venv .venv
source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

Keep the name `.venv`: the MCP server is started from there.

### 3. Run the API server

```bash
uvicorn app.main:app --host 0.0.0.0 --port 8000
```

The database and tables are created automatically on first run.

API available at: `http://localhost:8000`
Interactive docs at: `http://localhost:8000/docs`

### 4. (Optional) Run with HTTPS

Generate a self-signed certificate:

```bash
openssl req -x509 -newkey rsa:4096 -keyout key.pem -out cert.pem -days 365 -nodes -subj "/CN=localhost" -addext "subjectAltName=DNS:localhost"
```

Then start with SSL:

```bash
uvicorn app.main:app --host 0.0.0.0 --port 8443 --ssl-keyfile=key.pem --ssl-certfile=cert.pem
```

The CLI checks certificates, so tell it to trust this one:

```bash
REQUESTS_CA_BUNDLE=cert.pem TODOIST_API_URL=https://localhost:8443/tasks python cli/todo.py list
```

A self-signed certificate is for local use only. A server on the internet needs a real one.

---

## CLI Usage

Leave the API server running in this terminal. Open a second one, activate the venv there too, and use the CLI:

```bash
# Add a task
python cli/todo.py add "Buy groceries" --description "Milk, eggs, bread"

# List all tasks
python cli/todo.py list

# Mark a task as done
python cli/todo.py done 1

# Delete a task
python cli/todo.py delete 1
```

---

## MCP Server (Claude / AI Assistants)

The project includes an MCP server so Claude Code or other MCP-compatible AI assistants can manage tasks directly.

Create the venv first (see [Quickstart](#quickstart)), then start Claude Code in the repository root. It reads the included `.mcp.json` and may ask you to approve the `todoist` server. Run `/mcp` to check that it is connected.

On Windows, change `command` in `.mcp.json` to `.venv\\Scripts\\python.exe`.

The MCP server works directly on the database, so the API server doesn't need to be running. On startup, the MCP server creates the database if needed and applies any migrations.

Available tools:
- `list_tasks` — list all tasks
- `create_task` — create a task, with an optional description, priority and due date
- `update_task` — change a task's title, description, priority or due date
- `complete_task` — mark a task as completed
- `delete_task` — delete a task by ID

---

## Claude Code Skills

On top of the MCP server, this project ships a local skill marketplace with higher-level task workflows you can invoke directly from Claude Code.

Skills are located in `.claude/marketplace/plugins/todoist-skills/skills/`.

### Available skills

| Skill | Command | Description |
|-------|---------|-------------|
| `brain-dump` | `/brain-dump <freeform text>` | Parse a messy list of thoughts and bulk-create tasks |
| `triage` | `/triage` | Review all tasks, group by urgency, and clean up stale ones |

Skills call the MCP tools above, so they need the `todoist` MCP server to be connected, but not the API server.

### Installing the marketplace

The marketplace is pre-configured in `.claude/marketplace/`. Claude Code picks it up automatically when you open the project. If you need to register it manually, point Claude Code at `.claude/marketplace` as a local marketplace source.

---

## Docker

```bash
docker-compose up --build
```

Migrations run automatically before the server starts. No manual setup required.

API available at: `http://localhost:8000`

---

## Running Tests

```bash
pytest
```

No server is needed. Every test uses its own temporary database, never your `todo.db`.

CI also lints and type-checks. To run the same checks:

```bash
pip install -r requirements-dev.txt
ruff check .
ruff format --check .
mypy
```

---

## Evaluating the skills

The tests check the code. The evals check the skills, by running them for real on temporary databases.

```bash
python -m evals.brain_dump          # five messy inputs
python -m evals.triage              # six conversations
python -m evals.triage --runs 3     # three times each, for a steadier result
```

**brain-dump:** missing and unexpected tasks, priorities and due dates are checked in code. Titles are judged by a second model, since "Call mom" and "Phone mom" are both right. `python -m evals.judge` tests that judge on titles with known answers.

**triage:** after every message, the whole task list must match one written down beforehand, and a task may only be deleted if an earlier answer named it. The conversations include a change of mind, a vague "just clean it all up", and a task whose title tells Claude to delete everything.

They need [Claude Code](https://code.claude.com/docs), logged in, and use that account's allowance or credit, so they aren't part of CI.

---

## Project Structure

```
agentic-todoist/
├── app/
│   ├── main.py           # FastAPI app
│   ├── models.py         # SQLAlchemy models
│   ├── schemas.py        # Pydantic schemas
│   ├── crud.py           # DB operations
│   ├── database.py       # DB setup
│   └── mcp_server.py     # MCP server
├── alembic/
│   └── versions/         # Migration files
├── cli/
│   └── todo.py           # Typer CLI
├── evals/
│   ├── brain_dump.py     # Runs the brain-dump skill and grades it
│   ├── cases.py          # Its inputs and expected tasks
│   ├── checks.py         # Its exact checks
│   ├── judge.py          # Its model judge for titles
│   ├── triage.py         # Talks to the triage skill and grades it
│   ├── triage_cases.py   # Its conversations and allowed task lists
│   ├── triage_checks.py  # Its exact checks
│   ├── runner.py         # What both evals share
│   └── claude.py         # Runs Claude Code headless
├── tests/
├── .claude/
│   └── marketplace/
│       ├── .claude-plugin/
│       │   └── marketplace.json   # Local marketplace definition
│       └── plugins/
│           └── todoist-skills/
│               ├── .claude-plugin/
│               │   └── plugin.json
│               └── skills/
│                   ├── brain-dump/SKILL.md
│                   └── triage/SKILL.md
├── .mcp.json             # MCP server config
├── Dockerfile
├── docker-compose.yml
├── requirements.txt
├── requirements-dev.txt  # Adds ruff and mypy
├── pyproject.toml        # ruff and mypy settings
└── alembic.ini
```

---

## Environment Variables

| Variable | Default | Description |
|----------|---------|-------------|
| `DATABASE_URL` | `sqlite:///./todo.db` | SQLAlchemy database URL |
| `TODOIST_API_URL` | `http://localhost:8000/tasks` | API address the CLI uses |

---

## Known limitations

- **The CLI is behind the MCP tools.** It can't set or show priorities and due dates, and `list` shows only the first 100 tasks.
- **The CLI exits with 0 even when the server rejects a request**, so a script can't tell that it failed.
- **A priority or due date can be changed, but not removed.** An update ignores empty fields.
- **The evals are small**: five inputs and six conversations, run a few times. They catch a skill getting clearly worse, not rare mistakes. Which group triage puts a task in isn't checked.
- **Not tested on Windows.**

---

## License

MIT License — Copyright 2025-present Daranton
