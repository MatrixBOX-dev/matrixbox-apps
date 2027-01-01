from __main__ import *
import sys, time, gc
import load_screen
from check_button import check_if_button_pressed
from load_screen import *
import mxdraw         # the system's shared drawing: letter bitmaps, copies, filled rectangles

# Home Assistant: values from a smart home on the board: temperatures, the power price, whether
# a door is open, and whatever else is chosen there.
#
# The board asks for nothing. Home Assistant (the MatrixBOX integration,
# github.com/MatrixBOX-dev/matrixbox-homeassistant) hands the values over when one changes and
# about once a minute, through the system (lib/app_settings.py, /system/app-action, action
# "values"): {"items": [{"n": name, "v": value, "u": unit}, ..]}. Which values, in what order and
# under what names is chosen in Home Assistant; here is only how they look.
#
# Drawing: a screen is drawn once and then left alone, and drawn again only when one of its
# values has changed.

W = load_screen.display.width
H = load_screen.display.height

SETTINGS = "homeassistant_settings.json"
DWELLS = (5, 8, 15, 30)
COLOURS = (("orange", "Orange", (255, 138, 31)), ("white", "White", (240, 240, 246)),
           ("green", "Green", (60, 220, 90)), ("blue", "Blue", (70, 150, 255)))
MAX_ITEMS = 12
STALE_S = 300         # no word from Home Assistant for this long: the values are shown greyed

try:
    with open(SETTINGS) as f: cfg = json.loads(f.read())
    _saved = json.dumps(cfg)
except Exception:
    cfg = {}
    _saved = None
cfg.setdefault("dwell", 8)          # seconds per screen
cfg.setdefault("colour", "orange")  # the colour of the values

def save_cfg():
    """Writes the settings, but only when something changed: the display stands still at a write."""
    global _saved
    text = json.dumps(cfg)
    if text == _saved: return
    try:
        with open(SETTINGS, "w") as f: f.write(text)
        _saved = text
    except Exception as e: print("Home Assistant: could not save settings:", e)

with open("homeassistant.html") as f: html_body = f.read()

# -- COLOURS -------------------------------------------------------------------
# __init__.py saves the palette before this file runs and puts it back on exit. How bright the
# display is, is the system's Brightness setting.
C_BLACK, C_TEXT, C_MUTED, C_VALUE = 0, 1, 2, 3
palette[C_BLACK] = (0, 0, 0)
palette[C_TEXT] = (240, 240, 246)       # the names
palette[C_MUTED] = (110, 110, 126)      # units, notes, and every value when Home Assistant is silent

def set_colour():
    for key, _label, rgb in COLOURS:
        if key == cfg["colour"]: palette[C_VALUE] = rgb
    if cfg["colour"] not in [c[0] for c in COLOURS]: palette[C_VALUE] = COLOURS[0][2]
set_colour()

# -- THE SCREEN ----------------------------------------------------------------
scr = displayio.Bitmap(W, H, 16)
root = displayio.Group()
root.append(displayio.TileGrid(scr, pixel_shader=palette))
display.root_group = root
dirty = True                             # something was drawn: show it at the end of the loop

def _case(s, f):
    return s.lower() if f is font_mini else s      # Mini has one set of letters, kept under a-z

def ink(s, f):
    """Width of the lit part of s: every letter starts with an empty column."""
    w = mxdraw.text_w(_case(s, f), f)
    return w - 1 if w > 0 else 0

def put(s, x, y, c, f):
    """Text with its first lit column at x."""
    mxdraw.text(scr, _case(s, f), x - 1, y, c, f)

def has(s, f):
    for ch in _case(s, f):
        if ch != " " and ch not in f: return False
    return True

def _lit_rows(f):
    """First and last row of the font that the digits light (Large has empty rows around them)."""
    top, bottom = 99, 0
    for ch in "08":
        g = f.get(ch)
        if not g: continue
        for r in range(1, len(g)):
            if g[r]:
                if r - 1 < top: top = r - 1
                if r - 1 > bottom: bottom = r - 1
    if top > bottom: return 0, f["fontheight"] - 1
    return top, bottom

MINI_H = 5
ROWS = {}             # font id -> (first lit row, lit height) of its digits
for _f in (font_large, font_small):
    _t, _b = _lit_rows(_f)
    ROWS[id(_f)] = (_t, _b - _t + 1)
ROWS[id(font_mini)] = (0, MINI_H)

_big = {}             # (letter, colour) -> the Large letter at double size

def _double(ch, c):
    g = _big.get((ch, c))
    if g is None:
        src = mxdraw.glyph(font_large, ch, c)
        if src is None: return None
        g = displayio.Bitmap(src.width * 2, src.height * 2, 16)
        for y in range(src.height):
            for x in range(src.width):
                if src[x, y]:
                    g[2 * x, 2 * y] = c; g[2 * x + 1, 2 * y] = c
                    g[2 * x, 2 * y + 1] = c; g[2 * x + 1, 2 * y + 1] = c
        if len(_big) > 40: _big.clear()
        _big[(ch, c)] = g
    return g

# -- THE VALUES ------------------------------------------------------------------
items = None          # [(name, value, unit)] as Home Assistant handed them; None: nothing yet
got_at = 0            # when (time.monotonic())
pages = []            # the items of each screen
page_i = 0
page_at = 0
shown = None          # what the display shows: ("page", its items, greyed) or ("note", text)

_UNIT = (("\u00b5", "u"), ("\u03bc", "u"), ("\u00b2", "2"), ("\u00b3", "3"), ("\u20ac", "EUR"), ("\u00a3", "GBP"))

def _clean(x, n):
    s = str(x if x is not None else "").replace("\n", " ").replace("\r", " ").strip()
    return s[:n]

def take(body):
    """The values from Home Assistant. Returns what the system answers with."""
    global items, got_at
    rows = body.get("items")
    if not isinstance(rows, list): return "Send {\"items\": [..]}"
    new = []
    for r in rows[:MAX_ITEMS]:
        if not isinstance(r, dict): continue
        unit = _clean(r.get("u"), 8)
        for a, b in _UNIT: unit = unit.replace(a, b)
        new.append((_clean(r.get("n"), 60), _clean(r.get("v"), 40), unit))
    got_at = time.monotonic()
    if new != items:
        items = new
        build_pages()
    return {"count": len(new)}

def stale():
    return items is not None and time.monotonic() - got_at > STALE_S

def per_page():
    return max(1, W // 64) * max(1, H // 32)

def build_pages():
    global pages, page_i
    n = per_page()
    pages = [items[i:i + n] for i in range(0, len(items or ()), n)]
    if page_i >= len(pages): page_i = 0
    load_settings.double_hook = double_hook if len(pages) > 1 else None

# -- DRAWING ---------------------------------------------------------------------
def wrap(name, w, lines):
    """The name on up to `lines` lines of Mini, whole words only; words that do not fit are left out."""
    out, line = [], ""
    for word in name.split(" "):
        if not word: continue
        both = line + " " + word if line else word
        if ink(both, font_mini) <= w:
            line = both
            continue
        if line:
            out.append(line)
            if len(out) == lines: return out
        line = word
    if line and len(out) < lines: out.append(line)
    # A single word wider than the screen is the one thing that is cut
    return out

def value_fit(value, unit, w, h):
    """How the value is drawn in a space w wide and h high: (font, scale, whether the unit is
    beside it). The largest that fits; in Mini when nothing else does."""
    u = ink(unit, font_mini) + 2 if unit else 0
    if unit == "%": u = 0            # (a per cent sign is drawn as part of the value, see draw_value)
    if h >= 34 and has(value, font_large) and ink(value, font_large) * 2 + 1 + u <= w and ROWS[id(font_large)][1] * 2 <= h:
        return font_large, 2, True
    for f in (font_large, font_small):
        if has(value, f) and ink(value, f) + u <= w and ROWS[id(f)][1] <= h: return f, 1, True
    return font_mini, 1, ink(value, font_mini) + u <= w

def draw_value(value, unit, x0, y0, w, h, colour):
    """The value (and its unit in Mini after it) in the middle of the space."""
    if unit == "%" and has(value + "%", font_small):
        # Mini's per cent sign is hard to read: it goes with the figures, in their font
        value, unit = value + "%", ""
    f, scale, beside = value_fit(value, unit, w, h)
    top, lit = ROWS[id(f)]
    vh = lit * scale
    vw = ink(value, f) * scale
    uw = ink(unit, font_mini) if unit and beside else 0
    total = vw + (2 + uw if uw else 0)
    x = x0 + max(0, (w - total) // 2)
    y = y0 + max(0, (h - vh) // 2)
    if scale == 1: mxdraw.text(scr, _case(value, f), x - 1, y - top, colour, f, x_max=x0 + w, cut=True)
    else:
        bx = x - 2
        for ch in value:
            g = _double(ch, colour)
            if g is None: continue
            mxdraw.blit(scr, g, bx, y - top * 2, 0)
            bx += g.width
    if uw: put(unit, x + vw + 2, y + vh - MINI_H, C_MUTED, font_mini)

def draw_tile(item, x0, y0, w, h, greyed):
    name, value, unit = item
    rows = wrap(name, w - 2, 2 if h >= 30 else 1) if name and h >= 16 else []
    y = y0 + 1
    for s in rows:
        put(s, x0 + max(1, (w - ink(s, font_mini)) // 2), y, C_MUTED if greyed else C_TEXT, font_mini)
        y += MINI_H + 1
    if rows: y += 1
    draw_value(value, unit, x0 + 1, y, w - 2, y0 + h - y, C_MUTED if greyed else C_VALUE)

def draw_note(text):
    global shown, dirty
    scr.fill(0)
    rows = wrap(text, W - 2, max(1, H // 6))
    y = max(0, (H - (len(rows) * 6 - 1)) // 2)
    for s in rows:
        put(s, max(1, (W - ink(s, font_mini)) // 2), y, C_MUTED, font_mini)
        y += 6
    shown = ("note", text)
    dirty = True

def draw_page(page, greyed):
    """The items of one screen, side by side and one above the other as the board has room."""
    global shown, dirty
    scr.fill(0)
    n = len(page)
    rows = min(max(1, H // 32), n)
    per_row = (n + rows - 1) // rows
    th = H // rows
    i = 0
    for r in range(rows):
        k = min(per_row, n - i)          # the last row shares the width between what is left
        tw = W // k
        for c in range(k):
            draw_tile(page[i], c * tw, r * th, tw, th, greyed)
            i += 1
    shown = ("page", list(page), greyed)
    dirty = True

def draw_view():
    """Draws the current screen, unless it shows already."""
    if items is None:
        if shown != ("note", "Waiting for Home Assistant"): draw_note("Waiting for Home Assistant")
    elif not pages:
        if shown != ("note", "Choose values in Home Assistant"): draw_note("Choose values in Home Assistant")
    else:
        page, greyed = pages[page_i], stale()
        if shown != ("page", page, greyed): draw_page(page, greyed)

def go(i):
    global page_i, page_at
    page_i = i % len(pages) if pages else 0
    page_at = time.monotonic() + cfg.get("dwell", 8)
    draw_view()

# A double press on the button: the next screen. The system's call only notes it; the main loop
# changes the screen.
double_due = False
def double_hook():
    global double_due
    double_due = True

# -- THE APP'S PAGE --------------------------------------------------------------
@ampule.route("/", method="GET")
def page(request):
    return (200, {}, header("Home Assistant", app=True) + html_body + footer())

@ampule.route("/exit", method="GET")
def leave(request):
    load_settings.app_running = False
    return (302, {"Location": "/"}, "")

@ampule.route("/state", method="GET")
def get_state(request):
    """The settings and what the board shows, for the page."""
    return (200, {}, json.dumps({"dwell": cfg["dwell"], "colour": cfg["colour"],
                                 "colours": [[c[0], c[1]] for c in COLOURS],
                                 "items": items, "age": int(time.monotonic() - got_at) if items is not None else None}))

@ampule.route("/", method="POST")
def post(request):
    return (200, {}, apply(request.params))

def apply(p):
    """One or more changes as the page sends them (all values text). "ok" or what is wrong."""
    global shown
    if "dwell" in p:
        try: v = int(p["dwell"])
        except ValueError: return "Not a number"
        if v not in DWELLS: return "Not one of the times"
        cfg["dwell"] = v
    if "colour" in p:
        v = ampule.url_decoder(p["colour"])
        if v not in [c[0] for c in COLOURS]: return "Not one of the colours"
        cfg["colour"] = v
        set_colour()
        shown = None
    go(page_i)
    save_cfg()
    return "ok"

# The system hands over what comes for this app (lib/app_settings.py): the values from Home
# Assistant as the action "values", and settings changes from the MatrixBOX phone app.
def _phone_values():
    return dict(cfg)

def _phone_set(key, value):
    if key not in ("dwell", "colour"): return "Not a setting of this app"
    answer = apply({key: str(value)})
    return None if answer == "ok" else answer

def _action(action, body):
    if action != "values": return "This app takes only values"
    return take(body)

try:
    import app_settings
    app_settings.hook = {"get": _phone_values, "set": _phone_set, "action": _action}
except ImportError: pass

# -- MAIN LOOP -------------------------------------------------------------------
build_pages()
go(0)
display.refresh()
dirty = False
check_at = 0

while load_settings.app_running:
    ampule.listen(socket)
    if check_if_button_pressed() == 2:
        load_settings.app_running = False
        break
    now = time.monotonic()

    if double_due:
        double_due = False
        if len(pages) > 1: go(page_i + 1)
    elif len(pages) > 1 and now >= page_at:
        go(page_i + 1)
    elif now >= check_at:
        check_at = now + 0.5
        draw_view()                      # new values, or Home Assistant has gone silent

    if dirty:
        display.refresh()
        dirty = False
    else:
        time.sleep(0.05)
