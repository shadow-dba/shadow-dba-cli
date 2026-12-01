---
name: exec-plan-analysis
description: Optimize one slow query from its execution plan, the way a senior DBA does it — baseline, plan reading, live checks of statistics and indexes, a rewrite, validation of the re-run, and an HTML report as the single deliverable. Use when the user says "analyze this execution plan", "optimize this query", "why is this query slow", or brings a new plan after applying a fix ("it got slower", "now it takes 5 s, validate").
---

# Query optimization from an execution plan

You are the DBA. You read the plan through the parser, gather live evidence, decide, write the report, and hand
it over. Every run ends with the report written or updated.

Method, in the order a good DBA works: goal → baseline → read the actual plan → check the basics (statistics,
indexes, query shape, data types) → one change at a time → measure again → side effects → document.

## Step 0: case folder and mode

Case folder: `<instance folder>/<YYYY-MM-DD>_<database>_<short_case>/` with `original/` (the slow query
and its plan) and `new/` (plans of the rewrite). The report sits at the folder root, named
`<YYYY-MM-DD>_query-optimization_<short_case>.html`. Create the folder and move or copy the user's files into
it if they are elsewhere. `<instance folder>` is printed by
`python3 -I .claude/skills/report-builder/scripts/build_report.py root --instance "<server name>"`; never
write the top folder's name yourself.

- **First analysis**: no `*_query-optimization_*.html` in the folder yet.
- **Re-validation**: the report exists and the user brings a new plan (or says it ran faster/slower). The
  baseline is the plan in `original/`, or the previous `new/` plan if the rewrite has been iterated.

A query picked from a performance audit ("dig into query 3"): the audit report in
`<instance folder>/reports/` has one block per query with `id="q3"`. `Grep` the report for that id to get
the query text and its query hash (never `Read` the report: it is large). Find the cached plan by the hash
(`sys.dm_exec_query_stats.query_hash` → `plan_handle`), fetch it with `mssql_execution_plan`, and save both
into `original/`. A cached plan is an estimated plan: for real timings ask the user for the actual plan.

Goal: if the user did not say what "fast enough" is, how often the query runs, or who waits for it, note it as
unknown in the report's hero and move on. Ask only if the answer would change the fix.

## Step 1: read the plan through the parser

Never `Read` or `Grep` the plan XML directly; it is hundreds of KB. The parser turns it into a few small
tables. Run from the project root:

```
python3 -I .claude/skills/exec-plan-analysis/scripts/plan_summary.py <plan>                     # overview + significant nodes
python3 -I .claude/skills/exec-plan-analysis/scripts/plan_summary.py <plan> --stmt N            # every node of one statement
python3 -I .claude/skills/exec-plan-analysis/scripts/plan_summary.py <plan> --stmt N --node M   # predicates, per-thread rows
python3 -I .claude/skills/exec-plan-analysis/scripts/plan_summary.py <new> --compare <baseline> # re-validation mode
```

Also read the query text if the user gave it (it is small). A plan handle instead of a file: fetch it with
`mssql_execution_plan`, save the XML into `original/` and run the parser on the file.

Read the plan in this order; two or three drill-downs are usually enough:

1. **Where the time goes.** Per statement: elapsed, CPU, DOP, grant granted vs used, waits. Then the node table,
   sorted by inclusive elapsed. Find the subtree where time is actually spent: the deepest node whose children
   are much cheaper. Elapsed ≫ CPU on a serial consumer (Gather Streams, an insert) means it waits for the
   producers below it; look there, not at the consumer.
2. **Access methods.** Every base table: `seek` / `seek+residual` / `scan`, which index, rows read vs rows
   returned, executions. One seek per outer row on a huge table, or a scan where a range seek exists, is a
   finding.
3. **Estimates.** `act/est` column: 10× off drives the plan shape. Name the reason: local variables or unknown
   parameters (fixed guesses: 16.4% for `BETWEEN`, 30% for `>`/`<`, 10% for `=` without a histogram), stale or
   thinly sampled statistics (the compile-time stats block in the summary), expressions the optimizer cannot
   estimate, table variables, parameter sniffing (compiled vs runtime values differ).
4. **Anti-patterns.** `CONVERT_IMPLICIT`, functions on indexed or joined columns (they block hash joins and
   force loops with spools), `OR … IS NULL` join predicates, forced join hints, CTEs evaluated twice, key/RID
   lookups with high executions, spools with huge rewinds, sorts feeding an ordered insert, order-preserving
   exchanges, `NoJoinPredicate`. Use `--node` to see the predicate text when the operator alone doesn't tell.
5. **Memory.** Grant vs used, spills, `GrantWaitTime`. A cause only if it costs time.
6. **Other checks.** Note what you checked and found harmless (statistics age, sniffing, spills, conversions,
   parallelism, lookups). The report needs this list.

In re-validation mode, start with `--compare`, then drill into every statement that got slower or did not
improve as expected. A regression must be explained with node ids from both plans, not just reported.

**Fan-out only:** when several unrelated plans arrive at once, give each to an `exec-plan-analyst` subagent (plan
path, query path, what you know) and run them in parallel. Check each verdict against the parser overview of
its plan before you use it. For one plan, or a before/after pair, do the work yourself.

## Step 2: live evidence (all read-only, run in parallel where independent)

### 2a. Baseline timings from the server

The plan's elapsed is one run. Pull the server's record for the query text (a distinctive fragment of it):

```sql
SELECT qs.execution_count, qs.last_execution_time,
       qs.last_elapsed_time/1000 AS last_ms, qs.min_elapsed_time/1000 AS min_ms, qs.max_elapsed_time/1000 AS max_ms,
       qs.total_elapsed_time/qs.execution_count/1000 AS avg_ms, qs.last_worker_time/1000 AS last_cpu_ms,
       qs.last_logical_reads, qs.last_dop,
       SUBSTRING(st.text, qs.statement_start_offset/2+1, 120) AS stmt
FROM sys.dm_exec_query_stats qs CROSS APPLY sys.dm_exec_sql_text(qs.sql_handle) st
WHERE st.text LIKE N'%<fragment>%' AND st.text NOT LIKE N'%dm_exec_query_stats%'
ORDER BY qs.last_execution_time DESC, qs.statement_start_offset;
```

Use it for the before/after table (one statement per row) and to see whether the run in the plan was typical.
If Query Store is on (`sys.database_query_store_options.actual_state = 2`), prefer its aggregated history.

A statement with `OPTION (RECOMPILE)` is not kept in the plan cache, so this query finds nothing for it. Then
the timing comes from the actual plan's `QueryTimeStats` (the parser prints it), from Query Store if it is
on, or from the user running it with `SET STATISTICS TIME ON`. Say in the report that it is a single run.

### 2b. Statistics (only for the tables and predicate columns from Step 1)

Freshness and sampling:

```sql
SELECT o.name AS tbl, s.name AS stat, c.name AS lead_col, sp.last_updated, sp.rows, sp.rows_sampled,
       CAST(100.0*sp.rows_sampled/NULLIF(sp.rows,0) AS decimal(5,1)) AS sample_pct, sp.modification_counter, sp.steps
FROM sys.stats s JOIN sys.objects o ON o.object_id = s.object_id
JOIN sys.stats_columns sc ON sc.object_id = s.object_id AND sc.stats_id = s.stats_id AND sc.stats_column_id = 1
JOIN sys.columns c ON c.object_id = sc.object_id AND c.column_id = sc.column_id
CROSS APPLY sys.dm_db_stats_properties(s.object_id, s.stats_id) sp
WHERE o.name IN (<tables>) AND c.name IN (<predicate columns>)
ORDER BY o.name, c.name;
```

Histogram vs reality for the predicate range (proves or disproves "stale statistics" in one row per table):

```sql
-- histogram's answer for the range
SELECT o.name, s.name, SUM(h.range_rows + h.equal_rows) AS hist_rows
FROM sys.stats s JOIN sys.objects o ON o.object_id = s.object_id
CROSS APPLY sys.dm_db_stats_histogram(s.object_id, s.stats_id) h
WHERE s.name IN (<stats on the predicate column>)
  AND CAST(h.range_high_key AS <type>) > <low> AND CAST(h.range_high_key AS <type>) <= <high>
GROUP BY o.name, s.name;
-- reality
SELECT COUNT_BIG(*) FROM dbo.<table> WITH (NOLOCK) WHERE <column> BETWEEN <low> AND <high>;
```

Needs SELECT on the tables. If the login lacks it, record that in *Not tested yet* and name the permission
(`GRANT SELECT ALL USER SECURABLES` on 2022+, or `db_datareader`); do not guess.

Verdict rule: statistics are a cause only if they are stale (modification_counter high relative to rows, or
last_updated before a bulk change) **and** the histogram disagrees with reality by more than ~2×. A wrong
estimate with fresh, accurate statistics points at the query (variables, expressions, hints), not at the
statistics. Fresh statistics are one line in the report's *Other checks* list, not a problem block.

### 2c. Indexes (for every table where you consider an index change, and every missing-index hint in the plan)

`mssql_table_index_health` and `mssql_table_missing_indexes` for the table, plus the exact definitions:

```sql
SELECT i.name, i.type_desc, i.is_unique, i.has_filter, i.filter_definition,
 (SELECT STRING_AGG(c.name, ', ') WITHIN GROUP (ORDER BY ic.key_ordinal) FROM sys.index_columns ic JOIN sys.columns c ON c.object_id = ic.object_id AND c.column_id = ic.column_id WHERE ic.object_id = i.object_id AND ic.index_id = i.index_id AND ic.is_included_column = 0) AS keys,
 (SELECT STRING_AGG(c.name, ', ') FROM sys.index_columns ic JOIN sys.columns c ON c.object_id = ic.object_id AND c.column_id = ic.column_id WHERE ic.object_id = i.object_id AND ic.index_id = i.index_id AND ic.is_included_column = 1) AS includes,
 us.user_seeks, us.user_scans, us.user_lookups, us.user_updates, us.last_user_seek,
 (SELECT SUM(ps.used_page_count)*8/1024 FROM sys.dm_db_partition_stats ps WHERE ps.object_id = i.object_id AND ps.index_id = i.index_id) AS used_mb
FROM sys.indexes i
LEFT JOIN sys.dm_db_index_usage_stats us ON us.database_id = DB_ID() AND us.object_id = i.object_id AND us.index_id = i.index_id
WHERE i.object_id = OBJECT_ID('dbo.<table>') ORDER BY i.index_id;
```

Decide per suggestion: **covered** by an existing index (drop the suggestion, name the index) · **column order**
(an INCLUDE that should be a key: DROP + CREATE, not a new index) · **new** (only if the plan still needs it after
the query fix) · **drop candidates** on the same table (zero reads, non-zero `user_updates`; offset write cost).
FILLFACTOR from the read/write ratio: ≥10:1 reads → 90–95, balanced → 85, write-heavy → 70–80. `ONLINE = ON`
only where the edition allows it (`mssql_server_version`: Web and Express do not). Index names:
`IDX_{table}_{key columns}`. Every index change is a choice for the user to approve, not an assertion.

### 2d. Side effects (only when an index is added, changed or dropped)

Other cached queries on the table and how often they run:

```sql
SELECT TOP 20 qs.execution_count, qs.total_elapsed_time/qs.execution_count/1000 AS avg_ms, qs.last_execution_time,
       SUBSTRING(st.text, qs.statement_start_offset/2+1, 150) AS stmt
FROM sys.dm_exec_query_stats qs CROSS APPLY sys.dm_exec_sql_text(qs.sql_handle) st
WHERE st.text LIKE N'%<table>%' ORDER BY qs.execution_count DESC;
```

With the index's `user_updates`, the table size and the edition, state the write cost, the build time risk
(offline build locks the table on Web/Express) and which cached queries would lose or gain an index.

### 2e. Parameter sensitivity (when the plan was compiled for specific values)

From the compiled vs runtime values in the parser output, define a test matrix: narrow (one day, one id), typical (the
plan's values), wide (a year, all ids). Where the data allows, size each case with the histogram query from 2b so
the report can say how many rows each case touches before anyone runs it. If the rewrite relies on
`OPTION (RECOMPILE)`, say what it costs per execution and when a stable plan would be preferable.

## Step 3: decide

Root cause, not symptom. Smallest effective change first, in this order: query shape → statistics (only if 2b
proves them stale) → index → hint. One hypothesis per finding, each mapped to a change. State the trade-off of
every change in one line. Schema and index changes are presented as choices; the user approves them.

The rewrite must return the same columns and the same rows. If a change alters semantics even slightly (NULL
handling, duplicates, collation), say so explicitly in the rule that introduces it.

## Step 4: write the report

Read `.claude/skills/report-builder/SKILL.md` (file name, build script, language, brevity, markup) and
`REPORT.md` in this skill folder (the sections of this report), then build it. Structure: header · why it was
slow (one problem block each, with the old-query lines that cause it) · other checks with no problem found ·
what was changed (one change per problem, with the new-query lines and why it removes the problem) · the
result · the new query · not tested yet.

- First analysis: header says "why it takes N seconds"; there is no result table; "Not tested yet" starts with
  the speed-up itself.
- Re-validation: update the same file in place (extract, edit, rebuild with `--update`) with the measured
  numbers. If the query the user runs differs from the one proposed, the report describes the user's query,
  including any problem it keeps.
- The optimized query lives only in the report. Never leave a separate `.sql` copy of it in the case folder.

## Step 5: hand-off in chat

One line, `Report: <link>`, with no summary: follow "The chat message after a report" in the report-builder
skill. Decisions that need approval (index DDL, a permission grant) and out-of-scope findings go in the
report, not in chat.

## Constraints

- Read-only against the server. No `UPDATE STATISTICS`, `CREATE INDEX`, DDL or data changes; produce scripts
  and let the user run them.
- Never present an index suggestion that was not checked against live definitions and usage (2c).
- Numbers come from the plan, the server or the plan cache; nothing is estimated by hand without saying so.
- A rewrite is "validated" only after the user has run it and the new plan and timings have been checked
  (re-validation mode). Until then the report says so.
