# Extending

[← README](../README.md)

## Where to change things

| Change | Edit | Then |
|---|---|---|
| Tier thresholds | `TIERS` | The legend updates itself · update `Tiers` tests |
| Sample scenarios | add a `.txt` file to `sample-data/ps4b/` | Keep the names made up (FERPA) |
| New AI model | `AI_WORDS` | Add match and non-match cases to `AiTags` |
| New timezone name | `TZ_NAMES` | — |
| New table column | `COLUMNS`, `SORT_KEYS`, `render_table` insert | — |
| Palette | color constants in `app.py` | Run `test_theme.py` |
| Export / CLI | import `load_folder` from `commit_parser` | **Don't** import `app` |

## Known limitations

| Limitation | Impact |
|---|---|
| AI tags are a hint | False positives from names or other meanings ("Claude") |
| Duration = span between commits | Not actual working time |
| Every row is rendered | Fine for hundreds of files; thousands would need virtualized rows |
| No reload on file change | Re-open the folder |
