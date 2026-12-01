# Changelog

## 0.3.0

- Copies kept in `.shadow-dba/` (base and backups) no longer contain a `.claude/` folder or a
  `CLAUDE.md`: they are stored as `claude/` and `_CLAUDE.md`. Existing workspaces are converted at
  the next update.
- `harness update --diff` shows the changed lines of each file before you apply the update.
- The MCP server starts with `npx -y @shadow-dba/mssql-dba-mcp@latest`, so workspaces always run
  the newest MCP release.
- Every full analysis now ends with one plain-English HTML report in `servers/`, named
  `<date>_<report type>_<subject>.html`. The chat gives only the link. The new `report-builder` skill
  holds the shared style, template and build script. Reports need Python 3.9+ as `python3`.
- exec-plan-analysis is rewritten: it optimizes one slow query in the main session and reads plans with
  a Python parser (`plan_summary.py`).
- performance-audit is now the full analysis with a report (waits, top queries by number, memory, IO,
  tempdb). The new `performance-triage` skill answers "slow right now" in chat.
- The exec-plan-analyst subagent is used only when several unrelated plans arrive at once.
- New workspaces get a `servers/` folder (one subfolder per server), and no longer
  get an empty `scripts/` folder. The installer warns when `python3`
  is missing. Settings allow the two Python scripts and edits inside `servers/`.

## 0.2.0

- New command names: `shadow-dba harness` creates a workspace and `shadow-dba harness update`
  merges newer templates. `workspace init`, `workspace update` and `app` are removed.
  Bare `shadow-dba` and `shadow-dba update` still work.
- The interactive installer offers to overwrite a workspace folder that already exists.
- DOCS.html follows the brand kit: brand colors, IBM Plex Sans type scale, the brand logo and
  favicon. The workflow example is named "instance risk audit", like the skill.
- New logo in the README.

## 0.1.0 (2026-10-20)

First public release.

- `shadow-dba workspace init`: creates a Claude Code DBA workspace for SQL Server
  (`--name`, `--engine mssql`, `--no-open`). Bare `shadow-dba` still works.
- `shadow-dba workspace update`: 3-way merges newer templates into a workspace and keeps your edits.
  `shadow-dba update` still works.
- `shadow-dba app`: placeholder for the server app.
- Skills: instance-risk-audit, performance-audit, exec-plan-analysis, index-tuning, backup-audit,
  schema-review. Subagent: exec-plan-analyst.
- The MCP server starts with `npx -y @shadow-dba/mssql-dba-mcp@0.1` and reads `.env` itself
  (works on Windows).
- Skills, the subagent and DOCS use the MCP 0.1 tool names (`mssql_` prefix, snake_case).
- `.env.example` defaults to a read-only `shadow-dba` login; comments sit on their own lines.
