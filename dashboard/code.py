from __main__ import *
import sys, time, gc, math, random
import load_screen
from check_button import check_if_button_pressed
from load_screen import *
# The display on/off schedule in the board's Settings (system 1.056, lib/screen_schedule.py):
# while it keeps the display off, nobody sees the data, so nothing is fetched. Fetching starts
# again by itself when the display comes back on. (On an older system the display is never off.)
_sched = sys.modules.get("screen_schedule")
def asleep(): return _sched is not None and _sched.dark()
try: import bitmaptools
except: bitmaptools = None
import mxdraw         # the system's shared drawing: letter bitmaps, copies, filled rectangles
# Shared fonts (listed in the version file, installed into /fonts with the app on system 1.020+).
# Without them (an older system) the system fonts stand in, and the web page says why.
_MISSING_FONTS = []
def _font_missing(name):
    if name in _MISSING_FONTS: return
    _MISSING_FONTS.append(name)
    try: load_settings.notify("Dashboard: the font " + name + " is missing, so a system font stands in. Update the system (v1.020 or later), then reinstall Dashboard.", "error")
    except Exception as e: print("font missing:", name, e)
# The shared fonts are read from /fonts. A font that is missing is downloaded the first time it is needed
# (the same way as News and Departures), and kept there for the next start.
FONTS_URL = "https://raw.githubusercontent.com/MatrixBOX-dev/matrixbox-fonts/main/"
def _load_font(name):
    mod = "font_" + name
    try:
        __import__(mod)
    except Exception:
        try:
            import os
            from __main__ import requests
            r = requests.get(FONTS_URL + mod + ".py", timeout=20)
            try:
                if r.status_code != 200: raise OSError("http " + str(r.status_code))
                text = r.text
            finally:
                r.close()
            try: os.stat("/fonts")                # a real mkdir blanks the display: only when /fonts is not there
            except OSError: os.mkdir("/fonts")
            with open("/fonts/" + mod + ".py", "w") as f: f.write(text)
            del text
            gc.collect()
            __import__(mod)
        except Exception as e:
            print("font", name, "not loaded:", e)
            return None
    return getattr(sys.modules[mod], mod)

font_compact = _load_font("compact")
if font_compact is None:
    font_compact = font_small
    _font_missing("compact")
# The weather and calendar icons: the font is /fonts/font_icons8.py; without it the icons are left out.
font_icons8 = _load_font("icons8")
if font_icons8 is None: _font_missing("icons8")
# Which glyphs make up each icon. Layer: # main, y highlight, b accent.
ICONS8 = {'sun': [('', 'y')], 'moon': [('', '#')], 'partly': [('', '#'), ('', 'y')], 'cloud': [('', '#')], 'fog': [('', '#')], 'rain': [('', '#'), ('', 'b')], 'sleet': [('', '#'), ('', 'b')], 'snow': [('', '#')], 'thunder': [('', '#'), ('', 'y')], 'calendar': [('', '#')]}
try: from supervisor import ticks_ms
except: ticks_ms = lambda: int(time.monotonic() * 1000) & 0x1FFFFFFF

def ticks_diff(a, b):
    return ((a - b + 0x10000000) & 0x1FFFFFFF) - 0x10000000

# Dashboard: clock, weather, forecast and calendar on one board, page by page.
# Made for the XS (64x32). The clock can be the Time app's analog dial (a choice on the app's page);
# the weather page is the Weather app's moving picture.
# The button: a short press = display off and on (the system does it, since 1.059), a long press (0.8 s) = leave the app.

microcontroller.cpu.frequency = 160000000
# the screen as it is turned (settings width/height are the panels: they don't swap at 90/270)
DISP_W = load_screen.display.width
DISP_H = load_screen.display.height
SECS_OK = max(DISP_W, DISP_H) > 64     # the XS (64x32) has no room for seconds on the digital clock
TALLSCR = DISP_H > DISP_W   # a board turned 90 or 270 degrees: the pages stack their parts instead
CFG_FILE = "dashboardsettings.txt"
PAGES = ("clock", "weather", "forecast", "calendar")

# -- COLOUR SCHEMES -------------------------------------------------------------
# Four colours on black, each with one job on every page:
#   main      the big things: temperature now, the date under the clock, forecast highs, event titles, clouds
#   soft      the quiet things: lows, "min", "Feels like", the temperature under the clock
#   accent    the palette's own colour: the clock (digits, minute hand), weekdays, calendar date, rain/snow
#   highlight what to look at: today's "max", event times, sun and lightning
# Colours are written as they should LOOK; _scale() turns them into LED values.
SCHEMES = {
    "brand":   ("MatrixBOX",      0xffffff, 0x8c8c8c, 0xff9000, 0xffe600),
    "airport": ("Airport",        0xffffff, 0x9a9a9a, 0xffe000, 0x00b4ff),
    "green":   ("Terminal Green", 0x33ff55, 0x1f8f38, 0xc8ffc0, 0xffd000),
    "ice":     ("Ice",            0xffffff, 0x6a8cb4, 0x2ab4ff, 0x5effd2),
    "neon":    ("Neon",           0xffffff, 0x00a0b4, 0xb400ff, 0xffe600),
    "forest":  ("Forest",         0xf2ffe6, 0x74a064, 0x4fe04f, 0xffa000),
    "minimal": ("Minimal",        0xffffff, 0x737373, 0xff2a2a, 0xb4b4b4),
    "night":   ("Night Red",      0xff2200, 0xa01400, 0xff5a00, 0xff9a00),
    "signal":  ("Signal",         0xffffff, 0x8c8c8c, 0xff3a2a, 0x2aff6a),
    "cyber":   ("Cyber",          0x00ffff, 0x1a8c8c, 0xff2aff, 0xffff00),
    "candy":   ("Candy",          0xffe8d6, 0xb49ae6, 0x6effc0, 0xff7aa0),
    "ocean":   ("Ocean",          0xe6faff, 0x4a8aa0, 0x00d2c8, 0xff8a50),
}
SCHEME_ORDER = ("brand", "airport", "green", "ice", "neon", "forest", "minimal", "night", "signal", "cyber", "candy", "ocean")
C_BG, C_MAIN, C_SEC, C_ACC, C_HI = 0, 1, 2, 3, 4
T = 15                # "no pixel" in letter bitmaps
LAYER_C = {"#": C_MAIN, "y": C_HI, "b": C_ACC}       # icon parts: cloud, sun/lightning, rain/snow

# -- SETTINGS ------------------------------------------------------------------
try:
    with open(CFG_FILE) as f: cfg = json.loads(f.read())
except: cfg = {}
# The app had a Brightness bar of its own until 1.019 (1-10, 2 unless changed). How bright the display is,
# is the system's Brightness setting since system 1.078, and the colours here are fixed at what 2 was.
cfg.pop("brightness", None)
cfg.pop("bscale", None)
BRIGHT = 0.2
cfg.setdefault("scheme", "candy")
cfg.pop("lang", None)
cfg.pop("clock", None)                  # (an old setting; the digital clock is always Segment)
cfg.setdefault("face", "digital")       # clock page: "digital" (Segment digits), "analog" (round dial) or "rect" (square dial)
cfg.pop("wxlook", None)                 # (an old setting; the weather page is always the moving picture)
cfg.pop("ghost", None)
cfg.pop("font", None)                  # text is always Compact (Mini for the small print)
cfg.setdefault("secs", 5)               # seconds per page; 0 = stays on one page
if cfg["secs"] > 12: cfg["secs"] = 12   # 20 and 30 s are no longer offered: the longest left
if cfg["face"] not in ("digital", "analog", "rect"): cfg["face"] = "digital"
# Clock page, ported from the old Time app: what the clock page shows and how.
cfg.setdefault("clock_fn", "clock")     # "clock", "stopwatch" or "countdown"
if cfg["clock_fn"] not in ("clock", "stopwatch", "countdown"): cfg["clock_fn"] = "clock"
cfg.setdefault("h12", 0)                # 12-hour time
cfg.setdefault("show_seconds", 0)
cfg.setdefault("blink", 1)              # the colon blinks
cfg.setdefault("tenths", 1)             # stopwatch and countdown: tenths of a second
cfg.setdefault("preset_ms", 60000)      # countdown length
cfg.setdefault("progress", 0)           # countdown: a bar along the bottom
cfg.setdefault("show_date", 1)          # the date (weekday, holiday) on the clock page
cfg.setdefault("show_weather", 1)       # the weather on the clock page
cfg.setdefault("show_border", 1)        # analog faces: the outline (circle or square)
cfg.setdefault("show_dots", 1)          # analog faces: the 12 hour dots
cfg.setdefault("pages", [1, 1, 1, 1])
cfg.setdefault("city", "Stockholm")
cfg.setdefault("lat", 59.3294)
cfg.setdefault("lon", 18.0687)
cfg.setdefault("cc", "SE" if cfg["city"] == "Stockholm" else "")   # the place's country (for public holidays); "" = ask once
cfg.setdefault("tz", 60)                # minutes east of UTC, only if the time server is out
cfg.setdefault("events", "")
cfg.setdefault("ical", "")               # a calendar's private iCal link (Google, iCloud, Outlook)
if cfg["scheme"] not in SCHEMES: cfg["scheme"] = "brand"
# Whose forecast Open-Meteo sends: "auto" (its own pick for the place) or one weather service, by
# Open-Meteo's name for it. Their names for people are in dashboard.html and settings.json.
WX_SRC = ("auto", "metno_seamless", "dmi_seamless", "icon_seamless", "knmi_seamless", "ukmo_seamless",
          "gfs_seamless", "gem_seamless", "jma_seamless", "ecmwf_ifs")
if cfg.get("wx_src") not in WX_SRC: cfg["wx_src"] = "auto"

_saved = None          # the settings as they were last written
def save_cfg():
    """Writes the settings file, but only when something changed: each write stops the display
    for a moment, and the page sends every change as it is made."""
    global _saved
    text = json.dumps(cfg)
    if text == _saved: return
    try:
        with open(CFG_FILE, "w") as f: f.write(text)
        _saved = text
    except Exception as e: print("Could not save settings:", e)

# The panel's steps per colour: 4 bits (0..15) since 1.006 turned the 5-bit mode off (it crashed some boards).
# Rounding to more steps than the panel has let it cut the green out of orange and yellow (they showed red).
LEVELS = (1 << getattr(load_screen, "_bit_depth", 4)) - 1
def _scale(rgb24, k=1.0):
    """A scheme colour is written as it should LOOK. LEDs give light in straight proportion to the
    number, and eyes do not see it that way (half the number looks almost as bright as full), so
    the colour is gamma-corrected, dimmed to the app's brightness (BRIGHT), and rounded to the panel's
    own steps here, where the app can still keep a colour's hue and not the panel's rounding."""
    b = BRIGHT * k
    return _levels([(((rgb24 >> s) & 255) / 255) ** 2.2 * b for s in (16, 8, 0)], True)

def _led(rgb):
    """A colour of the weather scene. These come from the Weather app, where they are written as
    LED values (120 = that app's white), so they get no gamma: only the app's brightness (BRIGHT)."""
    b = BRIGHT
    return _levels([min(1.0, v / 120 * b) for v in rgb])

def _levels(lin, hue=False):
    m = max(lin)
    if 0 < m * LEVELS < 1: lin = [v / (m * LEVELS) for v in lin]; m = 1 / LEVELS   # never darker than the lowest step
    out = [min(LEVELS, int(v * LEVELS + 0.5)) for v in lin]
    if hue and m:          # a part of the colour worth a fifth of it keeps at least one step (orange keeps its green)
        out = [max(o, 1) if v >= m * 0.2 else o for o, v in zip(out, lin)]
    return tuple(o * 255 // LEVELS for o in out)

def setup_palette():
    s = SCHEMES[cfg["scheme"]]
    palette[C_BG] = (0, 0, 0)
    for i in (C_MAIN, C_SEC, C_ACC, C_HI): palette[i] = _scale(s[i])
    palette[T] = (0, 0, 0)
    scene_palette()

# -- TEXTS ---------------------------------------------------------------------
TXT = {
    "en": {"days": ("sun", "mon", "tue", "wed", "thu", "fri", "sat"),
           "months": ("jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"),
           "none": "no more today", "tomorrow": "tomorrow"},
}
def tx(): return TXT["en"]           # English only

# -- LETTERS -------------------------------------------------------------------
_FONTS = {}

def font(name):
    """The fonts are loaded only when a page needs them."""
    if name in _FONTS: return _FONTS[name]
    if name == "seg":
        f = _load_font("seg24")
        if f is None: f = font_large; _font_missing("seg24")
    elif name == "compact": f = font_compact
    elif name == "small": f = font_small
    elif name == "mini": f = font_mini
    elif name == "large": f = font_large
    _FONTS[name] = f
    return f

def tfont(): return font("compact")

def _ch(f, ch):
    if ch in f and isinstance(f[ch][1], int): return ch
    lo = ch.lower()
    if lo in f and isinstance(f[lo][1], int): return lo
    up = ch.upper()
    if up in f and isinstance(f[up][1], int): return up
    return None

def glyph(f, ch, c):
    k = _ch(f, ch)
    return None if k is None else mxdraw.glyph(f, k, c, T)

def text_w(s, f):
    w = 0
    for ch in s:
        k = _ch(f, ch)
        if k is not None: w += f[k][0]
    return w

def _blit(dst, g, x, y): mxdraw.blit(dst, g, x, y, T)

def text(bmp, s, x, y, c, f):
    for ch in s:
        g = glyph(f, ch, c)
        if g is None: continue
        _blit(bmp, g, x, y)
        x += g.width
    return x

def text_r(bmp, s, xr, y, c, f): return text(bmp, s, xr - text_w(s, f), y, c, f)
def _lead(s, f):
    """Blank columns before the first letter's ink."""
    for ch in s:
        k = _ch(f, ch)
        if k is None: continue
        g = f[k]; w = g[0]
        for x in range(w):
            if any((r >> (w - x)) & 1 for r in g[1:]): return x
        return w
    return 0

def text_c(bmp, s, xc, y, c, f):
    lb = _lead(s, f)
    return text(bmp, s, xc - (text_w(s, f) - lb) // 2 - lb, y, c, f)

def icon(bmp, name, x, y):
    if font_icons8 is None: return x
    w = 0
    for ch, layer in ICONS8.get(name, ()):
        g = glyph(font_icons8, ch, LAYER_C.get(layer, C_MAIN))
        if g is not None:
            _blit(bmp, g, x, y); w = g.width
    return x + w

# -- CLOCK (Date header of the T-skylt time server, as in the Time app) -------
_MON = {"Jan": 1, "Feb": 2, "Mar": 3, "Apr": 4, "May": 5, "Jun": 6, "Jul": 7, "Aug": 8, "Sep": 9, "Oct": 10, "Nov": 11, "Dec": 12}
# Time: the exact moment (UTC) comes from the T-skylt time server (the Date header, as in the Time
# app), with Open-Meteo's Date header as a fallback. The local offset comes from Open-Meteo for
# the chosen place (summer time included); the time server's own offset is Swedish time, so it
# is only used until the weather has answered once.
clock = {"utc": 0, "mono": 0.0, "off": cfg["tz"] * 60, "src": "", "off_src": ""}

def _days(y, m, d):
    if m <= 2: y -= 1
    era = y // 400
    yoe = y - era * 400
    doy = (153 * (m + (-3 if m > 2 else 9)) + 2) // 5 + d - 1
    doe = yoe * 365 + yoe // 4 - yoe // 100 + doy
    return era * 146097 + doe - 719468

def _civil(z):
    """(year, month, day) of a day number from 1970-01-01."""
    z += 719468
    era = z // 146097
    doe = z - era * 146097
    yoe = (doe - doe // 1460 + doe // 36524 - doe // 146096) // 365
    y = yoe + era * 400
    doy = doe - (365 * yoe + yoe // 4 - yoe // 100)
    mp = (5 * doy + 2) // 153
    d = doy - (153 * mp + 2) // 5 + 1
    m = mp + 3 if mp < 10 else mp - 9
    return (y + 1 if m <= 2 else y), m, d

def _tz_secs(z):
    z = z.strip()
    if not z or z in ("GMT", "UTC", "UT", "Z"): return 0
    sign = -1 if z[0] == "-" else 1
    z = z[1:].replace(":", "") if z[0] in "+-" else z
    if len(z) >= 4 and z[:4].isdigit(): return sign * (int(z[:2]) * 3600 + int(z[2:4]) * 60)
    return 0

def parse_http_date(s):
    try:
        p = s.strip().split()
        if p[0][-1:] == ",": p = p[1:]
        d, mo, y = int(p[0]), _MON[p[1][:3]], int(p[2])
        t = p[3].split(":")
        off = _tz_secs(p[4]) if len(p) > 4 else 0
        return _days(y, mo, d) * 86400 + int(t[0]) * 3600 + int(t[1]) * 60 + int(t[2]) - off, off
    except: return 0, 0

def sync_time():
    try:
        with pool.socket() as s:
            s.settimeout(5)
            s.connect(("data.t-skylt.se", 89))
            s.sendall(b"GET / HTTP/1.0\r\nHost: data.t-skylt.se\r\n\r\n")
            buf = bytearray(512)
            n = s.recv_into(buf)
            raw = bytes(buf[:n]).decode("utf-8")
        utc, off = parse_http_date(raw.split("Date:", 1)[1].split("\r\n")[0])
        if utc:
            clock["utc"], clock["mono"], clock["src"] = utc, time.monotonic(), "t-skylt"
            if clock["off_src"] != "place": clock["off"], clock["off_src"] = off, "t-skylt"
            return True
    except Exception as e: print("Time server:", e)
    return False

def local_now():
    """Local seconds since 1970 (0 if the time is not known yet)."""
    if not clock["utc"]: return 0
    return clock["utc"] + int(time.monotonic() - clock["mono"]) + clock["off"]

def split_time(loc):
    days = loc // 86400
    s = loc - days * 86400
    y, m, d = _civil(days)
    return {"y": y, "m": m, "d": d, "wd": (days + 4) % 7, "h": s // 3600, "min": (s // 60) % 60, "s": s % 60, "days": days}

def hm(h, m): return ("0" if h < 10 else "") + str(h) + ":" + ("0" if m < 10 else "") + str(m)
def date_str(t): return tx()["days"][t["wd"]] + " " + str(t["d"]) + " " + tx()["months"][t["m"] - 1]

# -- WEATHER (Open-Meteo, no key; the forecast of one weather service when the user chose one) -------------------------------
weather = {"ok": False, "last": -9999.0, "err": "", "fallback": False}
WX_MIN = 15 * 60
TALL = DISP_H >= 64   # a board with room for more forecast lines (the 2X): chance of rain and wind too

def wmo(code, day=1):
    if code == 0: return "clear", ("sun" if day else "clear_night")
    if code <= 2: return "partly", ("partly" if day else "partly_night")
    if code == 3: return "cloud", "cloud"
    if code in (45, 48): return "fog", "fog"
    if 51 <= code <= 57: return "drizzle", "rain"
    if code in (65, 82): return "heavy", "heavy_rain"
    if 61 <= code <= 64 or 80 <= code <= 81: return "rain", "rain"
    if code in (66, 67): return "sleet", "sleet"
    if 71 <= code <= 77 or code in (85, 86): return "snow", "snow"
    if code >= 95: return "thunder", "thunder"
    return "cloud", "cloud"
ICON8_OF = {"sun": "sun", "clear_night": "moon", "partly": "partly", "partly_night": "partly", "cloud": "cloud", "fog": "fog",
            "rain": "rain", "heavy_rain": "rain", "sleet": "sleet", "snow": "snow", "thunder": "thunder"}

def _wx_get(src):
    """Open-Meteo's answer for the place from one source, or None when that source has no weather there."""
    url = ("https://api.open-meteo.com/v1/forecast?latitude=" + str(cfg["lat"]) + "&longitude=" + str(cfg["lon"]) +
           "&current=temperature_2m,weather_code,is_day"
           "&daily=weather_code,temperature_2m_max,temperature_2m_min" +
           (",precipitation_probability_max,wind_speed_10m_max&wind_speed_unit=ms" if TALL else "") +
           "&timezone=auto&forecast_days=6" + ("" if src == "auto" else "&models=" + src))
    r = requests.get(url, timeout=10)
    if not clock["utc"]:
        utc, off = parse_http_date(r.headers.get("date", ""))
        if utc: clock["utc"], clock["mono"], clock["src"] = utc, time.monotonic(), "weather"
    j = r.json()
    r.close()
    cur, dl = j.get("current"), j.get("daily")
    if not cur or not dl or None in (cur["temperature_2m"], cur["weather_code"], dl["temperature_2m_max"][0],
                                     dl["temperature_2m_min"][0], dl["weather_code"][0]):
        if src == "auto": raise ValueError(j.get("reason", "no weather for this place"))
        return None
    return j

def fetch_weather():
    if asleep(): return                        # (weather["last"] stays old: fetched when the display is back on)
    weather["last"] = time.monotonic()
    try:
        j = _wx_get(cfg["wx_src"])
        weather["fallback"] = j is None          # the chosen service does not cover the place: Open-Meteo's own pick
        if j is None:
            gc.collect()
            j = _wx_get("auto")
        cur, dl = j["current"], j["daily"]
        if "utc_offset_seconds" in j:             # the chosen place's own time
            clock["off"], clock["off_src"] = j["utc_offset_seconds"], "place"
            if cfg["tz"] != clock["off"] // 60: cfg["tz"] = clock["off"] // 60; save_cfg()
        weather.update({"ok": True, "err": "", "temp": cur["temperature_2m"],
                        "code": cur["weather_code"], "day": cur.get("is_day", 1),
                        "days": [(dl["time"][i], dl["temperature_2m_max"][i], dl["temperature_2m_min"][i], dl["weather_code"][i],
                                  dl["precipitation_probability_max"][i] if TALL else None, dl["wind_speed_10m_max"][i] if TALL else None)
                                 for i in range(len(dl["time"]))
                                 if None not in (dl["temperature_2m_max"][i], dl["temperature_2m_min"][i], dl["weather_code"][i])]})
        j = None
    except Exception as e:
        weather["err"] = str(e)
        print("Weather:", e)
    gc.collect()
    fetch_calendar()                          # on the same 15-minute rhythm
    fetch_holidays()

def deg(v): return str(int(v + 0.5) if v >= 0 else -int(-v + 0.5))

# -- PUBLIC HOLIDAYS (Nager.Date, no key) ------------------------------------------
# The year's public holidays of the place's country, read once a day. On a holiday its name is the
# first line of the calendar page, and the clock shows it in turns with the date when it fits. The name
# is in the country's own language ("Juldagen") when the font can write it, else in English.
hol = {"key": "", "days": {}, "try": -99999.0, "err": ""}

def fetch_holidays():
    loc = local_now()
    if not loc: return
    t = split_time(loc)
    if not cfg["cc"]:                         # a place chosen before v0.6 has no country: ask for it once
        if hol["key"] == "?": return
        hol["key"] = "?"
        try:
            r = requests.get("https://geocoding-api.open-meteo.com/v1/search?count=1&name=" + cfg["city"].replace(" ", "+"), timeout=10)
            j = r.json()
            r.close()
            cfg["cc"] = j["results"][0]["country_code"].upper()[:2]
            save_cfg()
        except Exception as e:
            print("Country:", e); return
    key = cfg["cc"] + str(t["y"]) + "-" + str(t["days"])
    if hol["key"][:6] == key[:6] and (hol["key"] == key or time.monotonic() - hol["try"] < 3600): return
    if hol["key"][:6] != key[:6]: hol["days"] = {}      # another country or year
    hol["try"] = time.monotonic()
    try:
        r = requests.get("https://date.nager.at/api/v3/PublicHolidays/" + str(t["y"]) + "/" + cfg["cc"], timeout=10)
        if r.status_code != 200:
            r.close()
            hol["err"] = "no holidays for " + cfg["cc"]
        else:
            j = r.json()
            r.close()
            hol["days"] = {h["date"]: _hol_name(h) for h in j if h.get("global", True)}
            hol["err"] = ""
            j = None
        hol["key"] = key                      # done for today (a country the service does not know: tried once a day)
        cal["key"] = ""
    except Exception as e:
        hol["key"] = key[:6]
        hol["err"] = "no answer"
        print("Holidays:", e)
    gc.collect()

def _hol_name(h):
    """The holiday's name in the country's own language when the font has all its letters, else in English."""
    n = (h.get("localName") or "").strip()
    if n and all(c == " " or _ch(font_compact, c) is not None for c in n): return n[:40]
    return h["name"][:40]

def holiday(t):
    """The name of the public holiday on the day of t, or ""."""
    return hol["days"].get("%04d-%02d-%02d" % (t["y"], t["m"], t["d"]), "")

def turn(t): return (t["s"] // 3) % 2 == 1    # two texts that share a place take turns every 3 s

# -- CALENDAR ------------------------------------------------------------------
# One event per line:  "16:00 Dentist" (every day), "mon 09:30 Standup" (every week),
# "2026-12-24 15:00 Party" (that day). A time may have an end: "16:00-17:00 Dentist".
_WD = {}
for _days_ in (TXT["en"]["days"], ("sön", "mån", "tis", "ons", "tor", "fre", "lör")):   # Swedish names still work
    for _i, _d in enumerate(_days_): _WD[_d] = _i

# The linked calendar is read by data.t-skylt.se (a board cannot hold a whole calendar file): it
# answers with the next two days as lines like "2026-12-10 16:00-17:00 Dentist" ("--:--" = all day;
# the end is there because the board asks for it, and only when the calendar has one).
CAL_URL = "https://data.t-skylt.se/calendar"
ical = {"lines": [], "err": "", "at": ""}

def fetch_calendar():
    if asleep(): return
    if not cfg["ical"]:
        ical.update({"lines": [], "err": "", "at": ""}); return
    try:
        r = requests.post(CAL_URL, json={"url": cfg["ical"], "tz": clock["off"] // 60, "days": 2, "end": 1}, timeout=25)
        j = r.json()
        r.close()
        if j.get("ok"):
            ical["lines"] = [l[:80] for l in j.get("events", [])[:40]]
            ical["err"] = ""
            t = split_time(local_now()) if local_now() else None
            ical["at"] = hm(t["h"], t["min"]) if t else ""
        else: ical["err"] = j.get("err", "?")
        j = None
    except Exception as e:
        ical["err"] = "no answer"
        print("Calendar:", e)
    cal["key"] = ""
    gc.collect()

def events_on(t):
    """The day's events as (start, title, end) in minutes; start -2 = public holiday, -1 = all day; end -1 = none."""
    out = []
    h = holiday(t)
    if h: out.append((-2, h, -1))                 # first of the day, like an all-day event
    for line in cfg["events"].split("\n") + ical["lines"]:
        p = line.strip().split(" ", 1)
        if len(p) < 2: continue
        first, rest = p[0].lower(), p[1].strip()
        if first in _WD:
            if _WD[first] != t["wd"]: continue
            p = rest.split(" ", 1)
            if len(p) < 2: continue
            first, rest = p[0], p[1].strip()
        elif len(first) == 10 and first[4] == "-":
            try:
                if (int(first[:4]), int(first[5:7]), int(first[8:10])) != (t["y"], t["m"], t["d"]): continue
            except: continue
            p = rest.split(" ", 1)
            if len(p) < 2: continue
            first, rest = p[0], p[1].strip()
        if first == "--:--": out.append((-1, rest, -1)); continue        # all day
        se = first.replace(".", ":").split("-")
        try:
            q = se[0].split(":")
            h, m = int(q[0]), int(q[1])
            end = -1
            if len(se) > 1 and se[1]:
                q = se[1].split(":")
                end = (int(q[0]) * 60 + int(q[1])) % 1440
        except: continue
        out.append((h * 60 + m, rest, end))
    out.sort()
    return out

# -- PAGES ---------------------------------------------------------------------
bmp = displayio.Bitmap(DISP_W, DISP_H, 16)
screen = displayio.Group()
screen.append(displayio.TileGrid(bmp, pixel_shader=palette))
state = {"page": 0, "since": 0.0, "drawn": "", "msg": ""}

_BL = {}
GAP = 2
def _blank(f, ch):
    """(blank columns on the left, on the right) of a letter."""
    k = (id(f), ch)
    if k not in _BL:
        g = f[ch]; w = g[0]
        ink = [x for x in range(w) if any((r >> (w - x)) & 1 for r in g[1:])]
        _BL[k] = (ink[0], w - 1 - ink[-1]) if ink else (0, 0)
    return _BL[k]

def draw_digits(s, color, blink=True, y=None):
    """The big digits (Segment 24), centred on what is lit. Returns the top row they use."""
    f = font("seg")
    fh = f["fontheight"]
    if y is None: y = max(0, min((DISP_H - fh) // 2, DISP_H - 8 - fh))    # in the middle of the screen, but clear of the bottom line
    # the colon gets the same 2 px of space on each side as the digits have between them
    pos, x = [], 0
    for i in range(len(s)):
        ch = s[i]
        if ch == ":" and i: x += GAP - (_blank(f, ":")[0] + _blank(f, s[i - 1])[1])
        if i and s[i - 1] == ":": x += GAP - (_blank(f, ":")[1] + _blank(f, ch)[0])
        pos.append(x)
        x += f[ch][0]
    # centred on what is lit, not on the letters' boxes: a digit's box has two dark columns on its
    # left and none on its right, and a "1" is only the three columns on the right of its box
    a = pos[0] + _blank(f, s[0])[0]
    b = x - _blank(f, s[-1])[1]
    x0 = (DISP_W - (b - a)) // 2 - a
    for i in range(len(s)):
        ch = s[i]
        g = glyph(f, ch, color)
        if g is not None and (ch != ":" or blink): _blit(bmp, g, x0 + pos[i], y)
    return y

def two(n): return ("0" + str(n))[-2:]

def digit_rows(s):
    """A turned (narrow) board: the digits in rows that fit its width, "12:34" as "12" over "34".
    A row still too wide loses its tenths ("23.4" -> "23")."""
    f = font("seg")
    if text_w(s, f) <= DISP_W: return [s]
    rows = []
    for part in s.split(":"):
        if text_w(part, f) > DISP_W and "." in part: part = part.split(".")[0]
        rows.append(part)
    return rows

TL = 9                # a text line under the digits or the dial on a turned board
def tall_block(rows, lines, top_h, t, draw_top):
    """A turned board: draw_top(y) draws the top part (top_h rows high), the text lines go under it,
    all centred up and down. Lines that do not fit take turns, a screenful every 3 s.
    A line is (text, colour) or ("wx", None) for the weather icon and temperature."""
    f = tfont()
    room = max(0, (DISP_H - top_h - 2) // TL)
    shown = lines
    if len(lines) > room:
        shown = lines[:room] if room else []
        if room:
            pages = (len(lines) + room - 1) // room
            k = (t["s"] // 3) % pages if t else 0
            shown = lines[k * room:(k + 1) * room]
    h = top_h + (2 + room * TL if shown else 0)
    if len(lines) <= room: h = top_h + (2 + len(lines) * TL if lines else 0)
    y = max(0, (DISP_H - h) // 2)
    draw_top(y)
    y += top_h + 2
    for s, c in shown:
        if c is None:
            temp = deg(weather["temp"]) + "°"
            x = (DISP_W - 9 - text_w(temp, f)) // 2
            icon(bmp, ICON8_OF[wmo(weather["code"], weather["day"])[1]], x, y)
            text(bmp, temp, x + 9, y, C_SEC, f)
        else: text_c(bmp, s, DISP_W // 2, y, c, f)
        y += TL

def date_lines(t, dc=None, hc=None, extra=""):
    """Weekday and date for a turned board: one line if it fits, else two; a public holiday takes
    turns with the weekday."""
    f = tfont()
    dc = dc or C_MAIN
    day, date = tx()["days"][t["wd"]], str(t["d"]) + " " + tx()["months"][t["m"] - 1]
    hday = holiday(t)
    if hday and turn(t) and text_w(hday, f) <= DISP_W: day, dc = hday, C_HI
    if extra: date += " " + extra
    one = day + " " + date
    if text_w(one, f) <= DISP_W: return [(one, dc)]
    return [(day, dc), (date, hc or (C_HI if hday else dc))]

def draw_digits_tall(s, color, blink, lines, t):
    rows = digit_rows(s)
    fh = font("seg")["fontheight"]
    def top(y):
        for i, r in enumerate(rows): draw_digits(r, color, blink, y + i * (fh + 2))
    tall_block(rows, lines, len(rows) * (fh + 2) - 2, t, top)

def draw_clock(t):
    if cfg["clock_fn"] != "clock": return draw_timer()
    if cfg["face"] in ("analog", "rect"): return draw_face(t, cfg["face"])
    h = t["h"]
    if cfg["h12"]: s = str(h % 12 or 12) + ":" + two(t["min"])
    else: s = two(h) + ":" + two(t["min"])
    if cfg["show_seconds"] and SECS_OK: s += ":" + two(t["s"])
    if TALLSCR:
        lines = []
        if cfg["show_weather"] and weather["ok"]: lines.append(("wx", None))
        if cfg["show_date"]: lines += date_lines(t, extra=("am" if h < 12 else "pm") if cfg["h12"] else "")
        return draw_digits_tall(s, C_ACC, (not cfg["blink"]) or t["s"] % 2 == 0, lines, t)
    draw_digits(s, C_ACC, (not cfg["blink"]) or t["s"] % 2 == 0)
    if not (cfg["show_date"] or cfg["show_weather"]): return     # the time alone
    y = DISP_H - 7                            # bottom line in Compact: weather and date
    f = tfont()
    hday = holiday(t) if cfg["show_date"] else ""
    if hday and turn(t) and text_w(hday, f) <= DISP_W:        # a public holiday: its name has the row every other 3 s
        text_c(bmp, hday, DISP_W // 2, y, C_HI, f); return
    if cfg["show_weather"] and weather["ok"]:
        x = icon(bmp, ICON8_OF[wmo(weather["code"], weather["day"])[1]], 0, y)
        text(bmp, deg(weather["temp"]) + "°", x + 1, y, C_SEC, f)
    if cfg["show_date"]:
        d = date_str(t)
        if cfg["h12"]: d += " " + ("am" if h < 12 else "pm")
        text_r(bmp, d, DISP_W, y, C_MAIN, f)

# -- STOPWATCH AND COUNTDOWN (ported from the old Time app) ----------------------
# On the clock page: Show = Stopwatch or Countdown. The web page has
# Start/Pause and Reset. A countdown stops at zero and its digits flash.
SW_STOPPED, SW_RUNNING, SW_PAUSED, SW_FINISHED = 0, 1, 2, 3
SW_LABELS = ("Ready", "Running", "Paused", "Done")
sw = {"state": SW_STOPPED, "elapsed": 0, "start": 0.0}

def sw_ms():
    if sw["state"] == SW_RUNNING: return int((time.monotonic() - sw["start"]) * 1000) + sw["elapsed"]
    return sw["elapsed"]

def sw_start():
    if cfg["clock_fn"] == "countdown" and sw["elapsed"] >= int(cfg["preset_ms"]): sw["elapsed"] = 0
    sw["state"], sw["start"] = SW_RUNNING, time.monotonic()

def sw_pause():
    if sw["state"] == SW_RUNNING:
        sw["elapsed"] = sw_ms()
        sw["state"] = SW_PAUSED

def sw_reset(): sw.update({"state": SW_STOPPED, "elapsed": 0, "start": 0.0})

def sw_toggle():
    if sw["state"] == SW_RUNNING: sw_pause()
    elif sw["state"] == SW_FINISHED: sw_reset()
    else: sw_start()

def sw_check():
    """A countdown that reaches its preset stops, and its digits flash."""
    if cfg["clock_fn"] == "countdown" and sw["state"] == SW_RUNNING and sw_ms() >= int(cfg["preset_ms"]):
        sw["elapsed"], sw["state"] = int(cfg["preset_ms"]), SW_FINISHED

def timer_shown():
    """Milliseconds to show: time so far, or time left for a countdown."""
    ms = sw_ms()
    return max(0, int(cfg["preset_ms"]) - ms) if cfg["clock_fn"] == "countdown" else ms

def timer_text(ms):
    total = ms // 1000
    hh, mm, ss = total // 3600, (total % 3600) // 60, total % 60
    if hh: return str(hh) + ":" + two(mm) + ":" + two(ss)
    if cfg["tenths"]: return two(mm) + ":" + two(ss) + "." + str((ms % 1000) // 100)
    return two(mm) + ":" + two(ss)

def draw_timer():
    shown = timer_shown()
    st = sw["state"]
    flash = st == SW_FINISHED and int(time.monotonic() * 2) % 2 == 1
    if cfg["face"] in ("analog", "rect"):
        total = shown // 1000
        hands = {"h": total // 3600, "min": (total % 3600) // 60, "s": total % 60}
        draw_face(hands, cfg["face"], (SW_LABELS[st], ""))
    elif TALLSCR:
        draw_digits_tall(timer_text(shown), C_HI if flash else C_ACC, True, [(SW_LABELS[st], C_SEC)], None)
    else:
        draw_digits(timer_text(shown), C_HI if flash else C_ACC)
        text_c(bmp, SW_LABELS[st], DISP_W // 2, DISP_H - 7, C_SEC, tfont())
    preset = int(cfg["preset_ms"])
    if cfg["clock_fn"] == "countdown" and cfg["progress"] and preset > 0:
        rect_fill(0, DISP_H - 1, DISP_W, DISP_H, C_BG)
        rect_fill(0, DISP_H - 1, DISP_W * shown // preset, DISP_H, C_ACC)

# -- ANALOG CLOCK (the round dial of the Time app) ----------------------------------
# The dial stands on the left; weekday, date and the temperature are beside it. The dial's ring is
# soft, its twelve dots and the hour hand main, the minute hand accent, the second hand highlight.
def line(x0, y0, x1, y1, c):
    if bitmaptools:
        bitmaptools.draw_line(bmp, x0, y0, x1, y1, c); return
    dx, dy = abs(x1 - x0), -abs(y1 - y0)
    sx, sy = (1 if x0 < x1 else -1), (1 if y0 < y1 else -1)
    e = dx + dy
    while True:
        bmp[x0, y0] = c
        if x0 == x1 and y0 == y1: return
        e2 = 2 * e
        if e2 >= dy: e += dy; x0 += sx
        if e2 <= dx: e += dx; y0 += sy

def _angle(v, total): return v / total * 2 * math.pi - math.pi / 2

def hand(cx, cy, a, length, c, thick):
    ex = int(cx + math.cos(a) * length + 0.5)
    ey = int(cy + math.sin(a) * length + 0.5)
    line(cx, cy, ex, ey, c)
    if thick:
        dx = int(math.cos(a + math.pi / 2) + 0.5)
        dy = int(math.sin(a + math.pi / 2) + 0.5)
        line(cx + dx, cy + dy, ex, ey, c)
        line(cx - dx, cy - dy, ex, ey, c)

def circle(cx, cy, r, c):
    x, y, d = 0, r, 3 - 2 * r
    while x <= y:
        for px, py in ((cx + x, cy + y), (cx - x, cy + y), (cx + x, cy - y), (cx - x, cy - y),
                       (cx + y, cy + x), (cx - y, cy + x), (cx + y, cy - x), (cx - y, cy - x)):
            if 0 <= px < DISP_W and 0 <= py < DISP_H: bmp[px, py] = c
        if d < 0: d += 4 * x + 6
        else:
            d += 4 * (x - y) + 10
            y -= 1
        x += 1

def draw_face(t, kind, info=None):
    """The analog face: a round dial, or a square one for kind 'rect', with the hands from t. info = (top, bottom)
    text for the timer; without it the clock's weekday, date, holiday and weather are beside the face."""
    R = min(DISP_W, DISP_H) // 2 - 2
    wide = DISP_W >= 100                      # the XS has no room for a dial in the middle and text beside it
    cx, cy = (DISP_W // 2 if wide else R + 2), DISP_H // 2
    if TALLSCR:                               # a turned board: the dial on top, the lines under it
        if info is not None: lines = [(info[0], C_ACC)] + ([(info[1], C_HI)] if info[1] else [])
        else:
            lines = date_lines(t, C_ACC, C_ACC) if cfg["show_date"] and "wd" in t else []
            if weather["ok"] and cfg["show_weather"]: lines.append(("wx", None))
        pos = []
        tall_block(None, lines, 2 * R + 1, t if "wd" in t else None, lambda y: pos.append(y))
        cx, cy = DISP_W // 2, pos[0] + R
    if cfg["show_border"]:
        if kind == "rect":
            line(cx - R, cy - R, cx + R, cy - R, C_SEC)
            line(cx - R, cy + R, cx + R, cy + R, C_SEC)
            line(cx - R, cy - R, cx - R, cy + R, C_SEC)
            line(cx + R, cy - R, cx + R, cy + R, C_SEC)
        else:
            circle(cx, cy, R, C_SEC)
    if cfg["show_dots"]:                      # a dot for every hour, on the edge
        for i in range(12):
            a = _angle(i, 12)
            ca, sa = math.cos(a), math.sin(a)
            k = R
            if kind == "rect":
                k = min(R / abs(ca) if abs(ca) > 0.001 else 9999, R / abs(sa) if abs(sa) > 0.001 else 9999)
            bmp[int(cx + ca * k + 0.5), int(cy + sa * k + 0.5)] = C_MAIN
    hand(cx, cy, _angle(t["min"], 60), int(R * 0.8), C_ACC, True)
    hand(cx, cy, _angle(t["h"] % 12 + t["min"] / 60, 12), int(R * 0.5), C_MAIN, True)
    hand(cx, cy, _angle(t["s"], 60), int(R * 0.85), C_HI, False)
    bmp[cx, cy] = C_MAIN
    if TALLSCR: return
    # weekday, date and weather to the right of the dial. The dial is in the middle of the screen and
    # the lines start just after it; on the XS the dial is on the left and they are centred in the rest.
    f = tfont()
    if info is not None:
        day, date, dc, hc, temp = info[0], info[1], C_ACC, C_HI, ""
    else:
        day, date = (tx()["days"][t["wd"]], str(t["d"]) + " " + tx()["months"][t["m"] - 1]) if cfg["show_date"] else ("", "")
        dc = C_ACC
        hday = holiday(t) if cfg["show_date"] else ""     # a public holiday: the date is in the highlight colour, and the
        hc = C_HI if hday else C_ACC                      # name takes turns with the weekday where it fits (the XL)
        if hday and turn(t) and text_w(hday, f) <= DISP_W - (cx + R + 5 if wide else cx + R + 2): day, dc = hday, C_HI
        temp = deg(weather["temp"]) + "°" if weather["ok"] and cfg["show_weather"] else ""
    y = (DISP_H - 28) // 2
    if wide:
        need = max(text_w(day, f), text_w(date, f), 9 + text_w(temp, f))
        x = min(cx + R + 5, DISP_W - need)
        text(bmp, day, x, y, dc, f)
        text(bmp, date, x, y + 9, hc, f)
        x += 1                                # (letters have a blank first column, the icon has not)
    else:
        xc = (cx + R + 2 + DISP_W) // 2
        text_c(bmp, day, xc, y, dc, f)
        text_c(bmp, date, xc, y + 9, hc, f)
        x = xc - (9 + text_w(temp, f)) // 2
    if temp:
        icon(bmp, ICON8_OF[wmo(weather["code"], weather["day"])[1]], x, y + 20)
        text(bmp, temp, x + 9, y + 20, C_SEC, f)

# -- WEATHER SCENE (the moving pictures of the Weather app) -------------------------
# Sky with sun or moon, drifting clouds, birds, rain, snow, lightning, a beach when it is clear and
# above 23 degrees, a winter village when it snows below zero. The picture has the rows above the
# bottom text line. Its colours are the Weather app's own (a sky is blue in every palette) and use
# the palette places 5-14, which the four scheme colours leave free.
S_SKY, S_SUN, S_GLOW, S_WHITE, S_CLA, S_CLB, S_PART, S_X1, S_X2, S_X3 = 5, 6, 7, 8, 9, 10, 11, 12, 13, 14
SKY_H = DISP_H - 8
_SKY = {"clear": (10, 25, 40), "partly_cloudy": (8, 20, 38), "cloudy": (8, 20, 38), "snow": (8, 20, 38),
        "fog": (30, 31, 34), "drizzle": (5, 18, 40), "rain": (5, 18, 40), "storm": (3, 4, 7)}
scn = {"key": None, "frame": 0, "clouds": [], "parts": [], "birds": [], "bolt": [], "age": 9999, "next": 0, "still": {}}

def wx_cond(code):
    if code <= 1: return "clear"
    if code == 2: return "partly_cloudy"
    if code == 3: return "cloudy"
    if code in (45, 48): return "fog"
    if 51 <= code <= 57: return "drizzle"
    if 61 <= code <= 67 or 80 <= code <= 82: return "rain"
    if 71 <= code <= 77 or code in (85, 86): return "snow"
    if code >= 95: return "storm"
    return "clear"

def scene_key():
    """(condition, night, beach, winter) of the weather as it is now."""
    cond = wx_cond(weather["code"])
    night = not weather["day"]
    return (cond, night, cond == "clear" and weather["temp"] > 23 and not night, cond == "snow" and weather["temp"] < 0)

def scene_palette():
    if not scn["key"]: return
    cond, night, beach, winter = scn["key"]
    cols = {S_SKY: (0, 0, 0) if night else _SKY[cond], S_WHITE: (120, 120, 120), S_CLB: (40, 42, 48),
            S_SUN: (120, 110, 30) if night else (120, 100, 0), S_GLOW: (120, 55, 0),
            S_CLA: (90, 92, 100) if cond in ("partly_cloudy", "cloudy") else (55, 58, 65),
            S_PART: (90, 95, 110) if cond == "snow" else (40, 60, 100), S_X1: (130, 130, 60)}
    if beach: cols.update({S_X1: (100, 15, 15), S_X2: (110, 90, 30), S_X3: (15, 50, 90), S_PART: (60, 30, 10)})
    if winter: cols.update({S_X1: (90, 12, 12), S_X2: (8, 45, 12), S_X3: (20, 55, 20), S_GLOW: (50, 28, 8),
                            S_SUN: (120, 100, 20), S_CLA: (30, 50, 80)})
    for i in cols: palette[i] = _led(cols[i])

def scene_init():
    W, H = DISP_W, DISP_H
    cond = scn["key"][0]
    scn["clouds"], scn["parts"], scn["birds"], scn["bolt"] = [], [], [], []
    scn["still"] = {}
    scn["age"] = 9999
    scn["next"] = scn["frame"] + random.randint(60, 120)
    if cond in ("clear", "partly_cloudy"):
        for _ in range(1 if scn["key"][1] else 3):
            scn["birds"].append([float(random.randint(-W, W)), float(random.randint(3, max(4, H // 2 - 8))),
                                 random.uniform(0.0, 6.28), random.uniform(0.25, 0.55)])
        if cond == "partly_cloudy":               # one cloud that drifts in front of the sun
            scn["clouds"].append([float(random.randint(W // 3, W - 10)), 2.0, 12, S_CLA])
    elif cond in ("cloudy", "fog"):
        for _ in range(4):
            scn["clouds"].append([float(random.randint(-12, W)), float(random.randint(1, H // 3)),
                                  random.randint(10, 18), S_CLA if cond == "cloudy" else S_WHITE])
    elif cond in ("drizzle", "rain", "storm"):
        for _ in range(3):
            scn["clouds"].append([float(random.randint(0, max(1, W - 20))), float(random.randint(0, 5)),
                                  random.randint(16, 24), S_CLB if cond == "storm" else S_CLA])
        for _ in range(40 if cond == "storm" else (22 if cond == "rain" else 5)):
            vy = random.uniform(1.5, 2.8)
            scn["parts"].append([float(random.randint(0, W - 1)), float(random.randint(-H, 0)), -vy * 0.18, vy])
    elif cond == "snow":
        scn["clouds"].append([float(random.randint(0, W - 16)), 0.0, 14, S_CLA])
        scn["clouds"].append([float(random.randint(0, W - 14)), 2.0, 12, S_CLB])
        for _ in range(20):
            scn["parts"].append([float(random.randint(0, W - 1)), float(random.randint(-H, 0)),
                                 random.uniform(-0.35, 0.35), random.uniform(0.2, 0.55)])

def _sp(x, y, c):
    x, y = int(x), int(y)
    if 0 <= x < DISP_W and 0 <= y < SKY_H: bmp[x, y] = c

def _fill(x, y, w, h, c):
    x1, y1, x2, y2 = max(0, x), max(0, y), min(DISP_W, x + w), min(SKY_H, y + h)
    if x2 > x1 and y2 > y1: rect_fill(x1, y1, x2, y2, c)

def _still(name, draw, x0, y0, x1, y1):
    """A part of the scene that does not move. draw() makes it pixel by pixel the first time; after
    that the area x0..x1, y0..y1 is copied from its own small bitmap."""
    global bmp
    x0, y0, x1, y1 = max(0, x0), max(0, y0), min(DISP_W, x1), min(SKY_H, y1)
    g = scn["still"].get(name)
    if g is None:
        screen, bmp = bmp, displayio.Bitmap(DISP_W, SKY_H, 16)
        try:
            bmp.fill(T)
            draw()
            g = displayio.Bitmap(x1 - x0, y1 - y0, 16)
            mxdraw.blit(g, bmp, 0, 0, None, x0, y0, x1, y1)
        finally: bmp = screen
        scn["still"][name] = g
    _blit(bmp, g, x0, y0)

def _disc(cx, cy, r, c):
    for dy in range(-r, r + 1):
        for dx in range(-r, r + 1):
            if dx * dx + dy * dy <= r * r: _sp(cx + dx, cy + dy, c)

def scene_cloud(x, y, w, c):                    # a body with three bumps
    hw = max(2, w // 3)
    _fill(x, y + 2, w, max(3, w // 5), c)
    _fill(x + 1, y + 1, hw, 2, c)
    _fill(x + w // 2 - 1, y, hw + 1, 2, c)
    _fill(x + w - hw - 1, y + 1, hw, 2, c)

def scene_sun(night):
    r = min(5, DISP_H // 7)
    cx, cy = DISP_W - r - 4, r + 2
    phase = (scn["frame"] // 6) % 2             # eight rays, long and short taking turns
    _still(("sun", phase), lambda: _sun(night, r, cx, cy, phase), cx - r - 3, cy - r - 3, cx + r + 4, cy + r + 4)

def _sun(night, r, cx, cy, phase):
    if night:                                   # a crescent: a disc without the part a second disc covers
        sx, sy = cx - r // 3, cy - 1
        for dy in range(-r, r + 1):
            for dx in range(-r, r + 1):
                if dx * dx + dy * dy <= r * r and (cx + dx - sx) ** 2 + (cy + dy - sy) ** 2 > r * r:
                    _sp(cx + dx, cy + dy, S_SUN)
        return
    for dy in range(-r - 1, r + 2):             # glow ring
        for dx in range(-r - 1, r + 2):
            if r * r < dx * dx + dy * dy <= (r + 1) * (r + 1): _sp(cx + dx, cy + dy, S_GLOW)
    _disc(cx, cy, r, S_SUN)
    for i, (rx, ry) in enumerate(((0, -1), (1, -1), (1, 0), (1, 1), (0, 1), (-1, 1), (-1, 0), (-1, -1))):
        for l in range(1, (2 if (i + phase) % 2 == 0 else 1) + 1):
            _sp(cx + rx * (r + 1 + l), cy + ry * (r + 1 + l), S_GLOW)

def scene_beach():
    W = DISP_W
    sea_y, sand_y = SKY_H * 2 // 3, SKY_H - 3
    rect_fill(0, sea_y, W, sand_y, S_X3)
    x0, last = 0, None                          # foam on a gentle wave, a stretch of even height at a time
    for x in range(W + 1):
        wv = int(math.sin(scn["frame"] * 0.06 + x * 0.25) * 1.2) if x < W else None
        if wv != last:
            if x: rect_fill(x0, sea_y + last, x, sea_y + last + 1, S_WHITE)
            x0, last = x, wv
    rect_fill(0, sand_y, W, SKY_H, S_X2)
    px, top, pr = W // 4, sand_y - 7, max(4, W // 10)
    _still("parasol", lambda: _parasol(px, top, pr, sand_y), px - pr, top - pr, px + pr + 1, sand_y + 1)

def _parasol(px, top, pr, sand_y):
    for y in range(top, sand_y + 1): _sp(px, y, S_PART)
    for dy in range(0, pr + 1):
        for dx in range(-pr, pr + 1):
            if dx * dx + dy * dy <= pr * pr:
                _sp(px + dx, top - dy, S_X1 if (((dx + pr) * 4) // (2 * pr + 1)) % 2 == 0 else S_WHITE)
    for dx in range(-pr, pr + 1): _sp(px + dx, top, S_X1)

def _pine(cx, ground_y, h, c):
    trunk = max(2, h // 4)
    ch = h - trunk
    top = ground_y - h
    for y in range(ground_y - trunk, ground_y): _sp(cx, y, S_GLOW)
    for row in range(ch):
        hw = (row * (ch // 3 + 2)) // ch
        for dx in range(-hw, hw + 1): _sp(cx + dx, top + row, c)
        if row < 2 or row % 3 == 0:               # snow on the tips
            _sp(cx - hw, top + row, S_WHITE); _sp(cx + hw, top + row, S_WHITE)
    _sp(cx, top, S_WHITE); _sp(cx, top + 1, S_WHITE)

def scene_winter(): _still("winter", _winter, 0, SKY_H // 2 - 5, DISP_W, SKY_H)

def _winter():                                  # the village: house, trees, snowman and the ground
    W = DISP_W
    gy = SKY_H - 2                              # the ground is 2 px
    hx, hw, hh = W * 3 // 5, max(10, W // 5), max(7, SKY_H // 4)       # the red house
    hy = gy - hh
    rh = max(3, hh // 3)
    _fill(hx, hy, hw, hh, S_X1)
    cxh = hx + hw // 2
    for row in range(rh):                       # roof: black, with snow on the top
        span = (row + 1) * hw // (2 * rh)
        for x in range(cxh - span, cxh + span + 1): _sp(x, hy - rh + row, S_WHITE if row < 2 else C_BG)
    chx = cxh + hw // 4                         # chimney
    for y in range(hy - rh - max(2, rh // 2), hy - rh + rh // 2 + 1):
        _sp(chx, y, C_BG); _sp(chx + 1, y, C_BG)
    _fill(hx + hw // 5, hy + hh // 3, max(2, hw // 5), max(2, hh // 4), S_SUN)      # lit window
    dh = max(3, hh // 2)
    _fill(hx + hw * 3 // 5, gy - dh, max(2, hw // 6), dh, S_GLOW)                    # door
    _pine(W * 2 // 5, gy, max(8, SKY_H // 3), S_X2)
    _pine(W // 7, gy, max(5, SKY_H // 5), S_X3)
    sx, br = W // 4, max(3, SKY_H // 10)        # the snowman
    by = gy - br
    hr = max(2, br * 2 // 3)
    hdy = by - br - hr
    _disc(sx, by, br, S_WHITE)
    _disc(sx, hdy, hr, S_WHITE)
    _sp(sx - 1, hdy - 1, C_BG); _sp(sx + 1, hdy - 1, C_BG)
    _sp(sx, hdy, S_SUN); _sp(sx + 1, hdy, S_SUN)
    for y in (by - br // 2, by, by + br // 2): _sp(sx, y, C_BG)
    for i in range(1, br + 1):
        _sp(sx - br - i, by - br // 2 + i // 2, S_GLOW); _sp(sx + br + i, by - br // 2 + i // 2, S_GLOW)
    rect_fill(0, gy, W, gy + 2, S_CLA)          # the ground last, with patches of snow
    for x in range(W):
        h = (x * 137 + 53) % 97
        if h % 5 < 2: _sp(x, gy, S_WHITE)
        if h % 7 < 1: _sp(x, gy + 1, S_WHITE)

def scene_draw():
    """One frame of the scene: everything moves a step and the sky rows are drawn again."""
    W = DISP_W
    key = scene_key()
    if key != scn["key"]:
        scn["key"] = key
        scene_palette()
        scene_init()
    cond, night, beach, winter = key
    fr = scn["frame"] = scn["frame"] + 1
    rect_fill(0, 0, W, SKY_H, S_SKY)
    if cond == "storm":
        if fr >= scn["next"]:                   # a new lightning: its path, top to bottom
            scn["age"] = 0
            scn["next"] = fr + random.randint(60, 140)
            scn["bolt"] = []
            x = random.randint(W // 5, 4 * W // 5)
            for y in range(SKY_H - 2):
                scn["bolt"].append((x, y))
                if (y + 1) % 3 == 0: x = max(2, min(W - 3, x + random.choice((-2, -1, 1, 2))))
        if scn["age"] < 3:                      # the flash, around the path
            for bx, by in scn["bolt"]: _fill(bx - 3, by, 7, 1, S_X1)
        scn["age"] += 1
    if cond in ("clear", "partly_cloudy"): scene_sun(night)
    if cond != "clear":
        for cl in scn["clouds"]:
            cl[0] -= 0.07
            if cl[0] + cl[2] < -5: cl[0] = float(W + 3)
            scene_cloud(int(cl[0]), int(cl[1]), cl[2], cl[3])
    for b in scn["birds"]:
        b[0] += b[3]
        b[2] += 0.12
        if b[0] > W + 5:
            b[0] = -5.0
            b[1] = float(random.randint(3, max(4, DISP_H // 2 - 8)))
        x, y = int(b[0]), int(b[1])
        wy = -1 if int(b[2] * 2) % 4 < 2 else 0   # wings up, wings level
        _sp(x - 2, y + wy, S_CLB); _sp(x - 1, y, S_CLB); _sp(x, y + 1, S_CLB); _sp(x + 1, y, S_CLB); _sp(x + 2, y + wy, S_CLB)
    if beach: scene_beach()
    if winter: scene_winter()
    snow = cond == "snow"
    for p in scn["parts"]:
        if snow: p[0] = (p[0] + p[2] + math.sin(fr * 0.04 + p[0] * 0.15) * 0.08) % W      # flakes sway
        else: p[0] += p[2]
        p[1] += p[3]
        if p[1] >= SKY_H:                         # at the bottom: start again at the top
            p[0], p[1] = float(random.randint(0, W - 1)), -1.0
            continue
        _sp(p[0], p[1], S_PART)
        if not snow: _sp(p[0] - 1, p[1] - 1, S_PART)                                       # a slanted streak
    if cond == "storm" and 3 <= scn["age"] < 12:
        for bx, by in scn["bolt"]: _fill(bx, by, 2, 1, S_X1)

def draw_weather(t):
    """The moving picture, and one line under it: now on the left, today's highest and lowest on the right."""
    f = tfont()
    if not weather["ok"]:
        text(bmp, "...", 2, 2, C_MAIN, f); return
    scene_draw()
    y = DISP_H - 7
    now = deg(weather["temp"]) + "°"
    d0 = weather["days"][0]
    lo, hi = deg(d0[2]) + "°", deg(d0[1]) + "°"
    if text_w(now, f) + text_w(hi, f) + text_w(lo, f) + 4 > DISP_W:     # a narrow (turned) board: now, then highest and lowest
        if turn(t):
            text_c(bmp, hi, DISP_W // 4, y, C_HI, f); text_c(bmp, lo, DISP_W * 3 // 4, y, C_SEC, f)
        else: text_c(bmp, now, DISP_W // 2, y, C_MAIN, f)
        return
    text(bmp, now, 0, y, C_MAIN, f)
    text_r(bmp, lo, DISP_W, y, C_SEC, f)
    text_r(bmp, hi, DISP_W - text_w(lo, f) - 2, y, C_HI, f)

def draw_forecast(t):
    """One column per coming day: weekday, icon, highest, lowest. Four days, five on a board as wide as
    the XL. A tall board (2X) has two more lines: the chance of rain and the strongest wind."""
    if not weather["ok"]: return
    f = font("compact")
    n = 5 if DISP_W >= 192 else 4
    cw = DISP_W // n
    tall, cols, bh = TALL, n, 0
    if TALLSCR:       # a turned board: the days in a grid, 16 px columns (32 px with rain and wind on the 2X)
        cw = 32 if DISP_W >= 64 else 16
        cols = DISP_W // cw
        bh = 64 if cw >= 32 else 32
        tall = bh == 64
        n = min(5, cols * max(1, DISP_H // bh))
    ys = (2, 11, 21, 30, 43, 53) if tall else (0, 8, 16, 24)
    for i, (day, mx, mn, code, rain, wind) in enumerate(weather["days"][1:1 + n]):
        cx = (i % cols) * cw + cw // 2
        if bh: ys = tuple(v + (i // cols) * bh + (DISP_H - (DISP_H // bh) * bh) // 2 for v in ((2, 11, 21, 30, 43, 53) if tall else (0, 8, 16, 24)))
        try: wd = (_days(int(day[:4]), int(day[5:7]), int(day[8:10])) + 4) % 7
        except: wd = 0
        text_c(bmp, tx()["days"][wd], cx, ys[0], C_ACC, f)
        icon(bmp, ICON8_OF[wmo(code, 1)[1]], cx - 4, ys[1])
        s = deg(mx) + "°"
        if text_w(s, f) > cw: s = deg(mx)           # "-10°" does not fit a 16 px column
        text_c(bmp, s, cx, ys[2], C_MAIN, f)
        s = deg(mn) + "°"
        if text_w(s, f) > cw: s = deg(mn)
        text_c(bmp, s, cx, ys[3], C_SEC, f)
        if tall:
            if rain is not None: text_c(bmp, str(int(rain)) + "%", cx, ys[4], C_ACC, f)
            if wind is not None: text_c(bmp, deg(wind) + "m/s", cx, ys[5], C_SEC, f)

# -- CALENDAR PAGE -------------------------------------------------------------
# The date on top, centred. Under it a list, one line per event: the time stands still and a title
# too long for its line slides back and forth. With more lines than fit, the list moves up one line
# at a time to the bottom, then back down one line at a time to the top. Every move, of the list and
# of a sliding title or time, starts slowly, is fastest halfway and ends slowly. Today's passed events stay
# on the list in the soft colour; the list starts at the first event that has not passed.
# Everything is shown before anything moves on: a title (or time) starts to slide when its line has
# come into full view, the list waits for the slides in view to reach their end before it moves, and
# the page stays (whatever "Seconds per page" says) until every line has been shown that way.
# An event's end: on a wide board (X, XL, 2X) the time reads "14:00-15:30" and stands still. The XS
# shows only the start, turned or not. On a turned 2X "14:00-15:30" (the end in the accent colour)
# slides back and forth inside the time column, as wide as "00:00"; on a turned X or XL the start and
# the end ("-15:30") take turns every 3 seconds.
# An all-day event has a mark in the accent colour (a public holiday: highlight): a block in the
# time column on a wide board, a short upright bar before the title on a narrow one.
LIST_Y = 8            # the list's top row
LINE = 8              # one list line
TITLE_X = text_w("00:00", font_compact) + 2   # titles start here (after the time and 2 px)
WIDE = DISP_W >= 128  # room for "14:00-15:30" before the title
ENDS = max(DISP_W, DISP_H) > 64      # the XS shows only when an event starts
BAR_W = 4             # the upright all-day bar (2 px) and its gap
cal = {"lines": [], "key": "", "v": 0, "vt": 0, "h": 0, "dir": 1, "moving": False, "t0": 0.0, "alt": 0, "v0": 0,
       "need": [], "h0": [], "seen": b"", "left": 0}

def _end(m): return hm(m // 60, m % 60) if ENDS and m >= 0 else ""
def _tag(m): return "hol" if m == -2 else "--:--" if m < 0 else hm(m // 60, m % 60)

def cal_lines(t):
    """The list's lines as (time, title, passed, end). Today's events stay on the list all day; one
    counts as passed when it has ended, or without an end when it began more than 30 minutes ago."""
    nowm = t["h"] * 60 + t["min"]
    today = events_on(t)
    out = []
    left = 0                                    # events with a time that have not passed
    for m, title, end in today:
        if m < 0: passed = False
        elif end < 0: passed = m <= nowm - 30
        else: passed = m <= end <= nowm         # (an end before the start is after midnight: not passed today)
        if m >= 0 and not passed: left += 1
        out.append((_tag(m), title, passed, _end(end)))
    if not left:                                # nothing with a time left today: then tomorrow too
        if not today: out.append((None, tx()["none"], False, ""))
        ev = events_on(split_time((t["days"] + 1) * 86400))
        if ev: out.append((None, tx()["tomorrow"], False, ""))
        for m, title, end in ev: out.append((_tag(m), title, False, _end(end)))
    return out

def _line_bmp(s, c, f):
    b = displayio.Bitmap(max(1, text_w(s, f)), f["fontheight"], 16)
    b.fill(T)
    text(b, s, 0, 0, c, f)
    return b

def _mark_bmp(w, x0, x1, y0, y1, c):
    b = displayio.Bitmap(w, 7, 16)
    b.fill(T)
    mxdraw.rect(b, x0, y0, x1, y1, c)
    return b

def cal_prepare(t):
    """Makes the list's lines: (left, left2, title, over, x) and for a sliding time a sixth value, how
    many pixels it is too wide. left is at the line's start (a time or an all-day mark; left2 takes
    turns with it), the title is drawn from x and slides when it is `over` pixels too wide."""
    f = tfont()
    lines = cal_lines(t)
    key = repr(lines) + cfg["scheme"]
    if key == cal["key"]: return
    cal["key"] = key
    narrow = DISP_W - TITLE_X < 24                # a narrow (turned) board: the time on its own line, the title under it
    col = TITLE_X                                 # the time column: wider when a time has an end
    if WIDE and any(l[3] for l in lines): col = text_w("00:00-00:00", f) + 2
    out = []
    start = 0                                     # the first line after the passed ones
    alt = False
    for tm, title, passed, end in lines:
        ct, cx = (C_SEC, C_SEC) if passed else (C_HI, C_MAIN)     # a passed event: all in the soft colour
        if tm is None: out.append((None, None, _line_bmp(title, C_MAIN, f), 0, 0))
        elif tm in ("--:--", "hol"):              # all day: a mark, no time (a public holiday: highlight)
            c, cm = (C_HI, C_HI) if tm == "hol" else (C_MAIN, C_ACC)
            if WIDE: mk, x = _mark_bmp(col, 1, col - 2, 1, 5, cm), col
            else: mk, x = _mark_bmp(BAR_W, 1, 3, 0, 6, cm), BAR_W
            tb = _line_bmp(title, c, f)
            out.append((mk, None, tb, max(0, tb.width - (DISP_W - x)), x))
        else:
            t1 = _line_bmp(tm + "-" + end if end and WIDE else tm, ct, f)
            t2 = _line_bmp("-" + end, C_SEC if passed else C_ACC, f) if end and not WIDE else None
            tb = _line_bmp(title, cx, f)
            if t2 and not narrow:                 # a turned 2X: "14:00-15:30" slides inside the time column
                b = displayio.Bitmap(t1.width + t2.width, f["fontheight"], 16)
                b.fill(T)
                text(b, tm, 0, 0, ct, f)
                text(b, "-" + end, t1.width, 0, C_SEC if passed else C_ACC, f)
                t1 = t2 = None
                out.append((b, None, tb, max(0, tb.width - (DISP_W - col)), col, b.width - (col - 2)))
            elif narrow:
                if t2: alt = True
                out.append((t1, t2, None, 0, DISP_W))
                out.append((None, None, tb, max(0, tb.width - DISP_W), 0))
            else: out.append((t1, t2, tb, max(0, tb.width - (DISP_W - col)), col))
        if passed: start = len(out)
    cal["lines"] = out
    last = max(0, len(out) * LINE - (DISP_H - LIST_Y))             # how far down the list can go
    cal["v"] = min(start * LINE, last)            # the list starts at the first event that has not passed
    cal["vt"] = cal["h"] = 0
    cal["dir"] = -1 if 0 < last == cal["v"] else 1
    cal["t0"] = time.monotonic()
    cal["alt"] = alt
    cal["moving"] = alt or len(out) * LINE > DISP_H - LIST_Y or any(o[3] or len(o) > 5 for o in out)
    need = []                                     # steps each line must be in full view to have been shown
    for o in out:
        w = max(o[3], o[5] if len(o) > 5 else 0)
        need.append(max(LIST_HOLD, 2 * PAUSE + max(w, 10) if w else ALT_STEPS if o[1] is not None else 0))   # at least about 3 s to read
    cal["need"] = need
    cal["h0"] = [-1] * len(out)                   # the step at which each line came into full view (-1: not in view)
    cal["seen"] = bytearray(len(out))
    cal["left"] = len(out)                        # lines not shown yet; the page stays until it is 0
    _cal_view()

def _cal_view():
    """Notes the lines in full view and marks those that have been there long enough as shown.
    True when every line in full view has had its time (the list may move on)."""
    v, h, h0, need, seen = cal["v"], cal["h"], cal["h0"], cal["need"], cal["seen"]
    bottom = v + DISP_H - LIST_Y
    first = v // LINE
    ok = True
    for i in range(max(0, first - 1), min(len(h0), first + (DISP_H - LIST_Y) // LINE + 2)):
        y = i * LINE
        if y >= v and y + LINE <= bottom:
            if h0[i] < 0: h0[i] = h
            if h - h0[i] < need[i]: ok = False
            elif not seen[i]:
                seen[i] = 1
                cal["left"] -= 1
        elif y + LINE <= v or y >= bottom: h0[i] = -1
    return ok

def _blit_clip(src, sx, x, y, w, ytop):
    """Part of src (columns sx.. sx+w) at x, y; rows above ytop are left out."""
    y1 = max(0, ytop - y)
    y2 = min(src.height, DISP_H - y)
    w = min(w, src.width - sx, DISP_W - x)
    if y2 <= y1 or w <= 0: return
    mxdraw.blit(bmp, src, x, y + y1, T, x1=sx, y1=y1, x2=sx + w, y2=y2)

PAUSE = 25            # steps a title waits at each end before it slides back
ALT_STEPS = 140       # steps for a start and an end that take turns (3 s each) to both have shown
def _ease(k, n): return (1 - math.cos(math.pi * k / n)) / 2     # 0 to 1 in n steps: slow, fast, slow
def _pingpong(over, h):
    if not over: return 0
    d = max(over, 10)                             # steps one way (a short slide still takes half a second)
    p = h % (2 * (d + PAUSE))
    if p < PAUSE: return 0
    if p < PAUSE + d: return round(over * _ease(p - PAUSE, d))
    if p < 2 * PAUSE + d: return over
    return over - round(over * _ease(p - 2 * PAUSE - d, d))

def cal_draw_list():
    rect_fill(0, LIST_Y, DISP_W, DISP_H)
    lines = cal["lines"]
    n = len(lines)
    if not n: return
    vis = (DISP_H - LIST_Y) // LINE
    second = cal["alt"] and int((time.monotonic() - cal["t0"]) / 3) % 2 == 1     # the ends' turn
    first = cal["v"] // LINE
    h0 = cal["h0"]
    for k in range(vis + 1):
        i = first + k
        if i >= n: continue
        y = LIST_Y + k * LINE - cal["v"] % LINE
        h = cal["h"] - h0[i] if h0[i] >= 0 else 0     # a slide starts when its line is in full view
        tb, tb2, xb, over, x = lines[i][:5]
        if len(lines[i]) > 5: _blit_clip(tb, _pingpong(lines[i][5], h), 0, y, x - 2, LIST_Y)
        elif tb is not None: _blit_clip(tb2 if tb2 is not None and second else tb, 0, 0, y, x, LIST_Y)
        if xb is not None: _blit_clip(xb, _pingpong(over, h), x, y, DISP_W - x, LIST_Y)

def rect_fill(x0, y0, x1, y1, c=C_BG): mxdraw.rect(bmp, x0, y0, x1, y1, c)

LIST_HOLD = 60        # steps the list stands still between moves (about 3 s)
LIST_MOVE = 12        # steps one move of the list takes
def cal_step():
    """One animation step (every SCROLL_MS). True if the screen changed."""
    if not cal["moving"]: return False
    cal["h"] += 1
    n = len(cal["lines"])
    ok = _cal_view()
    if n * LINE > DISP_H - LIST_Y:
        if cal["vt"] != LIST_HOLD or ok: cal["vt"] += 1     # the list waits for the slides in view
        if cal["vt"] > LIST_HOLD:                    # move to the next line in LIST_MOVE steps: slow, fast, slow
            last = n * LINE - (DISP_H - LIST_Y)       # how far down the list can go
            k = cal["vt"] - LIST_HOLD
            if k == 1: cal["v0"] = cal["v"]
            to = min(last, max(0, cal["v0"] + cal["dir"] * LINE))
            cal["v"] = cal["v0"] + round((to - cal["v0"]) * _ease(k, LIST_MOVE))
            if k >= LIST_MOVE:
                cal["v"], cal["vt"] = to, 0
                if to >= last: cal["dir"] = -1        # at the bottom: back up
                elif to <= 0: cal["dir"] = 1          # at the top: down again
    cal_draw_list()
    return True

def draw_calendar(t, first):
    f = tfont()
    s = date_str(t)
    if 9 + text_w(s, f) > DISP_W: s = str(t["d"]) + " " + tx()["months"][t["m"] - 1]    # a turned board: no weekday
    if 9 + text_w(s, f) > DISP_W: s = str(t["d"])
    lb = _lead(s, f)
    x0 = (DISP_W - (7 + 2 + text_w(s, f) - lb)) // 2   # icon (7 px of ink), 2 px, the date: centred together
    icon(bmp, "calendar", x0 - 1, 0)              # (the icon's first column is blank)
    text(bmp, s, x0 + 9 - lb, 0, C_ACC, f)
    if first: cal["key"] = ""
    cal_prepare(t)
    cal_draw_list()

def redraw(first=False):
    loc = local_now()
    bmp.fill(C_BG)
    if PAGES[state["page"]] == "clock" and cfg["clock_fn"] != "clock":     # a stopwatch or countdown does not need the clock
        draw_timer(); return
    if not loc:
        text(bmp, "Dashboard", 0, 0, C_MAIN, tfont())
        text(bmp, state["msg"] or "...", 0, 10, C_SEC, tfont())
        return
    t = split_time(loc)
    p = PAGES[state["page"]]
    if p == "clock": draw_clock(t)
    elif p == "weather": draw_weather(t)
    elif p == "forecast": draw_forecast(t)
    else: draw_calendar(t, first)

def next_page():
    for k in range(1, 5):
        p = (state["page"] + k) % 4
        if cfg["pages"][p]:
            state["page"] = p; break
    state["since"] = time.monotonic()
    redraw(True)
    display.refresh()

# A double press on the button (system 1.061): the next page. The system's call only notes it; the main
# loop changes the page. With only one page ticked there is nothing to change to (offer_double).
page_due = False

def double_hook():
    global page_due
    page_due = True

def offer_double(): load_settings.double_hook = double_hook if sum(cfg["pages"]) > 1 else None

# -- WEB -----------------------------------------------------------------------
with open("dashboard.html") as f: html_body = f.read()

@ampule.route("/", method="GET")
def page(request):
    return (200, {}, header("Dashboard", app=True) + html_body + footer())

@ampule.route("/exit", method="GET")
def exit_app(request):
    load_settings.app_running = False
    return (302, {"Location": "/"}, "")

@ampule.route("/settings", method="GET")
def get_settings(request):
    out = dict(cfg)
    out["schemes"] = [[k, SCHEMES[k][0]] + ["#%06x" % c for c in SCHEMES[k][1:]] for k in SCHEME_ORDER]
    out["page_now"] = state["page"]
    out["seconds_ok"] = SECS_OK
    out["timer_state"] = SW_LABELS[sw["state"]]
    out["timer_text"] = timer_text(timer_shown())
    out["weather_err"] = weather["err"]
    out["weather_fallback"] = weather["fallback"]
    out["clock_src"] = clock["src"]
    out["clock_off"], out["clock_off_src"] = clock["off"] // 60, clock["off_src"]
    out["hol_n"], out["hol_err"] = len(hol["days"]), hol["err"]
    out["ical_err"], out["ical_n"], out["ical_at"] = ical["err"], len(ical["lines"]), ical["at"]
    return (200, {}, json.dumps(out))

def _int(v, lo, hi, d):
    try: return min(hi, max(lo, int(v)))
    except: return d

@ampule.route("/", method="POST")
def post(request):
    return (200, {}, json.dumps(_apply(request.params)))

def _apply(q):
    # One or more changes, as the page sends them (all values text). Answers {"ok": ..} or {"error": ..}.
    pal = refetch = False
    if "scheme" in q and q["scheme"] in SCHEMES: cfg["scheme"] = q["scheme"]; pal = True
    if q.get("face") in ("digital", "analog", "rect"): cfg["face"] = q["face"]
    if "fn" in q and q["fn"] in ("clock", "stopwatch", "countdown"):
        cfg["clock_fn"] = q["fn"]; sw_reset()
    if "action" in q:
        a = q["action"]
        if a == "start": sw_start()
        elif a == "pause": sw_pause()
        elif a == "toggle": sw_toggle()
        elif a == "reset": sw_reset()
    if "preset" in q:                         # the countdown length: "mm:ss", "h:mm:ss" or seconds
        raw = q["preset"].replace("%3A", ":").replace("+", " ").strip()
        try:
            if ":" in raw:
                pts = [int(x) for x in raw.split(":")]
                if len(pts) == 2: cfg["preset_ms"] = (pts[0] * 60 + pts[1]) * 1000
                elif len(pts) == 3: cfg["preset_ms"] = (pts[0] * 3600 + pts[1] * 60 + pts[2]) * 1000
            elif raw: cfg["preset_ms"] = int(float(raw) * 1000)
            cfg["preset_ms"] = max(1000, min(int(cfg["preset_ms"]), 99 * 3600 * 1000))
        except: pass
    for key, name in (("h12", "h12"), ("show_seconds", "seconds"), ("blink", "blink"), ("tenths", "tenths"), ("progress", "progress"),
                      ("show_date", "date"), ("show_weather", "weather"), ("show_border", "border"), ("show_dots", "dots")):
        if name in q: cfg[key] = _int(q[name], 0, 1, cfg[key])
    if "secs" in q: cfg["secs"] = _int(q["secs"], 0, 12, 5)
    if "pages" in q:
        pg = [1 if c == "1" else 0 for c in q["pages"][:4]]
        if len(pg) == 4 and sum(pg): cfg["pages"] = pg
    if "show" in q:
        state["page"] = _int(q["show"], 0, 3, 0); state["since"] = time.monotonic()
    if "lat" in q and "lon" in q:
        try:
            cfg["lat"], cfg["lon"] = round(float(q["lat"]), 4), round(float(q["lon"]), 4)
            cfg["city"] = ampule.url_decoder(q.get("city", "")).strip()[:40] or "?"
            cfg["cc"] = "".join(c for c in q.get("cc", "").upper() if "A" <= c <= "Z")[:2]
            refetch = True
        except: return {"error": "bad place"}
    if q.get("wx_src") in WX_SRC and q["wx_src"] != cfg["wx_src"]: cfg["wx_src"] = q["wx_src"]; refetch = True
    if pal: setup_palette()
    mxdraw.clear()
    if refetch: fetch_weather()
    save_cfg()
    redraw(True); display.refresh()
    return {"ok": True, "city": cfg["city"], "weather_err": weather["err"], "weather_fallback": weather["fallback"]}

@ampule.route("/ical", method="POST")
def post_ical(request):
    u = (request.body or "").strip()[:600]
    if u and not (u.startswith("https://") or u.startswith("http://") or u.startswith("webcal://")):
        return (200, {}, json.dumps({"ok": False, "err": "not a link"}))
    cfg["ical"] = u
    save_cfg()
    fetch_calendar()
    redraw(True); display.refresh()
    return (200, {}, json.dumps({"ok": not ical["err"], "err": ical["err"], "n": len(ical["lines"])}))

@ampule.route("/events", method="POST")
def post_events(request):
    cfg["events"] = (request.body or "")[:1500]
    save_cfg()
    redraw(True); display.refresh()
    return (200, {}, json.dumps({"ok": True}))

# The phone app changes settings through the system (lib/app_settings.py, system 1.031 and later),
# by the keys in settings.json. "show_pages" and "place" are the phone's view of "pages" and of
# city/lat/lon/cc; the rest are the keys of the settings file.
PAGE_KEYS = ("clock", "weather", "forecast", "calendar")

# The Clock card's switches: the key in the settings file and the name the page sends.
_CLOCK_SWITCHES = {"h12": "h12", "show_seconds": "seconds", "blink": "blink", "tenths": "tenths", "progress": "progress",
                   "show_date": "date", "show_weather": "weather", "show_border": "border", "show_dots": "dots"}

def _preset_text():
    # The countdown length as the page shows it: "mm:ss", or "h:mm:ss" from an hour.
    t = int(cfg["preset_ms"]) // 1000
    h, m, sec = t // 3600, t // 60 % 60, t % 60
    return (str(h) + ":" + two(m) if h else two(m)) + ":" + two(sec)

def _phone_values():
    return dict(cfg, show_pages=[PAGE_KEYS[i] for i in range(4) if cfg["pages"][i]],
                preset=_preset_text(), _hidden=[] if SECS_OK else ["show_seconds"],
                place={"city": cfg["city"], "lat": cfg["lat"], "lon": cfg["lon"], "cc": cfg["cc"]},
                # each palette with its four colours (main, soft, accent, highlight), as on the app's
                # own page: the phone draws them next to the name
                _options={"scheme": [[k, SCHEMES[k][0], ["#%06x" % c for c in SCHEMES[k][1:]]] for k in SCHEME_ORDER]})

def _app_settings_set(key, value):
    if key == "show_pages":
        if not value: return "Choose at least one page"
        _apply({"pages": "".join("1" if k in value else "0" for k in PAGE_KEYS)})
    elif key == "place":
        try:
            lat, lon = float(value["lat"]), float(value["lon"])
            city = str(value.get("city", "")).strip()[:40] or "?"
            cc = "".join(c for c in str(value.get("cc", "")).upper() if "A" <= c <= "Z")[:2]
        except Exception: return "Send the place as {city, lat, lon, cc}"
        if not (-90 <= lat <= 90 and -180 <= lon <= 180): return "Not a place on Earth"
        cfg["lat"], cfg["lon"], cfg["city"], cfg["cc"] = round(lat, 4), round(lon, 4), city, cc
        mxdraw.clear()
        fetch_weather()
        save_cfg()
        redraw(True); display.refresh()
    elif key == "ical":
        u = value.strip()[:600]
        if u and not (u.startswith("https://") or u.startswith("http://") or u.startswith("webcal://")):
            return "Not a calendar link (it starts with https://)"
        cfg["ical"] = u
        save_cfg()
        fetch_calendar()
        redraw(True); display.refresh()
    elif key == "events":
        cfg["events"] = value[:1500]
        save_cfg()
        redraw(True); display.refresh()
    elif key == "clock_fn":
        if value not in ("clock", "stopwatch", "countdown"): return "Choose clock, stopwatch or countdown"
        _apply({"fn": value})
    elif key == "preset":
        try: ok = 1 <= len([int(x) for x in str(value).strip().split(":")]) <= 3
        except ValueError: ok = False
        if not ok: return "Write it as 05:00 (minutes:seconds) or 1:30:00"
        _apply({"preset": str(value).strip()})
    elif key in _CLOCK_SWITCHES:
        _apply({_CLOCK_SWITCHES[key]: "1" if value else "0"})
    elif key in ("scheme", "face", "secs", "wx_src"):
        answer = _apply({key: str(value)})
        if "error" in answer: return answer["error"]
        if cfg[key] != value: return "Not accepted"
    else: return "Not a setting of this app"
    return None

try:
    import app_settings
    app_settings.hook = {"get": _phone_values, "set": _app_settings_set}
except ImportError: pass      # a system before 1.031

# -- MAIN LOOP -----------------------------------------------------------------
setup_palette()
display.root_group = screen
state["msg"] = "time..."
redraw(); display.refresh()
if sync_time(): state["synced"] = time.monotonic()
state["msg"] = "weather..."
redraw(); display.refresh()
fetch_weather()
if not cfg["pages"][state["page"]]: next_page()
state["since"] = time.monotonic()
redraw(True); display.refresh()
gc.collect()

SCROLL_MS = 45
SCENE_MS = 50         # the weather scene: at most 20 pictures a second
last_sec = -1
last_listen = last_scroll = last_btn = last_scene = ticks_ms()
last_tmr = 0
while load_settings.app_running:
    t = ticks_ms()
    if ticks_diff(t, last_listen) >= 120:
        last_listen = t
        ampule.listen(socket)
    if ticks_diff(t, last_btn) >= 30:
        last_btn = t
        offer_double()
        if check_if_button_pressed() == 2: load_settings.app_running = False; break
        if page_due:
            page_due = False
            next_page()
    sw_check()
    if cfg["clock_fn"] != "clock" and PAGES[state["page"]] == "clock" and sw["state"] in (SW_RUNNING, SW_FINISHED) and ticks_diff(t, last_tmr) >= (100 if cfg["tenths"] else 250):
        last_tmr = t                          # the tenths and the flashing move on faster than once a second
        redraw(); display.refresh()
    if PAGES[state["page"]] == "calendar" and ticks_diff(t, last_scroll) >= SCROLL_MS:
        last_scroll = t
        if local_now() and cal_step(): display.refresh()
    if PAGES[state["page"]] == "weather" and weather["ok"] and ticks_diff(t, last_scene) >= SCENE_MS:
        last_scene = t
        if local_now():
            scene_draw(); display.refresh()
    now = time.monotonic()
    loc = local_now()
    if not loc and now - state.get("retry", 0) >= 30:     # no clock yet: try again now and then
        state["retry"] = now
        if sync_time(): state["synced"] = now
        if not weather["ok"]: fetch_weather()
    sec = loc % 86400
    if sec != last_sec:                       # once a second: the page is drawn again
        last_sec = sec
        _one = sum(cfg["pages"]) <= 1          # one page ticked: it never changes
        # The calendar stays until all of it has been shown: the list to its end, every long title slid out.
        _more = PAGES[state["page"]] == "calendar" and cal["moving"] and cal["left"] > 0
        if cfg["secs"] and now - state["since"] >= cfg["secs"] and not _one and not _more:
            if now - weather["last"] >= WX_MIN:   # between pages: the screen may stand still a moment
                fetch_weather()
            if now - state.get("synced", 0) >= 6 * 3600 and sync_time(): state["synced"] = now
            next_page()
        else:
            redraw(); display.refresh()
        # No page changes (Off, or one page): weather, calendar and the clock are fetched here.
        # Until 1.020 a single page with seconds set never fetched again after the start.
        if not cfg["secs"] or _one:
            if now - weather["last"] >= WX_MIN: fetch_weather()
            if now - state.get("synced", 0) >= 6 * 3600 and now - state.get("sync_try", 0) >= 600:
                state["sync_try"] = now
                if sync_time(): state["synced"] = now
    time.sleep(0.005)

