# What's On Hastings

An Android home-screen widget showing things to do in Hastings & St Leonards for the next 14 days. The event list rebuilds itself every Wednesday.

## Install

Open the [latest release](../../releases/latest) on your phone, download `hastings-whats-on.apk` and open it. Android asks once for permission to install from your browser. Then open the app and tap **Add widget**, or long-press the home screen and pick it from Widgets.

Updates install over the top, because every build is signed with the same key. The app checks for a new release once a day, and the widget then shows "Update available". Tap it to download the APK.

The search icon on the widget looks through all 14 days by title, venue or category, including categories hidden in settings.

## How it works

```
Wednesday 06:00 UTC   GitHub Actions runs collector/  ->  commits data/events.json
Once a day            the app downloads events.json and redraws the widget
```

- `collector/` gathers, filters, categorises and de-duplicates events. Run it with `python -m collector`.
- `collector/regulars.yaml` is the hand-kept list of weekly events, pub quizzes included. **Edit this one by hand.**
- `data/events.json` is the result. `data/run_log.json` shows what each source returned and any errors.
- `android/` is the app. Pushing a change there tests the widget on an emulator and, if that passes, publishes a new APK.

### Optional: better categories

Keyword rules label most events. The rest are filed under "Fun" unless the repo has an `ANTHROPIC_API_KEY` secret (Settings > Secrets and variables > Actions), in which case Claude Haiku 5.5 labels them.

## Sources

| Source | How it is read |
|---|---|
| Active Hastings (council) | Search pages, one per activity type. Entries marked "various days and times" are skipped. |
| Hastings Independent Press | The seven public Google Calendars behind its listings page |
| Hastings Flyer | Its public JSON API. Not in the original brief; added because it lists hundreds of local gigs and quizzes. |
| Visit 1066 Country | Listing and event pages |
| Salt Guide | RSS feed |
| Eventbrite, Meetup, Skiddle, AllEvents | Event data embedded in their Hastings pages |

Eventbrite and Salt Guide answer from a home connection but refused GitHub's servers on 18 December 2026. When a source fails, its earlier events are kept until their dates pass, and `data/run_log.json` records the error. Running `python -m collector` at home and pushing `data/` tops them up.

Not used: **Ents24** builds its page with JavaScript, so there is nothing to read. **1066online** was only ever a cross-check.

The collector names itself, waits at least a second between requests and follows robots.txt, with one exception chosen by the owner: Google's robots.txt blocks crawlers from calendar.google.com, but the HIP calendars there are public subscription feeds, so they are fetched once a week.

If a source breaks, its events from the previous run are kept and the error goes in `run_log.json`.

## Choices worth knowing

- **20 days of data, 14 shown.** `window_end` is today + 13, but the file also holds the six days after it. Without them the widget would be down to 8 days by the Tuesday before a refresh.
- **No time given:** `start` is then a date without a time, and the widget shows "–".
- **Christmas:** weekly events are left out on 25 and 26 December and 1 January, and marked unverified from 24 December to 1 January.
- **Long exhibitions** (over 28 days) are left out, as they would fill every day.
- **Out of town** events are dropped, except at the De La Warr Pavilion.
- **Film:** ordinary screenings are dropped. Q&As, talks, festivals and quizzes stay.

## Signing key

The APK is signed with the key in the `KEYSTORE_BASE64`, `KEYSTORE_PASSWORD` and `KEY_ALIAS` secrets. Keep a backup: if the key is lost, the app has to be uninstalled before a newer version will install.
