---
name: report-builder
description: Shared rules and HTML template for every report this workspace writes — file name and folder, language, brevity, visual pieces (problem blocks, marked code samples, bars, tables, script block). Used by exec-plan-analysis, performance-audit, instance-risk-audit, backup-audit, index-tuning and schema-review at their report step. Also use when the user says "make a report", "write this up as a report", "put the findings in a report".
---

# Building a report

Every full analysis in this workspace ends with one self-contained HTML file. This skill holds what all
reports share. The skill that did the analysis has its own `REPORT.md` with the sections of its report; read
both before writing.

The report is the only deliverable: it holds everything the reader needs. The chat message after it is one
line with the link; see "The chat message after a report" at the end. This is a hard rule.

No report for a firefight (`performance-triage`) or a narrow question one check answers ("when was the last
backup of X?"): answer those in chat.

## Reader

Written first for a **non-technical reader whose first language is not English** (for example, the user's
manager): what is wrong, what it risks or costs, what to do. One section at the end holds the ready-to-run
script for the DBA. The technical trail (tool names, DMV names, node ids) stays out of the report.

## File name and folder

`<YYYY-MM-DD>_<report type>_<subject>.html`. The build script composes the name; pass the parts.

| Skill | Report type | Subject | Goes to |
|---|---|---|---|
| exec-plan-analysis | `query-optimization` | short case name | the case folder (`--dir`) |
| performance-audit | `performance-audit` | instance | the instance's reports folder (`--instance`) |
| instance-risk-audit | `instance-risk-audit` | instance | the instance's reports folder (`--instance`) |
| backup-audit | `backup-audit` | instance | the instance's reports folder (`--instance`) |
| index-tuning | `index-tuning` | database, or database.table | the instance's reports folder (`--instance`) |
| schema-review | `schema-review` | database, or database.table | the instance's reports folder (`--instance`) |

**Never write the name of the top folder yourself.** The build script owns it (it differs between
workspaces). Everything a skill saves lives under `<instance folder>`, which the script prints:

```
python3 -I .claude/skills/report-builder/scripts/build_report.py root --instance "<server name>"
```

Audit reports go to `<instance folder>/reports/` (the script does this for `--instance`); a query case is a
folder `<instance folder>/<YYYY-MM-DD>_<database>_<short_case>/`. The server name comes from
`mssql_server_version`. The date is the day of the analysis. A new audit on another day is a new file, so the folder keeps the history. The same audit
repeated on the same day replaces that day's file.

## How to build it

Never read, copy or edit `template.html` (fonts and CSS, about 200 KB). Write only the sections:

1. Write the `<section>` blocks to a fragment file, `<instance folder>/sections.html` (or
   `<case folder>/sections.html`). Nothing else in it: no `<html>`, `<head>`, `<style>`, `<script>`.
2. Build, from the project root:

```
python3 -I .claude/skills/report-builder/scripts/build_report.py build --sections <fragment> \
  --instance "<server name>" --type <report type> --subject <subject> --title "<title>" --description "<one sentence>"
```

   For a query case pass `--dir <case folder>` instead of `--instance`.

   It prints the path of the report and deletes the fragment.
3. To change an existing report (re-validation, a correction): never edit the HTML. Extract, edit, rebuild:

```
python3 -I .claude/skills/report-builder/scripts/build_report.py extract <report.html> --to <fragment>
python3 -I .claude/skills/report-builder/scripts/build_report.py build --sections <fragment> --update <report.html>
```

`--title`: 2–4 words naming the case, e.g. `Top Posts Report`, `Backup Audit`. `--description`: one neutral
sentence with the main result.

## Language

- **Neutral and impersonal.** No "we", "our", "I". No selling ("10× faster!", "dramatic"). State what is.
- **Simple English.** Short sentences. Common words. One idea per sentence. Numbers written as the reader
  says them: "2 million users", "65 thousand rows", "7.6 seconds", "3 days".
- **Define a term the first time it appears, in the sentence itself**, then use it: query, index,
  statistics, backup chain, transaction log, memory grant ("memory reserved"), processor time, wait.
- **Never name a feature or setting without a clause saying why the reader should care.** The reader never
  has to search the web to understand a finding.
- **Never use:** CTE, operator, node id, DOP, cardinality, spool, hash/merge/nested loops, RID, seek/scan
  (say "reads the table by date" / "reads the whole table"), DMV, optimizer (say "SQL Server"), tool names.
  Wait type names (`PAGEIOLATCH_SH`) appear only in mono after the plain words ("waiting for the disk").
- **No invented labels** ("variant B", "node 43"). **No obvious instructions** (how to copy, how to open
  SSMS). No "your decision" section.
- Every number comes from the server, the plan or the plan cache, read in this session. Say "about" when it
  is rounded. A check that could not run (missing permission) is written as "not checked", never as healthy.
- Examples and names come from the user's server. Never invent object names.

## Brevity (the top requirement)

Brevity and simplicity matter more than completeness. The reader skims; every extra sentence hides the point.

- **Say each fact once.** Text next to a figure does not restate its values; a paragraph does not repeat
  the notes under a code sample.
- **Hard limits:** problem paragraph ≤ 3 short sentences · change or action paragraph ≤ 2 · `why` line 1
  sentence · section lead 1 sentence · code note 1 sentence · `checks` line ≤ 1 sentence · `steps` item ≤ 2
  sentences · table cell ≤ 1 sentence.
- **No background** beyond the one sentence that makes the cause understandable.
- **One figure per problem at most**, and only when it replaces words.
- **At most 7 problem blocks.** More findings of low severity go into one table, grouped (one row for "12
  databases", not 12 rows).
- A section is present only if it carries something. A check that found nothing is one line in the
  "Other checks" list, never a section.
- Before building, re-read each block and cut every sentence whose removal loses nothing.

## Pieces

All classes are in the template. No inline styles except `--w` on bars. No external resources. Escape `<`,
`>`, `&` in every code block. Use `class="reveal"` (fade-in on scroll) exactly where the samples below show
it.

### Header (always first)

```html
<section class="section hero simple">
  <div class="wrap">
    <div class="hero-copy">
      <span class="eyebrow">StackOverflow · top posts report · one query</span>
      <h1>Top posts report: from 23 seconds to <span class="accent">2 seconds</span></h1>
      <div class="meta-row">
        <span class="chip">SQLPROD01</span><span class="chip">2026-11-25</span>
      </div>
    </div>
    <div class="big">
      <div class="kpi hot"><span class="v">23<small>s</small></span><span class="l">old query</span></div>
      <div class="kpi"><span class="v">2<small>s</small></span><span class="l">new query</span></div>
    </div>
  </div>
</section>
```

Eyebrow: scope, lower case, parts joined by ` · `. `h1`: the result in one line, the key number or word in
`accent`. **No paragraph under the `h1`.** Chips: server, database, date, period measured. Two tiles (`big`),
or up to four small ones (`<div class="kpis">` instead of `big`); `kpi hot` marks the bad number.

### Section

```html
<section class="section simple" id="why" data-nav="why it was slow">
  <div class="wrap">
    <div class="section-head reveal">
      <h2>Why it was slow<span class="dot">.</span></h2>
      <p class="lead-text">3 problems explain 20 of the 23 seconds.</p>
    </div>
    …blocks…
  </div>
</section>
```

`id` and `data-nav` (lower case, 1–4 words) make the link in the top bar. The lead is one sentence or absent.

### Problem or change block (`cause`)

```html
<div class="cause reveal">
  <span class="num">Problem 1 · about 7 of the 23 seconds</span>
  <h3>The same work is done two times</h3>
  <p>One paragraph, at most 3 short sentences.</p>
  …one figure and/or one code sample…
  <p class="why"><b>Why this removes the problem.</b> One sentence.</p>
</div>
```

`num` line: "<Problem|Change|Finding|Query> k · <share, role or scope>". In audits the `num` line starts with
the severity pill: `<span class="pill hot">critical</span>`, `<span class="pill solid">warning</span>` or
`<span class="pill">standing risk</span>`, then ` · ` and the scope ("3 databases"). Critical means data
loss, corruption or an outage; warning means higher risk but no outage now; standing risk is a deviation
from good practice. `why` lines (`<b>` label + one sentence) carry "Why it matters.", "What to do.",
"Cost.", "Open point.".

### Code sample (`snip`)

```html
<div class="snip">
  <p class="cap">Old query · what this sample shows</p>
<pre>with UserPosts as (
<span class="hl"><span class="m">1</span>    SELECT p.OwnerUserId, COUNT(*) AS Posts</span>
    FROM dbo.Posts AS p
    <span class="c">(9 more columns)</span>
<span class="hl"><span class="m">2</span>where p.OwnerUserId = 22656;</span></pre>
  <ol class="notes">
    <li><span class="m">1</span><span>What this line does, in one sentence.</span></li>
    <li><span class="m">2</span><span>…</span></li>
  </ol>
</div>
```

- Lines are **complete and real**, copied from the query or script. Never `...` inside a line. Skipped parts
  are a plain-English comment line in parentheses: `(9 more columns)`, `(the same pattern for comments)`.
- Mark the lines that carry the point with a numbered circle (`m`) on a solid band (`hl`). The same number
  explains the line in the `notes` list. Several lines may share a number when they make one point.
- Mark what the explanation talks about, not the lines around it.
- Under ~25 lines. Only letter case of keywords may differ from the user's text; nothing else is reworded.

### Bars (`fig plain`)

```html
<div class="fig plain">
  <div class="bars">
    <div class="bar-row"><span class="bl">Guess</span><span class="track"><span class="fill" style="--w:4%" tabindex="0" data-tip="SQL Server expected 65 thousand rows"></span></span><span class="bv">65 thousand</span></div>
    <div class="bar-row"><span class="bl">Real</span><span class="track"><span class="fill hot" style="--w:100%" tabindex="0" data-tip="1.6 million rows were read"></span></span><span class="bv">1.6 million</span></div>
  </div>
</div>
```

`--w` is the percentage of the row's maximum; `hot` on the bad side; every bar carries its value in `bv`.
Labels are words the reader uses ("Guess", "Real", "Read", "Kept", "Target", "Today").

Duplicated work uses the `twice` diagram:

```html
<div class="fig plain"><div class="twice">
  <div class="twice-row"><span class="twice-l">first time</span><div class="twice-boxes"><i>read posts</i><i>count by user</i></div></div>
  <div class="twice-row"><span class="twice-l">second time</span><div class="twice-boxes bad"><i>read posts</i><i>count by user</i></div></div>
</div><p class="twice-cap">One sentence.</p></div>
```

### Table (`tbl`)

```html
<div class="tbl-wrap reveal"><table class="tbl">
  <thead><tr><th>Finding</th><th>Why it matters</th><th>Scope</th><th>What to do</th></tr></thead>
  <tbody><tr><td>…</td><td>…</td><td class="nm">12 of 12 databases</td><td>…</td></tr></tbody>
</table></div>
<p class="def">One sentence defining a term used in the table.</p>
```

At most 5 columns. `nm` for names and numbers (mono). In a before/after table the new value is in `<b>`.

### Checks with no problem (`checks`)

```html
<h3>Other checks, with no problem found</h3>
<ul class="checks reveal">
  <li><span class="k">statistics</span><span>Updated 2 days ago; the row counts match the table.</span></li>
</ul>
```

Always present when anything was checked and found fine: it shows what the analysis covered.

### Ordered steps (`steps`)

```html
<ol class="steps reveal">
  <li><span class="n">01</span><div><b>Short title</b>At most 2 sentences.</div></li>
</ol>
```

Used for "What to do, in order" and for the closing "Not tested yet" / "Not checked" list.

### The script (at most one per report)

```html
<div class="console code-console reveal">
  <div class="console-bar">
    <span class="dots"><i></i><i></i><i></i></span>
    <span class="console-title">the new query</span>
    <button class="replay" id="copy-sql" type="button"><span>copy</span></button>
  </div>
<pre class="sql" id="sql">SELECT …</pre>
</div>
```

The complete, formatted, ready-to-run text: the new query, or the fix script in the order it should run,
with a one-line comment before each statement saying what it does. The template colors it and wires the
copy button. This is the only copy: never leave a separate `.sql` file for it. Scripts change the server
only when the user runs them; nothing in a report is applied by the skill.

## The chat message after a report (hard rule)

The last message of the run is exactly this, and nothing before or after it:

```
Report: [<file name>](<path>)
```

- **No summary.** No verdict, no numbers, no list of findings, no "nothing was changed", no description of
  what the report holds. The user opens the report.
- **Everything goes in the report, including decisions.** A fix that needs the user's choice, its trade-off
  and a possible next step belong in "What to do" and "Not checked", never in chat.
- **At most one extra line**, and only when the work cannot continue without the user's answer (a missing
  permission, a file the user must provide): one question, at most 15 words, no explanation.
- If the user asked a direct question that the report does not answer, answer it in one sentence.

Wrong: "The audit is finished. The main problem is locking: 59% of the waiting time…" followed by the link.
Right: `Report: [2026-11-25_performance-audit_SQLPROD01.html](<path the build printed>)`
