# Parsing rules

[← README](../README.md) · Source: `commit_parser.py`

## Input

```
* <hash>:<YYYY-MM-DD HH:MM:SS ±ZZZZ>:<email local part>:<name>:<message>
| <continuation of the message above>
```

- The file is ordered **newest first**.
- The filename is `<assignment>-<email local part>-<github>.txt`.

## Counted vs excluded

```
* d87ff23:2026-11-18 13:45:35 -0500:jdoe:Jane Doe:Fix float bug      ◀ counted (top = "last")
|
* 1a2b3c4:2026-11-17 09:10:00 -0500:jdoe:Jane Doe:Start part 1       ◀ counted (earliest = "first")
|
* e8ea3e4:2026-11-15 23:02:37 -0500:…:[Classroom 50] Open Feedback…  ◀ cutoff: excluded
| [skip ci]                                                           ◀ excluded
* be01061:2026-11-15 23:02:33 -0500:…:Initial commit                  ◀ excluded
```

<!-- SCREENSHOT: log-viewer.png
     Lower panel for a student with 2+ commits: bright message text, gray metadata,
     gray excluded lines at the bottom, and the "Excluded from counts" note.
     Capture from sample-data/ps4b only; never real students (FERPA). -->
![Log viewer](images/log-viewer.png)

## Field rules

| Field | Source | Notes |
|---|---|---|
| **Commits** | `*` lines above the cutoff | Non-empty `\|` lines are appended to the commit above |
| **Duration** | top − earliest counted | Timezone-aware, floored to minutes · 1 commit = `0m` · 0 commits = `—` |
| **Tier** | Duration | ◆ ≤ 30m (or 0 commits) · ▲ ≤ 1h · ● ≤ 1h 30m · else none |
| **Email** | top student commit | Falls back to the bot email with `<digits>+` stripped |
| **Name** | top student commit | Falls back to the GitHub username |
| **GitHub** | filename | Split after the known email (both may contain `-`); fallback: last segment |
| **Timezones** | offsets of counted commits | `TZ_NAMES` lists candidates (`-0500` → `EST / CDT`) |

> ⚠️ **Bot commits aren't trusted for identity.** Their email can carry a `<digits>+` prefix, and their name field may be junk (for example `13`). Stray quote characters (`“`) at either end of the email and name fields are stripped.

## Identity resolution

```mermaid
flowchart TD
    A{Student commits?} -->|yes| B[email, name ← top commit]
    A -->|no| C["email ← bot email minus &lt;digits&gt;+<br/>name ← GitHub username"]
    B --> D[GitHub ← filename after '-email-']
    C --> D
    D -->|no match| E[GitHub ← last '-' segment]
```

## AI tags

| Rule | Example |
|---|---|
| Ignores case | `CLAUDE` ✅ |
| `[\s._-]*` allowed between word parts | `chat gpt`, `Chat-GPT`, `Deep_Seek` ✅ |
| No letters or digits glued on | `claudette`, `openair` ❌ |
| Scans counted messages only | names and bot lines are never scanned |

Models: ChatGPT/GPT · OpenAI · Claude/Anthropic · Gemini · Bard · Copilot · Llama · Mistral · DeepSeek · Perplexity
