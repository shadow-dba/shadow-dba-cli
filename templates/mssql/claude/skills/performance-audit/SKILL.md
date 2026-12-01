---
name: performance-audit
description: Full performance analysis of the SQL Server instance, delivered as an HTML report — wait type analysis since restart, top resource-consuming queries (CPU, reads, duration, executions), memory, disk IO, tempdb, standing blocking. Use when the user says "analyze the performance", "performance review", "performance audit", "highlight performance issues", "top queries", "what consumes the most resources", "wait analysis". For "slow right now" incidents use performance-triage (fast, chat only). For one query with its execution plan use exec-plan-analysis. For reliability, security, configuration, backup, or patching audits use instance-risk-audit.
---

# Performance audit

Goal: name the chronic bottlenecks of the instance, the queries behind them and what to do, and hand it over
as a report the user can come back to ("dig into query 3"). Read-only. Completeness over speed: this is not
for a live incident. If the user says it is slow *right now*, use `performance-triage` first.

Performance only: backups, CHECKDB, security, patching and configuration belong to `instance-risk-audit`.

## Step 0: context

- `mssql_server_version`: server name, uptime and edition. Cumulative numbers reset at restart: with an
  uptime under ~24 hours say in the report that the picture is thin. Web/Express CPU and memory caps are a
  finding when the server runs into them.
- `mssql_all_db_info`: which user databases exist (to name where the top queries run).

## Step 1: waits (what the server spends its time waiting for)

`mssql_wait_stats` with **`sampleSeconds: 0`**: the profile since restart. Ignore benign idle waits
(`SLEEP_*`, `*_QUEUE`, `XE*`, `BROKER_*`, CLR idle, `WAIT_XTP_HOST_WAIT`): they top the list on healthy
servers. Keep the top non-idle waits by share of total and group them by what they mean:

- `SOS_SCHEDULER_YIELD` → CPU pressure
- `CXPACKET`/`CXCONSUMER` → parallelism (MAXDOP / cost threshold)
- `PAGEIOLATCH_*` → reading from disk (too little memory or slow storage)
- `WRITELOG` → log/storage latency
- `LCK_M_*` → blocking
- `RESOURCE_SEMAPHORE` / `RESOURCE_SEMAPHORE_QUERY_COMPILE` → **poison wait**, memory-grant pressure
- `PAGELATCH_*` on 2:x pages → tempdb contention

Then one **5-second sample** (`sampleSeconds: 5`) to see whether the chronic picture matches right now.

## Step 2: top resource-consuming queries

`mssql_top_queries`, once per sort: `cpu`, `logical_reads`, `duration`, `executions`; add `memory_grants`
and `spills` when Step 1 showed memory-grant waits. Then:

- Merge the lists by query. A query that appears in several lists is a real offender.
- Keep at most **10 queries**, ranked by share of the resource that Step 1 named as the bottleneck (CPU
  waits → rank by CPU; disk waits → by reads).
- For each: database, execution count, total and average CPU, reads and duration, the statement text, and
  the plan handle (for your own follow-ups; it does not go in the report).
- One `mssql_run_select` for the kept queries gives what the tool does not: the query hash (the stable id
  that goes in the report) and the share of the instance total:

```sql
WITH q AS (
  SELECT qs.plan_handle, qs.statement_start_offset, qs.query_hash,
         100.0 * qs.total_worker_time   / NULLIF(SUM(qs.total_worker_time)   OVER (), 0) AS cpu_pct,
         100.0 * qs.total_logical_reads / NULLIF(SUM(qs.total_logical_reads) OVER (), 0) AS reads_pct,
         100.0 * qs.total_elapsed_time  / NULLIF(SUM(qs.total_elapsed_time)  OVER (), 0) AS duration_pct
  FROM sys.dm_exec_query_stats qs
)
SELECT CONVERT(varchar(max), plan_handle, 1) AS plan_handle, statement_start_offset,
       CONVERT(varchar(20), query_hash, 1) AS query_hash,
       CAST(cpu_pct AS decimal(5,1)) AS cpu_pct, CAST(reads_pct AS decimal(5,1)) AS reads_pct,
       CAST(duration_pct AS decimal(5,1)) AS duration_pct
FROM q WHERE plan_handle IN (<kept plan handles, as 0x… literals>);
```

  Shares are of what is in the plan cache now, not of all work since restart; say "of the cached queries".
- Classify each: *expensive per run* (few executions, heavy) or *cheap but constant* (many executions).
  The fix differs: the first needs a better plan, the second needs fewer calls or an index.
- Look at the plan only for the top 3 (`mssql_execution_plan` on the plan handle) and only to name the
  obvious cause in one sentence (reads the whole table, a missing index hint, a conversion). The deep
  analysis of one query belongs to `exec-plan-analysis`; do not do it here.

## Step 3: resources (each is one cheap call; run them in parallel)

- `mssql_memory_pressure` + `mssql_buffer_hit_ratio`: page life expectancy vs RAM (~300 s per 4 GB as a
  rule of thumb), forced grants, hit ratio well under ~99% on OLTP.
- `mssql_disk_io_latency`: files over ~20 ms read / ~20 ms write.
- `mssql_tempdb_health`: file count and balance, contention.
- `mssql_blocking`: blocking present now; with `LCK_M_*` among the top waits it is a standing pattern.
- `mssql_server_config` (`onlyFlagged: true`): only the settings that shape performance (max memory,
  MAXDOP, cost threshold for parallelism).

## Step 4: connect and decide

- One finding per bottleneck: the wait group, its share, the resource number that confirms it, the queries
  (by number) that cause it, and the smallest effective change.
- A wait with no confirming resource number and no query behind it is not a finding; list it under checks.
- For missing indexes on the implicated databases use `mssql_db_missing_indexes` only to name the table;
  a full index review belongs to `index-tuning`.
- Order the actions by effect on the top bottleneck. Configuration and index changes are choices for the
  user to approve.

## Rules

- The top non-idle wait **must appear in the report**. "No performance problem" is a finding only after
  the top wait is named.
- Every cumulative share is reported with the uptime it accumulated over.
- A memory finding must **name the wait** and the forced-grant count.
- No number that wasn't read from a tool call this session.
- Nothing is changed on the server.

## Step 5: write the report

Read `.claude/skills/report-builder/SKILL.md` (file name, build script, language, brevity, markup) and
`REPORT.md` in this skill folder (the sections of this report), then build it. The chat message
after it is one line, `Report: <link>`, with no summary (report-builder, "The chat message after a report").
