# Commit Grader

> Local desktop tool for grading GitHub Classroom commit logs.
> Python standard library only · offline · nothing saved to disk

<!-- SCREENSHOT: main-window.gif (5–10s; a .png also works, just update the path)
     Click a row → type in search → click the Duration heading to sort.
     Capture from sample-data/ps4b only; never real students (FERPA). -->
![Main window](docs/images/main-window.gif)

## Quick start

```bash
python3 app.py [assignment_folder]          # run
python3 app.py sample-data/ps4b             # try it with sample data
python3 -m unittest test_parser test_theme  # test
```

## What it does

| | |
|---|---|
| 🔍 **Search** | by name, email local part or GitHub username |
| 🔢 **Count** | student commits, excluding `[Classroom 50]` and everything below it |
| ⏱ **Time** | top commit − earliest counted commit, excluding `[Classroom 50]` and everything below it |
| 🚩 **Flag** | ◆ ≤ 30m · ▲ ≤ 1h · ● ≤ 1h 30m · ✦ AI mention |
| 📄 **Read** | full log; message text bright, metadata gray |

## How it works

```mermaid
flowchart LR
    F[".txt folder"] -->|load_folder| S["Submission list<br/>(stats cached)"]
    S -->|search + sort| T[Table]
    T -->|click / ↑↓| D[Details + log viewer]
```

## Docs

| Doc | Read it for |
|---|---|
| [PRD](docs/PRD.md) | Problem, users, requirements, non-goals |
| [Architecture](docs/architecture.md) | Files, data flow, **caching**, redraw policy |
| [Parsing rules](docs/parsing-rules.md) | Cutoff, identity, duration, AI tags, timezones |
| [UI design](docs/ui-design.md) | Layout, visual hierarchy, accessibility |
| [Extending](docs/extending.md) | Where to change things, limitations |

## Files

```
app.py             Tkinter UI ──imports──▶ commit_parser.py   parsing + stats (no UI)
test_parser.py     parsing rules           test_theme.py      WCAG contrast
sample-data/ps4b/  6 made-up students: every tier, an AI mention, 0 commits (used by tests)
docs/              design docs + images/
```
