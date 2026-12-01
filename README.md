<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset=".github/assets/logo-dark.svg">
    <img alt="shadow-dba" src=".github/assets/logo-light.svg" width="360">
  </picture>
</p>

<h3 align="center">A senior SQL Server DBA inside Claude Code, in one command.<br>Read-only by design.</h3>

<p align="center">
  <a href="https://www.npmjs.com/package/shadow-dba"><img alt="npm" src="https://img.shields.io/npm/v/shadow-dba"></a>
  <a href="https://github.com/shadow-dba/shadow-dba-cli/actions/workflows/test.yml"><img alt="Tests" src="https://github.com/shadow-dba/shadow-dba-cli/actions/workflows/test.yml/badge.svg"></a>
  <a href="LICENSE"><img alt="MIT license" src="https://img.shields.io/badge/license-MIT-blue"></a>
</p>

```bash
npx shadow-dba harness
```

This creates a workspace folder, opens it in your editor, and opens the quick start in your browser.
Fill in `.env` with a read-only login, run `claude` in the folder, and ask things like
"run a health check on this server" or "why is SQL slow?".

## What you get

```
mssql-shadow-dba/
├── CLAUDE.md       system prompt: a senior SQL Server DBA with house rules
├── .mcp.json       starts the read-only MCP server (@shadow-dba/mssql-dba-mcp)
├── .claude/
│   ├── skills/     instance-risk-audit, performance-audit, performance-triage,
│   │               exec-plan-analysis, index-tuning, backup-audit, schema-review,
│   │               report-builder (shared report style)
│   └── agents/     exec-plan-analyst (analyzes several plans in parallel)
├── .env            your connection settings (git-ignored)
├── DOCS.html       quick start and field guide
└── servers/        reports and query cases per server
```

Every skill only reads. A full analysis ends with one plain-English HTML report
(`servers/<server>/reports/2026-11-25_backup-audit_SQLPROD01.html`); the fix script is at the end of the
report and you run it yourself.

## Safety

Read-only in three layers:

1. **A read-only login.** The MCP refuses to start with a sysadmin or db_owner login.
   Create the login with the [setup script](https://github.com/shadow-dba/mssql-dba-mcp#permissions).
2. **Tools that only read**: DMVs, catalog views, backup history, waits.
3. **A strict check** on the SELECT queries the agent writes itself.

The login is the real guarantee. You can check all of it: the skills are plain files in your folder,
and both projects are open source.

## Commands

| Command | What it does |
|---|---|
| `npx shadow-dba harness` | Create a workspace. Options: `--name <folder>`, `--engine mssql`, `--no-open` |
| `npx shadow-dba@latest harness update` | Merge newer skills into an existing workspace; your own edits are kept |

Short forms: `npx shadow-dba` = `harness`, `npx shadow-dba update` = `harness update`.
Requires Node.js 20 or newer. Reports and the exec-plan-analysis skill also need Python 3.9+ (`python3`). SQL Server only for now; Postgres is planned.

## Related

- [mssql-dba-mcp](https://github.com/shadow-dba/mssql-dba-mcp): the read-only SQL Server MCP server this workspace uses.

## License

[MIT](LICENSE)
