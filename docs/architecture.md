# Architecture

[← README](../README.md)

## Modules

```mermaid
flowchart LR
    subgraph UI["app.py (Tkinter)"]
        A[App]
    end
    subgraph Domain["commit_parser.py (no UI)"]
        L[load_folder] --> P[parse_text] --> S[Submission]
        H[message_start · ai_spans · format_minutes]
    end
    A -->|imports| L
    A -->|imports| H
    T1[test_parser.py] --> Domain
    T1 -.reads.-> SD[(sample-data/ps4b)]
    T2[test_theme.py] --> UI
```

- **One-way dependency:** `app → commit_parser`.
- **Headless reuse:** the parser never imports Tk, so a future CLI or CSV export imports it alone.

## Data model

```mermaid
classDiagram
    class Submission {
        path, raw, cutoff_line
        name, email, github
        commits: list~Commit~
        count / first / last  «property»
        minutes / tier / ai_tags / timezones / search_text  «cached»
    }
    class Commit {
        time (tz-aware)
        email, name, message
        extra_lines
    }
    Submission "1" --> "*" Commit : newest first
```

## Caching

> **In memory only · scoped to one opened folder · nothing written to disk.**

```mermaid
flowchart TB
    O[open_folder] -->|replaces| SUBS["App.subs<br/>list of Submission"]
    SUBS --> CP["@cached_property<br/>minutes · tier · ai_tags · timezones · search_text"]
    CP -->|read many times| R[sort · filter · render]
```

| Layer | Holds | Invalidated when |
|---|---|---|
| `Submission` `@cached_property` | derived stats | **Never:** a `Submission` doesn't change after parsing |
| `App.subs` | every parsed file | Every `open_folder` (re-open the folder to reload) |

| Decision | Why |
|---|---|
| Cache the derived stats | Read on every redraw; computed once per file instead of on every redraw |
| Don't cache `count` / `first` / `last` | Already O(1) |
| No file watching or mtime checks | Logs are exported snapshots (YAGNI) |

## Redraw policy

```mermaid
flowchart LR
    C[Row click / ↑↓] --> SR["_style_row<br/>old + new row only"] --> RD[render_detail]
    K[Search keystroke] --> DB["debounce<br/>SEARCH_DEBOUNCE_MS"] --> RT[render_table]
    SO[Sort click] --> RH[render_header] --> RT
    RT --> Y["keep yview<br/>(scroll position)"]
```

| Event | Cost |
|---|---|
| Select a row | 2 rows restyled + viewer rebuilt |
| Type in search | 1 table rebuild, after typing pauses |
| Sort | Header + table rebuild |
| Content fits / overflows | Scrollbar hidden / shown (`scrolled_text`) |

## Why a `tk.Text` table, not `ttk.Treeview`

| Need | Treeview | Tagged `Text` |
|---|---|---|
| Bold primary columns only | ❌ fonts are per row | ✅ |
| Tier tint across the row | ✅ | ✅ |
| Inline ✦ AI badge and tier glyph | ❌ | ✅ |
| Columns | built in | tab stops computed from `COLUMNS` |
