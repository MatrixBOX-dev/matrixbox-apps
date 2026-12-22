import gc
import sys
import time

import bitmaptools
import displayio

from __main__ import (
    ampule,
    footer,
    header,
    json,
    load_settings,
    palette,
    requests,
    settings,
    socket,
)
from check_button import check_if_button_pressed
import load_screen
from load_screen import font_large, font_small, pprint, refresh, strlen, window
# The display on/off schedule in the board's Settings (system 1.056, lib/screen_schedule.py):
# while it keeps the display off, nobody sees the data, so Last.fm is asked only every SLEEP_POLL
# seconds (still asked: a song playing keeps the app from closing itself). Asked at once when the
# display comes back on. (On an older system the display is never off.)
_sched = sys.modules.get("screen_schedule")
def asleep(): return _sched is not None and _sched.dark()
SLEEP_POLL = 300

SETTINGS_FILE = "lastfm_settings.json"
POLL_INTERVAL = 5

SCROLL_SPEED = 1  # px advanced per frame while scrolling
SCROLL_MARGIN = 4  # blank px kept before/after scrolling text
TOP_MARGIN = 2  # px above the top line in double layout (capped at freed space)
HOLD_START = 1.2  # seconds frozen at the start of a scroll cycle
HOLD_END = 1.2  # seconds frozen at the end (the fetch hides in this pause)
LINE_GAP = 0  # px between the two lines (the top line's shadow row separates them)

LAYOUT_SINGLE = "single"  # one scrolling line: "artist - track"
LAYOUT_DOUBLE = "double"  # two lines: artist / track

API_URL = (
    "https://ws.audioscrobbler.com/2.0/?method=user.getrecenttracks"
    "&user={user}&api_key={key}&format=json&limit=1"
)

DEFAULTS = {
    "username": "",
    "api_key": "",
    "artist_color": "#ffffff",
    "song_color": "#ffffff",
    "dash_color": "#ffffff",
    "shadow_color": "#380000",
    "layout": LAYOUT_SINGLE,
    "align": "center",  # "center" or "left" (applies to non-scrolling lines)
    "idle_timeout": 10,  # minutes of no music before auto-exit; 0 = never
}

# Palette slots reused for the text colors; __init__.py restores them on exit.
# apply_colors() sets their RGB; pprint takes the slot index directly as color.
ARTIST_SLOT = 5
SONG_SLOT = 7
DASH_SLOT = 8
SHADOW_SLOT = 9

# the screen as it is turned (settings width/height are the panels: they don't swap at 90/270)
DISP_W = load_screen.display.width
DISP_H = load_screen.display.height
TALL = DISP_H > DISP_W  # a board turned 90 or 270 degrees: artist and song are word-wrapped
FONT_H = font_large["fontheight"]
LINE_H = FONT_H + 1  # one extra row for the 1px drop shadow


def hex_to_rgb(value: str) -> tuple:
    value = value.lstrip("#")
    if len(value) != 6:
        return (255, 255, 255)

    try:
        return (int(value[0:2], 16), int(value[2:4], 16), int(value[4:6], 16))
    except ValueError:
        return (255, 255, 255)


def load_config() -> dict:
    config = dict(DEFAULTS)

    try:
        with open(SETTINGS_FILE) as f:
            config.update(json.loads(f.read()))
    except (OSError, ValueError):
        pass

    return config


_saved = None  # the settings text as it was last written


def save_config(config: dict) -> bool:
    """Writes the settings file, but only when something changed: the page
    sends every change as it is made. False when the file could not be written."""
    global _saved
    text = json.dumps(config)
    if text == _saved:
        return True

    try:
        with open(SETTINGS_FILE, "w") as f:
            f.write(text)

        _saved = text
        return True
    except OSError:
        return False


def apply_colors() -> None:
    palette[ARTIST_SLOT] = hex_to_rgb(config["artist_color"])
    palette[SONG_SLOT] = hex_to_rgb(config["song_color"])
    palette[DASH_SLOT] = hex_to_rgb(config["dash_color"])
    palette[SHADOW_SLOT] = hex_to_rgb(config["shadow_color"])


def fetch_now_playing() -> tuple:
    if not config["username"] or not config["api_key"]:
        return ("Last.fm", "set user & key", False)

    url = API_URL.format(user=config["username"], key=config["api_key"])
    r = requests.get(url)

    try:
        tracks = r.json()["recenttracks"]["track"]
    finally:
        r.close()
        gc.collect()

    if not tracks:
        return ("Last.fm", "no tracks", False)

    # tracks[0] carries @attr.nowplaying only while something is actually
    # playing; otherwise it's the latest scrobble, which we don't show.
    track = tracks[0] if isinstance(tracks, list) else tracks
    if (track.get("@attr") or {}).get("nowplaying") != "true":
        return ("Last.fm", "nothing playing", False)

    return (track["artist"]["#text"], track["name"], True)


def _text_bitmap(text: str, color: int, font=font_large):
    w = max(strlen(text, font), 1) + 2
    bmp = displayio.Bitmap(w, font["fontheight"] + 1, 16)
    pprint(
        text,
        line=0,
        color=color,
        font=font,
        top_offset=-1,
        clear=False,
        _refresh=False,
        _clearscreen=False,
        window=bmp,
        block=True,
        shadow_color=SHADOW_SLOT,
    )

    return bmp, w


def _compose_single(artist: str, song: str):
    a, aw = _text_bitmap(artist, ARTIST_SLOT)
    d, dw = _text_bitmap(" - ", DASH_SLOT)
    s, sw = _text_bitmap(song, SONG_SLOT)
    bmp = displayio.Bitmap(aw + dw + sw, LINE_H, 16)
    bitmaptools.blit(bmp, a, 0, 0)
    bitmaptools.blit(bmp, d, aw, 0)
    bitmaptools.blit(bmp, s, aw + dw, 0)

    return bmp, aw + dw + sw


def _make_line(bmp, w: int, y: int) -> dict:
    """Wrap a text bitmap with scroll state. Wide text gets SCROLL_MARGIN of
    blank lead/tail baked in so the start has a left margin and the end isn't
    flush against the right edge; `off` then runs 0 -> max_off and back."""
    if w <= DISP_W:
        return {
            "bmp": bmp,
            "w": w,
            "y": y,
            "scroll": False,
            "off": 0,
            "max_off": 0,
        }

    src_w = w + 2 * SCROLL_MARGIN
    src = displayio.Bitmap(src_w, LINE_H, 16)
    bitmaptools.blit(src, bmp, SCROLL_MARGIN, 0)

    return {
        "bmp": src,
        "w": w,
        "y": y,
        "scroll": True,
        "off": 0,
        "max_off": src_w - DISP_W,
    }


_NO_HYPHEN = " -/.,:;!?\"'()[]0123456789&"


def _wrap(text: str, font, width: int) -> list:
    """Words in lines no wider than width (the bitmaps add 2 px); a word too long is cut, with a
    hyphen between two letters."""
    fits = lambda t: strlen(t, font) + 1 <= width     # (+1: the drop shadow)
    out, cur = [], ""
    for word in text.split():
        t = cur + " " + word if cur else word
        if fits(t):
            cur = t
            continue
        if cur:
            out.append(cur)
        cur = word
        while not fits(cur) and len(cur) > 1:
            h = cur.rfind("-", 0, len(cur) - 1)          # a word with a hyphen of its own breaks there
            while h > 0 and not fits(cur[:h + 1]):
                h = cur.rfind("-", 0, h)
            if h > 0:
                out.append(cur[:h + 1])
                cur = cur[h + 1:]
                continue
            n = len(cur) - 1
            while n > 1 and not fits(cur[:n] + "-"):
                n -= 1
            if n > 1 and cur[n - 1] not in _NO_HYPHEN and cur[n] not in _NO_HYPHEN:
                out.append(cur[:n] + "-")
            else:
                while n < len(cur) - 1 and fits(cur[:n + 1]):
                    n += 1
                out.append(cur[:n])
            cur = cur[n:]
    if cur:
        out.append(cur)
    return out


def _build_tall(artist: str, song: str) -> bool:
    """A turned (narrow) board: artist and song word-wrapped, one under the other, in Large or
    else Small. False when even Small is too tall: then the lines scroll sideways as usual."""
    global lines
    width = DISP_W - (SCROLL_MARGIN if config["align"] == "left" else 0)
    for font in (font_large, font_small):
        lh = font["fontheight"] + 1
        parts = [(ln, ARTIST_SLOT) for ln in _wrap(artist, font, width)]
        gap = 3 if parts else 0
        parts += [(ln, SONG_SLOT) for ln in _wrap(song, font, width)]
        h = len(parts) * lh + gap
        if h > DISP_H:
            continue
        y = (DISP_H - h) // 2
        lines = []
        for i, (ln, slot) in enumerate(parts):
            if slot == SONG_SLOT and i and parts[i - 1][1] == ARTIST_SLOT:
                y += gap
            bmp, w = _text_bitmap(ln, slot, font)
            lines.append({"bmp": bmp, "w": w, "y": y, "scroll": False, "off": 0, "max_off": 0})
            y += lh
        return True
    return False


def build_lines(artist: str, song: str) -> None:
    global lines
    if TALL and _build_tall(artist, song):
        gc.collect()
        return
    if config["layout"] == LAYOUT_DOUBLE:
        block_h = 2 * LINE_H + LINE_GAP
        top = min(TOP_MARGIN, max(DISP_H - block_h, 0))
        ab, aw = _text_bitmap(artist, ARTIST_SLOT)
        sb, sw = _text_bitmap(song, SONG_SLOT)
        lines = [
            _make_line(ab, aw, top),
            _make_line(sb, sw, top + LINE_H + LINE_GAP),
        ]
    else:
        bmp, w = _compose_single(artist, song)
        lines = [_make_line(bmp, w, max((DISP_H - LINE_H) // 2, 0))]

    gc.collect()


def render() -> None:
    # Clear the buffer directly (no intermediate refresh) then blit + one
    # refresh, so the frame never flashes black mid-draw. clearscreen() would
    # refresh after filling, which is the flicker.
    window.fill(0)
    left = config["align"] == "left"
    for line in lines:
        if line["scroll"]:
            ox = line["off"]
            bitmaptools.blit(
                window,
                line["bmp"],
                0,
                line["y"],
                x1=ox,
                y1=0,
                x2=ox + DISP_W,
                y2=LINE_H,
            )
        else:
            x = SCROLL_MARGIN if left else max((DISP_W - line["w"]) // 2, 0)
            bitmaptools.blit(window, line["bmp"], x, line["y"])

    refresh()


config = load_config()
_saved = json.dumps(config)  # what the file holds now (with the standard values filled in)
apply_colors()
lines = []
needs_rebuild = False  # layout change -> rebuild the bitmaps

with open("lastfm.html") as f:
    html_body = f.read()


@ampule.route("/exit", method="GET")
def exit_app(request):
    load_settings.app_running = False
    return (200, {}, """<meta http-equiv="refresh" content="0; url=../" />""")


@ampule.route("/settings", method="GET")
def get_settings(request):
    return (200, {}, json.dumps(config))


@ampule.route("/", method="GET")
def index(request):
    return (200, {}, header("Last.fm", app=True) + html_body + footer())


def _apply(p: dict) -> str:
    """Applies changed settings (plain values, colours with or without "#") and
    saves them: the same for the web page and the phone app."""
    global needs_rebuild

    for key in ("username", "api_key", "align"):
        if key in p:
            config[key] = str(p[key]).strip()

    for color_type in ["artist", "song", "dash", "shadow"]:
        color = f"{color_type}_color"
        if color in p:
            config[color] = "#" + str(p[color]).lstrip("#")

    if "layout" in p:
        config["layout"] = p["layout"]
        needs_rebuild = True  # layout swap needs new bitmaps; the loop handles it

    if "idle_timeout" in p:
        try:
            config["idle_timeout"] = int(p["idle_timeout"])
        except ValueError:
            config["idle_timeout"] = 0

    # Cheap enough to just reapply the palette and repaint for any change; the
    # loop rebuilds on the next iteration if the layout changed.
    apply_colors()
    render()

    # Every change saves itself; nothing is written when nothing changed.
    if not save_config(config):
        return "Could not save"

    return "ok"


@ampule.route("/", method="POST")
def update_settings(request):
    p = dict(request.params)
    for key in ("username", "api_key"):
        if key in p:
            p[key] = ampule.url_decoder(p[key])

    answer = _apply(p)
    return (200 if answer == "ok" else 500, {}, answer)


# The phone app shows and changes settings through the system (lib/app_settings.py,
# system 1.031 and later), by the keys in settings.json, the same way as the page.
_CHOICES = {"layout": (LAYOUT_SINGLE, LAYOUT_DOUBLE), "align": ("left", "center")}


def _phone_values() -> dict:
    return dict(config, api_key="")  # the key itself never leaves the board


def _app_settings_set(key, value):
    if key not in DEFAULTS:
        return "Not a setting of this app"
    if key in _CHOICES and value not in _CHOICES[key]:
        return "Not one of the choices"
    answer = _apply({key: value})
    return None if answer == "ok" else answer


try:
    import app_settings
    app_settings.hook = {"get": _phone_values, "set": _app_settings_set}
except ImportError:
    pass  # a system before 1.031


def poll() -> bool:
    """Fetch now-playing; if the track changed, rebuild the lines and restart
    the scroll cycle. Returns True when the display needs a redraw."""
    global last_track, last_active, last_poll, scroll_phase, phase_until
    if asleep() and time.monotonic() - last_poll < SLEEP_POLL: return False
    last_poll = time.monotonic()
    changed = False

    try:
        artist, song, playing = fetch_now_playing()
        if playing:
            last_active = last_poll

        track = (artist, song)
        if track != last_track:
            last_track = track
            build_lines(artist, song)
            scroll_phase = "start"
            phase_until = last_poll + HOLD_START
            changed = True
    except Exception as e:
        print("lastfm fetch error:", e)
    finally:
        gc.collect()

    return changed


build_lines("Last.fm", "loading")
render()

last_track = ("Last.fm", "loading")
last_active = time.monotonic()  # last time a song was playing; drives auto-exit
last_poll = time.monotonic()
scroll_phase = "start"  # "start" hold -> "scroll" -> "end" hold -> snap back
phase_until = last_poll + HOLD_START

if poll():  # fetch real data immediately instead of waiting a cycle
    render()

while load_settings.app_running:
    ampule.listen(socket)

    if check_if_button_pressed() == 2:
        sys.exit()

    now = time.monotonic()
    redraw = False

    if needs_rebuild:  # layout changed in the web UI -> rebuild the bitmaps
        needs_rebuild = False
        build_lines(last_track[0], last_track[1])
        scroll_phase = "start"
        phase_until = now + HOLD_START
        redraw = True

    scrolls = any(line["scroll"] for line in lines)

    if not scrolls:
        if now - last_poll >= POLL_INTERVAL and poll():
            redraw = True
    elif scroll_phase == "start":
        if now >= phase_until:
            scroll_phase = "scroll"
    elif scroll_phase == "scroll":
        # Scroll to the end, freeze there while the blocking fetch happens, then
        # snap back. The only visible jump is the snap, not a mid-scroll stutter.
        done = True
        for line in lines:
            if not line["scroll"]:
                continue

            if line["off"] < line["max_off"]:
                line["off"] = min(line["off"] + SCROLL_SPEED, line["max_off"])

            if line["off"] < line["max_off"]:
                done = False

        if done:
            scroll_phase = "end"
            phase_until = now + HOLD_END

            render()  # show the end frame before the blocking fetch freezes us
            redraw = poll()  # True only if the track changed (poll restarts us)
        else:
            redraw = True
    else:  # "end" hold -> snap back to the start
        if now >= phase_until:
            for line in lines:
                line["off"] = 0

            scroll_phase = "start"
            phase_until = now + HOLD_START
            redraw = True

    timeout = config["idle_timeout"] * 60
    if timeout > 0 and now - last_active >= timeout:
        sys.exit()  # the kernel clears the screen and redraws the selector

    if redraw:
        render()

    time.sleep(0.03 if scroll_phase == "scroll" else 0.1)
