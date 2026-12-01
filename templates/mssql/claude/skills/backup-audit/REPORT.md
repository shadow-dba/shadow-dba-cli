# Backup audit report: sections

Common rules (file name, build script, language, brevity, markup of every piece) are in
`.claude/skills/report-builder/SKILL.md`. Read it first. This file lists only what is specific to this report.

Report type `backup-audit`, subject = the instance; it goes to the instance's reports folder (`--instance`).

The report answers one question: if this server died now, how much would be lost and how fast could it be
back. Say "data loss window" for RPO and "time to restore" for RTO, each defined once.

## Sections, in order

### 1. Header

Eyebrow: server · backup audit. `h1`: the answer in one line, e.g. "A crash now would lose up to
<span class="accent">3 days</span> of data in one database" or "Every database can be restored to the last
15 minutes". Chips: server, number of user databases, date. Two big tiles: the worst data loss window
(`kpi hot` when over target) and the number of databases at risk out of the total.

### 2. Findings (`id="findings"`)

Lead: "N problems, biggest loss first." One `cause` block per finding:

- `num` line: severity pill · scope ("database StackOverflow", "4 databases").
- `h3`: plain words ("The full backup exists only on the server's own disk").
- One paragraph: what was found and the number.
- `why` line "Why it matters.": what is lost in a crash.
- `why` line "What to do.": one sentence.
- A bars figure for backup age vs target when it replaces words ("Target" / "Today").

Then "Other checks, with no problem found" as a `checks` list (chain complete, destination offsite, server
name matches the backup history, log backups running).

### 3. Per database (`id="databases"`)

One `tbl`, databases at risk first; healthy databases collapsed into one last row ("9 other databases").

| Database | Last full backup | Last log backup | Data loss window | Where it is stored |

`nm` class on the database name; the recovery model goes under it in a `<span>`.

### 4. What to do, in order (`id="actions"`)

A `steps` list, at most 7 items.

### 5. The script (`id="script"`)

The script block: backup commands or job fixes for the findings, one comment line before each. Paths and
schedules that only the user knows are placeholders in `<angle brackets>`, named in the comment. Absent
when nothing can be scripted.

### 6. Not checked (`id="open"`)

A `steps` list. Always present; the first item is the restore test when none could be found ("No restore
test was found. A backup is proven only by restoring it.").
