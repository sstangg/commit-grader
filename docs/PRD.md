# PRD: Commit Grader

[← README](../README.md)

## Problem

Graders review one `.txt` commit log per student per assignment and, for each one, work out by hand:

- how many real commits there are
- how long the student worked
- whether the work looks rushed or AI-assisted

That doesn't scale to a class.

## Users

**CS graders and TAs** on a laptop, working through **one assignment folder** at a time.

## Use cases

| # | Goal | Flow |
|---|---|---|
| 1 | Triage rushed work | Open folder → sort Duration ↑ → review the ◆ red rows first |
| 2 | Answer a grade email | Search the student → read their log |
| 3 | Check AI use | Spot the ✦ AI badge → open the student → read the highlighted words |
| 4 | Explain an odd duration | Check the Timezones field for travel or a second machine |

## Requirements

| # | Requirement | Status |
|---|---|---|
| R1 | Open a folder of `*.txt` logs | ✅ |
| R2 | Search by name, email local part or GitHub username | ✅ |
| R3 | Count commits, excluding `[Classroom 50]` and everything below it | ✅ |
| R4 | Duration = top commit − earliest counted commit | ✅ |
| R5 | Sort by any column; Commits and Duration are the primary columns | ✅ |
| R6 | Flag ≤ 30m red · ≤ 1h orange · ≤ 1h 30m yellow | ✅ |
| R7 | Flag AI-model mentions (ignoring case and spacing) | ✅ |
| R8 | Full raw log, with message text over metadata | ✅ |
| R9 | First and last times, plus the timezones used | ✅ |
| R10 | Data never leaves the machine | ✅ no network code |
| R11 | Dark UI, WCAG 2.2 AA, tiers not shown by color alone | ✅ |

## Non-goals

- ❌ Writing grades or exporting files
- ❌ Comparing across assignments
- ❌ Fetching from GitHub
- ❌ Editing logs
- ❌ Multi-user use
