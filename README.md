# Anki Rich Presence

[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)
![Anki 25.x](https://img.shields.io/badge/Anki-25.x-4f8ff7)
![No dependencies](https://img.shields.io/badge/dependencies-none-brightgreen)

An Anki add-on that shows what you're studying as your Discord status: the deck you're in, a round flag for the
language you're learning, and a rotating set of status lines that range from honest to slightly unhinged.

```
Playing Anki                                   [Anki logo + 🇨🇳 flag]
Is in a toxic relationship with Chinese
Chinese › HSK 1
00:12:34 elapsed
```

## Features

- **Deck and language at a glance**: the deck name as the second line, the Anki logo as the large image and the
  language's flag as the small round badge.
- **Automatic language detection** from deck names in English, German and native scripts
  (`Chinese`, `Chinesisch`, `HSK 3`, `日本語`, `Koreanisch`, ...). Subdecks inherit the language of their parent.
- **39 languages** with round flags that fit Discord's circular badge.
- **Nine activities**: reviewing, deck overview, deck list, adding cards, browsing, editing, statistics, options and
  the add-on manager, each with its own pool of random phrases.
- **Fully configurable**: write your own phrases, map decks to languages, switch "Playing" to "Competing in",
  or hide the deck name.
- **No dependencies**: talks to Discord's local IPC socket directly, nothing else to install.
  If Discord starts after Anki, the add-on connects automatically.

## Installation

1. Download `anki_rich_presence.ankiaddon` from the [latest release](../../releases/latest).
2. Double-click it, or in Anki go to **Tools → Add-ons → Install from file…**
3. Set up a Discord application (below), then restart Anki. Make sure the Discord **desktop app** is running.

### Discord application (one-time, ~2 minutes)

Discord only shows a custom activity for a registered application, so you need one of your own:

1. Open the [Discord Developer Portal](https://discord.com/developers/applications) and click **New Application**.
2. Name it **Anki**. This name is what Discord shows ("Playing **Anki**").
3. Optional: upload an app icon under **General Information**.
4. Copy the **Application ID**.
5. In Anki, open **Tools → Add-ons**, select *Anki Rich Presence*, click **Config** and paste the ID into
   `client_id`.

Nothing needs to be uploaded under *Rich Presence → Art Assets*: the logo and flags are loaded from URLs.

### From source

```bash
git clone https://github.com/foapse/anki-rich-presence.git
cd anki-rich-presence
python build.py   # creates anki_rich_presence.ankiaddon
```

For development, link the add-on folder into Anki's add-on directory instead, so changes apply after a restart:

```powershell
# Windows (PowerShell, Anki closed)
New-Item -ItemType Junction -Path "$env:APPDATA\Anki2\addons21\anki_rich_presence" -Target "$PWD\anki_rich_presence"
```

```bash
# Linux
ln -s "$PWD/anki_rich_presence" ~/.local/share/Anki2/addons21/anki_rich_presence
# macOS
ln -s "$PWD/anki_rich_presence" ~/Library/Application\ Support/Anki2/addons21/anki_rich_presence
```

## Activities

| Activity    | When                        | Example                                    | Deck + flag |
|-------------|-----------------------------|--------------------------------------------|:-----------:|
| `review`    | Studying cards              | Is pressing 'Again' on Japanese            | ✓ |
| `overview`  | Deck selected, not started  | Is counting due Chinese cards in fear      | ✓ |
| `idle`      | Deck list                   | Is procrastinating in Anki                 |   |
| `adding`    | Add Cards window            | Is adding cards they'll regret tomorrow    | ✓ |
| `browsing`  | Card browser                | Is judging their old cards                 |   |
| `editing`   | Editing the current card    | Is editing a card for the 5th time         |   |
| `stats`     | Statistics                  | Is flexing their review count              |   |
| `options`   | Deck options, preferences   | Is min-maxing the algorithm                |   |
| `addons`    | Add-on manager              | Is installing even more add-ons            |   |

The add-on checks which Anki window is in front every two seconds. While Anki is in the background, the last
activity stays.

## Configuration

Open **Tools → Add-ons**, select *Anki Rich Presence* and click **Config**. Changes apply immediately.

| Key                       | Default     | Description |
|---------------------------|-------------|-------------|
| `client_id`               | `""`        | Your Discord Application ID, see [Discord application](#discord-application-one-time-2-minutes). |
| `activity_type`           | `"playing"` | `"playing"`, `"listening"`, `"watching"` or `"competing"`. |
| `show_deck_name`          | `true`      | Show the deck name as the second line. |
| `show_when_idle`          | `true`      | Show an activity while you're on the deck list. |
| `phrase_rotation_minutes` | `10`        | Pick a new random phrase every N minutes. `0` = only when the activity or deck changes. |
| `activities`              | see config  | Phrase pools per activity. `{lang}` is replaced by the language name. |
| `auto_detect`             | `true`      | Detect the language from deck names. |
| `skip_languages`          | `[]`        | Languages auto-detection ignores, typically your native language. |
| `deck_languages`          | `{}`        | Manual deck → language mapping, takes priority over auto-detection. |
| `anki_icon`               | Anki logo   | URL of the large image. |

### Phrases

Phrases containing `{lang}` are only used when the deck's language is known, so you can mix both kinds freely:

```json
"activities": {
    "review": [
        "Is grinding {lang}",
        "Is losing a fight against {lang} particles",
        "Is clicking 'Good' and hoping"
    ]
}
```

### Deck languages

If auto-detection gets a deck wrong, or the deck name doesn't mention the language, map it manually.
Mappings apply to subdecks too, and the most specific match wins:

```json
"deck_languages": {
    "My Vocab": "chinese",
    "University::Semester 2": "japanese",
    "Klingon": {"name": "Klingon", "flag": "https://example.com/klingon.png"},
    "Geography": ""
}
```

A value can be a language name, an object with your own `name` and `flag` (a two-letter country code or an image
URL), or `""` for no language.

If your deck names contain your native language as well (`English - German`), add it to `skip_languages` so the
right one is picked:

```json
"skip_languages": ["german"]
```

## Supported languages

| Region | Languages |
|---|---|
| Asia | Chinese, Cantonese, Japanese, Korean, Vietnamese, Thai, Indonesian, Malay, Tagalog, Hindi |
| Western Europe | English, German, French, Spanish, Italian, Portuguese, Brazilian Portuguese, Dutch, Latin |
| Northern Europe | Swedish, Norwegian, Danish, Finnish, Icelandic |
| Eastern Europe | Russian, Ukrainian, Polish, Czech, Hungarian, Romanian, Bulgarian, Croatian, Serbian, Greek |
| Middle East & Africa | Turkish, Arabic, Hebrew, Persian, Swahili |

Missing one? Add it via `deck_languages`, or open a pull request against
[`languages.py`](anki_rich_presence/languages.py).

## Troubleshooting

**Nothing shows up in Discord**
- Check that `client_id` is set in the add-on config. Without it, Anki shows a hint on startup.
- Rich Presence only works with the Discord **desktop app**, not in the browser.
- In Discord, make sure activity sharing is turned on under **Settings → Activity Privacy**.
- Restart Anki after installing or updating the add-on.

**A deck shows the wrong flag or none**
- Map it in `deck_languages`, or add your native language to `skip_languages`.

**Logs**
- Start Anki from a terminal (`anki-console.bat` on Windows) and look for lines starting with
  `[Anki Rich Presence]`.

## Privacy

The add-on only talks to the Discord app on your own computer. It sends what you see in your status (activity,
deck name, language) and nothing else. Discord loads the images from GitHub (Anki logo) and
[wsrv.nl](https://wsrv.nl) (flags). Your friends can see your deck names, so set `show_deck_name` to `false` if
you'd rather keep them private.

## Compatibility

Developed and tested on Anki 25.x on Windows. The IPC client also supports Linux (including Flatpak and Snap Discord)
and macOS, but those haven't been tested yet. Reports and pull requests are welcome.

## Credits

- Round flags: [circle-flags](https://github.com/HatScripts/circle-flags) by HatScripts (MIT)
- Image conversion: [wsrv.nl](https://wsrv.nl)
- Anki logo © [Ankitects](https://apps.ankiweb.net/)

## License

[MIT](LICENSE)
