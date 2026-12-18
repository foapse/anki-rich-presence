**client_id**: The Application ID from the Discord Developer Portal. The application's name ("Anki") is what Discord shows as the activity.

**activity_type**: The verb in front of "Anki": `"playing"` (Playing Anki), `"listening"` (Listening to Anki), `"watching"` (Watching Anki) or `"competing"` (Competing in Anki).

**show_deck_name**: Show the deck name as the second line.

**show_when_idle**: While you're on the deck list, show an activity (`true`) or nothing (`false`).

**phrase_rotation_minutes**: How often a new random phrase is picked. `0` = only when the activity or deck changes.

**activities**: Random phrases per activity. `{lang}` becomes the deck's language, e.g. "Is grinding Chinese". Phrases with `{lang}` are skipped when no language is known.

- `review`: studying cards
- `overview`: deck selected, before studying
- `idle`: deck list
- `adding`: Add Cards window
- `browsing`: card browser
- `editing`: editing the current card
- `stats`: statistics
- `options`: deck options, preferences
- `addons`: add-on manager

**auto_detect**: Detect the language from the deck name ("Chinese", "Chinesisch", "HSK", "日本語", ...).

**skip_languages**: Languages that auto-detection ignores, e.g. your native language, so that "English - German" is detected as English: `["german"]`.

**deck_languages**: Manual mapping, takes priority over auto-detection and also applies to subdecks:

```json
"deck_languages": {
    "My Vocab": "chinese",
    "Uni::Semester 2": "japanese",
    "Klingon": {"name": "Klingon", "flag": "https://example.com/klingon.png"},
    "Geography": ""
}
```

A value can be a language name, an object with your own `name` and `flag` (2-letter country code or image URL), or `""` for no language.

**anki_icon**: URL of the large image.

Flags: [circle-flags](https://github.com/HatScripts/circle-flags) (MIT).
