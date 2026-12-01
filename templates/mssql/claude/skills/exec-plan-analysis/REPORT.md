# Query optimization report: sections

Common rules (file name, build script, language, brevity, markup of every piece) are in
`.claude/skills/report-builder/SKILL.md`. Read it first. This file lists only what is specific to this report.

Report type `query-optimization`, subject = the short case name; it goes to the case folder (`--dir`). The report
explains what was slow, what changed, and what it proved, in a way that needs no SQL Server knowledge. Say
"the old query" and "the new query".

## Sections, in order

### 1. Header

Eyebrow: database · report name · scope. `h1`: "<Report name>: from N seconds to <span class="accent">M
seconds</span>". Chips: database and server, test period, date, and result rows when measured. Two big tiles:
old time (`kpi hot`), new time (`kpi`). Before the new query has been measured, the second tile says "not
measured yet" and the `h1` is "<Report name>: why it takes N seconds". Unknown goal (target time, how often
it runs) is not written in the header; mention it in *Not tested yet* only if it matters.

### 2. Why it was slow (`id="why"`)

Lead: "N problems explain T of the S seconds." One `cause` block per problem, biggest share of time first:

- `num` line: "Problem k · <share of time or role>" (e.g. "about 7 of the 23 seconds", "decides how the
  tables are read", "7.6 seconds at every run"). No severity pill in this report.
- `h3`: the cause in plain words ("The same work is done two times").
- One paragraph: what the old query does and what it costs. The mechanism goes in the code notes, the
  numbers in the figure.
- One figure when it is simpler than words: bars for guess vs real, copied vs needed, read vs kept; the
  `twice` diagram for duplicated work.
- One code sample from the **old** query.

After the problems: "Other checks, with no problem found" as a `checks` list: statistics (last update,
histogram vs real), indexes (what exists), data types/collation, memory spills, anything else that was ruled
out. When one of these *was* a cause it is a problem block instead.

### 3. What was changed (`id="fix"`)

Lead: "One change per problem." One `cause` block per change, numbered to match the problems ("Change 1 ·
for problem 1"):

- `h3`: the change in plain words.
- One paragraph: what the new query does instead. Omit it when the `h3` and the code note already say it.
- Code sample from the **new** query.
- `why` line "Why this removes the problem.": the mechanism plus the measured effect.
- `why` line "Cost.": when the change has a trade-off (RECOMPILE, extra reads, write cost of an index).
- A semantics note (same rows only under a condition) is one sentence in the same `why` style.
- If a problem is only partly solved in the query that is actually used, say so in the heading and the
  paragraph, give the remaining cost, and add a `why` line "Open point.".

Index changes are changes too: the DDL is the code sample, the cost is the write overhead.

### 4. The result (`id="result"`)

Only after the new query has been run. Lead: "Same period, real database." A `tbl` with rows: time to run ·
processor time · memory reserved · rows in the result, old vs new, new in bold. Under it a `def` paragraph:
one sentence defining processor time, plus at most one sentence on anything the reader should know (small
spills, one-run measurement).

### 5. The new query (`id="query"`)

Lead: "Same N columns as the old query; the first lines hold the dates and the user." The script block with
the **complete query as the user runs it**, formatted (aligned columns, one clause per line, short comments
at the sub-query names). If the fix is an index, this section is "The index script" and holds the DDL.

### 6. Not tested yet (`id="open"`)

A `steps` list, no lead: repeat runs, other periods (one day, whole year), row-by-row comparison, anything
measured only on an earlier version of the query. Always present. Before the new query has been run, the
first item is the speed-up itself.

## Figures

No plan-shape diagrams, no operator names, no node ids in the report.

## Re-validation

When the user brings the plan of the query they actually run, the report describes **that** query. Extract
the sections of the existing report, replace the query block, re-measure the result table and header, and
rewrite each change to what the production query does, including any problem it keeps or only partly
solves; then rebuild with `--update`. The file keeps its name. Numbers measured on an earlier version go to
"Not tested yet" ("an earlier version of the new query took 16 seconds for the whole year").
