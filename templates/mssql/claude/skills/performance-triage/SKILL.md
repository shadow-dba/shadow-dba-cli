---
name: performance-triage
description: Fast live check of why SQL Server is slow right now — a 5-second wait sample, the running queries, the blocker, the one resource under pressure. Answers in chat in a few lines, no report. Use when the user says "why is SQL slow", "the server is slow right now", "users are stuck", "what's blocking", "something is hammering the DB", "live bottleneck". For a full performance analysis with a report (wait history, top resource-consuming queries, memory, IO, tempdb) use performance-audit. For one slow query with its execution plan use exec-plan-analysis.
---

# Performance triage (slow right now)

Single goal: name the live bottleneck and the query or resource behind it, in minutes. Read-only. The value
is speed: answer in chat, no report, no full review.

If nothing is on fire (no blocking, no heavy running request, top live wait benign), say so in one line and
offer `performance-audit` for the full picture.

## Steps

1. `mssql_wait_stats` with **`sampleSeconds: 5`**: the live top non-idle wait names the bottleneck.
   Re-sample once if the first sample looks transient.
2. `mssql_running_requests`: what is executing now (CPU, reads, elapsed, blocker, SQL text). Use
   `includeSleeping: true` if you suspect an abandoned open transaction holding locks.
3. Corroborate the top wait with **exactly one** resource tool:
   - memory wait → `mssql_memory_pressure` (+ `mssql_buffer_hit_ratio`); name the wait + forced grants
   - IO wait → `mssql_disk_io_latency` (flag files over ~20 ms read / ~20 ms write)
   - lock wait → `mssql_blocking` (head blocker, blocked count)
   - tempdb → `mssql_tempdb_health`
4. Only if a query stands out: `mssql_top_queries` (sort by the implicated resource) →
   `mssql_execution_plan` on the returned plan handle.

`mssql_server_version` once for the edition: Web/Express CPU and memory caps are often the real bottleneck.

## Wait decode

Ignore benign idle waits (`SLEEP_*`, `*_QUEUE`, `XE*`, `BROKER_*`, CLR idle, `WAIT_XTP_HOST_WAIT`): they top
the list on healthy servers.

- `CXPACKET`/`CXCONSUMER` → parallelism (MAXDOP / cost threshold)
- `PAGEIOLATCH_*` → reading from disk
- `LCK_M_*` → blocking
- `WRITELOG` → log/storage latency
- `RESOURCE_SEMAPHORE` / `RESOURCE_SEMAPHORE_QUERY_COMPILE` → **poison wait**, memory-grant pressure; escalate
- `SOS_SCHEDULER_YIELD` → CPU pressure
- `PAGELATCH_*` on 2:x pages → tempdb contention

## Rules

- The top non-idle wait **must appear in the answer**, even when it is the only line.
- A memory finding must **name the wait** (e.g. `RESOURCE_SEMAPHORE`) and the forced-grant count.
- No number that wasn't read from a tool call this session.
- Killing a session, changing a setting or any other action is a choice for the user, never done here.

## Output (chat only)

One-line verdict first:

- 🔴 **Firefight**: active bottleneck blocking users now
- 🟠 **Degraded**: measurable pressure, not blocking
- 🟢 **No bottleneck**: top non-idle wait is benign

Then one table:

```
| Bottleneck | Top wait | Query/resource behind it | Suggested action |
```

Then the top 1-3 offending queries with the single highest-value next step. Keep it short. End with one
line offering the follow-up that fits: `performance-audit` (full analysis with a report) or
`exec-plan-analysis` (one query, with its plan).
