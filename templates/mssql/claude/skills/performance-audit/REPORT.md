# Performance audit report: sections

Common rules (file name, build script, language, brevity, markup of every piece) are in
`.claude/skills/report-builder/SKILL.md`. Read it first. This file lists only what is specific to this report.

Report type `performance-audit`, subject = the instance; it goes to the instance's reports folder (`--instance`).

## Sections, in order

### 1. Header

Eyebrow: server · performance audit · "since <restart date>". `h1`: the verdict in one line, e.g. "The
server waits for the <span class="accent">disk</span> most of the time" or "No performance problem found".
Chips: server, edition, uptime, date, number of user databases. Up to four small tiles (`kpis`): the share of
the top wait (`kpi hot` when it is a problem), and the one number that confirms each bottleneck (e.g. "38 ms"
/ "average time to read from disk").

### 2. Where the time goes (`id="waits"`)

Lead: "The server spent N% of its waiting time on <plain words> since <date>." One bars figure: one row per
wait group, plain label first ("Waiting for the disk"), the wait names in the tooltip, `hot` on the groups
that are findings. Under it a `def` paragraph defining "wait" in one sentence. If the 5-second sample
disagrees with the history, one sentence says so.

### 3. Problems (`id="problems"`)

Lead: "N problems, biggest first." One `cause` block per bottleneck, at most 5:

- `num` line: severity pill · the share ("41% of all waiting time").
- `h3`: the bottleneck in plain words ("Queries read far more data than the memory can hold").
- One paragraph: what happens and the number that proves it.
- `why` line "Caused by.": the queries by number ("Queries 1, 3 and 4"), each a link `<a href="#q1">`.
- `why` line "What to do.": the smallest effective change. `why` line "Cost." when it has one.

Then "Other checks, with no problem found" as a `checks` list: every resource and wait group that was
checked and is fine (memory, disk, tempdb, blocking, parallelism, settings), one line each with its number.

### 4. Top queries (`id="queries"`)

Lead: "The N queries that use the most <resource>. Ask to dig into one by its number." First a `tbl`:

| # | What it does | Database | Runs | Share of <resource> |

`#` links to the block (`<a href="#q1">1</a>`). "What it does" is one plain clause from reading the
statement ("counts posts per user"), not the SQL. Then one `cause` block per query, in the same order,
**with `id="q1"`, `id="q2"`, … on the block**:

- `num` line: "Query k · <expensive per run | cheap but runs N times an hour> · hash <query hash>". The
  hash is how the query is found again later; always present.
- `h3`: what the query does, plain words.
- One code sample (`snip`) with the statement text as cached, under ~25 lines, the line that causes the
  cost marked when Step 2 found one. Cap: "Database <name> · N runs · average T".
- `why` line "Why it is expensive.": one sentence, only when the plan was looked at.
- `why` line "Next step.": one sentence ("An execution plan analysis of this query would show the fix").

No full rewrite of a query here.

### 5. What to do, in order (`id="actions"`)

A `steps` list, highest effect first, at most 7 items: title = the action, text = the expected effect and
its cost. Actions that need the user's approval (settings, indexes) say so in the text.

### 6. The script (`id="script"`)

Only when there are ready-to-run changes (settings, an index proven by Step 2). The script block, in the
order of section 5, one comment line before each statement. Absent when every action is "analyze query k".

### 7. Not checked (`id="open"`)

A `steps` list: what the audit could not see (short uptime, a missing permission, queries no longer in the
cache, anything measured once). Always present.
