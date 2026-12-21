#import microcontroller
from font_large import font_large
from font_small import font_small
from font_mini import font_mini
# Letters the fonts have no glyph for are drawn as their plain letter instead of "_": the font
# entry of the letter points at the plain letter's glyph (no new glyph, a few bytes each).
# First row: Romanian, Spanish, Catalan, Turkish (since 1.022). The rest, since 1.033, are the
# letters in stop names of the cities added in Dec 2026: Portuguese, Catalan, French, Latvian,
# Lithuanian, Estonian, Slovak, Icelandic, and the typographic quotes, dashes and dots.
# (The server already does this for destinations and messages; a station's own name comes
# from the settings, so it has to be done here.)
def _plain_letters():
    for letters, plain in (("\u021b\u0163", "t"), ("\u0219\u015f", "s"), ("\u0103", "a"), ("\u00ee", "i"), ("\u00f1", "n"), ("\u00e7", "c"),
                           ("\u021a\u0162", "T"), ("\u0218\u015e", "S"), ("\u0102", "A"), ("\u00ce", "I"), ("\u00d1", "N"), ("\u00c7", "C"),
                           ("\u00e0\u00e2\u00e3\u0101\u00aa", "a"), ("\u00c0\u00c2\u00c3\u0100", "A"), ("\u00e8\u00ea\u0113\u0117", "e"), ("\u00c8\u00ca\u0112", "E"), ("\u00ec\u00ef\u012b\u012f", "i"), ("\u00cc\u00cf\u012a\u012e", "I"), ("\u00f2\u00f5\u00ba\u00b0", "o"), ("\u00b9", "1"), ("\u00d2\u00d5", "O"), ("\u00f9\u00fb\u0173", "u"), ("\u00d9\u00db\u0172", "U"), ("\u0146", "n"), ("\u0145", "N"), ("\u013c\u013e", "l"), ("\u013b\u013d", "L"), ("\u0137", "k"), ("\u0136", "K"), ("\u0123", "g"), ("\u0122", "G"), ("\u0155", "r"), ("\u0154", "R"), ("\u00f0", "d"), ("\u00d0", "D"), ("\u00fe", "t"), ("\u00de", "T"), ("\u00ff", "y"), ("\u00c6", "A"), ("\u0152", "O"), ("\u0153", "o"), ("\u00b7", "."), ("\u2018\u2019\u00b4\u201c\u201d\u201e", "'"), ("\u2013\u2014", "-"), ("\u00a0", " "), ("\"", "'"), (";", ","), ("\u0203\u01ce", "a"), ("\u014d", "o"), ("\u014c", "O")):
        for font in (font_large, font_small, font_mini):
            base = plain if plain in font else plain.lower()       # (the mini font has no capitals)
            if base not in font: continue
            for ch in letters:
                if ch not in font: font[ch] = font[base]
try: _plain_letters()
except Exception as e: print("Plain letters not added:", e)
del _plain_letters
# Cyrillic (Bulgarian) letters are the shared font /fonts/font_cyrillic.py, not part of this app.
# They are added to the three fonts only when a station is in Bulgaria (see load_cyrillic).
CYRILLIC_URL = "https://raw.githubusercontent.com/MatrixBOX-dev/matrixbox-fonts/main/font_cyrillic.py"
_cyrillic_added = False
def load_cyrillic():
    """Adds the Cyrillic letters to font_large, font_small and font_mini, once. The first time, the
    shared font is downloaded into /fonts; after that it is read from the board. Without a connection
    nothing is added, and it is tried again the next time this is called."""
    global _cyrillic_added
    import sys
    if _cyrillic_added: return True
    sys.modules.pop("font_cyrillic", None)   # a cached copy (its dicts already moved) is not reused
    try:
        import font_cyrillic
    except Exception:   # missing, or broken (then it is downloaded again below)
        try:
            import gc
            from __main__ import requests
            r = requests.get(CYRILLIC_URL, timeout=20)
            try:
                if r.status_code != 200: raise OSError("http " + str(r.status_code))
                text = r.text
            finally:
                r.close()
            # a board may not have /fonts yet. os.stat is checked first: a real mkdir blanks the display
            import os
            try: os.stat("/fonts")
            except OSError: os.mkdir("/fonts")
            with open("/fonts/font_cyrillic.py", "w") as f: f.write(text)
            del text
            gc.collect()
            import font_cyrillic
        except Exception as e:
            print("Cyrillic letters not loaded:", e)
            return False
    font_large.update(font_cyrillic.large); font_small.update(font_cyrillic.small); font_mini.update(font_cyrillic.mini)
    # The letters now belong to the font dicts. The module is dropped from the cache, so when the app
    # starts again it is read afresh (a cached module with its dicts removed fails here).
    sys.modules.pop("font_cyrillic", None)
    _cyrillic_added = True
    return True
# Japanese letters (Tokyo rail names) are not stored on the board. For a station in Japan, the renderer
# asks the glyph helper (GLYPH_URL) for the Japanese characters that font_large has no glyph for. The
# reply is read and added to font_large (12 px, padded to its height). Nothing is written to /fonts.
GLYPH_URL = "http://data.t-skylt.se:8100/glyphs"
_ja_added = False
_glyph_asked = {}     # (character, size) -> time.monotonic() of its last request (a failed one is retried after 10 min)
def _is_japanese(ch):
    # the same ranges the helper accepts (glyphs/code.py in departures-server)
    cp = ord(ch)
    return 0x3000 <= cp <= 0x303f or 0x3040 <= cp <= 0x30ff or 0x3400 <= cp <= 0x9fff or 0xff00 <= cp <= 0xffef or cp == 0xb7
def _parse_glyphs(text):
    """The glyphs in a helper reply, lines like  '\\u516d':[12,0,64,...]  as {char: [width, rows...]}."""
    out = {}
    for line in text.split("\n"):
        if not line.startswith("'\\u"): continue
        cp = int(line[3:line.index("'", 3)], 16)
        out[chr(cp)] = [int(v) for v in line[line.index("[") + 1 : line.rindex("]")].split(",")]
    return out
def fetch_missing(text):
    """Asks the glyph helper for the Japanese characters in text that a font has no glyph for, and adds them:
    to font_large (12 px) and font_small (8 px). The helper answers in one size; a reply is merged only into
    the font of the same height. A character is asked for once per font; a failed one is tried again after
    10 minutes. Only once a station in Japan has been set up (load_japanese)."""
    if not _ja_added or not text: return
    import time
    for font, size in ((font_large, 12), (font_small, 8)):
        missing = []
        for ch in str(text):
            if ch in missing or not _is_japanese(ch) or ch in font: continue
            when = _glyph_asked.get((ch, size))
            if when is not None and time.monotonic() - when < 600: continue
            missing.append(ch)
        if not missing: continue
        chars = missing[:32]
        now = time.monotonic()
        for ch in chars: _glyph_asked[(ch, size)] = now
        try:
            from __main__ import requests
            query = "".join("%%%02X" % b for ch in chars for b in ch.encode("utf-8"))
            r = requests.get(GLYPH_URL + "?chars=" + query + "&size=%d" % size, timeout=10)
            try:
                if r.status_code != 200: raise OSError("http " + str(r.status_code))
                reply = r.text
            finally:
                r.close()
            h = int(reply.split('"fontheight":')[1].split(",")[0])
            if h != size:
                print("Japanese glyphs: helper answered %d px, wanted %d" % (h, size))
                continue
            got = _parse_glyphs(reply)
            del reply
            got["fontheight"] = h
            _add_glyphs(got, font)
            for ch in chars:
                if ch in font: _glyph_asked.pop((ch, size), None)
        except Exception as ex:
            print("Japanese glyphs not fetched:", ex)
def _add_glyphs(src, dst):
    """Copies glyphs into a font dict, padded to the dict's height. src: {char: [width, rows...]}, or a shared font."""
    height = dst["fontheight"]
    for ch, glyph in src.items():
        if ch == "fontheight": continue
        rows = list(glyph[1:])[:height]
        rows += [0] * (height - len(rows))
        dst[ch] = [glyph[0]] + rows
def load_japanese():
    """Called when a station is in Japan: from now on the renderer asks the glyph helper for Japanese letters."""
    global _ja_added
    _ja_added = True
    return True

# Vehicle icons for the list (setting "list_icons"), one set per list font. Each picture is as
# high as a capital letter of its font ('#' lit). It becomes a glyph of that font, keyed by a
# private-use character (LIST_ICONS): an empty column, the picture centred in w columns, and an
# empty column (the line ID that follows starts with one of its own).
LIST_ICONS = {"TRAIN": "\ue000", "METRO": "\ue001", "TRAM": "\ue002", "BUS": "\ue003", "SHIP": "\ue004"}
_LIST_ICON_ART = (
    # One width per font, the same for every icon: mini 5, small 9, large 9 px.
    (font_mini, 6, 5, {      # mini: 5 px high
        "TRAIN": [".###.", "#...#", "#####", ".###.", "#.#.#"],
        "METRO": [".###.", "#...#", "#####", "#.#.#", ".#.#."],
        "TRAM":  ["..#..", ".###.", "#...#", "#####", ".#.#."],
        "BUS":   ["#####", "#...#", "#####", "#.#.#", "#...#"],
        "SHIP":  ["..##.", "..##.", "#####", "#####", ".###."]}),
    (font_small, 8, 9, {     # small: 7 px high
        "TRAIN": ["..#####..", ".#.....#.", ".#.....#.", ".#######.", ".#.###.#.", "..#####..", "#.#.#.#.#"],
        "METRO": ["..#####..", ".#######.", ".##...##.", ".##...##.", ".#######.", ".#.###.#.", "..#...#.."],
        "TRAM":  ["...###...", "....#....", "..#####..", ".#.....#.", ".#.....#.", ".#.###.#.", "..#####.."],
        "BUS":   [".#######.", ".#.....#.", ".#.....#.", ".#######.", ".#.###.#.", ".#######.", ".##...##."],
        "SHIP":  ["....#....", "...###...", ".#######.", ".#.#.#.#.", "#########", ".#######.", "..#####.."]}),
    (font_large, 14, 9, {    # large: 10 px high, 2 px strokes (the bus 1 px)
        "TRAIN": [".#######.", "#########", "##.....##", "##.....##", "#########", "#########", "##.###.##", ".#######.", ".........", "#.#.#.#.#"],
        "METRO": ["..#####..", ".#######.", "##.....##", "##.....##", "##.....##", "#########", "##.###.##", "#########", ".##...##.", "##.....##"],
        "TRAM":  ["#########", "...#.#...", "....#....", ".#######.", "##.....##", "##.....##", "#########", "##.###.##", "#########", ".##...##."],
        "BUS":   ["#########", "#.......#", "#.......#", "#.......#", "#########", "#########", "#.#####.#", "#########", ".##...##.", ".##...##."],
        "SHIP":  ["....#....", "...###...", "...###...", ".#######.", ".#.#.#.#.", ".#######.", "#########", ".#######.", "..#####..", "...###..."]}),
)
def _make_list_icons():
    for font, rows, w, art in _LIST_ICON_ART:
        for mode, pic in art.items():
            pad = (w - len(pic[0])) // 2
            g = [w + 2]
            for r in range(rows):
                line = "." * pad + (pic[r] if r < len(pic) else "")
                line = line + "." * (w - len(line))
                g.append(int(line.replace(".", "0").replace("#", "1") + "00", 2))
            font[LIST_ICONS[mode]] = g
try: _make_list_icons()
except Exception as e: print("List icons not made:", e)
del _LIST_ICON_ART, _make_list_icons
# Crowding icons for the list (setting "crowd_icons"): three small figures before the time, one,
# two or three of them lit (few, some, many people on board), the others stay dark. One glyph
# per level in each list font (CROWD_ICONS, keyed by the level as the data server sends it), and
# an empty glyph of the same width (CROWD_PAD) that keeps the place free in the time text.
# The glyphs hold their colours themselves (a row is a text of palette numbers), so they are
# made again when the colour setting changes: make_crowd_icons(lit, dim).
CROWD_ICONS = {"1": "\ue011", "2": "\ue012", "3": "\ue013"}
CROWD_PAD = "\ue010"
CROWD_NONE = "\ue014"       # a departure without a level: no figures (an empty place)
def make_crowd_icons(lit_color, dim_color):
    _mini = ("#", ".", "#", "#", "#")
    _small = (".#.", ".#.", "###", ".#.", ".#.", "#.#", "#.#")
    # font, rows of a glyph, empty rows above the figure, the figure
    for font, rows, top, fig in ((font_mini, 6, 0, _mini), (font_small, 8, 0, _small), (font_large, 14, 3, _small)):
        fw = len(fig[0])
        w = fw * 3 + 2                      # three figures with one empty column between them
        for lit in range(4):
            g = [w + 2]
            for r in range(rows):
                line = ""
                if top <= r < top + len(fig):
                    for k in range(3):
                        line += fig[r - top].replace("#", str(lit_color if k < lit else dim_color)) + ("." if k < 2 else "")
                else: line = "." * w
                g.append("0" + line.replace(".", "0") + "0")     # an empty column on each side
            font[CROWD_ICONS[str(lit)] if lit else CROWD_NONE] = g
        font[CROWD_PAD] = [w + 2] + ["0" * (w + 2)] * rows
# Platform signs for the list (setting "platform", Small font only): a small lit box before the
# time with the platform or stop position in dark mini-font letters, one lit pixel round them.
# 7 pixels high, as high as a capital letter of the small font. The sign of one platform text
# is a glyph of the small font that holds its colours itself (as the crowding icons do); the
# list makes it when a platform first shows (functions._plat_char).
PLAT_MAX = 4                # letters of a platform that fit on a sign
# Letters the sign draws differently from the mini font: every letter is 4 columns wide (an
# empty column and 3), so the font's narrow i is drawn as a capital I with head and foot serifs.
_PLAT_GLYPHS = {"i": [4, 0b1110, 0b0100, 0b0100, 0b0100, 0b1110, 0]}
def _plat_glyph(ch):
    if ch in _PLAT_GLYPHS: return _PLAT_GLYPHS[ch]
    return font_mini[ch] if ch in font_mini else font_mini["_"]
def plat_text(value):
    t = str(value or "").strip()
    # Platform and sector range (DB: "13D-F", "6A-C"): the sign shows only the platform number
    if len(t) >= 4 and t[-2] == "-" and t[-1].isalpha() and t[-3].isalpha() and t[:-3].strip().isdigit():
        t = t[:-3].strip()
    return t[:PLAT_MAX].strip()
def plat_width(text):
    # mini-font letters (each starts with an empty column) and one more lit column after them
    w = 1
    for ch in text.lower():
        g = _plat_glyph(ch)
        w += g[0] if isinstance(g[1], int) else len(g[1])
    return w
def make_plat_sign(text, color):
    w = plat_width(text)
    rows = font_small["fontheight"]
    cells = [[1] * w for _ in range(7)]          # 1: lit, 0: dark (a letter)
    x = 0
    for ch in text.lower():
        g = _plat_glyph(ch)
        num = isinstance(g[1], int)
        gw = g[0] if num else len(g[1])
        for r in range(1, 7):                    # the letters start on the second row of the box
            if r >= len(g): break
            for c in range(gw):
                if (((g[r] >> (gw - c)) & 1) if num else (g[r][c] != "0")): cells[r][x + c] = 0
        x += gw
    lit = str(color)
    glyph = [w]
    for r in range(rows):
        glyph.append("".join((lit if v else "0") for v in cells[r]) if r < 7 else "0" * w)
    return glyph
station_names_dict = {
          'Hässelby strand': 'Hässelby str.', 
          'Skärmarbrink': 'Skärmarbr.',
          'Sankt Eriksplan': 'St. Eriksplan',
          'Hammarbyhöjden': 'Hammarbyh.',
          'Danderyds sjukhus': 'Danderyds sjh',
          'Fridhemsplan': 'Fridhemspl.',
          'Solna centrum': 'Solna C',
          'Enskede gård': 'Enskede grd',
          'Västra skogen': 'Väst. skogen',
          'Rådmansgatan': 'Rådmansg.',
          'Midsommarkransen': 'Midsommarkr.',
          'Sundbyberg centrum': 'Sundbyberg C',
          'Medborgarplatsen': 'Medborgarpl.',
          'Hägerstensåsen': 'Hägerstens:en',
          'Östermalmstorg': 'Östermalmst.',
          'Mörby centrum': 'Mörby centr.',
          'Tekniska högskolan': 'Tekn. Högsk.',
          'Kungsträdgården': 'Kungsträdg.',
          'Skogskyrkogården': 'Skogskyrkog.',
          'Stockholms östra': 'Stockholm Ö',
          'Stockholm C': 'Stockholm C',
          'Farsta strand': 'Farsta str.'}


replace_list_destinations = [
            (" central", " C"),
            (" centraal", " C"),
            (" centrum", " C"),
            (" Central", " C"),
            (" Centraal", " C"),
            (" hauptbahnhof", " Hbf"),
            (" Hauptbahnhof", " Hbf"),
            
            (" Centrum", " C"),
            ("Kyrka", "K:a"),
            (" kyrka", " k:a"),
            (" Station", " Stn."),
            (" station", " stn."),
            (" sjukhuset", " sjh."),
            (" sjukhus", " sjh."),
            (" strand", " str."),
            (" flygplats", " fpl."),
            (" institutet", " inst."),
            ("hamnen", "h."),
            ("Norra", "N:a"),
            ("norra", "n:a"),
            ("Södra", "S:a"),
            ("södra", "s:a"),
            ("Östra", "Ö:a"),
            ("östra", "ö:a"),
            ("Västra", "V:a"),
            ("västra", "v:a"),
            ("ängen ", "äng. "),
            (" via ", " v "),
            ("torp ", "t. "),
            ("berget", "berg. "),
            ("linjen", "l. "),
            ("SkåneExpressen", "S-Exp."),
            ("Gustavsberg Lugnet", "Gustavsb. Lugn."),
            ]

# Text from the settings page arrives with "%XX" for each byte of a character (UTF-8): url_decode
# turns it back. A "%" that is not part of a whole, valid character stays as it is, and "+" is left
# alone (the callers that need it replace it themselves). Until 1.025 this was a table of 223
# fixed codes: characters it lacked stayed coded, and "%25" (a typed "%") was decoded twice.
_HEX = "0123456789abcdefABCDEF"

def _pct(s, i):
    if i + 2 < len(s) and s[i] == "%" and s[i + 1] in _HEX and s[i + 2] in _HEX:
        return int(s[i + 1:i + 3], 16)
    return None

def url_decode(s):
    if "%" not in s: return s
    out = []
    i = 0
    n = len(s)
    while i < n:
        b = _pct(s, i)
        if b is None:
            out.append(s[i]); i += 1; continue
        # how many bytes this character has (from its first byte)
        k = 1 if b < 0x80 else 2 if b >> 5 == 6 else 3 if b >> 4 == 14 else 4 if b >> 3 == 30 else 0
        raw = bytearray([b])
        j = i + 3
        while k and len(raw) < k:
            c = _pct(s, j)
            if c is None or c >> 6 != 2: break      # (the following bytes are all 10xxxxxx)
            raw.append(c); j += 3
        ch = None
        if k and len(raw) == k:
            try: ch = bytes(raw).decode("utf-8")
            except Exception: ch = None
        if ch is None:
            out.append(s[i]); i += 1
        else:
            out.append(ch); i = j
    return "".join(out)



settingstoml = {"password": "PASSWORD",
            "mystation": "MYSTATION",
            "mini":"0",
            "msg": "MSG",
            "brightness": "BRIGHTNESS",
            "listmode": "LISTMODE",
            "reset": "RESET",
            "maxdest": "MAXDEST",
            "scroll": "SCROLL", 
            "ssid": "SSID", 
            "offset": "OFFSET", 
            "server": "SERVER",
            "sleep": "SLEEP",
            "show_my_station":"SHOW_MY_STATION",
            "siteid":"SITEID",
            "METRO":"METRO",
            "SHIP":"SHIP",
            "BUS":"BUS",
            "TRAIN":"TRAIN",
            "TRAM":"TRAM",
            "direction": "DIRECTION",
            "show_msgs": "SHOW_MSGS",
            "buses_option":"BUSES_OPTION",
            "red":"RED",
            "green":"GREEN",
            "blue":"BLUE",
            "operator":"OPERATOR",
            "country":"COUNTRY",
            "listcolor":"LISTCOLOR",
            "language":"LANGUAGE",
            "color":"COLOR",
            }

# ── Settings that follow one pattern ─────────────────────────────────────────────────────────
# One line per setting: (what the page sends, kind, kind's data, what has to happen on the board
# after the change[, the key in settings when it is not the same]).
#   "flip"   a switch. The page sends its state as on=1 or on=0; a request without it (a page from
#            before 1.026) flips the setting. "flip_inv": the switch shows the opposite (Countdown
#            on = clock time off). Data "state": the value itself may be 0 or 1 too.
#   "int"    a whole number; data (lowest, highest, per station). Outside: nothing changes.
#   "choice" one of data[0]; anything else sets data[1] (None: nothing changes).
# After: "redraw" the screen again, "colours" colours and redraw, "ticker" traffic messages and
# redraw, "msgcolour" message colour and redraw, "listcolours" colours and, in the list, redraw,
# "listredraw" redraw in the list only, "" nothing.
COLOURS = ("white", "gray", "orange", "amber")
SETTINGS = (
    ("show_msgs", "flip", None, "ticker"),
    ("sleep", "flip", None, "redraw"),
    ("show_station", "flip", None, "redraw", "show_my_station"),
    ("multiple", "flip", None, "redraw"),
    ("merged_list", "flip", None, "redraw"),
    ("custom_scroll_show", "flip", None, "redraw"),
    ("dsa_summer_time", "flip", None, "redraw"),
    ("vbz_color", "flip", None, "redraw"),
    ("ubahn_countdown_style", "flip", None, "redraw"),
    ("platform", "flip", None, "redraw"),
    ("crowd_icons", "flip", None, "redraw"),
    ("list_icons", "flip", None, "redraw"),
    ("clocktime", "flip_inv", None, "redraw"),
    ("listcolor_time", "flip", None, "redraw"),
    ("listcolor", "flip", None, "colours"),
    ("show_line_id", "flip", None, "redraw"),
    ("romaji", "flip", None, "redraw"),
    ("show_clock_row", "flip", None, "redraw"),
    ("dest_scroll", "flip", "state", "redraw"),
    ("scroll_live", "flip", None, ""),
    ("invert", "flip", None, "colours"),
    ("rt_indicator", "flip", None, "listredraw"),
    ("maxdest", "int", (None, None, False), "redraw"),
    ("direction", "int", (None, None, True), "redraw"),
    ("brightness", "int", (None, None, False), "listcolours"),
    ("color", "int", (None, None, False), "listcolours"),
    ("scroll", "int", (None, None, False), ""),
    ("line_length", "int", (0, 8, False), "redraw"),
    ("dlr_scroll_delay", "int", (1, 300, False), "redraw"),
    ("dsa_api_provider", "choice", ((1, 2, 3, 4), None), "redraw"),
    ("dsa_layout", "choice", ((1, 2), None), "redraw"),
    ("dest_color", "choice", (COLOURS, "orange"), "colours"),
    ("icon_color", "choice", (COLOURS, "gray"), "redraw"),
    ("crowd_color", "choice", (COLOURS, "orange"), "redraw"),
    ("platform_color", "choice", (COLOURS, "orange"), "redraw"),
    ("msgs_color", "choice", (COLOURS, "white"), "msgcolour"),
    ("line_align", "choice", (("left", "right"), "left"), "redraw"),
    ("time_align", "choice", (("left", "right"), "right"), "redraw"),
    ("clock_row_align", "choice", (("left", "center", "right"), "center"), "redraw"),
    ("clock_row_color", "choice", (COLOURS, "white"), "redraw"),
)
SETTINGS_BY_KEY = {}
for _e in SETTINGS: SETTINGS_BY_KEY[_e[0]] = _e

settingstxt = {"password": "none",
            "mystation": "",
            
            "brightness": 0,
            "listmode": 0,
            "rotation":0,
            
            "maxdest": 8,
            "scroll": 0, 
            "ssid": "my_ssid", 
            "offset": 0, 
            "mini":0,
            "large_list":0,
            "romaji": 0,          # Japan: station names and destinations in Latin letters (romaji)
            "show_line_id": 1,    # line ID in every list mode and the scroll view (was xs_line_id / multi_station_line_id)
            "line_align": "left",     # line IDs in the list: left (standard) or right aligned in their column
            "time_align": "right",    # times in the list: right (standard) or left aligned (all start in one column)
            "show_clock_row":0,
            "clock_row_align":"center",
            "clock_row_color":"white",
            "dest_scroll":1,
            "scroll_live":1,      # SL Scroll: times count down and the top row changes between fetches (was live_scroll, off)
            "dest_color": "orange",   # destination names in the list: white, gray or orange

            "dlr_scroll_delay": 15,
            "custom_scroll_show": 0,
            "custom_scroll_text": "",

            "dsa_api_provider": 1,
            "dsa_layout": 1,
            "dsa_summer_time": 0,

            "dk_api_key": "",

            "vbz_color": 1,

            "ubahn_countdown_style": 0,

            "clocktime": 0, 
            "list_icons": 0,    # vehicle icons in the list modes, not the scroll view (off as standard)
            "icon_color": "orange",   # their colour: white, gray, orange or amber (orange as standard)
            "crowd_icons": 0,   # crowding icons before the time in the list (off as standard)
            "crowd_color": "orange",   # their colour: white, gray, orange or amber (orange as standard)
            "platform": 0,      # platform sign before the time in the Small font list (off as standard)
            "platform_color": "orange",   # its colour: white, gray, orange or amber (orange as standard)

            "user": "", 
            "data_host": "", 
            "data_port": 90, 
            "power": 20,        # no longer used: it was never applied at start, see tx_power
            "tx_power": 20,     # WiFi TX power (7-20), applied when the app starts
            "show_lines": [],
            "strip_dest": [],
            "dest_abbrev": [],
            "rt_indicator": 0, 
            "line_length": 3, 
            "mins":" min",      # "" on the XS board, see varinit
            "msgs_color":"white",

            "sleep": 0,
            "button_mode": 0,
            "show_my_station":0,
            "siteid":"00",
            "METRO":1,          # a new board lists every kind of traffic (these are copied to
            "SHIP":1,           # stop 1 at the first start, see varinit): before 1.038 only the
            "BUS":1,            # metro was ticked, and a city without one showed no departures
            "TRAIN":1,
            "TRAM":1,
            "direction": 0,
            "show_msgs": 0,
            "buses_option":0,
            "red":1,
            "green":1,
            "blue":1,
            "operator":"",
            "country":"se",
            "listcolor":0,        # line ID colour: orange (the text colour) as standard
            "listcolor_time":0,   # minutes colour: orange as standard
            "language":"en",
            "version":"2.99",
            "color":0,
            "long":0,
            "invert":0,
            "multiple":0,
            "merged_list":0,
            "timer": {"Monday":"", "Tuesday":"", "Wednesday":"", "Thursday":"", "Friday":"", "Saturday":"", "Sunday":""},
            "stations":{"1":{"mystation":"",
                             "siteid":"",
                             "METRO":1,
                             "SHIP":1,
                             "BUS":1,
                             "TRAIN":1,
                             "TRAM":1,
                             "direction": 0,
                            "show_msgs": 0,
                            "buses_option":0,
                            "red":1,
                            "green":1,
                            "blue":1,
                            "operator":"sl",
                            "country":"se",
                            "offset": 0, 
                            "active":True
                             },
                        "2":{"mystation":"T-Centralen",
                             "siteid":"9001",
                             "METRO":1,
                             "SHIP":1,
                             "BUS":1,
                             "TRAIN":1,
                             "TRAM":1,
                             "direction": 0,
                            "show_msgs": 0,
                            "buses_option":0,
                            "red":1,
                            "green":1,
                            "blue":1,
                            "operator":"sl",
                            "country":"se",
                            "offset": 0, 
                            "active":True},
                        "3":{"mystation":"0",
                             "siteid":"00",
                             "METRO":1,
                             "SHIP":1,
                             "BUS":1,
                             "TRAIN":1,
                             "TRAM":1,
                             "direction": 0,
                            "show_msgs": 0,
                            "buses_option":0,
                            "red":1,
                            "green":1,
                            "blue":1,
                            "operator":"sl",
                            "country":"se",
                            "offset": 0, 
                            "active":True}
               

            }
            }


weekday = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
month = {"Jan":1, "Feb":2, "Mar":3, "Apr":4, "May":5, "Jun":6, "Jul":7, "Aug":8, "Sep":9, "Oct":10, "Nov":11, "Dec":12}


language = {
            "en":{"settings":{
                              "font_mini":"List font",
                              "not_connected":"Not connected",
                              "title":"Settings",
                              "network":"Your WIFI",
                              "password":"Your password",
                              "station_display":"Station &amp; traffic types", "appearance":"Display &amp; appearance",
                              "_search":"Search",
                              "no_departures":"Number of departures",
                              "subway":"Subway",
                              "buses":"Buses",
                              "trains":"Trains",
                              "trams":"Trams",
                              "ships":"Ships",
                              "traffic_types":"Traffic types",
                              "hide_departures":"Hide within",
                              "direction":"Direction",
                              "brightness":"Brightness",
                              "scroll":"Scroll speed",
                              "list":"Show departures as a list",
                              "list_mode":"List",
                              "scroll_mode":"SL Scroll (Stockholm)",
                              "mode_label":"Display style",
                              "t_info":"Show traffic disruption messages",
                              "turn_off":"Turn off display when no departures",
                              "button_mode":"Button switches view instead of power",
                              "switch_mode":"Switch mode",
                              "turn_off_short":"Turn off",
                              "button_behavior_label":"Button behavior",
                              "show_station":"Periodically show station name",
                              "multiple":"Multiple stations",
                              "save":"Save",
                              "return":"Return",
                              "advanced":"Advanced",
                              "color":"Color",
                              "developer":"Developer",
                              "rotation":"Rotate display 90&deg;",
                              "width":"Display width",
                              "country":"Country",
                              "tone":"Text tone",
                              "orange":"Orange",
                              "yellow":"Yellow",
                              "white":"White",
                              "not_required":"not required",
                              "clear":"Clear",
                              "connect":"Connect",
                              "info":"Welcome to settings",
                              "low":"Slow",
                              "max":"Max",
                              "no_data":"No data available",
                              "select_operator":"Select operator",
                              "invert":"Invert colors",
                              "operator":"OPERATOR",
                              "clocktime":"Show departure time instead of countdown",
                              "countdown":"Countdown",
                              "clock_time":"Clock time",
                              "time_label":"Time",
                              "rt_indicator":"Timetable indicator",
                              "power":"WiFi TX power (7-20)",
                              "show_lines":"Show only these lines",
                              "line_length":"Line ID length (0-8)",
                              "mins_label":"Minutes abbreviation",

                              "monday":"Monday",
                              "tuesday":"Tuesday",
                              "wednesday":"Wednesday",
                              "thursday":"Thursday",
                              "friday":"Friday",
                              "saturday":"Saturday",
                              "sunday":"Sunday",

                              "user":"E-mail",
                              "timer_title":"Display on/off schedule",

                              },
                              
                      
                      "display":{"your_settings":"Your settings:        ",
                                 "no_more_departures":"No departures",
                                 "check_connection":"Check your connection",
                                 "north_south":"Both directions",
                                 "north":"Direction 1",
                                 "south":"Direction 2",
                                 "_north_south":"Both directions",
                                 "_north":"Direction 1",
                                 "_south":"Direction 2",
                                 "new_version_available":"New version available: ",
                                 "sign":"Departures",
                                 "departures":" departures ",
                                 "hiding":"Hiding depts. within ",
                                 


                                 "settings":"Settings: ",
                                 "save":" ",
                                 "select_network":"Select network: ",

                                 "reboot":"Rebooting...",
                                 "updating":"Updating: ",
                                 "updating_file":"^ Updating file: ",
                                 "no_update":"No update available",
                                 "new_version":"New version: ",
                                 "try_again":"Try again - ",
                                 "checking_update":"Checking for updates...",


                                 "saving":"Saving...",
                                 "search_station":"Search station", "no_connection":"No connection", "data_error":"Data error",
                                 "wifi_step1":"1. Connect to WiFi", "wifi_step2":"2. Browse to",
                                 "searching":"Searching...",
                                 "no_update": "No update available",
                                 "dont_turn_off":"^ Do not turn off",
                                 "error":"Error",
                                 "connecting":"Connecting to:",

                                 "select_station":"Select station: "

                                 }}}
