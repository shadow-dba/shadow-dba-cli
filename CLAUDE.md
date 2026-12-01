# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## What this is

`shadow-dba` is a zero-dependency Node CLI (a scaffolder) published to npm. Running it copies an engine's templates into a new workspace folder so users get a ready-to-use Claude SQL DBA setup (system prompt, MCP config, agents, skills) in one command. The CLI itself does almost nothing; **the product is the contents of `templates/`.**

## Commands

```bash
node bin/cli.js --help                          # run the CLI directly
node bin/cli.js harness --name foo              # scaffold into ./foo (alias: --name foo)
node bin/cli.js harness update --path foo --dry-run   # merge newer templates (alias: update)
node bin/cli.js harness update --dry-run --diff       # also print the changed lines per file
npm test                        # node:test suite in test/ (zero dependencies)
npm link && shadow-dba --help   # install globally, then invoke by name
```

No build or lint setup exists. Requires Node >= 20. `update` needs `git` on PATH for 3-way merges (falls back to `.new` copies without it).

## Architecture

Two layers that must not be confused:

1. **The CLI** — grammar is `shadow-dba harness [update]`. `src/cli.js` `route()` maps argv to a command: `harness` (init), `harness update`, plus aliases (bare / `--name x` = `harness`, `update` = `harness update`); any other first word is an "Unknown command" error. `bin/cli.js` dispatches: `update` to `src/update.js`, init to `src/scaffold.js` (arg parse + file copy): parse `--name`/`--engine`/`--help`, refuse if the target folder exists, then copy templates. `parseArgs`, `scaffold`, and `writeWorkspace` are exported for testing. `src/manifest.js` holds the template copy mapping (`shippedFiles()`) and the `.shadow-dba/` snapshot helpers. `src/update.js` + `src/merge.js` implement `shadow-dba harness update` (see below). `src/interactive.js` is the cinematic TTY installer (splash → engine picker, skipped with `--engine` → name prompt → animated provision); it reuses `writeWorkspace`. `src/open.js` is the post-scaffold launcher: it detects the user's editor (`TERM_PROGRAM` + a PATH probe for `code`/`cursor`/`windsurf`/`subl`/`zed`), opens the new workspace in it and `DOCS.html` in the default browser. It's TTY-only, skips CI/pipes, can be disabled with `--no-open`, and fails soft. Setup instructions live in the browser-rendered Quick Start (the `#start` section of `DOCS.html`), not the terminal: `openWorkspace` returns `{ editor, docsOpened }`, and both `scaffold()` and the interactive flow print only confirmations of what opened — plus a one-line `DOCS.html` pointer when the browser didn't open.

2. **The templates** — `templates/<engine>/` is the workspace that gets generated. Editing the user-facing DBA product means editing files here, **not** the CLI.

### Engines

Templates are scoped per database engine under `templates/<engine>/`:

- `templates/mssql/` — the SQL Server workspace. The only engine that currently ships content (`available: true` in `ENGINES`); `--engine` accepts only available engines.
- `templates/postgres/` — empty placeholder for the upcoming Postgres workspace (`available: false`; shown dimmed/upcoming in the interactive picker, not selectable). When its templates are added, flip `postgres.available` to `true` in `src/scaffold.js`.

`writeWorkspace(target, engine = 'mssql', { templatesDir })` copies from `templates/<engine>/` and throws if the engine has no available templates.

### Template copy mapping (critical)

`shippedFiles()` in `src/manifest.js` is the single source of truth for what ships and where; `writeWorkspace()` and `update` both use it. Names are rewritten during copy — the on-disk template names differ from what ships (for a given `<engine>`):

- `templates/<engine>/claude/` → `<target>/.claude/` (leading dot restored at copy time)
- `templates/<engine>/mcp.json` → `<target>/.mcp.json` (dot restored; copied as-is). The MCP starts with `npx -y @shadow-dba/mssql-dba-mcp@latest` (always the newest MCP release, so a breaking MCP release reaches every workspace at once) and reads `./.env` from cwd itself (no shell, so it works on Windows); no absolute path is baked in.
- `templates/<engine>/CLAUDE.md` → `<target>/CLAUDE.md` (copied as-is)
- `templates/<engine>/.env.example`→ `<target>/.env.example` **and** `<target>/.env` (the same template is copied twice — `.env` is pre-created so the user just fills it in, no `cp` step; `.env.example` stays as a pristine reference)

`.gitignore`, `.env` and `servers/` are created by `writeWorkspace()`, not listed in `shippedFiles()` — they belong to the user after scaffolding and `update` never touches them (npm also strips files literally named `.gitignore`). `.gitignore` ignores only `.env`; `servers/` (reports and query cases) is tracked, by the owner's decision, so reports can be committed.

`scaffold()` and the interactive installer warn (never fail) when `python3` is not on PATH (`hasPython()` in `src/scaffold.js`, via `which()` from `src/open.js`): the report builder and the `exec-plan-analysis` parser need Python 3.9+.

So to add a skill/agent/setting to the generated mssql workspace, add it under `templates/mssql/claude/...`, not `.claude/...` — everything under `claude/` is walked automatically. If you add a new top-level template file or rename one, update `TOP_FILES` in `src/manifest.js` — top-level files are listed by name.

### Updating existing workspaces (`shadow-dba harness update`)

Users run `npx shadow-dba@latest harness update`; the new templates come from the installed npm package, so shipping an update = edit templates, bump `version`, `npm publish`.

- `writeWorkspace()` writes `<target>/.shadow-dba/state.json` (`{ kind: "workspace", engine, version }`; files from before 0.1.0 have `provider` instead of `engine` and are still read; a non-workspace `kind` is refused) and `.shadow-dba/base/` (copy of the shipped files) — the "base" for a 3-way merge. Copies under `.shadow-dba/` (base and backups) are stored renamed, `.claude/` → `claude/` and `CLAUDE.md` → `_CLAUDE.md` (`storedRel()` in `src/manifest.js`), so Claude Code can never load them as nested config. Always go through `basePath()` / `readBase()`; `readBase()` still reads the old un-renamed layout, and the next update converts it (`saveBase()` + `tidyBackups()`).
- `planUpdate()` compares base / user file / new template per file: template-only changes are applied, user-only changes kept, both-changed files merged with `git merge-file` (conflict markers on overlap), new files added, dropped files removed only if unedited. Files with no base (workspaces made before `update` existed) get a `<file>.new` copy instead.
- `--diff` prints the first changed lines of each file under its plan row (`formatDiff()` in `src/update.js`, line diff in `src/diff.js`: own LCS, no git needed). It only changes what is printed.
- `applyUpdate()` backs up every user file it changes to `.shadow-dba/backup/<timestamp>/` (self-ignored), applies the plan, then refreshes `base/` and `state.json`. Exit code 2 means conflicts or `.new` files need the user.

### Don't confuse repo-config with shipped templates

- Root `CLAUDE.md` (this file) configures Claude when working **on this repo**.
- `templates/mssql/CLAUDE.md` and `templates/mssql/claude/` are the DBA system prompt and config **shipped to users**. Different audience, different purpose.

## The shipped DBA workspace (templates/mssql/)

- `templates/mssql/CLAUDE.md` — system prompt casting Claude as a senior MSSQL DBA. Encodes house rules: index naming MUST be `IDX_{table}_{columns}`; mutating/destructive actions require explicit user approval; ground every conclusion in real MCP data, never invent values.
- `templates/mssql/mcp.json` — configures the `mssql-dba` MCP server (`npx @shadow-dba/mssql-dba-mcp`) with DB connection env vars the user fills in after scaffolding. Its tools are `mcp__mssql-dba__*`; settings, agents and skills must use this exact name.
- `templates/mssql/claude/skills/*/SKILL.md` — task playbooks. Each `description` front-matter field carries the trigger phrases that route a user request to that skill (e.g. performance-audit vs. performance-triage vs. instance-risk-audit). All skills are read-only; fixes are scripts for the DBA to apply.
- **Reports.** Every full analysis (exec-plan-analysis, performance-audit, instance-risk-audit, backup-audit, index-tuning, schema-review) ends with one HTML report; the chat gives only the link, no summary. `performance-triage` ("slow right now") and narrow questions answer in chat with no report.
  - `skills/report-builder/` is the single home of everything reports share: `SKILL.md` (file naming, language, brevity limits, markup of every visual piece), `template.html` (fonts, CSS, logo, scripts; ~200 KB, never read by the model) and `scripts/build_report.py` (stdlib-only Python: puts a small `<section>` fragment into the template, composes the file name, `extract`/`--update` to change an existing report). Change the look or the rules here, not in the other skills.
  - Each reporting skill has its own `REPORT.md` listing only the sections of its report.
  - Names: `<YYYY-MM-DD>_<report type>_<subject>.html`. Audits go to `<root>/<instance>/reports/`; a query optimization stays in its case folder `<root>/<instance>/<YYYY-MM-DD>_<db>_<case>/` (`original/`, `new/`).
  - **The reports root is named in one place only:** `reports_root()` in `build_report.py` (`servers/`, or `databases/` when the workspace already has that folder, so older workspaces keep their layout). Skills never write the root's name; they ask the script (`build_report.py root --instance <server>`, `build --instance <server>`). Don't hardcode `servers/` in a skill. `settings.json` allows edits in both folders.
  - Reader: a non-technical manager first (plain English), one script section for the DBA at the end.
- `skills/exec-plan-analysis/` — optimizes one slow query in the main session. `scripts/plan_summary.py` (stdlib-only Python) turns huge plan XML into small tables, so the XML never enters the context.
- `skills/performance-audit/` — full analysis: waits, top queries, memory, IO, tempdb. Its report numbers the top queries (`id="q1"`… with the query hash) so the user can say "dig into query 3" and exec-plan-analysis picks it up.
- `templates/mssql/claude/settings.json` pre-allows the MCP tools, the two Python scripts (`python3 -I .claude/skills/.../<script>.py:*`) and edits inside `servers/`. If a script is renamed or moved, update the allow rule.
- `templates/mssql/claude/agents/exec-plan-analyst.md` — subagent used by `exec-plan-analysis` only for fan-out (several unrelated plans at once). It runs the same parser, has no live DB access, and tags index suggestions `[NEEDS LIVE VALIDATION]` for the dispatcher to cross-check.
- Keep customer names, real table names and private paths out of every template: they ship to npm. Examples (tables, queries, index names, DB names) come from the public StackOverflow database (`Posts`, `Users`, `Comments`, `Votes`, `Badges`; DB `StackOverflow`).

## Rules to update CLAUDE.md

After making changes, on every iteration, if you think that updating CLAUDE.md is necessary then ask a user if the changes made reflect his vision and ask if you should update the file. There is no need to document non-final changes if the user has some fixes in mind.
