# Dashboard

Time, weather and calendar in one: a clock, the weather now, the coming days and your calendar
take turns on the board, page by page. Designed on the MatrixBOX XS (64 × 32) first; it also
fills the X, XL and 2X. It is installed from the board's Apps page.

## Files

| File | What it is |
| --- | --- |
| `code.py` | The app: pages, drawing, weather, calendar, time, settings |
| `dashboard.html` | The settings page (served by the board while the app runs) |
| `__init__.py` | Starts the app with a 5-bit panel and gives the screen back afterwards |
| `font_dashboard_icons8.py` | Dashboard's own icon font (only the icons it uses), packed, one glyph per line, to fit the XS's nearly full flash |
| `v1.001` | Version (each update is 0.001 higher, as the app guide says), what changed in each version, the oldest system it needs (`"system"`) and the shared fonts it uses (`"fonts"`) |

The text and clock fonts (Compact, Segment 24) are shared fonts from
[matrixbox-fonts](https://github.com/MatrixBOX-dev/matrixbox-fonts): the board downloads them to
`/fonts` when the app is installed, because the version file lists them.

The board keeps its own settings in `dashboardsettings.txt` in the app's folder; that file is never in this repo
(it can hold a private calendar link).

## Pages

1. **Clock**: Segment digits; the weather now and the date under it. Or, chosen on the settings
   page, **Analog**: the round dial of the Time app (soft ring, main hour dots and hour hand, accent
   minute hand, highlight second hand) with weekday, date and temperature to its right. The dial is in the
   middle of the screen, except on the XS, where it is on the left. The digital time is in the middle
   of the screen with the weather and date on the bottom row.
2. **Weather**: a moving picture, the animated sky of the Weather app (sun or moon, clouds, birds,
   rain, snow, lightning, a beach when it is clear and above 23°, a winter village when it snows
   below 0°) with one line under it: the temperature now on the left, today's highest and lowest on
   the right. The picture keeps the Weather app's own colours in every palette (they use palette
   places 5-14) and follows the brightness setting.
3. **Forecast**: the next four days (five on the XL): weekday, icon, highest, lowest. On the 2X
   each day also has the chance of rain and the strongest wind.
4. **Calendar**: the date, then the events of today, then tomorrow's. The time stands still and
   long titles slide back and forth. More events than fit: the list moves down and back up.
   - Everything is shown before the page changes, whatever "Seconds per page" says: a title starts
     to slide when its line has come into full view, the list waits for the slides in view to reach
     their end before it moves, and the page stays until every line has been shown that way.
   - Passed events of today (ended, or without an end begun more than 30 minutes ago) stay on
     the list in the soft colour; the list opens at the first event that has not passed.
   - An event's end: X, XL and 2X show `14:00-15:30`; the XS shows only the start. On a turned 2X
     `14:00-15:30` slides inside the time column; a turned X or XL shows the start and the end
     (`-15:30`, accent colour) in turns, 3 seconds each.
   - An all-day event has no time but a mark in the accent colour (a public holiday: highlight):
     a block in the time column on X, XL and 2X, a short upright bar before the title on the XS
     and turned boards.

On the board, a quick press on the button goes to the next page. A long press leaves the app.

## Where the data comes from

- **Time**: the exact moment from the T-skylt time server (`data.t-skylt.se:89`, Date header, the
  same as the Time app). It answers in Swedish time, so the local offset comes from Open-Meteo for
  the chosen place, with summer time included.
- **Public holidays**: Nager.Date (no key), the year's list for the place's country, read once a day.
  A holiday's name (in the country's own language when the font has the letters, else in English) is the first line of the calendar page on its day, in the highlight
  colour, and the digital clock shows it on the bottom row in turns with the weather and date when it
  fits. The analog clock shows the date in the highlight colour on a holiday, and the name in turns
  with the weekday where there is room (the XL). The country comes with the place picked on the settings page.
- **Weather**: Open-Meteo (no key). Place search on the settings page: Open-Meteo geocoding.
  "Weather from" (`wx_src`): Automatic, or one weather service by Open-Meteo's `models` name (the
  list is `WX_SRC` in `code.py`; only services that give every value the pages show, worldwide).
  A service with no forecast for the place: the board asks again without it.
- **Calendar**: a private iCal link (Google "secret address in iCal format", an iCloud public
  calendar, or an Outlook published ICS link). The board POSTs it to
  `https://data.t-skylt.se/calendar` every 15 minutes and gets back only today's and
  tomorrow's events (with their end times, which the board asks for).
  Own events typed on the settings page are shown as well:
  `16:00 Dentist` (every day), `mon 09:30 Standup` (every Monday), `2026-12-24 15:00 Party`
  (that day). A time may have an end: `16:00-17:00 Dentist`.

## Colours

Each palette has four colours on black, and each colour has the same job on every page:

| Colour | Used for |
| --- | --- |
| main | the date under the digital clock, hour hand, temperature now, forecast highs, event titles, clouds in icons |
| soft | lows, the temperature under the clock, the analog dial's ring |
| accent | the digital clock's digits, weekdays, the calendar date, the minute hand, rain and snow in icons |
| highlight | today's highest, event times, the second hand, sun and lightning in icons |

Colours are written as they should look. `_scale()` in `code.py` gamma-corrects them, dims them
by the brightness setting, and rounds them to the panel's 32 steps. Without that, LEDs turn orange
into yellow and soft colours into white.

## Defaults (a new install)

Candy palette, brightness 2/10, 5 seconds per page, all four pages, digital clock, Stockholm, no
calendar link, no own events.
