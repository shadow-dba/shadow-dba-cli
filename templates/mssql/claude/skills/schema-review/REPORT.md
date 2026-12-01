# Schema review report: sections

Common rules (file name, build script, language, brevity, markup of every piece) are in
`.claude/skills/report-builder/SKILL.md`. Read it first. This file lists only what is specific to this report.

Report type `schema-review`, subject = the database, or database.table for a single table; it goes to the instance's reports folder (`--instance`).

The reader may be a developer's manager: every design term gets its one-clause meaning ("a primary key, the
column that identifies each row").

## Sections, in order

### 1. Header

Eyebrow: database · schema review · scope ("12 largest tables" or the table name). `h1`: the verdict in
one line, e.g. "<span class="accent">2 tables</span> can lose or duplicate data today". Chips: server,
database, number of tables reviewed, date. Small tiles (`kpis`): critical, warning, standing risk counts.

### 2. Findings (`id="findings"`)

Lead: "N problems, most serious first." One `cause` block per critical finding and per warning, at most 7:

- `num` line: severity pill · table name and its size ("dbo.Votes · 52 million rows").
- `h3`: plain words ("The table has no column that identifies a row").
- One paragraph: what was found, with the number.
- `why` line "Why it matters.": what goes wrong, concretely.
- Code sample: the part of the table definition that shows the problem (the column, the key), marked. Or
  a bars figure for capacity findings (identity range used vs total).
- `why` line "What to do.": one sentence; "Cost." when the change rewrites a large table.

### 3. Design debt (`id="debt"`)

Lead: "Works today, costs later." One `tbl`, one row per finding group:

| Finding | Why it matters | Where | What to do |

Then "Other checks, with no problem found" as a `checks` list (keys, foreign keys, data types, text sort
rules, identity ranges, row width).

### 4. The script (`id="script"`)

The script block: the fix statements the review tools returned plus the DDL for the findings, most serious
first, one comment line before each. First comment line: apply on a test copy first. Changes that rewrite
a large table are commented out with the reason.

### 5. Not checked (`id="open"`)

A `steps` list: tables outside the reviewed set, relationships guessed from column names that need a
person to confirm, missing permissions. Always present.
