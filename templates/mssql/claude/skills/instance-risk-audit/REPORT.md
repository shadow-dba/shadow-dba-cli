# Instance risk audit report: sections

Common rules (file name, build script, language, brevity, markup of every piece) are in
`.claude/skills/report-builder/SKILL.md`. Read it first. This file lists only what is specific to this report.

Report type `instance-risk-audit`, subject = the instance; it goes to the instance's reports folder (`--instance`).

## Sections, in order

### 1. Header

Eyebrow: server · instance risk audit. `h1`: "Health score <span class="accent">42 of 100</span>: at risk"
(the label from the score table in SKILL.md). Chips: server, version and build, edition (with its CPU/memory
cap for Web/Express), number of user databases, date. Small tiles (`kpis`): the score (`kpi hot` under 60),
the count of critical findings, of warnings, of standing risks.

### 2. Urgent findings (`id="urgent"`)

Lead: "N findings need action now." One `cause` block per critical finding and per warning, critical first:

- `num` line: severity pill · scope ("database StackOverflow", "3 databases", "the instance").
- `h3`: the finding in plain words ("One database has no log backup for 3 days").
- One paragraph: the observed value and the limit it breaks.
- `why` line "Why it matters.": what breaks or is lost if it stays ("A crash today loses up to 3 days of
  data").
- `why` line "What to do.": one sentence.
- A bars figure only where it replaces words (age of last backup vs target, drive space used vs free).

Absent when there is nothing critical and no warning; the header then says so.

### 3. What to do, in order (`id="actions"`)

A `steps` list the DBA runs top to bottom, at most 7 items. Title = the action, text = the effect. This is
the highest-value section; never drop it.

### 4. Standing risks (`id="risks"`)

Lead: "Deviations from good practice. No outage now; each one costs later." One `tbl`, one row per
finding group:

| Finding | Why it matters | Scope | What to do |

"Scope" aggregates ("12 of 12 databases", "3 databases, worst: StackOverflow"). Then "Checks with no
problem found" as a `checks` list, one line per area that passed (backups, corruption check, alerts, admin
logins, tempdb, storage, settings).

### 5. The script (`id="script"`)

The script block with the ready-to-run fixes, in the order of section 3, then the standing risks. One comment
line before each statement. Statements that need a decision (dropping a login, changing the recovery
model) are commented out, with the decision named in the comment. Absent when nothing can be scripted.

### 6. Not checked (`id="open"`)

A `steps` list: checks that could not run (missing permission), settings no tool reads (failsafe operator,
Agent registry settings), a patch level that could not be verified. Always present.
