from __main__ import *
import sys, time, gc, math
import load_screen
from check_button import check_if_button_pressed
from load_screen import *
import mxdraw         # the system's shared drawing: letter bitmaps, copies, filled rectangles

# Sports: the score of your team, or of a whole competition, like a scoreboard.
#
# The board never talks to a sports data service itself: those answer with 50-200 KB per
# question, more than a board can hold. It asks the MatrixBOX server (matrixbox-server,
# sports/), which answers in 1-3 KB: the matches, the table and, when a team is followed,
# its last and next match. The team pictures come from there too, already at LED size.
#
# Drawing: a screen is drawn once and then left alone. Nothing is redrawn per frame; while a
# match is on only the score and the minute are drawn again, and only when they change.

# The display on/off schedule in the board's Settings (system 1.056): while it keeps the display
# off nobody sees the scores, so nothing is fetched.
_sched = sys.modules.get("screen_schedule")
def asleep(): return _sched is not None and _sched.dark()

W = load_screen.display.width
H = load_screen.display.height

SERVER = "https://data.t-skylt.se/sports"
SETTINGS = "sports_settings.json"

# The sports, and the competitions of each (the same lists are in settings.json for the phone
# app, and on the server). The first competition of a sport is the one shown when it is chosen.
SPORTS = (("soccer", "Football"), ("rugby", "Rugby"), ("hockey", "Ice hockey"),
          ("basketball", "Basketball"), ("football", "American football"), ("mma", "MMA"))
LEAGUES = (
    ("soccer", "eng.1", "Premier League"), ("soccer", "swe.1", "Allsvenskan"),
    ("soccer", "eng.2", "Championship (England, 2nd division)"), ("soccer", "eng.fa", "FA Cup"),
    ("soccer", "esp.1", "LaLiga"), ("soccer", "ger.1", "Bundesliga"), ("soccer", "ita.1", "Serie A"),
    ("soccer", "fra.1", "Ligue 1"), ("soccer", "ned.1", "Eredivisie"), ("soccer", "por.1", "Primeira Liga"),
    ("soccer", "sco.1", "Scottish Premiership"), ("soccer", "bel.1", "Belgian Pro League"),
    ("soccer", "tur.1", "Super Lig"), ("soccer", "nor.1", "Eliteserien"), ("soccer", "den.1", "Superliga"),
    ("soccer", "usa.1", "MLS"), ("soccer", "mex.1", "Liga MX"), ("soccer", "bra.1", "Brasileirao"),
    ("soccer", "arg.1", "Liga Profesional"), ("soccer", "ksa.1", "Saudi Pro League"),
    ("soccer", "jpn.1", "J1 League"), ("soccer", "aus.1", "A-League"),
    ("soccer", "eng.w.1", "Women's Super League"), ("soccer", "uefa.champions", "Champions League"),
    ("soccer", "uefa.europa", "Europa League"), ("soccer", "uefa.europa.conf", "Conference League"),
    ("soccer", "uefa.wchampions", "Women's Champions League"), ("soccer", "uefa.nations", "Nations League"),
    ("soccer", "uefa.euro", "EURO (European Championship)"), ("soccer", "fifa.world", "World Cup"),
    ("soccer", "fifa.wwc", "Women's World Cup"),
    ("rugby", "rugby.six", "Six Nations"), ("rugby", "rugby.top14", "Top 14 (France)"),
    ("rugby", "rugby.prem", "Premiership (England)"), ("rugby", "rugby.urc", "United Rugby Championship"),
    ("rugby", "rugby.champions", "Champions Cup"), ("rugby", "rugby.world", "World Cup"),
    ("hockey", "nhl", "NHL"), ("basketball", "nba", "NBA"), ("football", "nfl", "NFL"),
    ("mma", "ufc", "UFC"), ("mma", "pfl", "PFL"),
)
def sport_of(league):
    for l in LEAGUES:
        if l[1] == league: return l[0]
    return "soccer"
def leagues_of(sport):
    return [[l[1], l[2]] for l in LEAGUES if l[0] == sport]
DWELLS = (5, 8, 15, 30)
# What the board does when a team scores, by the server's name of the sport: the word shown
# while the figure blinks. Basketball is not here: a basket every half minute is no event.
SCORED = {"soccer": "GOAL", "hockey": "GOAL", "rugby": "", "football": ""}
TABLE_HOLD = 3          # seconds the top of the table shows before it moves, and its end after
TABLE_SPEED = 16        # pixels a second while it moves
NAME_HOLD = 0.2         # seconds a long team name stands still at each end (the soft start and stop add about 0.3 to the eye)
NAME_SPEED = 12         # pixels a second it moves, as a mean: it starts and stops softly

def name_run(far):
    """Seconds a name takes to move far pixels."""
    return far / NAME_SPEED + 0.4

try:
    with open(SETTINGS) as f: cfg = json.loads(f.read())
    _saved = json.dumps(cfg)
except Exception:
    cfg = {}
    _saved = None
cfg.setdefault("league", "eng.1")
if cfg["league"] not in [l[1] for l in LEAGUES]: cfg["league"] = "eng.1"
cfg["sport"] = sport_of(cfg["league"])      # the sport is the chosen competition's: never the two apart
cfg.setdefault("team", "")          # the followed team's id at the server; "" = the whole competition
cfg.setdefault("table", 1)          # the table takes its turn on the display
cfg.setdefault("others", 0)         # with a team followed: the competition's other matches too
cfg.setdefault("dwell", 8)          # seconds per screen
cfg.setdefault("tz", "")            # the board's time zone by name, sent by the app's page

def save_cfg():
    """Writes the settings, but only when something changed: the display stands still at a write."""
    global _saved
    text = json.dumps(cfg)
    if text == _saved: return
    try:
        with open(SETTINGS, "w") as f: f.write(text)
        _saved = text
    except Exception as e: print("Sports: could not save settings:", e)

with open("sports.html") as f: html_body = f.read()

# -- COLOURS -------------------------------------------------------------------
# __init__.py saves the palette before this file runs and puts it back on exit. How bright the
# display is, is the system's Brightness setting (system 1.078): no bar of our own.
C_BLACK, C_TEXT, C_MUTED, C_ORANGE, C_RED, C_DIM = 0, 1, 2, 3, 4, 5
palette[C_BLACK] = (0, 0, 0)
palette[C_TEXT] = (240, 240, 246)       # scores, names
palette[C_MUTED] = (110, 110, 126)      # what is over or still to come: FT, the day, table figures
palette[C_ORANGE] = (255, 138, 31)      # what is happening now: the minute, a goal, your team
palette[C_RED] = (255, 60, 60)          # a problem: a red card, a match called off
palette[C_DIM] = (48, 48, 58)           # the line between the two scores
# Eight fixed colours for the small flags of a list (MMA's fight card): many flags show at once,
# so they share these (the server draws each flag in them).
FLAT0 = 6
for _i, _c in enumerate(((240, 240, 246), (255, 30, 30), (30, 70, 255), (20, 200, 70), (255, 200, 0),
                         (70, 160, 255), (255, 120, 0), (48, 48, 58))):
    palette[FLAT0 + _i] = _c
C_WIN = FLAT0 + 3                       # the winner of a fight: green (the loser is grey)

# -- THE SCREEN ----------------------------------------------------------------
# One bitmap for texts, and two small pictures on top of it for the teams' crests. A crest has
# colours of its own (seven), so each picture has its own small colour table.
TWO = H >= 64
if TWO: CREST = 32
elif W >= 128: CREST = 24
elif W >= 64: CREST = 20
else: CREST = 14                         # a board turned on its side

scr = displayio.Bitmap(W, H, 16)
root = displayio.Group()
root.append(displayio.TileGrid(scr, pixel_shader=palette))
crest_bmp, crest_pal, crest_tg, crest_now = [], [], [], [None, None]
for _i in range(2):
    crest_bmp.append(displayio.Bitmap(CREST, CREST, 8))
    crest_pal.append(displayio.Palette(8))
    crest_pal[_i].make_transparent(0)     # (two flags stand close: the empty part of one must not hide the other)
    crest_tg.append(displayio.TileGrid(crest_bmp[_i], pixel_shader=crest_pal[_i]))
    crest_tg[_i].hidden = True
    root.append(crest_tg[_i])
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

def put_mid(s, x0, x1, y, c, f):
    """Text with its lit part in the middle of x0..x1 (x1 not included)."""
    put(s, x0 + (x1 - x0 - ink(s, f)) // 2, y, c, f)

def put_right(s, x1, y, c, f):
    """Text with its last lit column at x1 - 1."""
    put(s, x1 - ink(s, f), y, c, f)

def fits(s, f, w): return ink(s, f) <= w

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

BIG = font_large
BIG_TOP, BIG_BOTTOM = _lit_rows(BIG)
BIG_H = BIG_BOTTOM - BIG_TOP + 1
SMALL_TOP, SMALL_BOTTOM = _lit_rows(font_small)
SMALL_H = SMALL_BOTTOM - SMALL_TOP + 1
MINI_H = 5

_big = {}             # (letter, colour) -> the Large letter at double size (2X board)

def _double(ch, c):
    g = _big.get((ch, c))
    if g is None:
        src = mxdraw.glyph(BIG, ch, c)
        if src is None: return None
        g = displayio.Bitmap(src.width * 2, src.height * 2, 16)
        for y in range(src.height):
            for x in range(src.width):
                if src[x, y]:
                    g[2 * x, 2 * y] = c; g[2 * x + 1, 2 * y] = c
                    g[2 * x, 2 * y + 1] = c; g[2 * x + 1, 2 * y + 1] = c
        _big[(ch, c)] = g
    return g

def big_w(s, scale):
    return mxdraw.text_w(s, BIG) * scale

def big(s, x, y, c, scale):
    """Large digits with the box of the first one at x, the first lit row at y."""
    if scale == 1:
        mxdraw.text(scr, s, x, y - BIG_TOP, c, BIG)
        return
    for ch in s:
        g = _double(ch, c)
        if g is None: continue
        mxdraw.blit(scr, g, x, y - BIG_TOP * 2, 0)
        x += g.width

# -- CRESTS --------------------------------------------------------------------
crests = {}           # team id -> (width, height, pixels as bytes, colours) or None (the server has none)
CREST_KEEP = 40

def show_crest(side, team_id, x, y):
    """Puts the team's picture in the left (0) or right (1) crest box; nothing when we lack it."""
    global dirty
    tg = crest_tg[side]
    c = crests.get(team_id)
    if not c:
        if not tg.hidden: tg.hidden = True; dirty = True
        crest_now[side] = None
        return
    if crest_now[side] != team_id:
        w, h, data, cols = c
        bmp = crest_bmp[side]
        bmp.fill(0)
        mxdraw.pixels(bmp, data, (CREST - w) // 2, (CREST - h) // 2, w, h)
        pal = crest_pal[side]
        for i in range(7): pal[i + 1] = cols[i] if i < len(cols) else 0
        crest_now[side] = team_id
    if tg.x != x: tg.x = x
    if tg.y != y: tg.y = y
    if tg.hidden: tg.hidden = False
    dirty = True

def hide_crests():
    global dirty
    for tg in crest_tg:
        if not tg.hidden: tg.hidden = True; dirty = True

def _keep_crest(tid, c):
    try:
        w, h, px = int(c["w"]), int(c["h"]), c["px"]
        if w > CREST or h > CREST or len(px) != w * h: return
        data = bytearray(w * h)
        for i in range(w * h): data[i] = (ord(px[i]) - 48) & 7
        crests[tid] = (w, h, bytes(data), [int(p, 16) for p in c["pal"][:7]])
    except Exception as e: print("Sports: crest", tid, e)

# -- DATA ----------------------------------------------------------------------
data = None           # the server's last answer
data_at = 0           # when it came (monotonic)
fetch_at = 0          # when to ask next
fails = 0
error = ""            # why there is no data, for the app's page
goals = {}            # match id -> (home goals, away goals) as last seen, to notice a goal
flash = None          # [match id, side, until, word]: a goal just now, its digit blinks
fighting = {}         # MMA: fight id -> when we last saw it being fought
finish = None         # [fight, when it began]: a knockout or submission just now, its animation runs
teams = None          # [[id, name], ..] of the chosen competition, for the page and the phone app
teams_for = ""

def stale():
    """True when the last answer is too old to show: ten minutes while a match is on (the score
    would be wrong), an hour otherwise (a fixture and a table stay true for long)."""
    if data is None: return False
    age = time.monotonic() - data_at
    for m in (data.get("m") or []) + (data.get("f") or []):
        if m["s"] in ("in", "ht"): return age > 600
    return age > 3600

def base():
    return cfg.get("server") or SERVER       # "server" is only for testing against another server

def _tz():
    tz = cfg.get("tz") or ""
    off = 0
    if _sched is not None:
        try:
            tz = _sched._cfg.get("tz") or tz
            off = int(_sched._cfg.get("offset") or 0)
        except Exception: pass
    return "&tz=" + tz + "&off=" + str(off)

def _get(url):
    r = None
    try:
        gc.collect()
        r = requests.get(url, timeout=12)
        if r.status_code != 200: raise ValueError("the server answered " + str(r.status_code))
        return json.loads(r.text)
    finally:
        try: r.close()
        except Exception: pass

def fetch():
    """Asks the server for the matches. On failure the old answer stays for a while."""
    global data, data_at, fetch_at, fails, error, flash, finish
    now = time.monotonic()
    try:
        d = _get(base() + "/board?league=" + cfg["league"] + "&team=" + cfg["team"]
                 + ("&table=1" if cfg["table"] else "") + _tz())
        if "m" not in d: raise ValueError(str(d.get("err", "no matches in the answer")))
    except Exception as e:
        fails += 1
        fetch_at = now + (20 if fails < 3 else 60)
        print("Sports: fetch failed:", e)
        if fails == 3:
            error = "No answer from the MatrixBOX server: " + str(e)
            try:
                load_settings.notify("Sports: " + error, "error")
                load_settings.log_error("Sports: " + error)
            except Exception: pass
        return False
    fails = 0
    error = ""
    # a goal: the score of a match that is on went up since the last answer
    word = SCORED.get(d.get("sport", "soccer"))
    for m in d["m"]:
        g = (m["h"]["g"], m["a"]["g"])
        old = goals.get(m["i"])
        if word is not None and old is not None and m["s"] in ("in", "ht") and g != old and (g[0] > old[0] or g[1] > old[1]):
            flash = [m["i"], 0 if g[0] > old[0] else 1, now + 12, word]
        if m["s"] in ("in", "ht", "pre"): goals[m["i"]] = g
        else: goals.pop(m["i"], None)
    # MMA: a fight we saw being fought has ended by a knockout or a submission: that is celebrated.
    # (The result can come a little after the end, so a fight is remembered for a while.)
    for f in d.get("f", ()):
        if f["s"] == "in": fighting[f["i"]] = now
        elif f["i"] in fighting:
            won = f["a"].get("win") or f["b"].get("win")
            if f["s"] == "post" and f.get("res") in ("KO", "SUB") and won and now - fighting[f["i"]] < 600: finish = [f, now]
            if f["s"] != "post" or f.get("res") and (won or f["res"] in ("DRAW", "NC")) or now - fighting[f["i"]] >= 600:
                fighting.pop(f["i"])
    data = d
    data_at = now
    try: fetch_at = now + max(10, min(900, int(d.get("poll", 300))))
    except Exception: fetch_at = now + 300
    return True

minis = {}            # country -> small flag in the fixed colours (a bitmap), or None

def _want_minis():
    """The countries of the fight card whose small flag we lack, when the card shows now or next."""
    if data is None or "f" not in data or not views: return []
    if "table" not in (views[view_i][0], views[(view_i + 1) % len(views)][0]): return []
    out = []
    for f in data["f"]:
        for k in ("a", "b"):
            c = f[k]["f"]
            if c and c not in minis and c not in out: out.append(c)
    return out

def _wanted():
    """Team ids whose crest this screen or the next one needs and we have not asked for yet.
    (Not the whole match day at once: every fetch stops the board for a moment.)"""
    out = []
    for n in (0, 1):
        if not views: break
        v = views[(view_i + n) % len(views)]
        if v[0] in ("fight", "gala"):                     # MMA: the two fighters' flags
            for k in ("a", "b"):
                tid = v[1][k]["f"]
                if tid and tid not in crests and tid not in out: out.append(tid)
        if v[0] != "match": continue
        for k in ("h", "a"):
            tid = v[1][k]["i"]
            if tid not in crests and tid not in out: out.append(tid)
    return out

def fetch_crests():
    """Fetches up to four missing crests. True when one of them is on the screen now."""
    want = _wanted()[:4]
    if not want:
        want = _want_minis()[:12]                 # the small flags of the fight card, all at once
        if not want: return False
        if len(minis) > 80: minis.clear()
        for c in want: minis[c] = None
        try:
            got = _get(base() + "/crests?league=" + cfg["league"] + "&ids=" + ",".join(want) + "&size=9&flat=1")
            for c in got:
                w, h, px = int(got[c]["w"]), int(got[c]["h"]), got[c]["px"]
                if "pal" in got[c] or w > 14 or h > 10 or len(px) != w * h: continue      # (an older server: a crest in its own colours)
                b = displayio.Bitmap(w, h, 16)
                for i in range(w * h):
                    v = ord(px[i]) - 48
                    if 0 < v < 9: b[i % w, i // w] = FLAT0 + v - 1
                minis[c] = b
        except Exception as e:
            print("Sports: flags failed:", e)
            for c in want: minis.pop(c, None)
            return False
        gc.collect()
        return True
    if len(crests) > CREST_KEEP: crests.clear()
    for tid in want: crests[tid] = None           # asked: not asked again when the server has none
    try:
        got = _get(base() + "/crests?league=" + cfg["league"] + "&ids=" + ",".join(want) + "&size=" + str(FLAG if "f" in data else CREST))
        for tid in got: _keep_crest(tid, got[tid])
    except Exception as e:
        print("Sports: crests failed:", e)
        for tid in want: crests.pop(tid, None)     # asked again with the next answer
        return False
    gc.collect()
    return True

def fetch_teams():
    global teams, teams_for
    try:
        teams = _get(base() + "/teams?league=" + cfg["league"])
        teams_for = cfg["league"]
    except Exception as e:
        print("Sports: teams failed:", e)
        teams = None
    return teams

# -- SCREENS -------------------------------------------------------------------
views = []            # ("match", match) | ("table", 0) | ("note", text) | MMA: ("gala", main fight) | ("fight", fight, next up)
view_i = 0
view_at = 0           # when the next screen is due
shown = None          # what the screen shows now, to draw only what changed

def table_rows():
    if TWO: return (H - 8) // 11
    return max(1, (H + 2) // 10)

# The table is one screen that moves: its top stands still for TABLE_HOLD seconds, then it
# rolls down to its last row at TABLE_SPEED (starting and stopping softly), and the end stands
# still as long again. A table that fits on the display does not move.
TABLE_STEP = 11 if TWO else 10      # pixels from one row to the next
table_t0 = 0                        # when the table came on the display

def table_far():
    """How many pixels the table has to move to show its last row."""
    if data is None: return 0
    return max(0, (len(data.get("f") or data.get("table") or []) - table_rows()) * TABLE_STEP)

def _table_ramp(far):
    return min(0.8, far / TABLE_SPEED)             # seconds to reach full speed, and to stop

def table_time():
    """Seconds the move takes."""
    far = table_far()
    return far / TABLE_SPEED + _table_ramp(far) if far else 0

def table_pos(now):
    """(pixels moved, True while it moves) at the time now."""
    far = table_far()
    t = now - table_t0 - TABLE_HOLD
    if not far or t <= 0: return 0, False
    ramp = _table_ramp(far)
    total = far / TABLE_SPEED + ramp
    if t >= total: return far, False
    if t < ramp: at = TABLE_SPEED * t * t / (2 * ramp)
    elif t > total - ramp: at = far - TABLE_SPEED * (total - t) * (total - t) / (2 * ramp)
    else: at = TABLE_SPEED * (t - ramp / 2)
    return int(at + 0.5), True

def build_views():
    """The screens that take turns, from the last answer."""
    global views, view_i
    old = views[view_i] if view_i < len(views) else None
    v = []
    if data is None:
        v.append(("note", "No data" if fails else "Loading"))
    elif "f" in data:
        # MMA: the event. While it is on: the fight in the cage, the one that is next and the
        # last result. Before and after it: the event, its main fights, and the whole card.
        fs = data["f"]                                     # the main event first
        live = [f for f in fs if f["s"] == "in"]
        pre = [f for f in fs if f["s"] == "pre"]
        post = [f for f in fs if f["s"] == "post"]
        if live or (pre and post):
            for f in live: v.append(("fight", f, False))
            if pre: v.append(("fight", pre[-1], True))
            if post: v.append(("fight", post[0], False))
        elif fs:
            if data.get("ev"): v.append(("gala", fs[0]))
            for f in fs[:5]: v.append(("fight", f, False))
        if cfg["table"] and fs and not live: v.append(("table", 0))
        if not v: v.append(("note", "No fights"))
    else:
        ms = data.get("m") or []
        mine = data.get("team")
        if cfg["team"] and mine is not None:
            live = [m for m in ms if m["s"] in ("in", "ht") and cfg["team"] in (m["h"]["i"], m["a"]["i"])]
            if live:
                v.append(("match", live[0]))
            else:
                if mine.get("next"): v.append(("match", mine["next"]))
                if mine.get("last"): v.append(("match", mine["last"]))
            if cfg["others"]:
                have = [x[1]["i"] for x in v]
                for m in ms[:10]:
                    if m["i"] not in have: v.append(("match", m))
            rows = data.get("table") or []
            if cfg["table"] and rows and not live: v.append(("table", 0))
        else:
            for m in ms[:10]: v.append(("match", m))
            rows = data.get("table") or []
            if cfg["table"] and rows and not [m for m in ms if m["s"] in ("in", "ht")]: v.append(("table", 0))
        if not v: v.append(("note", "No matches"))
    views = v
    # stay on the screen that was showing, if it is still there
    view_i = 0
    if old is not None:
        for i in range(len(v)):
            if v[i][0] == old[0] and (v[i][1]["i"] == old[1]["i"] if old[0] in ("match", "fight", "gala") else v[i][1] == old[1]):
                view_i = i
                break
    load_settings.double_hook = double_hook if len(views) > 1 else None

def status_text(m, room, f):
    """The line under the score and its colour: the minute, FT, or the day of the match."""
    s = m["s"]
    if s in ("in", "ht"): return m.get("c") or "Live", C_ORANGE
    if s == "off": return m.get("c") or "Off", C_RED
    day = m.get("D", "")
    if s == "post":
        end = m.get("c") or "FT"
        if "p" in m["h"] and "p" in m["a"]:
            t = "Pens " + str(m["h"]["p"]) + "-" + str(m["a"]["p"])
            if fits(t, f, room): return t, C_MUTED
        if day in ("", "Today"): return end, C_MUTED
    for t in (day, m.get("w", "")):                 # "Tomorrow" where it fits, else "Sat"
        if t and fits(t, f, room): return t, C_TEXT if day == "Today" and s == "pre" else C_MUTED
    return "", C_MUTED

def score_w(hs, as_, scale):
    """Width of a score in the Large font: both figures and the line between them."""
    return big_w(hs, scale) + big_w(as_, scale) + 7 * scale

# -- LONG TEAM NAMES -------------------------------------------------------------
# On the X, 2X and XL a team's whole name is shown. A name longer than its place is drawn once
# on a strip of its own, and a window of that strip is copied to the display: the start of the
# name stands still for NAME_HOLD seconds, the name moves to its end, stands still again and
# moves back. Both names of a match move by the same clock.
FULL_NAMES = TWO or W >= 128
rollers = []          # [strip, x0, x1, y, pixels to move] per name that is moving
name_t0 = 0           # when the match came on the display

def name_far():
    far = 0
    for r in rollers:
        if r[4] > far: far = r[4]
    return far

def name_pos(now, far):
    """(pixels a name with far pixels to go has moved, True while it moves) at the time now."""
    if not far: return 0, False
    run = name_run(far)
    t = (now - name_t0) % (2 * (NAME_HOLD + run))
    if t < NAME_HOLD: return 0, False
    if t < NAME_HOLD + run: return int(far * (1 - math.cos(math.pi * (t - NAME_HOLD) / run)) / 2 + 0.5), True      # half a sine wave
    if t < 2 * NAME_HOLD + run: return far, False
    return far - int(far * (1 - math.cos(math.pi * (t - 2 * NAME_HOLD - run) / run)) / 2 + 0.5), True

def roll_names(now):
    """Copies each long name's window to the display. True while one of them moves."""
    global dirty
    moving = False
    for r in rollers:
        off, m = name_pos(now, r[4])
        if m: moving = True
        if r[5] != off:
            r[5] = off
            mxdraw.blit(scr, r[0], r[1], r[3], None, x1=off, x2=off + r[2] - r[1])
            dirty = True
    return moving

def match_layout(m):
    """Where the parts of a match screen are, for this board and this score. All x1 values are
    not included. A score too wide for its place between the crests (rugby, basketball, ten goals)
    moves: L["split"] is then set, each team's figure stands under its own crest, and the time
    of the match takes the middle."""
    L = {"split": None}
    play = not (m["s"] == "pre" or (m["s"] == "off" and not (m["h"]["g"] or m["a"]["g"])))
    hs, as_ = str(m["h"]["g"]), str(m["a"]["g"])
    if TWO:
        half = W // 2
        cx = max(0, (half - 22 - CREST) // 2)
        L["crest"] = ((cx, 3), (W - cx - CREST, 3))
        x0, x1 = cx + CREST + 1, W - cx - CREST - 1
        if play and score_w(hs, as_, 2) - 2 > x1 - x0:
            side = 2 * cx + CREST                                      # a column as wide as the crest and its margins
            L["crest"] = ((cx, 0), (W - cx - CREST, 0))                # (higher up: three rows under each other)
            L["split"] = ((0, side), (W - side, W), CREST + 3, 2)      # x0, x1 per team, first lit row, scale
            L["name"] = ((0, side, CREST + 26, font_mini), (W - side, W, CREST + 26, font_mini))
            L["status"] = (x0 + 2, x1 - 2, 0, CREST)                   # x0, x1, top, height: lines in the middle
        else:
            L["score"] = (x0, x1, 5, 2)                                # x0, x1, first lit row, scale
            L["name"] = ((0, half - 14, CREST + 7, font_small), (half + 14, W, CREST + 7, font_small))
            L["status"] = (half - 30, half + 30, CREST + 20, 0)
    elif W >= 128:
        y = (H - CREST) // 2
        L["crest"] = ((0, y), (W - CREST, y))
        mid = 34                                                       # the score's room in the middle
        if play: mid = max(mid, score_w(hs, as_, 1) + 4)
        if (W - mid) // 2 - CREST - 3 >= 40:
            # XL: the names beside the score
            ny = 5 + (BIG_H - SMALL_H) // 2 - SMALL_TOP
            L["score"] = ((W - mid) // 2, (W + mid) // 2, 5, 1)
            L["name"] = ((CREST + 3, (W - mid) // 2 - 3, ny, font_small), ((W + mid) // 2 + 3, W - CREST - 3, ny, font_small))
            L["status"] = (CREST + 2, W - CREST - 2, 5 + BIG_H + 4, 0)
        else:
            # X: three lines between the crests: the score, the two names, the time of the match
            L["score"] = ((W - mid) // 2, (W + mid) // 2, 2, 1)
            L["name"] = ((CREST + 3, W // 2 - 4, 14 - SMALL_TOP, font_small), (W // 2 + 4, W - CREST - 3, 14 - SMALL_TOP, font_small))
            L["status"] = (CREST + 2, W - CREST - 2, 24, 0)
    else:
        L["crest"] = ((0, 1), (W - CREST, 1))
        x0, x1 = CREST, W - CREST
        if play and W >= 64 and score_w(hs, as_, 1) - 2 > x1 - x0 and not fits(hs + "-" + as_, font_small, x1 - x0 - 4):
            L["split"] = ((0, CREST), (W - CREST, W), CREST + 3, 0)    # scale 0: the Small font
            L["name"] = None
            L["status"] = (CREST + 1, W - CREST - 1, 1, CREST)
        else:
            L["score"] = (x0, x1, 1 + (CREST - BIG_H) // 2, 1)
            L["name"] = ((0, CREST, CREST + 4, font_mini), (W - CREST, W, CREST + 4, font_mini))
            L["status"] = (CREST + 1, W - CREST - 1, CREST + 4, 0)
    L["sig"] = (bool(L["split"]), L.get("score"))
    return L

def draw_score(m, L, blink_side=None, lit=True):
    """The score, or the start time of a match that has not begun. Only this box is redrawn."""
    global dirty
    dirty = True
    hs, as_ = str(m["h"]["g"]), str(m["a"]["g"])
    ch = C_TEXT if not (blink_side == 0) else (C_ORANGE if lit else C_BLACK)
    ca = C_TEXT if not (blink_side == 1) else (C_ORANGE if lit else C_BLACK)
    if L["split"]:                            # each team's figure under its own crest
        left, right, y, scale = L["split"]
        for box, t, c in ((left, hs, ch), (right, as_, ca)):
            x0, x1 = box
            if scale:
                mxdraw.rect(scr, x0, y, x1, y + BIG_H * scale, 0)
                if c: big(t, x0 + (x1 - x0 - big_w(t, scale) + scale) // 2 - scale, y, c, scale)
            else:
                mxdraw.rect(scr, x0, y, x1, y + SMALL_H, 0)
                if c: put_mid(t, x0, x1, y - SMALL_TOP, c, font_small)
        return
    x0, x1, y, scale = L["score"]
    mxdraw.rect(scr, x0, y - 1, x1, y + BIG_H * scale + 1, 0)
    if m["s"] == "pre" or (m["s"] == "off" and not (m["h"]["g"] or m["a"]["g"])):
        t = m.get("d", "") if m["s"] == "pre" else "-"
        if big_w(t, 1) - 1 <= x1 - x0:            # (a start time is never doubled: it is not the score)
            big(t, x0 + (x1 - x0 - big_w(t, 1) + 1) // 2 - 1, y + (BIG_H * scale - BIG_H) // 2, C_TEXT, 1)
        else:
            f = font_small
            put_mid(t, x0, x1, y + (BIG_H * scale - SMALL_H) // 2 - SMALL_TOP, C_TEXT, f)
        return
    gap = 3 * scale                       # between a digit and the line
    line = 3 * scale
    w = score_w(hs, as_, scale) - 2 * scale
    if w > x1 - x0 and scale == 1:        # 10-10 on a small board: the small font
        put_mid(hs + "-" + as_, x0, x1, y + (BIG_H - SMALL_H) // 2 - SMALL_TOP, C_TEXT, font_small)
        return
    x = x0 + (x1 - x0 - w) // 2
    if ch: big(hs, x - scale, y, ch, scale)
    x += big_w(hs, scale) - scale + gap
    ly = y + (BIG_H * scale - scale * 2) // 2
    mxdraw.rect(scr, x, ly, x + line, ly + 2 * scale, C_DIM)
    x += line + gap
    if ca: big(as_, x - scale, y, ca, scale)

def draw_status(m, L):
    """The minute, FT or the day. With the score under the crests it stands between them, on
    two lines when one is too short ("Q3" over "5:32")."""
    global dirty
    x0, x1, y, tall = L["status"]
    f = font_small if TWO else font_mini
    fh = SMALL_H if TWO else MINI_H
    top = SMALL_TOP if TWO else 0
    mxdraw.rect(scr, x0, y, x1, y + (tall or (8 if TWO else MINI_H)), 0)
    dirty = True
    t, c = status_text(m, x1 - x0, f)
    if flash and flash[0] == m["i"] and flash[3] and fits(flash[3], f, x1 - x0): t, c = flash[3], C_ORANGE
    if not t: return
    lines = [t]
    if not fits(t, f, x1 - x0) and " " in t:
        lines = t.split(" ", 1) if tall else [t.split(" ")[0]]       # "P2 12:34" -> "P2" where there is one line
    if tall: y += (tall - len(lines) * fh - (len(lines) - 1) * 3) // 2
    for t in lines:
        put_mid(t, x0, x1, y - top, c, f)
        y += fh + 3

def match_key(m, L):
    return ("match", m["i"], m["h"]["g"], m["a"]["g"], m["s"], m.get("c"), m.get("d"), m.get("D"),
            bool(crests.get(m["h"]["i"])), bool(crests.get(m["a"]["i"])), L["sig"])

def draw_match(m, L):
    """A whole match screen: crests, names, score, status."""
    global shown, name_t0
    scr.fill(0)
    rollers.clear()
    for side, k in ((0, "h"), (1, "a")):
        t = m[k]
        cx, cy = L["crest"][side]
        show_crest(side, t["i"], cx, cy)
        have = t["i"] in crests and crests[t["i"]]
        if not have and not TWO and W < 128:
            # no crest (yet): the short name stands in its place, the name line stays empty
            put_mid(t["a"], cx, cx + CREST, 1 + (CREST - SMALL_H) // 2 - SMALL_TOP, C_TEXT, font_small)
            continue
        if not L["name"]: continue
        x0, x1, y, f = L["name"][side]
        red = 4 if t.get("r") else 0
        name = t["n"]
        if not fits(name, f, x1 - x0 - red):
            if FULL_NAMES:
                # the whole name on a strip of its own; roll_names() shows a window of it
                if red:                                   # the red card keeps its place at the outer end
                    if side == 0: x0 += red
                    else: x1 -= red
                    ry = y + (SMALL_TOP if f is font_small else 0)
                    ex = x0 - red if side == 0 else x1 + 2
                    mxdraw.rect(scr, ex, ry, ex + 2, ry + 4, C_RED)
                strip = displayio.Bitmap(ink(name, f), f["fontheight"], 16)
                mxdraw.text(strip, _case(name, f), -1, 0, C_TEXT, f)
                rollers.append([strip, x0, x1, y, strip.width - (x1 - x0), -1])
                continue
            name = t["a"]
        if TWO or W < 128:
            put_mid(name, x0, x1, y, C_TEXT, f)
            ex = x0 + (x1 - x0 + ink(name, f)) // 2 + 2
        elif side == 0:
            put(name, x0, y, C_TEXT, f)
            ex = x0 + ink(name, f) + 2
        else:
            put_right(name, x1, y, C_TEXT, f)
            ex = x1 - ink(name, f) - 4
        if red:                                           # a red card: a small red card by the name
            ry = y + (SMALL_TOP if f is font_small else 0)
            mxdraw.rect(scr, ex, ry, ex + 2, ry + 4, C_RED)
    draw_score(m, L)
    draw_status(m, L)
    name_t0 = time.monotonic()
    roll_names(name_t0)
    shown = match_key(m, L)

# The names in the table: the short one on the XS, the team's name on the wider boards, as much
# of it as there is room for before the first column of figures. The columns of figures stand
# as far right as their widest figure (and heading, on the 2X) allows, TABLE_GAP pixels apart,
# so the names get the rest. Worked out once per answer.
TABLE_GAP = 7
_tnames = [None, (), (0, 0, 0)]        # the answer, the names, the right edge of the two first columns and the names' room

def _col_w(rows, i, head):
    w = ink(head, font_mini) if TWO else 0
    for r in rows:
        k = ink(r[i], font_small)
        if k > w: w = k
    return w

def table_names():
    if _tnames[0] is not data:
        rows = data.get("table") or []
        cols = data.get("cols") or ("P", "+/-", "Pts")
        out = []
        x2 = W - 1 - _col_w(rows, 5, cols[2]) - TABLE_GAP          # right edge of the middle column
        x1 = x2 - _col_w(rows, 4, cols[1]) - TABLE_GAP             # and of the first
        room = x1 - _col_w(rows, 3, cols[0]) - 5 - 15
        _tnames[2] = (x1, x2, room)
        for r in rows:
            n = r[6] if W >= 128 and len(r) > 6 else r[2]
            while len(n) > 1 and W >= 128 and not fits(n, font_small, room): n = n[:-1].rstrip()
            out.append(n)
        _tnames[0] = data
        _tnames[1] = out
    return _tnames[1]

def draw_table(off):
    """The table, moved off pixels up: place, team, (played, goal difference,) points. Your team
    in orange. Only the rows that show are drawn; on the 2X the headings stay where they are."""
    global shown, dirty
    if "f" in data: return draw_card(off)
    rollers.clear()
    hide_crests()
    scr.fill(0)
    rows = data.get("table") or []
    wide = W >= 128
    names = table_names()
    n = table_rows()
    y0 = 9 if TWO else max(0, (H - (n * TABLE_STEP - 2)) // 2)
    top = 8 if TWO else 0
    for i in range(max(0, off // TABLE_STEP - 1), len(rows)):
        y = y0 + i * TABLE_STEP - off
        if y >= H: break
        if y + SMALL_H <= top: continue
        r = rows[i]
        me = r[1] == cfg["team"]
        c = C_ORANGE if me else C_TEXT
        c2 = C_ORANGE if me else C_MUTED
        ty = y - SMALL_TOP
        put_right(str(r[0]), 11, ty, c2, font_small)
        put(names[i], 15, ty, c, font_small)
        put_right(r[5], W - 1, ty, c, font_small)
        if wide:
            put_right(r[4], _tnames[2][1], ty, c2, font_small)
            put_right(r[3], _tnames[2][0], ty, c2, font_small)
    if TWO:
        cols = data.get("cols") or ("P", "+/-", "Pts")
        mxdraw.rect(scr, 0, 0, W, 8, 0)                   # rows on their way out pass under the headings
        put_right(cols[2], W - 1, 1, C_MUTED, font_mini)
        put_right(cols[1], _tnames[2][1], 1, C_MUTED, font_mini)
        put_right(cols[0], _tnames[2][0], 1, C_MUTED, font_mini)
        if data.get("group"): put(data["group"], 1, 1, C_MUTED, font_mini)
    shown = ("table", off)
    dirty = True

# -- MMA -------------------------------------------------------------------------
# A fight is two rows, one per fighter: flag, name ("Y. Rodriguez"), and columns of figures at
# the right: odds and records before the fight; strikes, takedowns and control time during and
# after it; the judges' scores after a decision. The X and XL show a group of columns at once,
# the XS one column at a time (changed every COL_TIME seconds). The 2X has one fighter at the
# left and one at the right, with their figures under them; so has the XL when a fight is over.
# A name too long for its place rolls.
FLAG = 14               # pixels a flag is wide
COL_TIME = 3
fight_i = 0             # which column shows
fight_n = 1             # of how many

def last_name(n):
    return n.split(" ")[-1]

def fight_cols(f):
    """(heading, short heading, the first fighter's figure, the second's), .."""
    a, b = f["a"], f["b"]
    out = []
    if f["s"] == "pre":
        if a.get("o") and b.get("o"): out.append(("ODDS", "ODDS", a["o"], b["o"]))
        if a.get("rec") and b.get("rec"): out.append(("RECORD", "REC", a["rec"], b["rec"]))
        xa, xb = a.get("x"), b.get("x")
        if TWO and xa and xb:                             # the 2X has room to compare the two
            for i, t in ((4, "KO WINS"), (0, "AGE"), (1, "HEIGHT CM"), (2, "REACH CM"), (3, "STANCE")):
                if len(out) < 6 and xa[i] and xb[i]: out.append((t, t, xa[i], xb[i]))
    else:
        if a.get("j") and b.get("j"): out.append(("JUDGES", "JUDGES", a["j"], b["j"]))
        sa, sb = a.get("st"), b.get("st")
        if sa and sb:
            out.append(("STRIKES", "STR", sa[0], sb[0]))
            out.append(("TAKEDOWNS", "TD", sa[1], sb[1]))
            out.append(("CONTROL", "CTRL", sa[2], sb[2]))
        if f["s"] == "post" and (W >= 128 or not out):    # (the XS has enough turns with the figures)
            if sa and sb and W >= 128 and len(sa) > 3 and len(sb) > 3: out.append(("KNOCKDOWNS", "KD", sa[3], sb[3]))
            if a.get("rec") and b.get("rec"): out.append(("RECORD", "REC", a["rec"], b["rec"]))
    return out

def fight_groups(f):
    """The columns in the groups that show together on this board."""
    cols = fight_cols(f)
    if W < 128: return [[c] for c in cols]
    if TWO: return [cols[i:i + 3] for i in range(0, len(cols), 3)]
    out = []
    if cols and cols[0][0] == "JUDGES": out.append([cols.pop(0)])                  # the scores are wide
    if len(cols) > 3:
        out.append(cols[:3])
        cols = cols[3:]
    if cols: out.append(cols)
    return out

# The line with the small text: pieces (text, colour), as many beside each other as fit; the
# rest take turns. It says what fight it is, which event and when, or how it ended.
GAP = 6                 # pixels between two pieces of a line

def line_w(line): return sum([ink(t, font_mini) for t, c in line]) + GAP * (len(line) - 1)

def put_line(line, x0, x1, y, mid=True):
    x = x0 + (x1 - x0 - line_w(line)) // 2 if mid else x0
    for t, c in line:
        t = _cut(t, font_mini, x1 - x)
        put(t, x, y, c, font_mini)
        x += ink(t, font_mini) + GAP

def event_names():
    """The event's name, the longest way first. A Fight Night has a number of its own, which is
    never cut off: UFC Fight Night 296, Fight Night 296, FN 296. (Not "UFC 296": that is another event.)"""
    ev = data.get("ev") or {}
    n = ev.get("n") or data.get("name", "")
    no = ev.get("no")
    return (n + " " + no, "Fight Night " + no, "FN " + no) if no else (n,)

def event_name(room=999, f=None):
    """The longest way to write the event's name that fits in room."""
    names = event_names()
    for n in names:
        if fits(n, f or font_mini, room): return n
    return names[-1]

def fight_when(f):
    """When the fight is (or was), the longest way first: Sun 17 Jan 02:00, 17 Jan 02:00, 17 Jan."""
    ev = data.get("ev") or {}
    own = f.get("D")                                      # (an older server: only the event's day)
    day, wd, t = (own, f.get("wd", ""), f.get("d", "")) if own else (ev.get("D", ""), ev.get("w", ""), ev.get("d", ""))
    if not day: return []
    if f["s"] != "pre": return [day] if f["s"] == "post" and day != "Today" else []
    return ([wd + " " + day + " " + t] if wd and day[:1].isdigit() else []) + [(day + " " + t).strip(), day]

def event_lines(f, room, c):
    """The event's name and the fight's day: on one line when they fit, else on two."""
    whens = fight_when(f)
    cw = C_TEXT if f["s"] == "pre" else C_MUTED
    for n in event_names()[:2]:
        for t in whens[:-1] if f["s"] == "pre" else whens:    # (the time of day is not left out to fit on one line)
            if line_w([(n, c), (t, cw)]) <= room: return [[(n, c), (t, cw)]]
    out = [[(event_name(room), c)]]
    for t in whens:
        if fits(t, font_mini, room):
            out.append([(t, cw)])
            break
    return out

def fight_lines(f, nxt, room):
    """The lines that take turns under (on the 2X: above) the names."""
    word, more, c = fight_status(f, nxt)
    if f["s"] == "pre":
        first = [(t, c) for t in (word, more) if t]
        if line_w(first) > room: first = [(f["w"], c)] if W < 128 else [(t, c) for t in (word, f["w"]) if t]
        if nxt: return [first] + ([[(event_name(room), C_ORANGE)]] if W >= 128 else [])      # (next up: it is today)
        if W < 128: return [first, [(event_name(room), C_ORANGE)]] + ([] if len(fight_groups(f)) > 1 else event_lines(f, 1, C_ORANGE)[1:] or [[(t, C_TEXT)] for t in fight_when(f)[1:2]])
        return [first] + event_lines(f, room, C_ORANGE)
    t = (word + "  " + more).strip()
    how = f.get("how") if f["s"] == "post" else ""
    if how and fits(t + "  " + how, font_mini, room): t += "  " + how; how = ""
    out = [[(t, c)]]
    for t in (how, f["w"] if W >= 128 else ""):
        if not t: continue
        if line_w(out[-1] + [(t, c)]) <= room: out[-1].append((t, C_MUTED))
        else: out.append([(t, C_MUTED)])
    if W >= 128:
        for l in event_lines(f, room, C_MUTED)[:1]:
            if line_w(out[-1] + l) <= room: out[-1] += l
            else: out.append(l)
    return out

def fight_status(f, nxt):
    """(word, more, colour): NOW and the round, how it ended, or the weight class."""
    if f["s"] == "in": return "NOW", f.get("c") or "", C_ORANGE
    if f["s"] == "post":
        r = f.get("res") or "OVER"
        return ("DECISION" if r == "DEC" else r), f.get("rt") or "", C_ORANGE
    return ("NEXT" if nxt else ""), f["w"] + "  " + str(f["r"]) + " RD", C_MUTED

def fight_places(cols):
    """Where the figures at the right go: (column, its right edge, its heading) .., and where the names end."""
    xs = W < 128
    fv = font_small                                       # the figures' font: Mini on the XS when they are wide
    if xs and cols and (ink(cols[0][2], font_small) > 13 or ink(cols[0][3], font_small) > 13): fv = font_mini
    places = []
    x1 = W
    for cl in reversed(cols):
        head = cl[0] if W >= 192 else cl[1]
        places.append((cl, x1, head))
        x1 -= max(ink(cl[2], fv), ink(cl[3], fv), 0 if xs else ink(head, font_mini)) + 7
    if cols: x1 += 4 if xs else 3
    return places, x1, fv

def fight_side(cols):
    """The XL after a fight: the widths of the figures at each side, and all of it together."""
    widths = [max(ink(cl[2], font_small), ink(cl[3], font_small), ink(cl[1], font_mini)) for cl in cols]
    return widths, sum(widths) + 7 * len(widths)

def fight_plan(f, nxt):
    """(the groups of figures, the lines of text) that take turns on this board."""
    groups = fight_groups(f)
    if TWO:
        if f["s"] == "pre":
            lines = fight_lines(f, nxt, W)
            return groups, lines[1:]                      # (the first line has a place of its own)
        return groups, [[(f["w"], C_MUTED)]] + event_lines(f, W - 2 * FLAG - 6, C_MUTED)[:1]
    if W < 128: return groups, fight_lines(f, nxt, W)
    if W >= 192 and f["s"] == "post":
        room = min([W - 2 * fight_side(g)[1] for g in groups] or [W])
        out = []
        for l in ([(f["how"], C_MUTED)] if f.get("how") else [], [(f["w"], C_MUTED)], event_lines(f, room, C_MUTED)[0]):
            if not l: continue
            if out and line_w(out[-1] + l) <= room: out[-1] = out[-1] + l
            else: out.append(l)
        return groups, out
    room = min([fight_places(g)[1] - 6 for g in groups] or [W - 2])
    return groups, fight_lines(f, nxt, room)

def fight_turns(f, nxt=False):
    """How many different screens the fight shows in turn."""
    groups, lines = fight_plan(f, nxt)
    if W < 128: return len(groups) + len(lines)           # the XS: a line or figures
    return max(1, len(groups), len(lines))

def show_flag(side, code, x, y):
    """The flag with its top left corner at x, y (in a row 9 pixels high)."""
    c = crests.get(code)
    if not c: show_crest(side, None, 0, 0)
    else: show_crest(side, code, x - (CREST - c[0]) // 2, y + (9 - c[1]) // 2 - (CREST - c[1]) // 2)

def _cut(n, f, room):
    while len(n) > 1 and not fits(n, f, room): n = n[:-1].rstrip()
    return n

def _strip(s, c, f):
    """s on a bitmap of its own, for a name that rolls."""
    b = displayio.Bitmap(max(1, ink(s, f)), f["fontheight"], 16)
    mxdraw.text(b, _case(s, f), -1, 0, c, f)
    return b

def name_box(s, x0, x1, y, c, f, right=False):
    """s in the place x0..x1 (y as for put): as it is when it fits, else it rolls."""
    if fits(s, f, x1 - x0):
        if right: put_right(s, x1, y, c, f)
        else: put(s, x0, y, c, f)
        return
    b = _strip(s, c, f)
    rollers.append([b, x0, x1, y, b.width - (x1 - x0), -1])

def draw_fight(v, turn):
    global shown, dirty, fight_i, fight_n, name_t0
    f = v[1]
    now = time.monotonic()
    if not shown or shown[:2] != ("fight", f["i"]): name_t0 = now       # (a rolling name goes on through the turns)
    rollers.clear()
    scr.fill(0)
    word, more, sc = fight_status(f, v[2])
    status = (word + "  " + more).strip()
    groups, lines = fight_plan(f, v[2])
    fight_n = len(groups) + len(lines) if W < 128 else max(1, len(groups), len(lines))
    a, b = f["a"], f["b"]
    ca = cb = C_TEXT                                      # after the fight: the winner green, the loser grey
    if f["s"] == "post" and (a.get("win") or b.get("win")):
        ca = C_WIN if a.get("win") else C_MUTED
        cb = C_WIN if b.get("win") else C_MUTED
    if TWO:
        # one fighter at each side, their figures under them
        line = lines[turn % len(lines)] if lines else []
        if f["s"] == "pre" and not v[2]:                  # the event and when at the top, the weight class under it
            put_line(line, 0, W, 1)
            put_mid(_cut(status, font_mini, W - 2 * FLAG - 6), 0, W, 12, sc, font_mini)
        else:
            if f["s"] == "post" and f.get("how") and fits(status + "  " + f["how"], font_mini, W): status += "  " + f["how"]
            put_mid(_cut(status, font_mini, W), 0, W, 1, sc, font_mini)
            put_line(line, FLAG + 3, W - FLAG - 3, 12)
        show_flag(0, a["f"], 0, 9)
        show_flag(1, b["f"], W - FLAG, 9)
        name_box(a["s"], 0, W // 2 - 3, 21 - SMALL_TOP, ca, font_small)
        name_box(b["s"], W // 2 + 3, W, 21 - SMALL_TOP, cb, font_small, True)
        y = 33
        for cl in groups[turn % len(groups)] if groups else ():
            put(cl[2], 0, y - SMALL_TOP, C_TEXT if ca == C_WIN else ca, font_small)
            put_mid(cl[0], 0, W, y + 1, C_MUTED, font_mini)
            put_right(cl[3], W, y - SMALL_TOP, C_TEXT if cb == C_WIN else cb, font_small)
            y += 10
    elif W >= 192 and f["s"] == "post":
        # names on one row, each one's figures under the name, how it ended in the middle
        show_flag(0, a["f"], 0, 1)
        show_flag(1, b["f"], W - FLAG, 1)
        room = W // 2 - FLAG - 6
        n = "n" if fits(a["n"], font_small, room) and fits(b["n"], font_small, room) else "s"
        name_box(a[n], FLAG + 3, W // 2 - 3, 2 - SMALL_TOP, ca, font_small)
        name_box(b[n], W // 2 + 3, W - FLAG - 3, 2 - SMALL_TOP, cb, font_small, True)
        cols = groups[turn % len(groups)] if groups else []
        widths, side = fight_side(cols)                   # what the figures take at each side
        x = 0
        for cl, w in zip(cols, widths):
            put(cl[2], x, 14 - SMALL_TOP, C_TEXT if ca == C_WIN else ca, font_small)
            put(cl[1], x, 25, C_MUTED, font_mini)
            x += w + 7
        x = W - side + 7
        for cl, w in zip(cols, widths):
            x += w
            put_right(cl[3], x, 14 - SMALL_TOP, C_TEXT if cb == C_WIN else cb, font_small)
            put_right(cl[1], x, 25, C_MUTED, font_mini)
            x += 7
        room = W - 2 * side
        if fits(status, font_small, room): put_mid(status, side, W - side, 14 - SMALL_TOP, sc, font_small)
        else: put_mid(_cut(status, font_mini, room), side, W - side, 15, sc, font_mini)
        put_line(lines[turn % len(lines)], side, W - side, 25)
    else:
        xs = W < 128
        cols = []
        line = None
        if xs:
            turn %= len(groups) + len(lines)
            if turn < len(lines): line = lines[turn]
            else: cols = groups[turn - len(lines)]
        else:
            if groups: cols = groups[turn % len(groups)]
            line = lines[turn % len(lines)]
        places, x1, fv = fight_places(cols)
        n = "n" if W >= 192 and fits(a["n"], font_small, x1 - FLAG - 3) and fits(b["n"], font_small, x1 - FLAG - 3) else "s"
        for i in (0, 1):
            p = b if i else a
            c = cb if i else ca
            y = 12 if i else 1
            show_flag(i, p["f"], 0, y)
            for cl, x, head in places: put_right(cl[2 + i], x, y + 2 if fv is font_mini else y + 1 - SMALL_TOP, C_TEXT if c == C_WIN else c, fv)
            if xs: name_box(p["s"], FLAG + 2, x1, y + 2, c, font_mini)
            else: name_box(p[n], FLAG + 3, x1, y + 1 - SMALL_TOP, c, font_small)
        for cl, x, head in places: put_right(cl[0] if xs else head, x, 25, C_MUTED, font_mini)
        if line: put_line(line, 0 if xs else 1, W if xs else x1 - 6 if places else W - 2, 25, xs)
        elif xs:                                          # beside the heading: the day, then the time; or the event
            room = W - ink(cols[0][0], font_mini) - 4
            t, c = event_name(room), C_MUTED
            if f["s"] == "pre":
                t = "" if v[2] else f.get("d", "") if turn - len(lines) else (fight_when(f) or [""])[-1]
                c = C_TEXT
            if t and fits(t, font_mini, room): put(t, 1, 25, c, font_mini)
    fight_i = turn
    shown = ("fight", f["i"], turn)
    roll_names(now)
    dirty = True

# A knockout or a submission, seen live, gets an animation before its result is shown.
# A knockout: a blow spreads from the middle and the word lands with a shake. A submission: two
# jaws close, open again with the word between them and squeeze three times (tap, tap, tap).
# Then the winner's name comes up in green. No fast flashing: it can hurt people with epilepsy.
FINISH_TIME = 6

def _ease(t):
    return 0 if t <= 0 else 1 if t >= 1 else (1 - math.cos(math.pi * t)) / 2

def _jaw(y, up):
    """A jaw from the display's edge to row y, with teeth. Only its lip is bright: a whole display
    in full colour would draw a lot of power."""
    if up:
        if y <= 0: return
        mxdraw.rect(scr, 0, 0, W, y, C_DIM)
        mxdraw.rect(scr, 0, max(0, y - 2), W, y, C_ORANGE)
        for x in range(0, W, 8): mxdraw.rect(scr, x, y, x + 4, min(H, y + 2), C_ORANGE)
    else:
        if y >= H: return
        mxdraw.rect(scr, 0, y, W, H, C_DIM)
        mxdraw.rect(scr, 0, y, W, min(H, y + 2), C_ORANGE)
        for x in range(4, W, 8): mxdraw.rect(scr, x, max(0, y - 2), x + 4, y, C_ORANGE)

_fin = [None, None, None, None, None]      # the fight, its texts as bitmaps (word, winner, when and how), the last frame

def _finish_texts(f):
    """Draws the texts of the animation once, before it begins; every frame copies them."""
    global shown
    hide_crests()
    rollers.clear()
    shown = None
    _fin[4] = None
    def keep(h):                                          # what now stands at the top of the display, as a bitmap
        x1 = W
        x0 = 0
        while x0 < W - 1 and not any([scr[x0, y] for y in range(h)]): x0 += 1
        while x1 > x0 + 1 and not any([scr[x1 - 1, y] for y in range(h)]): x1 -= 1
        b = displayio.Bitmap(x1 - x0, h, 16)
        mxdraw.blit(b, scr, 0, 0, None, x1=x0, x2=x1, y2=h)
        scr.fill(0)
        return b
    ko = f["res"] == "KO"
    for word, scale in ((("KNOCKOUT", 2), ("KO", 2)) if ko else (("SUBMISSION", 2), ("SUBMISSION", 1), ("SUBMISSION", 0))):
        if (big_w(word, scale) if scale else ink(word, font_small)) <= W - 2: break
    scr.fill(0)
    if scale: big(word, 0, 0, C_ORANGE if ko else C_TEXT, scale)
    else: put(word, 0, -SMALL_TOP, C_TEXT, font_small)
    _fin[1] = keep(BIG_H * scale if scale else SMALL_H)
    p = f["a"] if f["a"].get("win") else f["b"]
    put(_cut(p["n"] if fits(p["n"], font_small, W) else p["s"], font_small, W), 0, -SMALL_TOP, C_WIN, font_small)
    _fin[2] = keep(SMALL_H + 2)                            # (with the tails of g and y)
    more = ((f.get("rt") or "") + "  " + (f.get("how") or "")).strip() if TWO else ""
    _fin[3] = None
    if more:
        put(_cut(more, font_mini, W), 0, 0, C_MUTED, font_mini)
        _fin[3] = keep(6)
    _fin[0] = f["i"]

def draw_finish(f, t):
    """The animation t seconds after it began."""
    global shown, dirty
    if _fin[0] != f["i"] or shown is not None: _finish_texts(f)
    ko = f["res"] == "KO"
    word, name, more = _fin[1:4]
    wh = word.height
    y = (H - wh - 4 - SMALL_H - (9 if more else 0)) // 2     # word, winner (and on the 2X: when and how)
    dx = dy = jaw = r = 0
    yw = y
    if ko:
        show = t >= 0.3
        if t < 0.9: r = int((W // 2 + 12) * math.sin(min(1, t / 0.8) * math.pi / 2))
        if 0.3 <= t < 1.1: dx = int(round(4 * (1.1 - t) * math.cos(t * 45)))
    else:
        show = t >= 0.7
        if t < 0.6: k = _ease(t / 0.5)                    # the jaws close ..
        elif t < 1.1: k = 1 - 0.85 * _ease((t - 0.6) / 0.5)      # .. open, and squeeze three times
        elif t < 2.6:
            b = (t - 1.1) % 0.5
            k = 0.15 + 0.12 * math.sin(math.pi * min(1, b / 0.35))
            dy = 1 if b < 0.35 else 0
        else: k = 0.15 * (1 - _ease((t - 2.6) / 0.4))
        jaw = int(H // 2 * k) if t < 3 else 0
        yw += int(((H - wh) // 2 - y) * (1 - _ease((t - 2.6) / 0.4))) + dy      # in the middle of the jaws first
    t0 = 1.3 if ko else 2.9
    ny = H
    if t >= t0:                                           # the winner comes up from below
        ny = y + wh + 4
        ny += int((H - ny) * (1 - _ease((t - t0) / 0.5)))
    last = more is not None and t >= t0 + 0.5
    key = (r, dx, yw, jaw, ny, show, last)
    if key == _fin[4]: return                             # nothing moved
    _fin[4] = key
    scr.fill(0)
    if r:                                                 # the blow: a ring and sparks, outwards
        cx, cy = W // 2, H // 2
        for yy in range(0, H, 2):
            d = r * r - (yy - cy) * (yy - cy)
            if d <= 0: continue
            a = int(math.sqrt(d))
            d = (r - 4) * (r - 4) - (yy - cy) * (yy - cy)
            b = int(math.sqrt(d)) if r > 4 and d > 0 else 0
            if cx <= b: continue                          # outside the display
            mxdraw.rect(scr, max(0, cx - a), yy, cx - b, yy + 2, C_ORANGE)
            mxdraw.rect(scr, cx + b, yy, min(W, cx + a), yy + 2, C_ORANGE)
        for n in range(14):
            q = r * (0.45 + 0.1 * (n * 7 % 5))
            px = int(cx + q * math.cos(n * 0.449 + 0.2))
            py = int(cy + q * math.sin(n * 0.449 + 0.2) * 0.8)
            if 0 <= px < W - 2 and 0 <= py < H - 2: mxdraw.rect(scr, px, py, px + 2, py + 2, C_RED if n % 3 else C_TEXT)
    if show: mxdraw.blit(scr, word, (W - word.width) // 2 + dx, yw, 0)
    if jaw:
        _jaw(jaw, True)
        _jaw(H - jaw, False)
    if ny < H: mxdraw.blit(scr, name, (W - name.width) // 2, ny, 0)
    if last: mxdraw.blit(scr, more, (W - more.width) // 2, ny + SMALL_H + 3, 0)
    dirty = True

def draw_gala(v):
    """The event: its name, the main fight, when and where."""
    global shown, dirty
    f = v[1]
    ev = data.get("ev") or {}
    rollers.clear()
    scr.fill(0)
    a, b = last_name(f["a"]["n"]), last_name(f["b"]["n"])
    when = (ev.get("D", "") + " " + ev.get("d", "")).strip()
    if W < 128:
        hide_crests()
        name = event_names()[0]
        if fits(name, font_small, W): put_mid(name, 0, W, 1 - SMALL_TOP, C_ORANGE, font_small)
        else: put_mid(_cut(event_name(W), font_mini, W), 0, W, 2, C_ORANGE, font_mini)
        put_mid(_cut(a, font_mini, W), 0, W, 11, C_TEXT, font_mini)
        put_mid(_cut("vs " + b, font_mini, W), 0, W, 18, C_TEXT, font_mini)
        put_mid(_cut(when, font_mini, W), 0, W, 26, C_MUTED, font_mini)
    elif TWO:
        put_mid(_cut(event_name(W, font_small), font_small, W), 0, W, 3 - SMALL_TOP, C_ORANGE, font_small)
        show_flag(0, f["a"]["f"], 10, 18)
        show_flag(1, f["b"]["f"], W - 10 - FLAG, 18)
        put_mid("vs", 0, W, 19 - SMALL_TOP, C_MUTED, font_small)
        put(_cut(a, font_small, W // 2 - 3), 1, 33 - SMALL_TOP, C_TEXT, font_small)
        put_right(_cut(b, font_small, W // 2 - 3), W, 33 - SMALL_TOP, C_TEXT, font_small)
        put_mid(_cut(f["w"] + "  " + str(f["r"]) + " ROUNDS", font_mini, W), 0, W, 46, C_MUTED, font_mini)
        if ev.get("p") and fits(when + "  " + ev["p"], font_mini, W): when += "  " + ev["p"]
        put_mid(_cut(when, font_mini, W), 0, W, 56, C_MUTED, font_mini)
    else:
        hide_crests()
        put_mid(_cut(event_name(W, font_small), font_small, W), 0, W, 2 - SMALL_TOP, C_ORANGE, font_small)
        t = ev.get("t") or (a + " vs " + b)
        if not fits(t, font_small, W): t = a + " vs " + b
        put_mid(_cut(t, font_small, W), 0, W, 13 - SMALL_TOP, C_TEXT, font_small)
        if ev.get("p") and fits(when + "  " + ev["p"], font_mini, W): when += "  " + ev["p"]
        if ev.get("k") and fits(when + "  " + str(ev["k"]) + " FIGHTS", font_mini, W): when += "  " + str(ev["k"]) + " FIGHTS"
        put_mid(_cut(when, font_mini, W), 0, W, 25, C_MUTED, font_mini)
    shown = ("gala", f["i"])
    dirty = True

# The card: every fight of the event as a list that rolls like a league table. Each row: the
# two fighters with a small flag each, in columns (every second flag at the same place), and at
# the right how the fight ended. The winner stands first in green, the loser is grey. A name too
# long for its column rolls. Worked out once per answer. (The XS shows only the winner of a
# finished fight, to have room for how it ended.)
_card = [None, (), None, False]      # the answer, the rows, the columns' places, True when a name rolls

def _card_name(s, c, f_, room):
    """(text, colour, its own bitmap when it has to roll)"""
    return (s, c, None if fits(s, f_, room) else _strip(s, c, f_))

def card_rows():
    if _card[0] is not data:
        xs = W < 128
        f_ = font_mini if xs else font_small
        full = W >= 192
        pre = []
        for f in data["f"]:
            a, b = f["a"], f["b"]
            if b.get("win"): a, b = b, a                   # the winner first
            if f["s"] == "post":
                r = f.get("res") or ""
                if (full or xs) and f.get("rt"): r += " " + f["rt"].split(" ")[0]
                ca, cb = (C_WIN, C_MUTED) if a.get("win") else (C_TEXT, C_TEXT)
            elif f["s"] == "in": r, ca, cb = "NOW", C_ORANGE, C_ORANGE
            else: r, ca, cb = (f.get("d", "") if full else ""), C_TEXT, C_TEXT
            pre.append((f, a, b, r, ca, cb))
        rw = 0
        for x in pre:
            if ink(x[3], f_) > rw: rw = ink(x[3], f_)
        xr = W - rw - 5 if rw else W                        # where the names' part ends
        xm = (W if xs else xr) // 2 + 1                     # where the second fighter's part begins
        g = (11, xm - 3, 0, xm, xm + 11, W if xs else xr)   # first name from..to, -, second flag, second name from..to
        out = []
        rolls = False
        for f, a, b, r, ca, cb in pre:
            if xs:
                if f["s"] == "post": row = (a["f"], _card_name(last_name(a["n"]), ca, f_, xr - 11), None, None, r, 11, xr)
                else: row = (a["f"], _card_name(last_name(a["n"]), ca, f_, g[1] - g[0]), b["f"], _card_name(last_name(b["n"]), cb, f_, g[5] - g[4]), "", 0, 0)
            else:
                na, nb = a["n"], b["n"]
                if not full or not fits(na, f_, g[1] - g[0]) or not fits(nb, f_, g[5] - g[4]): na, nb = last_name(na), last_name(nb)
                row = (a["f"], _card_name(na, ca, f_, g[1] - g[0]), b["f"], _card_name(nb, cb, f_, g[5] - g[4]), r, 0, 0)
            if row[1][2] or row[3] and row[3][2]: rolls = True
            out.append(row)
        _card[0] = data
        _card[1] = out
        _card[2] = g
        _card[3] = rolls
    return _card[1]

def _card_put(n, x0, x1, ty, now, f_, right=False):
    s, c, strip = n
    if strip is None:
        if right: put_right(s, x1, ty, c, f_)
        else: put(s, x0, ty, c, f_)
    else:
        o = name_pos(now, strip.width - (x1 - x0))[0]
        mxdraw.blit(scr, strip, x0, ty, None, x1=o, x2=o + x1 - x0)

def _card_flag(code, x, y):
    m = minis.get(code)
    if m: mxdraw.blit(scr, m, x, y + (7 - m.height) // 2, 0)

def draw_card(off):
    global shown, dirty
    now = time.monotonic()
    rollers.clear()
    hide_crests()
    scr.fill(0)
    rows = card_rows()
    g = _card[2]
    xs = W < 128
    f_ = font_mini if xs else font_small
    n = table_rows()
    y0 = 9 if TWO else max(0, (H - (n * TABLE_STEP - 2)) // 2)
    top = 8 if TWO else 0
    for i in range(max(0, off // TABLE_STEP - 1), len(rows)):
        y = y0 + i * TABLE_STEP - off
        if y >= H: break
        if y + SMALL_H <= top: continue
        fa, na, fb, nb, r, x0, x1 = rows[i]
        ty = y + 1 if xs else y - SMALL_TOP
        _card_flag(fa, 0, y)
        if nb is None: _card_put(na, x0, x1, ty, now, f_)  # the XS, a finished fight: flag, winner, how
        else:
            _card_put(na, g[0], g[1], ty, now, f_)
            _card_flag(fb, g[3], y)
            _card_put(nb, g[4], g[5], ty, now, f_)
        if r: put_right(r, W, ty, C_ORANGE if r == "NOW" else C_MUTED if xs else C_TEXT, f_)
    if TWO:
        mxdraw.rect(scr, 0, 0, W, 8, 0)
        put(_cut(event_name(W - 40), font_mini, W - 40), 1, 1, C_ORANGE, font_mini)
        put_right("CARD", W, 1, C_MUTED, font_mini)
    shown = ("table", off)
    dirty = True

def draw_note(text):
    global shown, dirty
    rollers.clear()
    hide_crests()
    scr.fill(0)
    put_mid(text, 0, W, (H - MINI_H) // 2, C_MUTED, font_mini)
    shown = ("note", text)
    dirty = True

def draw_view():
    """Draws the current screen. A match that is already showing only gets what changed."""
    global shown
    v = views[view_i]
    if v[0] == "match":
        m = v[1]
        L = match_layout(m)
        key = match_key(m, L)
        if shown == key: return
        if shown and shown[:2] == key[:2] and shown[4] == key[4] and shown[6:] == key[6:]:
            if shown[2:4] != key[2:4]: draw_score(m, L)      # same match, same stage, same places:
            draw_status(m, L)                               # the score and the minute
            shown = key
            return
        draw_match(m, L)
    elif v[0] == "table":
        off = table_pos(time.monotonic())[0]
        if shown != ("table", off): draw_table(off)
    elif v[0] == "fight":
        draw_fight(v, int((time.monotonic() - table_t0) / COL_TIME) % fight_turns(v[1], v[2]))
    elif v[0] == "gala":
        draw_gala(v)
    else:
        if shown != ("note", v[1]): draw_note(v[1])

def dwell():
    v = views[view_i]
    d = cfg.get("dwell", 8)
    if v[0] == "table" and table_far(): return 2 * TABLE_HOLD + table_time()      # its own pace
    if v[0] == "fight": d = max(d, fight_turns(v[1], v[2]) * COL_TIME)      # every column gets its turn
    if v[0] in ("match", "fight") and rollers:                       # long enough to read a long name to its end
        d = max(d, 2 * NAME_HOLD + name_run(name_far()))
    return d

def go(i):
    global view_i, view_at, table_t0, name_t0
    view_i = i % len(views)
    table_t0 = time.monotonic()
    if views[view_i][0] == "table": name_t0 = table_t0      # (the names of a fight card roll by this clock)
    draw_view()
    view_at = table_t0 + dwell()

# A double press on the button (system 1.061): the next screen. The system's call only notes
# it; the main loop changes the screen.
double_due = False
def double_hook():
    global double_due
    double_due = True

# -- THE APP'S PAGE --------------------------------------------------------------
@ampule.route("/", method="GET")
def page(request):
    return (200, {}, header("Sports", app=True) + html_body + footer())

@ampule.route("/exit", method="GET")
def leave(request):
    load_settings.app_running = False
    return (302, {"Location": "/"}, "")

@ampule.route("/settings", method="GET")
def get_settings(request):
    out = dict(cfg)
    out.pop("server", None)
    out["sports"] = SPORTS
    out["leagues"] = LEAGUES
    return (200, {}, json.dumps(out))

@ampule.route("/state", method="GET")
def get_state(request):
    """What the board shows: the matches of the last answer, for the page's list."""
    if data is None: return (200, {}, json.dumps({"err": error or "", "m": []}))
    ms = data.get("m", [])
    if "f" in data:                       # MMA: each fight as a line of the page's list
        ms = []
        for f in data["f"]:
            w, more, _ = fight_status(f, False)
            ms.append({"i": f["i"], "s": f["s"], "d": f.get("d", ""), "c": (w + " " + more).strip() if f["s"] != "pre" else "",
                       "h": {"i": "", "n": f["a"]["n"], "g": "W" if f["a"].get("win") else ""},
                       "a": {"i": "", "n": f["b"]["n"], "g": "W" if f["b"].get("win") else ""}})
    return (200, {}, json.dumps({"name": event_name(), "m": ms,
                                 "team": data.get("team"), "err": error,
                                 "age": int(time.monotonic() - data_at)}))

@ampule.route("/teams", method="GET")
def get_teams(request):
    if teams is None or teams_for != cfg["league"]: fetch_teams()
    return (200, {}, json.dumps(teams or []))

@ampule.route("/", method="POST")
def post(request):
    return (200, {}, apply(request.params))

def apply(p):
    """One or more changes as the page sends them (all values text). "ok" or what is wrong."""
    global data, fetch_at, teams, shown, view_at, flash, finish
    again = False
    if "sport" in p and "league" not in p:                # another sport: its first competition
        v = ampule.url_decoder(p["sport"])
        if v not in [x[0] for x in SPORTS]: return "Unknown sport"
        if v != cfg["sport"]: p = dict(p); p["league"] = leagues_of(v)[0][0]
    if "league" in p:
        v = ampule.url_decoder(p["league"])
        if v not in [l[1] for l in LEAGUES]: return "Unknown competition"
        if v != cfg["league"]:
            cfg["league"] = v
            cfg["sport"] = sport_of(v)
            cfg["team"] = ""
            teams = None
            crests.clear()                # team numbers are only the same within one sport
            crest_now[0] = crest_now[1] = None
            again = True
    if "team" in p:
        v = "".join([ch for ch in ampule.url_decoder(p["team"]) if ch.isalpha() or ch.isdigit()])[:12]
        if v != cfg["team"]:
            cfg["team"] = v
            again = True
    if "tz" in p:
        v = ampule.url_decoder(p["tz"])[:40]
        if v != cfg["tz"] and all(ch.isalpha() or ch.isdigit() or ch in "/_+-" for ch in v):
            cfg["tz"] = v
            if data is not None: fetch_at = time.monotonic() + 1     # the start times change
    for k in ("table", "others"):
        if k in p:
            v = 1 if p[k] in ("1", "true", "True") else 0
            if v != cfg[k]:
                cfg[k] = v
                if k == "table" and v and data is not None and "table" not in data: fetch_at = time.monotonic() + 1
    if "dwell" in p:
        try: v = int(p["dwell"])
        except ValueError: return "Not a number"
        if v not in DWELLS: return "Not one of the times"
        cfg["dwell"] = v
    if again:
        data = None                       # the old competition's matches are not shown any longer
        flash = finish = None
        goals.clear()
        fighting.clear()
        fetch_at = time.monotonic() + 0.5   # after this answer has gone to the page
    build_views()
    shown = None
    go(view_i)
    save_cfg()
    return "ok"

# The MatrixBOX phone app changes settings through the system (lib/app_settings.py), by the keys
# in settings.json. The teams to choose from are only known here, so they go along as options.
def _phone_values():
    out = dict(cfg)
    out.pop("server", None)
    out["table"] = bool(cfg["table"])
    out["others"] = bool(cfg["others"])
    out["card"] = out["table"]                            # MMA's name for the same switch
    if teams is None or teams_for != cfg["league"]: fetch_teams()
    out["_options"] = {"league": leagues_of(cfg["sport"]),
                       "team": [["", "All teams"]] + [[t[0], t[1]] for t in (teams or [])]}
    return out

def _phone_set(key, value):
    if key == "card": key = "table"
    if key not in ("sport", "league", "team", "table", "others", "dwell"): return "Not a setting of this app"
    if isinstance(value, bool): value = 1 if value else 0
    answer = apply({key: str(value)})
    return None if answer == "ok" else answer

try:
    import app_settings
    app_settings.hook = {"get": _phone_values, "set": _phone_set}
except ImportError: pass

# -- MAIN LOOP -------------------------------------------------------------------
build_views()
go(0)
display.refresh()
dirty = False
blink_at = 0
blink_on = True

while load_settings.app_running:
    ampule.listen(socket)
    if check_if_button_pressed() == 2:
        load_settings.app_running = False
        break
    now = time.monotonic()

    # A table on its way down is not held up: a fetch stops the board for a second, and that
    # would show as a jerk. The fetch waits for the table's end (some seconds).
    moving = False
    if finish:                                             # MMA: a knockout or submission just now
        if now - finish[1] < FINISH_TIME and not double_due and not asleep():
            draw_finish(finish[0], now - finish[1])
            moving = True
        else:                                              # then that fight and how it ended
            _fin[0] = _fin[1] = _fin[2] = _fin[3] = None
            k = [i for i in range(len(views)) if views[i][0] == "fight" and views[i][1]["i"] == finish[0]["i"]]
            finish = None
            double_due = False
            shown = None
            go(k[0] if k else view_i)
    elif views[view_i][0] == "table" and data is not None and not flash:
        off, moving = table_pos(now)
        if shown != ("table", off) or "f" in data and _card[3]: draw_table(off)      # (a card with rolling names: every time)
    elif rollers and views[view_i][0] == "match":
        moving = roll_names(now)                           # (a fetch waits for a name to stand still too)
    elif views[view_i][0] == "fight":                      # MMA: the next column of figures
        if int((now - table_t0) / COL_TIME) % fight_n != fight_i: draw_view()
        elif rollers: moving = roll_names(now)

    if moving:
        if double_due:
            double_due = False
            if len(views) > 1: go(view_i + 1)
    elif now >= fetch_at and not asleep():
        was = data is not None
        if fetch() or stale():
            if stale(): data = None                        # too old to show as the score
            build_views()
            if finish:                                     # the animation begins when its texts are ready
                _finish_texts(finish[0])
                finish[1] = time.monotonic()
            else: draw_view()
            if flash:                                      # a goal: show that match now
                for i in range(len(views)):
                    if views[i][0] == "match" and views[i][1]["i"] == flash[0]: go(i)
            if view_at == 0 or not was: view_at = now + dwell()
        elif data is None:
            build_views()
            draw_view()
        if not load_settings.app_running: break
        took = time.monotonic() - now                      # the table's and the names' clocks stood still meanwhile
        if views[view_i][0] == "table":
            table_t0 += took
            view_at += took
        elif rollers: name_t0 += took
    elif data is not None and (_wanted() or _want_minis()) and not asleep():
        before = time.monotonic()
        if fetch_crests(): draw_view()                     # a crest for the screen that is showing
        if views[view_i][0] == "table":
            took = time.monotonic() - before
            table_t0 += took
            view_at += took
        elif rollers: name_t0 += time.monotonic() - before
    elif double_due:
        double_due = False
        if len(views) > 1: go(view_i + 1)
    elif now >= view_at and not flash and (len(views) > 1 or views[0][0] == "table" and table_far()):
        go(view_i + 1)                                     # (a table alone starts again from its top)

    if flash:
        v = views[view_i]
        if now >= flash[2] or v[0] != "match" or v[1]["i"] != flash[0]:
            flash = None
            shown = None
            draw_view()
            view_at = now + dwell()
        elif now >= blink_at:
            blink_on = not blink_on
            blink_at = now + 0.4
            draw_score(v[1], match_layout(v[1]), flash[1], blink_on)

    if dirty:
        display.refresh()
        dirty = False
    time.sleep(0.01 if moving else 0.05)

save_cfg()
