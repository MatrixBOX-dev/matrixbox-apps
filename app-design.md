# MatrixBOX app design guide

How a MatrixBOX app should look and behave, on the LEDs and on its web page,
so every app feels like part of the same product. The official apps follow
these rules; new apps (yours, or made with the built-in agent) should too.

## 1. Principles

- **One glance.** The board is read from across a room. Show what matters
  most, large and steady, and leave out the rest.
- **Calm.** Few colours, little movement. Things move only when they have to
  (text that does not fit, a new value).
- **Works on every board.** XS, X, XL and 2X, in both skins of the web page,
  on a phone and a computer.
- **The board explains itself.** Errors are short on the LEDs and in full on
  the web page; nothing fails silently.

## 2. The LED screen

### Sizes

| Board | Pixels | Note |
|---|---|---|
| XS | 64 × 32 | Little room: one idea per screen, nearly full storage |
| X | 128 × 32 | |
| XL | 192 × 32 | Mounted turned 180°: choosing XL in Settings sets the rotation to 180, and the system then turns everything an app draws. An app never turns its own drawing |
| 2X | 128 × 64 | Two rows of 32 |

- Never hard-code a size: use `settings["width"]` and `settings["height"]`
  (or `display.width` / `display.height`) and lay out from those.
- Design the XS first. If it reads well on 64 × 32 it can grow; the other
  way round rarely works.
- Test on every size before a release (the simulator has all four).

### Text and fonts

- System fonts: **Mini** (`font_mini`, small print), **Small** (`font_small`,
  normal text), **Large** (`font_large`, big text). They are always there.
- Shared fonts (system v1.020 and later): **Compact**, **Bold**, **Tall**,
  **Segment 24**. How to use them: the [matrixbox-fonts](https://github.com/MatrixBOX-dev/matrixbox-fonts) README.
- At most two fonts on one screen, plus Mini for small print.
- Centre text by its ink, not its box: every glyph has a blank first column,
  so subtract it when centring.
- Text that does not fit scrolls. A single long line slides back and forth
  (ping-pong) and rests at each end; a list moves a line at a time and pauses.
  Don't cut words off.
- Numbers that change (clocks, prices, countdowns) keep the same width so
  nothing around them jumps.

### Colours

- The background is black. Draw with the palette names: `white`,
  `brightwhite`, `grey`, `yellow`, `orange`, `red`, `green`, `blue`,
  `light_blue`, `pink`.
- **Orange is the MatrixBOX colour**: use it for the one thing that matters
  most on the screen, not as a fill.
- At most four or five colours on a screen, each with a job (for example:
  main text, softer secondary text, an accent for labels, a highlight for
  warnings). Keep the same job for the same colour across the app's screens.
- Red means a problem (late, failed, offline); green means good. Don't use
  them for decoration.
- Don't light pixels that carry no information (no "unlit" segment shadows
  behind digits, no frames for decoration).
- Own colours (palette slots or a higher `bit_depth`) look different on LEDs
  than on a screen: apply gamma (about 2.2) and check them on a real board at
  low brightness. Pale and pastel colours turn white on LEDs.
- Default brightness low (about 2–3 of 10): the boards are bright indoors.

### The button

| Press | Does |
|---|---|
| Short | Display off and on. The system does it in every app (since 1.059); the app is not told |
| Double (two quick presses) | The app's own: "show the next one" (view, page, picture). Optional, since system 1.061 |
| Long, 0.8 s (`== 2`) | Leave the app |

**Every app must leave on a long press. No exceptions.** The button is the
only way to get out of an app without the web page, so an app that does not
react to it traps the user until the board is restarted. The short press
belongs to the system: put a choice of page or view on the app's web page.
Since system 1.059 the system also reads the button itself, at every
`ampule.listen()`, and ends an app that is still running 3 seconds after a long
press. Leave by yourself, so that your app can save and tidy up first.

A double press is for the app, if it wants it. Let it mean "show the next one",
so that it feels the same everywhere, and say what it does in the version notes.
Set `load_settings.double_hook` to a function that only notes the press; the main
loop does the work. The system removes it when the app ends. Without a hook, two
quick presses are ordinary short presses; with one, a short press takes about a
third of a second longer, so set it only while there is something to change to.
Save the choice a while later, not at once: the display goes dark for a moment
at a write. Never put something there that cannot be undone or that is only
reachable that way: it must be on the web page too.

```python
def double(): global due; due = True          # noted here, done in the main loop
load_settings.double_hook = double
```

No app has a display switch or a button setting of its own. An app that hides its
picture by itself for a while (Departures, when there are no more departures) sets
`load_settings.wake_hook` to a function that shows it again and returns True, or
returns False when the app was not asleep: a short press then wakes it.

- Check the button in the main loop, often enough that a long press leaves
  within about a second, also during scrolling, waiting and retries.
- Long work (a download, drawing a big screen) is split up or checks the
  button in between, so it never blocks leaving for more than a few seconds.
- Leaving means ending the main loop: set `load_settings.app_running = False`
  (or `sys.exit()`), and the system takes the board back to the start page.

```python
while load_settings.app_running:
    ampule.listen(socket)                     # the web page
    b = check_if_button_pressed()
    if b == 2:                                # long press: leave the app
        load_settings.app_running = False
        break
    draw_frame()
```

### Starting, waiting and errors

- The system shows "*appname*..." while an app starts; the app's first screen
  should come within a few seconds.
- While waiting for data, show something useful (the last data, or a short
  "Loading" in Mini), never a blank screen for long.
- Errors on the LEDs: one or two words (`No WiFi`, `No data`). The full
  reason goes to the web page with `load_settings.notify(text, "error")` and
  to the log with `load_settings.log_error(text)`.
- When leaving, give back what you changed (palette, `bit_depth`): the system
  has a safety net, but don't rely on it.

### Smooth movement

- Keep frames even: do network fetches and heavy drawing at still moments,
  not in the middle of a scroll.
- An open web page polls the board; each request stalls the app about
  150 ms. Poll from your own page no more often than every 3 s, and not at
  all when the tab is hidden.

### Drawing: use the system's, not your own copy

Since system 1.057 the system has one shared drawing module, `mxdraw` (`lib/mxdraw.py`). Setting
pixels one by one from Python is slow on a board; `mxdraw` makes each letter once as a small bitmap
and copies it with `bitmaptools`. An app does not bring its own letter store, copy or fill function.

- `mxdraw.text(bmp, s, x, y, colour, font)` draws a text and returns where it ended;
  `mxdraw.text_w(s, font)` measures it.
- `mxdraw.glyph(font, ch, colour, bg)` gives one letter as a bitmap, `mxdraw.blit(dst, src, x, y,
  skip)` copies a bitmap cut at the edges, `mxdraw.rect(bmp, x0, y0, x1, y1, colour)` fills an area,
  and `mxdraw.pixels(bmp, data, x, y, w, h)` copies a ready-made picture row by row.
- For lines and shapes call `bitmaptools` directly (`draw_line`, `fill_region`).
- An app that uses `mxdraw` says `"system": "1.057"` (or newer) in its version file.

## 3. The web page

Every app's page is a settings page for that app, opened from the board's
web interface while the app runs.

### Frame

- Start with the system's frame: `header("App name", app=True)` and end with
  `footer()`. For a page built as one HTML template, use `navbar("App name",
  app=True)` and `css()` (as Departures and Flights do). Never build your own
  navbar or tab icon: the shared navbar has the menu, WiFi, the skin switch,
  the board's status and the "×", and the tab icon and title
  ("MatrixBOX 2X") come from the system.
- The content sits in `.page` (at most 480 px wide). Group settings in
  `.card` blocks, each starting with a `.section-title`.
- **The "×" at the right end of the navbar closes what is on screen** and
  goes one step up (system v1.027 and later):
  - on an app's own page it opens `/exit`, which stops the app and shows the
    board's start page. It is the web page's way out, as the long press is
    the button's;
  - on Settings, File Manager, Terminal, Agent and Apps it goes back to the
    running app, which keeps running (or to the start page when no app
    runs);
  - the start page has none.
- **The app's name is a heading under the navbar**, not in it. The system
  draws it from the name given to `header("App name", app=True)` or
  `navbar("App name", app=True)`, so it looks the same in every app. While
  an app runs, "Home" in the menu carries the app's name and leads to its
  page.
- Never build a title row, a logo row or an "×" of your own, and do not
  repeat the app's name at the top of the content. (`app_header()` from
  system 1.022 is gone in 1.027; on an older system "Exit App" is in the
  navbar's menu.)

### Colours and the two skins

- Pages have a light and a dark skin; the user switches them in the navbar.
  Use the CSS variables, never fixed colours: `--bg`, `--surface`,
  `--surface2`, `--surface3`, `--text`, `--muted`, `--border`, `--accent`
  (orange `#ff8a1f`), `--r` and `--r-lg` (corner radius), `--shadow`.
- Check every page in both skins.
- Controls are black and white (switches, slider knobs, primary buttons);
  orange is for focus, links and the one thing to notice.
- The logo on every official app's page: the MatrixBOX symbol S2 (a dark box of LEDs with an orange M, no glow).
  Third party apps use their own.

### Controls

Use the system's controls so every app works the same:

| Need | Use |
|---|---|
| On/off | `checkbox(id, checked, label, name=...)` from `web_components` (a switch) |
| A number in a range | `<div class="range-wrap"><input type="range">` + `.range-val` |
| One of a few | segmented buttons (Departures' font size) or a `select` |
| Password or key | `password_field()` (with show/hide) |
| An icon | `icon(name)` from `web_components` |
| A message | `load_settings.notify()` (shows as a toast), not `alert()` |

- Labels are short, in sentence case (the system shows `label` in small
  upper-case letters).
- Ask for confirmation only before something that cannot be undone
  (deleting), with the browser's `confirm()`.
- **No Save button: every change saves itself.** The page sends each change
  to the board as it is made, and the board uses it at once, without a
  restart where possible.
  - A switch, a `select` or a segmented button saves when it changes.
  - A slider saves when it is let go, not while it is dragged.
  - A text field saves when the user leaves it or presses Enter, not at each
    key.
  - Send only the setting that changed, as Departures does, not the whole
    form.
  - A change that worked needs no message: the board showing it is the
    answer. A change that failed shows an error toast and the control goes
    back to its old value.
  - Each save writes a file, and the display stands still for a moment
    while it does. So never save on a timer or while a value is still
    moving, and do not write when the value is the same as before.
  - A button is still right for an action (Search, Test, Delete, Restore
    standard settings), and for something that must be sent in one piece,
    such as a password or a key: name the button after what it does
    ("Connect"), not "Save".
- Every control is at least 34 px high, and the page works on a 360 px wide
  phone.

### settings.json: the app's settings as data

**Every app has a `settings.json` in its folder**, existing apps too. It
describes the app's settings, so they can be shown by more than one screen:
the board's web page and the MatrixBOX phone app (iPhone and Android), which
draws its own settings screens from it. (Rule from 2026-12-13 for new apps,
for every app since 2026-12-18. The board and the phone app start reading
the file in coming releases; write it now so every app is ready.)

- An app without settings has one too, with no sections and still a file
  name: `{"file": "<app>_settings.json", "sections": []}`. Then the phone
  app knows there is nothing to set, instead of guessing. The file is never
  made; it is named because the board refuses a settings.json without one
  ("settings.json names no usable file", systems up to at least 1.041).
- When a setting is added, removed or changed on the web page, the same
  change goes into `settings.json`, in the same version.

- One file, English only (no translations for now).
- It describes, it does not store: the values stay where the app keeps them
  (`"file"`), and the keys are the same keys the app uses there.
- Settings come in sections, in the order they are shown, like the `.card`
  blocks of the web page.
- Labels and hints follow the rules for the web page: short, sentence case,
  plain words.

```json
{
  "file": "stocksettings.txt",
  "sections": [
    {
      "title": "Display",
      "settings": [
        {"key": "mode", "type": "choice", "label": "View", "default": "list",
         "options": [["list", "List"], ["ticker", "Ticker"]]},
        {"key": "speed", "type": "range", "label": "Scroll speed",
         "min": 1, "max": 5, "default": 3},
        {"key": "show_pct", "type": "switch", "label": "Change in %",
         "hint": "Next to the price", "default": true}
      ]
    },
    {
      "title": "Data",
      "settings": [
        {"key": "symbols", "type": "list", "label": "Tickers", "default": ["AAPL"]},
        {"key": "api_key", "type": "password", "label": "API key"}
      ]
    }
  ]
}
```

| `type` | Shown as | Extra fields |
|---|---|---|
| `switch` | on/off switch | `"invert": true` when on means the value 0 |
| `range` | slider | `min`, `max`, optional `step` |
| `number` | number field | optional `min`, `max` |
| `choice` | segmented buttons (up to 4) or a list | `options`: `[value, label]` pairs |
| `multi` | several of a list (the value is a list of the chosen values) | `options`: `[value, label]` pairs |
| `text` | text field | optional `placeholder`, `max` (letters, standard 200, at most 4000), `"multiline": true` |
| `password` | field with show/hide, sent with a button | optional `max` |
| `colour` | colour choice | `options` (named colours); without them any colour, stored as `"#rrggbb"` |
| `list` | list of texts to add to and remove from | optional `max` (letters per item), `max_items` |
| `custom` | the app's own control on its web page | `"screen"`: a name, e.g. `"stop-search"` |

- Every setting has `key`, `type` and `label`; `hint` (one line) and
  `default` are optional.
- `"show_if": {"key": "mode", "equals": "ticker"}` shows a setting only
  when another one has that value. `"in": ["a", "b"]` instead of `equals`:
  when it has one of these values; `"not": "s"`: any value but that one
  (phone app from version 1.0.0 build 9).
- Use `custom` only for what the types above cannot do (searching for a
  stop, a place, drawing). The phone app shows the app's web page for it
  until it has its own screen.
- A `custom` value is sent to the phone as the app keeps it, and changed
  only while the app runs: the app's hook checks it (see Departures'
  `stations`). `"data": "file.json"` names a JSON file in the app's folder
  that the phone gets with it (lists the screen needs, like countries).
- Custom screens the phone app has: `stop-search` (Departures),
  `place-search` (a place's `{city, lat, lon, cc}`; with `"zoom": [min, max]`
  also `zoom`), `map` (see below), and `feeds` (a list of `{name, url}`, at most `max_items`;
  the whole list is sent and the hook adds and removes the differences, see
  News' `custom`). The phone app does not open an app's own page: a setting
  without one of these screens is not shown in the phone app.
- `map`: a map the customer pans and zooms, for apps that draw a map of
  their own (Flights). The value is `{lat, lon, zoom}`: the middle of what
  the board shows and a whole Web Mercator zoom level, where one LED is one
  pixel of the 256-pixel map tiles at that zoom (the map server's
  `/basemap`). `"zoom": [min, max]` limits the zoom. The hook adds `width`
  and `height` to the value it gives: the LEDs the map fills, turned with the
  board (the phone sends only `lat`, `lon`, `zoom` back; without them it
  goes by the model). The phone shows a frame of that size at that scale, so what is inside the frame is what the board shows;
  it rounds to a whole zoom level when the map comes to rest and sends the
  value a moment later, like the web page. Give it `"live": true`.
- Options only the running app knows (files, effects): the hook's values hold
  `"_options": {"key": [[value, label], ..]}`, and the setting is `live`.
  The running app's options are used in place of the ones in `settings.json`.
- An option may carry colours as a third part, `[value, label, ["#rrggbb", ..]]`:
  the phone draws them as swatches next to the label (Dashboard's palettes, sent
  from its `SCHEMES` so the colours are written in one place).
- A setting the phone shows differently from how the app stores it (a list
  kept as a text with commas): give it its own key, `live`, and let the hook
  translate (see Stocks' `stock_list`).
- `"live": true`: the setting is changed only while the app runs, through
  its hook (for settings where the app has to do more than store a value,
  like Departures' display style).
- Settings that do not apply on every board: the hook's values hold
  `"_hidden": ["key", ..]` for this board, and the phone leaves them out.
- Things that are not settings (buttons like Search, Test, Restore, live
  data) stay on the web page only.

### Content

- Language: English, plain words, no jargon. Say what a setting does, not
  how it is stored.
- No external CSS, JavaScript or web fonts: the page must work when the
  board is on its own network without internet. (Calling a public data
  service from the browser, like Open-Meteo place search, is fine as an
  extra.)
- Keep pages small: they are built and sent by the board.

## 4. In the Apps page

- `description` in the version file: one sentence that says what the app
  shows ("News headlines from around the world, scrolling on the board like
  a news feed"). Every app has one: the phone app and the Apps page show it
  under the app's name. Not empty, not a technical name ("Text output tool"),
  but what the customer sees on the board.
- Version numbers of official MatrixBOX apps: a new app starts at `1.001`,
  and every update adds the smallest step, `0.001` (1.001, 1.002, ...
  1.009, 1.010). Always three decimals, and never a number lower than one
  already released: boards compare the numbers to see if there is an
  update. An app released before this rule goes on from its own number in
  steps of 0.001 (0.93 becomes 0.931). The version is the name of the
  version file (`v1.001`) and of its newest list of release notes.
- Release notes per version: what the user will notice, in plain words, one
  point per change.
- App folder name: lower case, one word, not the name of a Python module
  (`time`, `json`, ...) and not `apps`, `fonts` or `lib`.
- An app only uses paths inside its own folder (relative paths), never its
  own folder's full path: apps live in `/apps/<name>` from system v1.020 and
  in `/<name>` before that.

## 5. Checklist before a release

- [ ] Looks right on XS, X, XL and 2X (simulator, then a real board).
- [ ] A long press leaves the app within about a second, from every view
      and also while it loads or waits for data. Short press = next view.
- [ ] No more than two fonts and four or five colours per screen; orange for
      what matters most.
- [ ] Long text scrolls, nothing is cut off; frames are even.
- [ ] Errors: a word or two on the LEDs, the reason on the web page.
- [ ] Web page: no title row or "×" of its own; the name and the "×" come
      from the system.
- [ ] Web page: system navbar, cards, system controls; checked in light and
      dark and on a phone.
- [ ] `settings.json` lists every setting of the web page (`{"file": "<app>_settings.json", "sections": []}`
      if there are none), and is valid JSON.
- [ ] Version: one step (0.001) higher than the last one released.
- [ ] Version file: a description of what the app shows, release notes, `"fonts"` and `"system"` if
      it uses shared fonts.
