# Index tuning report: sections

Common rules (file name, build script, language, brevity, markup of every piece) are in
`.claude/skills/report-builder/SKILL.md`. Read it first. This file lists only what is specific to this report.

Report type `index-tuning`, subject = the database, or database.table for a single table; it goes to the instance's reports folder (`--instance`).

Define "index" once, in the first lead ("An index is a sorted copy of some columns that lets SQL Server find
rows without reading the whole table."). Say "indexes nothing reads" for unused, "the same index two times"
for duplicates, "scattered on disk" for fragmented.

## Sections, in order

### 1. Header

Eyebrow: database · index tuning. `h1`: the net result in one line, e.g. "<span class="accent">5 indexes
to drop</span>, 3 to add, 4 to rebuild". Chips: server, database, edition, uptime (usage numbers count from
the last restart), date. Small tiles (`kpis`): to drop, to add, to rebuild, and the disk space freed.

### 2. Indexes to remove (`id="drop"`)

Lead: "These indexes are written at every change but nothing reads them." One `tbl`:

| Table | Index | Reads | Writes | Size |

Under it one `cause` block per duplicate pair that needs explaining, with a code sample of the two
definitions and the shared columns marked. With an uptime under ~30 days add a `why` line "Open point.":
the index may serve a monthly job that has not run yet.

### 3. Indexes to add (`id="add"`)

One `cause` block per new or widened index, highest effect first:

- `num` line: "Index k · table <name> · about N queries a day would use it".
- `h3`: what it speeds up, plain words ("Finding a user's posts by date").
- One paragraph: what happens today without it.
- Code sample: the `CREATE INDEX` statement, key columns and included columns marked and explained.
- `why` line "Cost.": the write overhead and the size, one sentence.
- When an existing index is widened instead of adding a new one, the `h3` says so.

### 4. Indexes to rebuild (`id="rebuild"`)

One `tbl`: | Table | Index | Scattered | Size | Action |. Lead defines the term in one sentence.

### 5. Effect per table (`id="net"`)

One `tbl`: | Table | Indexes today | After | Change |, only for tables that both gain and lose indexes, so
the reader sees the write cost does not grow. Absent otherwise.

Then "Other checks, with no problem found" as a `checks` list.

### 6. The script (`id="script"`)

The script block: the complete ordered script (drop, create, rebuild), one comment line before each
statement. First comment lines: run on a test copy first; every index slows writes.

### 7. Not checked (`id="open"`)

A `steps` list: short uptime, tables skipped as too small, missing permissions. Always present.
