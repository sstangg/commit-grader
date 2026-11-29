# UI design

[← README](../README.md) · Source: `app.py`

## Layout

```
┌──────────────────────────────────────────────────────────────┐
│ [Open folder…]  ~/grading/ps4b · 42 files     ◆≤30m ▲≤1h ●≤1h30m │  toolbar
│ [ Search name, email, or GitHub (⌘F)                       ] │  search
├──────────────────────────────────────────────────────────────┤
│ Commits  Duration   Name             Email      GitHub       │  table
│ ▍ 1      0m  ◆      Jane Doe ✦ AI    jdoe       jdoe-gh      │  (fixed height)
├════════════════════ drag sash / ⇕ ═══════════════════════════┤
│ Commits  Duration   Jane Doe                               ⇕ │  details
│ 1        0m ◆       Email   jdoe          First  2026-…      │
│                     GitHub  jdoe-gh       Last   2026-…      │
│                     File    ps4b-….txt    Timezones -0500 …  │
├──────────────────────────────────────────────────────────────┤
│ * d87ff23:2026-…:jdoe:Jane Doe:Fix float bug                 │  log viewer
│ * e8ea3e4:…:[Classroom 50] …              (gray = excluded)  │  (takes the extra space)
└──────────────────────────────────────────────────────────────┘
```

## Visual hierarchy

| Level | Style | Elements |
|---|---|---|
| **1 Primary** | Bold, large, `TEXT` | Commits, Duration, commit message text |
| **2 Secondary** | Regular, `TEXT_2` | Name, email, GitHub, ✦ AI badge |
| **3 Tertiary** | Small, `TEXT_3` | Headings, legend, log metadata, excluded lines |

## Accessibility (WCAG 2.2 AA)

| Check | Rule | Enforced by |
|---|---|---|
| Text contrast ≥ 4.5:1 | 1.4.3 | `test_theme.py` |
| Borders and focus rings ≥ 3:1 | 1.4.11 | `test_theme.py` |
| Tiers not shown by color alone | 1.4.1 | shapes ◆ ▲ ● |
| Minimum font size | 13pt | font definitions |
| Keyboard | 2.1.1 | ⌘O · ⌘F · ↑↓ · Return/Space on the button |

The palette is fixed dark regardless of OS appearance, so tier tints read the same on every machine.

## Scrollbars

| State | Behavior |
|---|---|
| Content fits | Scrollbar hidden (matches macOS) |
| Content overflows | Native scrollbar shown |

> ⚠️ Tk on macOS can't recolor native scrollbars, so a visible scrollbar renders light. A custom-drawn scrollbar would fix that, but it isn't worth the code (YAGNI).
