from __main__ import *
import sys, time, gc
import load_screen
from check_button import check_if_button_pressed
from load_screen import *
try: import bitmaptools
except: bitmaptools = None


FONTS_URL = "https://raw.githubusercontent.com/MatrixBOX-dev/matrixbox-fonts/main/"
def _load_font(name):
 mod = "font_" + name
 try:
  __import__(mod)
 except Exception:
  try:
   import os, gc
   from __main__ import requests
   r = requests.get(FONTS_URL + mod + ".py", timeout=20)
   try:
    if r.status_code != 200: raise OSError("http " + str(r.status_code))
    text = r.text
   finally:
    r.close()

   try: os.stat("/fonts")
   except OSError: os.mkdir("/fonts")
   with open("/fonts/" + mod + ".py", "w") as f: f.write(text)
   del text
   gc.collect()
   __import__(mod)
  except Exception as e:
   print("font", name, "not loaded:", e)
   return None
 return getattr(sys.modules[mod], mod)
font_compact = _load_font("compact") or font_small
font_bold = _load_font("bold") or font_small
_MISSING_FONTS = [n for n, f in (("compact", font_compact), ("bold", font_bold)) if f is font_small]
try: from supervisor import ticks_ms
except: ticks_ms = lambda: int(time.monotonic() * 1000) & 0x1FFFFFFF

def ticks_diff(a, b):

 return ((a - b + 0x10000000) & 0x1FFFFFFF) - 0x10000000









microcontroller.cpu.frequency = 160000000



DISP_W = display.width
DISP_H = display.height
CFG_FILE = "newssettings.txt"
MODES = ("feed", "ticker")




SOURCES = {
"svt": ("SVT", "SVT Nyheter", "Sweden", "rss", "https://www.svt.se/nyheter/rss.xml"),
"ekot": ("SR", "Sveriges Radio Ekot", "Sweden", "rss", "https://api.sr.se/api/rss/program/83"),
"dn": ("DN", "Dagens Nyheter", "Sweden", "rss", "https://www.dn.se/rss/"),
"svd": ("SVD", "Svenska Dagbladet", "Sweden", "rss", "https://www.svd.se/feed/articles.rss"),
"ab": ("AB", "Aftonbladet", "Sweden", "rss", "https://rss.aftonbladet.se/rss2/small/pages/sections/senastenytt/"),
"exp": ("EXP", "Expressen", "Sweden", "rss", "https://www.expressen.se/rss/nyheter"),
"bbc": ("BBC", "BBC News World", "World", "rss", "https://feeds.bbci.co.uk/news/world/rss.xml"),
"aj": ("AJ", "Al Jazeera", "World", "rss", "https://www.aljazeera.com/xml/rss/all.xml"),
"gu": ("GU", "The Guardian World", "World", "rss", "https://www.theguardian.com/world/rss"),
"nyt": ("NYT", "New York Times World", "World", "rss", "https://rss.nytimes.com/services/xml/rss/nyt/World.xml"),
"npr": ("NPR", "NPR News", "World", "rss", "https://feeds.npr.org/1001/rss.xml"),
"sky": ("SKY", "Sky News World", "World", "rss", "https://feeds.skynews.com/feeds/rss/world.xml"),
"wsj": ("WSJ", "Wall Street Journal World", "World", "rss", "https://feeds.a.dj.com/rss/RSSWorldNews.xml"),
"ts": ("TS", "Tagesschau", "World", "rss", "https://www.tagesschau.de/xml/rss2/"),
"euro": ("EURO", "Euronews", "Europe", "rss", "https://www.euronews.com/rss"),
"f24": ("F24", "France 24", "Europe", "rss", "https://www.france24.com/en/rss"),
"dw": ("DW", "Deutsche Welle", "Europe", "rss", "https://rss.dw.com/rdf/rss-en-all"),
"pol": ("POL", "Politico Europe", "Europe", "rss", "https://www.politico.eu/feed/"),
"gue": ("GU", "The Guardian Europe", "Europe", "rss", "https://www.theguardian.com/world/europe-news/rss"),
"lm": ("LM", "Le Monde (FR)", "Europe", "rss", "https://www.lemonde.fr/rss/une.xml"),
"spi": ("SPI", "Der Spiegel (DE)", "Europe", "rss", "https://www.spiegel.de/schlagzeilen/index.rss"),
"pais": ("PAIS", "El País (ES)", "Europe", "rss", "https://feeds.elpais.com/mrss-s/pages/ep/site/elpais.com/portada"),
"cds": ("CDS", "Corriere della Sera (IT)", "Europe", "rss", "https://xml2.corriereobjects.it/rss/homepage.xml"),
"nos": ("NOS", "NOS Nieuws (NL)", "Europe", "rss", "https://feeds.nos.nl/nosnieuwsalgemeen"),
"nrk": ("NRK", "NRK (NO)", "Europe", "rss", "https://www.nrk.no/toppsaker.rss"),
"dr": ("DR", "DR Nyheder (DK)", "Europe", "rss", "https://www.dr.dk/nyheder/service/feeds/senestenyt"),
"yle": ("YLE", "Yle Uutiset (FI)", "Europe", "rss", "https://yle.fi/rss/uutiset/paauutiset"),
"hn": ("HN", "Hacker News", "Tech", "hn", "https://hn.algolia.com/api/v1/search?tags=front_page"),
}
SOURCE_ORDER = ("svt", "ekot", "dn", "svd", "ab", "exp",
"euro", "f24", "dw", "pol", "gue", "lm", "spi", "pais", "cds", "nos", "nrk", "dr", "yle",
"bbc", "aj", "gu", "nyt", "npr", "sky", "wsj", "ts", "hn")
MAX_CUSTOM = 3


try:
 with open(CFG_FILE) as f:
  cfg = json.loads(f.read())
except:
 cfg = {}
cfg.setdefault("sources", ["svt", "ekot", "svd", "ab", "bbc"])
cfg.setdefault("custom", [])
cfg.setdefault("mode", "feed")
if "font" in cfg:
 cfg.setdefault("hl_font", cfg["font"]); cfg.setdefault("body_font", cfg.pop("font"))
cfg.setdefault("hl_font", "bold")
cfg.setdefault("body_font", "compact")

cfg.pop("clock", None)
cfg.pop("wx", None); cfg.pop("wx_place", None); cfg.pop("txt_color", None)
cfg.setdefault("age", 1)
if "color" in cfg:
 cfg.setdefault("hl_color", cfg.pop("color"))
cfg.setdefault("hl_color", "yellow")
cfg.setdefault("src_color", "white")
cfg.setdefault("bar_color", "darkred")
cfg.setdefault("body_color", "grey")
cfg.setdefault("summary", 2)
cfg.setdefault("speed", 5)
cfg.setdefault("brightness", 1)
if "pause" in cfg:
 cfg.setdefault("stop", 3 if cfg.pop("pause") else 0)
cfg.setdefault("stop", 3)
cfg.setdefault("per_source", 5)
cfg.setdefault("interval", 10)
cfg.setdefault("tz", 60)
if cfg["mode"] not in MODES: cfg["mode"] = "feed"
for _k in ("hl_font", "body_font"):
 if cfg[_k] not in ("small", "bold", "compact", "mini"): cfg[_k] = "small"

_saved = None
def save_cfg():


 global _saved
 text = json.dumps(cfg)
 if text == _saved: return
 try:
  with open(CFG_FILE, "w") as f: f.write(text)
  _saved = text
 except Exception as e: print("Could not save settings:", e)

with open("news.html") as f: html_body = f.read()

def _src(sid):

 if sid in SOURCES: return SOURCES[sid]
 if sid[:1] == "c":
  try:
   i = int(sid[1:])
   c = cfg["custom"][i]
   tag = c.get("tag") or c["name"][:4].upper()
   return (tag, c["name"], "Own", "rss", c["url"])
  except: pass
 return None

def enabled_sources():
 out = [s for s in SOURCE_ORDER if s in cfg["sources"]]
 for i in range(len(cfg["custom"])):
  out.append("c" + str(i))
 return out







C_BLACK, C_HL, C_SRC, C_BAR, C_AGE, C_DIM, C_BODY, C_ORANGE = 0, 1, 2, 3, 4, 5, 6, 7
T = 15
COLORS = {"orange": (250, 100, 0), "amber": (220, 140, 0), "yellow": (230, 190, 0), "green": (40, 220, 60),
"cyan": (0, 200, 220), "blue": (50, 110, 255), "red": (255, 30, 20), "pink": (255, 70, 160),
"white": (170, 170, 170), "grey": (80, 80, 80), "black": (0, 0, 0)}

BAR_COLORS = {"darkred": (120, 0, 0), "red": (220, 20, 10), "orange": (200, 70, 0), "darkblue": (0, 25, 120),
"blue": (30, 80, 220), "darkgreen": (0, 90, 20), "purple": (90, 0, 120), "grey": (50, 50, 50),
"white": (170, 170, 170), "none": (0, 0, 0)}
COLOR_KEYS = ("hl_color", "src_color", "body_color")

def _scale(rgb, k=1.0):
 b = min(5, max(1, int(cfg.get("brightness", 3)))) / 5 * k
 out = [int(v * b) for v in rgb]


 m = max(out)
 if 0 < m < 16: out = [v * 16 // m for v in out]
 return tuple(out)

def _rgb(key, dflt):
 return COLORS.get(cfg.get(key), COLORS[dflt])

def setup_palette():
 palette[C_BLACK] = (0, 0, 0)
 palette[C_HL] = _scale(_rgb("hl_color", "yellow"))
 palette[C_SRC] = _scale(_rgb("src_color", "yellow"))
 palette[C_BAR] = _scale(BAR_COLORS.get(cfg.get("bar_color"), BAR_COLORS["darkred"]))
 palette[C_AGE] = _scale(_rgb("src_color", "white"), 0.6)
 palette[C_BODY] = _scale(_rgb("body_color", "grey"))
 palette[C_DIM] = _scale((22, 22, 22))
 palette[C_ORANGE] = _scale(COLORS["orange"])
 palette[T] = (0, 0, 0)





_OVR_S = {
",": ["...", "...", "...", "...", "...", "..#", "..#", ".#."],
";": ["...", "...", "...", "..#", "...", "..#", "..#", ".#."],
"(": ["...#", "..#.", ".#..", ".#..", ".#..", "..#.", "...#", "...."],
")": [".#..", "..#.", "...#", "...#", "...#", "..#.", ".#..", "...."],
'"': [".#.#", ".#.#", "....", "....", "....", "....", "....", "...."],
"$": ["..#..", ".####", "#.#..", ".###.", "..#.#", "####.", "..#..", "....."],
}
_OVR_B = {
"(": ["...##", "..##.", ".##..", ".##..", ".##..", "..##.", "...##", "....."],
")": [".##..", "..##.", "...##", "...##", "...##", "..##.", ".##..", "....."],
",": ["....", "....", "....", "....", "....", "..##", "..##", ".##."],
";": ["....", "....", "..##", "..##", "....", "..##", "..##", ".##."],
'"': [".##.##", ".##.##", "......", "......", "......", "......", "......", "......"],
"$": ["...##..", "..#####", ".##....", "..####.", ".....##", ".#####.", "...##..", "......."],
}
_OVR_C = {
"(": ["...#", "..#.", "..#.", "..#.", "..#.", "...#", "...."],
")": [".#..", "..#.", "..#.", "..#.", "..#.", ".#..", "...."],
";": ["...", "..#", "...", "...", "..#", "..#", ".#."],
'"': [".#.#", ".#.#", "....", "....", "....", "....", "...."],
"$": ["...#.", "..###", ".##..", "..##.", "...##", ".###.", "...#."],
}
_OVR_M = {
'"': ["#.#.", "#.#.", "....", "....", "....", "...."],
"$": [".##.", "##..", ".#..", "..##", "##..", "...."],
}

_FOLD = {"ñ": "n", "Ñ": "N", "ç": "c", "Ç": "C", "à": "a", "À": "A", "ã": "a", "Ã": "A", "ì": "i", "î": "i",
"ï": "i", "ò": "o", "õ": "o", "ù": "u", "û": "u", "ê": "e", "È": "E", "Ê": "E", "ş": "s", "Ş": "S",
"ğ": "g", "ı": "i", "İ": "I", "ț": "t", "ș": "s", "ā": "a", "ē": "e", "ī": "i", "ō": "o", "ū": "u",
"[": "(", "]": ")", "{": "(", "}": ")", "<": "(", "=": "-", "@": "a", "|": "/", "~": "-", "\\": "/",
"ÿ": "y", "œ": "oe", "Œ": "OE", "Î": "I", "Ù": "U", "Û": "U", "Ì": "I", "Ò": "O",
"½": " 1/2", "¼": " 1/4", "¾": " 3/4", "×": "x", "€": "EUR", "£": "GBP", "¤": "", "°": "", "ʼ": "'", "´": "'", "`": "'", '"': "'"}

_REPL = {"’": "'", "‘": "'", "“": '"', "”": '"', "„": '"', "«": '"', "»": '"',
"–": "-", "—": "-", "…": "...", " ": " ", "′": "'", "″": '"', "​": "",
"‐": "-", "‑": "-", "•": "-", "·": "-", "✓": "-", "✔": "-", "►": "-", "▶": "-", "\t": " ", "\n": " ", "\r": " "}
_ENT = {"amp": "&", "lt": "<", "gt": ">", "quot": '"', "apos": "'", "nbsp": " ", "ndash": "-", "mdash": "-",
"hellip": "...", "rsquo": "'", "lsquo": "'", "ldquo": '"', "rdquo": '"', "laquo": '"', "raquo": '"'}

def _overrides(f):
 if f is font_small: return _OVR_S
 if f is font_mini: return _OVR_M
 if f is font_compact: return _OVR_C
 if f is font_bold: return _OVR_B
 return None

_GL = {}
GSTAT = [0, 0]

def glyph(f, ch, c):

 key = (id(f), ch, c)
 if key in _GL: return _GL[key]
 _t0 = ticks_ms()
 if len(_GL) > 1500: _GL.clear()
 ov = _overrides(f)
 rows = ov.get(ch) if ov else None
 fh = f_height(f)
 g = None
 if rows:
  gw = len(rows[0])
  g = displayio.Bitmap(gw, fh, 16)
  g.fill(T)
  for y in range(len(rows)):
   r = rows[y]
   for x in range(gw):
    if r[x] == "#": g[x, y] = c
 elif ch in f and isinstance(f[ch][1], int):
  fg = f[ch]
  gw = fg[0]
  if gw > 0:
   g = displayio.Bitmap(gw, fh, 16)
   g.fill(T)
   for x in range(gw):
    sh = gw - x
    for y in range(min(fh, len(fg) - 1)):
     if (fg[y + 1] >> sh) & 1: g[x, y] = c
 _GL[key] = g
 GSTAT[0] += 1; GSTAT[1] += ticks_diff(ticks_ms(), _t0)
 return g

def f_height(f):

 return 6 if f is font_mini else f["fontheight"]

_CM = {}

def _map_ch(ch, f, ov):
 if ch in ov or ch in f: return ch
 if ch in _FOLD:
  out = ""
  for c2 in _FOLD[ch]:
   if c2 in ov or c2 in f: out += c2
   elif c2.lower() in f: out += c2.lower()
  return out
 if ch.lower() in f: return ch.lower()
 if ch.upper() in f: return ch.upper()
 return ""

def _chars(s, f):


 ov = _overrides(f) or {}
 fid = id(f)
 for ch in s:
  m = _CM.get((fid, ch))
  if m is None:
   m = _map_ch(ch, f, ov)
   _CM[(fid, ch)] = m
  if len(m) == 1: yield m
  else:
   for c2 in m: yield c2

def ch_w(f, ch, ov):

 r = ov.get(ch)
 if r: return len(r[0])
 fg = f.get(ch)
 if fg and isinstance(fg[1], int): return fg[0]
 return 0

def text_w(s, f):
 ov = _overrides(f) or {}
 w = 0
 for ch in _chars(s, f): w += ch_w(f, ch, ov)
 return w

def _blit(dst, g, x, y):
 x1, y1, x2, y2 = 0, 0, g.width, g.height
 if x < 0: x1 = -x
 if y < 0: y1 = -y
 if x + x2 > dst.width: x2 = dst.width - x
 if y + y2 > dst.height: y2 = dst.height - y
 if x2 <= x1 or y2 <= y1: return
 if bitmaptools:
  bitmaptools.blit(dst, g, x + x1, y + y1, x1=x1, y1=y1, x2=x2, y2=y2, skip_source_index=T)
 else:
  for yy in range(y1, y2):
   for xx in range(x1, x2):
    v = g[xx, yy]
    if v != T: dst[x + xx, y + yy] = v

def draw_text(bmp, s, x, y, c, f, x_max=None):

 lim = bmp.width if x_max is None else min(x_max, bmp.width)
 for ch in _chars(s, f):
  g = glyph(f, ch, c)
  if g is None: continue
  if x + g.width > lim: break
  if x + g.width > 0: _blit(bmp, g, x, y)
  x += g.width
 return x

def rect(bmp, x0, y0, x1, y1, c):
 x0 = max(0, x0); y0 = max(0, y0); x1 = min(bmp.width, x1); y1 = min(bmp.height, y1)
 if x1 <= x0 or y1 <= y0: return
 if bitmaptools: bitmaptools.fill_region(bmp, x0, y0, x1, y1, c)
 else:
  for yy in range(y0, y1):
   for xx in range(x0, x1): bmp[xx, yy] = c

_NO_HY = " -/.,:;!?\"'()[]0123456789"

def wrap_steps(s, f, width, lines):


 sp = text_w(" ", f)
 cur, cw, n = "", 0, 0
 for word in s.split(" "):
  if not word: continue
  ww = text_w(word, f)
  n += 1
  yield
  if cur and cw + sp + ww <= width:
   cur, cw = cur + " " + word, cw + sp + ww
   continue
  if cur: lines.append(cur)
  cur, cw = word, ww
  while cw > width and len(cur) > 1:
   hy = text_w("-", f)
   cut = len(cur) - 1
   while cut > 1 and text_w(cur[:cut], f) + hy > width: cut -= 1
   if cut > 1 and cur[cut - 1] not in _NO_HY and cur[cut] not in _NO_HY:
    lines.append(cur[:cut] + "-")
   else:
    lines.append(cur[:cut])
   cur = cur[cut:]
   cw = text_w(cur, f)
   yield
 if cur: lines.append(cur)

def wrap(s, f, width):
 lines = []
 for _ in wrap_steps(s, f, width, lines): pass
 return lines


def pitch(f):
 return 7 if f is font_mini else 8 if f is font_compact else 9

FONTS = {"small": font_small, "bold": font_bold, "compact": font_compact, "mini": font_mini}

def hl_font():
 return FONTS.get(cfg.get("hl_font"), font_small)

def bd_font():
 return FONTS.get(cfg.get("body_font"), font_small)

def base(f):

 return 5 if f is font_mini else 6 if f is font_compact else 7

def line_fonts(with_body):


 fs = [hl_font()]
 if with_body and bd_font() is not fs[0]: fs.append(bd_font())
 b = max([base(f) for f in fs])
 return max([pitch(f) for f in fs]), {id(f): b - base(f) for f in fs}




_MON = {"Jan": 1, "Feb": 2, "Mar": 3, "Apr": 4, "May": 5, "Jun": 6, "Jul": 7, "Aug": 8, "Sep": 9, "Oct": 10, "Nov": 11, "Dec": 12}
_TZ = {"GMT": 0, "UTC": 0, "UT": 0, "Z": 0, "EST": -300, "EDT": -240, "CST": -360, "CDT": -300,
"PST": -480, "PDT": -420, "CET": 60, "CEST": 120, "BST": 60}
clock = {"utc": 0, "mono": 0.0, "off": cfg["tz"] * 60, "src": ""}

def _days(y, m, d):

 if m <= 2: y -= 1
 era = y // 400
 yoe = y - era * 400
 doy = (153 * (m + (-3 if m > 2 else 9)) + 2) // 5 + d - 1
 doe = yoe * 365 + yoe // 4 - yoe // 100 + doy
 return era * 146097 + doe - 719468

def _tz_secs(z):
 z = z.strip()
 if not z: return 0
 if z in _TZ: return _TZ[z] * 60
 sign = -1 if z[0] == "-" else 1
 z = z[1:].replace(":", "") if z[0] in "+-" else z
 if len(z) >= 4 and z[:4].isdigit(): return sign * (int(z[:2]) * 3600 + int(z[2:4]) * 60)
 if len(z) == 2 and z.isdigit(): return sign * int(z) * 3600
 return 0

def parse_date(s):

 try:
  s = s.strip()
  if len(s) >= 19 and s[4] == "-" and s[10] in "T ":
   y, mo, d = int(s[0:4]), int(s[5:7]), int(s[8:10])
   hh, mm, ss = int(s[11:13]), int(s[14:16]), int(s[17:19])
   rest = s[19:]
   if rest[:1] == ".":
    i = 1
    while i < len(rest) and rest[i].isdigit(): i += 1
    rest = rest[i:]
   off = _tz_secs(rest)
  else:
   p = s.split()
   if p[0][-1:] == ",": p = p[1:]
   d, mo, y = int(p[0]), _MON[p[1][:3]], int(p[2])
   if y < 100: y += 2000
   t = p[3].split(":")
   hh, mm = int(t[0]), int(t[1])
   ss = int(t[2]) if len(t) > 2 else 0
   off = _tz_secs(p[4]) if len(p) > 4 else 0
  return _days(y, mo, d) * 86400 + hh * 3600 + mm * 60 + ss - off, off
 except Exception as e:
  return 0, 0

def sync_time():
 try:
  with pool.socket() as s:
   s.settimeout(5)
   s.connect(("data.t-skylt.se", 89))
   s.sendall(b"GET / HTTP/1.0\r\nHost: data.t-skylt.se\r\n\r\n")
   buf = bytearray(512)
   n = s.recv_into(buf)
   raw = bytes(buf[:n]).decode("utf-8")
  ds = raw.split("Date:", 1)[1].split("\r\n")[0]
  utc, off = parse_date(ds)
  if utc:
   clock["utc"], clock["mono"], clock["off"], clock["src"] = utc, time.monotonic(), off, "t-skylt"
   return True
 except Exception as e:
  print("Time server:", e)
 return False

def _time_from_header(resp):
 if clock["src"] == "t-skylt": return
 try:
  utc, off = parse_date(resp.headers.get("date", ""))
  if utc:
   clock["utc"], clock["mono"], clock["src"] = utc, time.monotonic(), "feed"
   clock["off"] = cfg["tz"] * 60
 except: pass

def now_utc():
 if not clock["utc"]: return 0
 return clock["utc"] + int(time.monotonic() - clock["mono"])

def clock_text():
 u = now_utc()
 if not u: return ""
 loc = u + clock["off"]
 h, m = (loc // 3600) % 24, (loc // 60) % 60
 return ("0" if h < 10 else "") + str(h) + ":" + ("0" if m < 10 else "") + str(m)

def age_text(ts, short=False):

 u = now_utc()
 if not cfg.get("age", 1) or not ts or not u: return ""
 a = (u - ts) // 60
 if a < 1: return "now"
 if short:
  if a < 60: return str(a) + "m"
  if a < 48 * 60: return str(a // 60) + "h"
  return str(a // 1440) + "d"
 if a < 60: return str(a) + " min"
 if a < 48 * 60: return str(a // 60) + " h"
 return str(a // 1440) + " d"




headlines = []
by_source = {}
status = {}
fetch_queue = []
fetch = {"last": -1e9, "next_step": 0.0, "busy": False, "version": 0, "updated": ""}

def _unent(s):
 if "&" not in s: return s
 out, i = [], 0
 while True:
  j = s.find("&", i)
  if j < 0:
   out.append(s[i:]); break
  k = s.find(";", j)
  if k < 0 or k - j > 10:
   out.append(s[i:j + 1]); i = j + 1; continue
  out.append(s[i:j])
  e = s[j + 1:k]
  try:
   if e[:2] in ("#x", "#X"): out.append(chr(int(e[2:], 16)))
   elif e[:1] == "#": out.append(chr(int(e[1:])))
   elif e in _ENT: out.append(_ENT[e])
   else: out.append(s[j:k + 1])
  except: out.append(s[j:k + 1])
  i = k + 1
 return "".join(out)

def clean(s):
 s = _unent(s)
 if "&" in s: s = _unent(s)
 if "<" in s:
  out, i = [], 0
  while True:
   j = s.find("<", i)
   if j < 0: out.append(s[i:]); break
   out.append(s[i:j])
   k = s.find(">", j)
   if k < 0: break
   i = k + 1
  s = "".join(out)
 s = "".join([_REPL.get(ch, ch) for ch in s])
 return " ".join(s.split())

def _tag(block, name):

 i = block.find(b"<" + name)
 while i >= 0:
  nx = block[i + 1 + len(name):i + 2 + len(name)]
  if nx in (b">", b" ", b"\t", b"\n", b"\r", b"/"): break
  i = block.find(b"<" + name, i + 1)
 if i < 0: return None
 k = block.find(b">", i)
 if k < 0 or block[k - 1:k] == b"/": return None
 e = block.find(b"</" + name + b">", k)
 if e < 0: return None
 v = block[k + 1:e].strip()
 if v[:9] == b"<![CDATA[":
  v = v[9:]
  if v[-3:] == b"]]>": v = v[:-3]
 try: return v.decode("utf-8")
 except: return None

PARA_MAX = 320

def paragraphs(raw, title):

 if not raw: return ()
 s = _unent(raw)
 if "&" in s: s = _unent(s)
 for br in ("</p>", "</P>", "<br>", "<br/>", "<br />", "<BR>"):
  if br in s: s = s.replace(br, "\n")
 out = []
 for para in clean_lines(s):
  if para == title or len(para) < 3: continue
  if len(para) > PARA_MAX:
   cut = para.rfind(" ", 0, PARA_MAX - 3)
   para = para[:cut if cut > 40 else PARA_MAX - 3] + "..."
  out.append(para)
  if len(out) == 3: break
 return tuple(out)

def clean_lines(s):
 return [clean(x) for x in s.split("\n") if x.strip()]

def _item(block):
 t = _tag(block, b"title")
 if not t: return None
 title = clean(t)
 if not title: return None
 d = _tag(block, b"pubDate") or _tag(block, b"published") or _tag(block, b"dc:date") or _tag(block, b"updated")
 body = paragraphs(_tag(block, b"description") or _tag(block, b"summary"), title)
 return [title, parse_date(d)[0] if d else 0, body]

_OPEN = (b"<item>", b"<item ", b"<entry>", b"<entry ")

def parse_feed(resp, n):
 items, buf, inside, close, got = [], b"", False, b"", None
 for chunk in resp.iter_content(chunk_size=1024):
  buf += chunk
  while True:
   if not inside:
    i, t = -1, None
    for o in _OPEN:
     j = buf.find(o)
     if j >= 0 and (i < 0 or j < i): i, t = j, o
    if i < 0:
     buf = buf[-8:]
     break
    close = b"</item>" if t[:5] == b"<item" else b"</entry>"
    buf, inside, got = buf[i:], True, None
   j = buf.find(close)
   if j < 0:
    if len(buf) > 6000:
     if got is None: got = _item(buf) or False
     buf = buf[-16:]
    break
   it = got if got else _item(buf[:j])
   buf, inside = buf[j + len(close):], False
   if it: items.append(it)
   if len(items) >= n: return items
 return items

def _release_sockets():



 try:
  import adafruit_connection_manager
  adafruit_connection_manager.connection_manager_close_all(pool)
 except Exception as e:
  print("release sockets:", e)

def fetch_source(sid):
 s = _src(sid)
 if not s: return
 n = int(cfg.get("per_source", 5))
 url = s[4]
 if s[3] == "hn": url += "&hitsPerPage=" + str(n) + "&attributesToRetrieve=title,created_at_i"
 gc.collect()
 resp = None
 t0 = time.monotonic()
 try:
  resp = requests.get(url, headers={"User-Agent": "MatrixBOX-News/0.1", "Accept-Encoding": "identity"}, timeout=10)
  if resp.status_code != 200: raise ValueError("HTTP " + str(resp.status_code))
  _time_from_header(resp)
  if s[3] == "hn":
   items = [[clean(h.get("title", "")), int(h.get("created_at_i", 0)), ()] for h in resp.json().get("hits", [])[:n]]
  else:
   items = parse_feed(resp, n)
  by_source[sid] = [[sid, it[0], it[1], it[2]] for it in items if it[0]]
  status[sid] = "ok " + str(len(items))
  print("News:", sid, len(items), "headlines in", int((time.monotonic() - t0) * 1000), "ms")
 except Exception as e:
  status[sid] = "error: " + str(e)
  print("News:", sid, "failed:", e)
 finally:
  try: resp.close()
  except: pass
  _release_sockets()
 gc.collect()

def merge():
 global headlines
 on = enabled_sources()
 allh = []
 for sid in on:
  allh += by_source.get(sid, [])

 allh.sort(key=lambda h: -h[2] if h[2] else 0)
 headlines = allh
 fetch["version"] += 1
 fetch["updated"] = clock_text()

def start_fetch():
 fetch_queue[:] = enabled_sources()
 fetch["last"] = fetch["next_step"] = time.monotonic()
 fetch["busy"] = bool(fetch_queue)

def quiet_moment():


 m = cfg["mode"]
 if m == "feed": return time.monotonic() < FD["hold"] - 1.0 or not FD["items"]
 return False

def fetch_step(now):


 if not fetch_queue:
  if now - fetch["last"] > int(cfg.get("interval", 10)) * 60: start_fetch()
  return False
 if now < fetch["next_step"]: return False
 if not quiet_moment() and now < fetch["next_step"] + 15 and cfg["mode"] != "ticker": return False
 sid = fetch_queue.pop(0)
 fetch_source(sid)
 if not fetch_queue: fetch["busy"] = False
 merge()
 if cfg["mode"] == "feed" and FD["hold"]: FD["hold"] = time.monotonic() + 0.5
 fetch["next_step"] = time.monotonic() + (4.0 if cfg["mode"] == "ticker" else 0.5)
 if not fetch_queue and clock["src"] != "t-skylt": sync_time()
 return True





JOBS = []

def run_jobs(budget_ms):

 t0 = ticks_ms()
 while JOBS and budget_ms - ticks_diff(ticks_ms(), t0) >= 3:
  j = JOBS[0]
  t1 = ticks_ms()
  j["n"] += 1
  try: next(j["gen"])
  except StopIteration:
   j["done"] = True
   JOBS.pop(0)
   PERF["jobs"].append([j["n"], ticks_diff(ticks_ms(), j["t0"])])
   if len(PERF["jobs"]) > 8: PERF["jobs"].pop(0)
  d = ticks_diff(ticks_ms(), t1)
  if d > 12:
   PERF["steps"].append([j.get("st"), d])
   if len(PERF["steps"]) > 12: PERF["steps"].pop(0)
 return bool(JOBS)

def finish(job):

 if not job["done"]:
  t0 = ticks_ms()
  for _ in job["gen"]: pass
  PERF["finish"].append([job.get("st"), ticks_diff(ticks_ms(), t0)])
  if len(PERF["finish"]) > 8: PERF["finish"].pop(0)
  job["done"] = True
  if job in JOBS: JOBS.remove(job)
 return job["bmp"]

def new_job(gen_fn, *args):
 job = {"bmp": None, "done": False, "t0": ticks_ms(), "n": 0}
 job["gen"] = gen_fn(job, *args)
 JOBS.append(job)
 return job

def _draw_steps(bmp, s, x, y, c, f, every=2):

 n = 0
 for ch in _chars(s, f):
  g = glyph(f, ch, c)
  if g is None: continue
  if x + g.width > bmp.width: break
  _blit(bmp, g, x, y)
  x += g.width
  n += 1
  if n % every == 0: yield x
 yield x

def box_top(y_text, f):

 return y_text + (base(f) - 1) // 2 - HDR_H // 2

def stop_s():
 return max(0, int(cfg.get("stop", 3)))


TK = {"lanes": [], "cursor": 0}
TK_GAP = 24

def body_of(h):

 n = int(cfg.get("summary", 0))
 if not n or len(h) < 4: return ()
 return h[3][:n]

def _measure_steps(s, f, acc):

 ov = _overrides(f) or {}
 n = 0
 for ch in _chars(s, f):
  acc[0] += ch_w(f, ch, ov)
  n += 1
  if n % 8 == 0: yield

def _ticker_job(job, h, f):

 hf, bf = hl_font(), bd_font()
 tag = _src(h[0])[0]
 box = text_w(tag, font_mini) + 3
 parts = [(h[1], C_HL, hf)]
 age = age_text(h[2])
 if age: parts.append(("   " + age, C_AGE, font_mini))
 b = body_of(h)
 if b: parts.append(("   " + " ".join(b), C_BODY, bf))
 p, off = TK["p"], TK["off"]
 yield
 acc = [box + 4]
 for s, c, pf in parts:
  for _ in _measure_steps(s, pf, acc): yield
 bmp = displayio.Bitmap(max(1, acc[0]), p, 16)
 yield
 yh = off.get(id(hf), 0) + 1
 bt = max(0, box_top(yh, hf))
 rect(bmp, 0, bt, box, bt + HDR_H, C_BAR)
 for x in _draw_steps(bmp, tag, 1, bt + 1, C_SRC, font_mini): pass
 x = box + 4
 for s, c, pf in parts:
  y = bt + 1 if pf is font_mini and c == C_AGE else off.get(id(pf), 0) + 1
  for x in _draw_steps(bmp, s, x, y, c, pf): yield
 job["bmp"] = bmp

def _next_headline():
 if not headlines: return None
 h = headlines[TK["cursor"] % len(headlines)]
 TK["cursor"] = (TK["cursor"] + 1) % len(headlines)
 return h

def ticker_build(root):
 f = hl_font()
 p, off = line_fonts(int(cfg.get("summary", 0)) > 0)
 TK["p"], TK["off"] = p, off
 top = 0

 most = 3 if DISP_H <= DISP_W else max(3, DISP_H // 16)
 n = max(1, min(most, (DISP_H - top) // p))
 space = (DISP_H - top) // n
 TK["lanes"], TK["f"], TK["empty"] = [], f, not headlines
 for i in range(n):
  y = top + i * space + (space - p) // 2 + 1

  ln = {"items": [], "y": y, "start": DISP_W + i * (DISP_W // 3), "job": None}
  if headlines: ln["job"] = new_job(_ticker_job, _next_headline(), f)
  TK["lanes"].append(ln)
 if not headlines: empty_screen(root)

def ticker_tick(now, root):

 if not headlines: return False
 for ln in TK["lanes"]:
  items = ln["items"]
  for it in items:
   it[1] -= 1
   it[0].x = it[1]
  if items and items[0][1] + items[0][2] <= 0:
   drop(root, items[0][0])
   items.pop(0)
  if items: nx = items[-1][1] + items[-1][2] + TK_GAP
  else:
   if ln["start"] > DISP_W: ln["start"] -= 1
   nx = ln["start"]
  if nx <= DISP_W:
   if ln["job"] is None: ln["job"] = new_job(_ticker_job, _next_headline(), TK["f"])
   bmp = finish(ln["job"])
   tg = displayio.TileGrid(bmp, pixel_shader=palette)
   tg.x, tg.y = nx, ln["y"]
   root.append(tg)
   items.append([tg, nx, bmp.width])

   ln["job"] = new_job(_ticker_job, _next_headline(), TK["f"])
 return True


FD = {"items": [], "cursor": 0, "hold": 0.0}

HDR_H = 7

def _feed_job(job, h, f):
 bf = bd_font()
 p, pb = pitch(f), pitch(bf)
 lines = []
 job["st"] = "wrap"
 for _ in wrap_steps(h[1], f, DISP_W - 1, lines): yield
 job["st"] = "bwrap"

 blines = []
 for para in body_of(h):
  bl = []
  for _ in wrap_steps(para, bf, DISP_W - 1, bl): yield
  blines.append(bl)

 hh = HDR_H + 2 + len(lines) * p + sum([2 + len(bl) * pb for bl in blines]) + 4
 job["st"] = "alloc"
 bmp = displayio.Bitmap(DISP_W, hh, 16)
 yield
 job["st"] = "head"


 rect(bmp, 0, 0, DISP_W, HDR_H, C_BAR)
 sx = 1
 for sx in _draw_steps(bmp, _src(h[0])[0], 1, 1, C_SRC, font_mini): yield

 age = age_text(h[2])
 if age and DISP_W - 2 - text_w(age, font_mini) < sx + 3: age = age_text(h[2], True)
 if age and DISP_W - 2 - text_w(age, font_mini) >= sx + 3:
  for x in _draw_steps(bmp, age, DISP_W - 2 - text_w(age, font_mini), 1, C_SRC, font_mini): yield
 job["st"] = "hl"
 y = HDR_H + 2
 for ln in lines:
  for x in _draw_steps(bmp, ln, 0, y, C_HL, f): yield
  y += p
 job["st"] = "body"
 for bl in blines:
  y += 2
  for ln in bl:
   for x in _draw_steps(bmp, ln, 0, y, C_BODY, bf): yield
   y += pb
 for xx in range(0, DISP_W, 2):
  bmp[xx, hh - 2] = C_DIM
 job["bmp"] = bmp

def feed_build(root):
 FD["items"], FD["f"], FD["hold"], FD["ahead"] = [], hl_font(), 0.0, []
 if not headlines:
  empty_screen(root)
  return

 _feed_append(root, 0)

def _feed_next_job():
 h = headlines[FD["cursor"] % len(headlines)]
 FD["cursor"] = (FD["cursor"] + 1) % len(headlines)
 return new_job(_feed_job, h, FD["f"])

FEED_AHEAD = 2


def _feed_append(root, y):
 ahead = FD["ahead"]
 if not ahead: ahead.append(_feed_next_job())
 bmp = finish(ahead.pop(0))
 tg = displayio.TileGrid(bmp, pixel_shader=palette)
 tg.y = y
 root.append(tg)
 FD["items"].append(tg)
 while len(ahead) < FEED_AHEAD: ahead.append(_feed_next_job())

def feed_tick(now, root):
 items = FD["items"]
 if not items: return False
 top = 0
 while items[-1].y + items[-1].tile_height < DISP_H:
  _feed_append(root, items[-1].y + items[-1].tile_height)
 if now < FD["hold"]: return False
 for tg in items: tg.y -= 1
 if items[0].y + items[0].tile_height <= top:
  drop(root, items[0])
  items.pop(0)

 if stop_s() and len(items) > 0:
  for tg in items:
   if tg.y == top:
    FD["hold"] = now + stop_s()
    break
 return True




screen = displayio.Group()
root = displayio.Group()

def drop(group, layer):

 for i in range(len(group)):
  if group[i] is layer:
   group.pop(i)
   return

def build_mode():
 global root
 while len(screen): screen.pop()
 root = None
 JOBS.clear()
 gc.collect()
 root = displayio.Group()
 m = cfg["mode"]
 if m == "ticker": ticker_build(root)
 else: feed_build(root)
 screen.append(root)
 display.root_group = screen
 display.refresh()
 gc.collect()


def empty_screen(root):



 if enabled_sources():
  if fetch["busy"]: return
  s, c = "No headlines", C_HL
 else:
  s, c = "Select sources >", C_ORANGE
 for f in (font_small, font_mini):
  lines = wrap(s, f, DISP_W)
  if len(lines) * pitch(f) <= DISP_H: break
 p = pitch(f)
 bmp = displayio.Bitmap(DISP_W, len(lines) * p, 16)
 for i, ln in enumerate(lines):
  draw_text(bmp, ln, (DISP_W - text_w(ln, f)) // 2, i * p, c, f)
 tg = displayio.TileGrid(bmp, pixel_shader=palette)
 tg.y = (DISP_H - len(lines) * p) // 2 + 1
 root.append(tg)


@ampule.route("/", method="GET")
def page(request):
 return (200, {}, header("News", app=True) + html_body + footer())

@ampule.route("/exit", method="GET")
def exit_app(request):
 load_settings.app_running = False
 return (302, {"Location": "/"}, "")

@ampule.route("/settings", method="GET")
def get_settings(request):
 return (200, {}, json.dumps(cfg))

@ampule.route("/sources", method="GET")
def get_sources(request):
 out = []
 for sid in SOURCE_ORDER:
  s = SOURCES[sid]
  out.append([sid, s[0], s[1], s[2], 1 if sid in cfg["sources"] else 0, status.get(sid, "")])
 for i in range(len(cfg["custom"])):
  sid = "c" + str(i)
  s = _src(sid)
  out.append([sid, s[0], s[1], s[2], 1, status.get(sid, ""), s[4]])
 return (200, {}, json.dumps(out))

@ampule.route("/headlines", method="GET")
def get_headlines(request):
 out = []
 for h in headlines[:40]:
  s = _src(h[0])
  if s: out.append([s[0], h[1], age_text(h[2]), s[1]])
 return (200, {}, json.dumps({"items": out, "busy": fetch["busy"], "updated": fetch["updated"], "clock": clock_text(),
"fps": fetch.get("fps", 0), "mem": gc.mem_free(), "perf": PERF}))

def _int(v, lo, hi, dflt):
 try: return min(hi, max(lo, int(v)))
 except: return dflt

@ampule.route("/", method="POST")
def post(request):
 return (200, {}, _apply(request.params))

def _apply(q):

 rebuild = refetch = pal = False
 if "mode" in q and q["mode"] in MODES:
  cfg["mode"] = q["mode"]; rebuild = True
 for k in ("hl_font", "body_font"):
  if k in q and q[k] in FONTS:
   cfg[k] = q[k]; rebuild = True
 if "age" in q:
  cfg["age"] = 1 if q["age"] == "1" else 0; rebuild = True
 if "summary" in q:
  cfg["summary"] = _int(q["summary"], 0, 3, 2); rebuild = True
 if "stop" in q: cfg["stop"] = _int(q["stop"], 0, 30, 3)
 for k in COLOR_KEYS:
  if k in q and q[k] in COLORS:
   cfg[k] = q[k]; pal = True
 if "bar_color" in q and q["bar_color"] in BAR_COLORS:
  cfg["bar_color"] = q["bar_color"]; pal = True
 if "speed" in q: cfg["speed"] = _int(q["speed"], 1, 5, 3)
 if "brightness" in q:
  cfg["brightness"] = _int(q["brightness"], 1, 5, 3); pal = True
 if "interval" in q: cfg["interval"] = _int(q["interval"], 2, 120, 10)
 if "per_source" in q:
  cfg["per_source"] = _int(q["per_source"], 1, 15, 5); refetch = True
 if "tz" in q:
  cfg["tz"] = _int(q["tz"], -720, 840, 60)
  if clock["src"] != "t-skylt": clock["off"] = cfg["tz"] * 60
 if "on" in q and q["on"] in SOURCES:
  if q["on"] not in cfg["sources"]: cfg["sources"].append(q["on"])
  pal = refetch = True
 if "off" in q:
  if q["off"] in cfg["sources"]: cfg["sources"].remove(q["off"])
  by_source.pop(q["off"], None)
  merge(); pal = rebuild = True
 if "add_url" in q:
  url = ampule.url_decoder(q["add_url"]).strip()
  name = ampule.url_decoder(q.get("add_name", "")).strip()[:24] or "Feed"
  if url[:7] != "http://" and url[:8] != "https://":
   return "badurl"
  if len(cfg["custom"]) >= MAX_CUSTOM:
   return "full"
  cfg["custom"].append({"name": name, "url": url, "tag": name[:4].upper()})
  pal = refetch = True
 if "del_custom" in q:
  i = _int(q["del_custom"], 0, 99, -1)
  if 0 <= i < len(cfg["custom"]):
   cfg["custom"].pop(i)
   by_source.clear()
   merge()
   pal = refetch = rebuild = True
 if "refresh" in q: refetch = True
 if pal: setup_palette()
 if refetch: start_fetch()
 if rebuild: build_mode()
 elif pal: display.refresh()
 save_cfg()
 return "ok"

def _enc(t):

 out = ""
 for b in t.encode():
  out += chr(b) if 48 <= b <= 57 or 65 <= b <= 90 or 97 <= b <= 122 or b in (45, 46, 95, 126) else "%%%02X" % b
 return out



def _app_settings_set(key, value):
 if key == "sources":
  for sid in [x for x in cfg["sources"] if x not in value]: _apply({"off": sid})
  for sid in [x for x in value if x not in cfg["sources"]]: _apply({"on": sid})
  return None if sorted(cfg["sources"]) == sorted(value) else "Not accepted"
 if key == "custom":

  if not isinstance(value, list) or not all(isinstance(f, dict) for f in value): return "Not a list of feeds"
  urls = [str(f.get("url", "")).strip() for f in value]
  for i in range(len(cfg["custom"]) - 1, -1, -1):
   if cfg["custom"][i]["url"] not in urls: _apply({"del_custom": str(i)})
  have = [c["url"] for c in cfg["custom"]]
  for f, url in zip(value, urls):
   if url in have: continue

   answer = _apply({"add_url": _enc(url), "add_name": _enc(str(f.get("name", "")))})
   if answer == "badurl": return "A feed address starts with http:// or https://"
   if answer == "full": return "At most " + str(MAX_CUSTOM) + " own feeds"
   have.append(url)
  return None
 if key not in cfg: return "Not a setting of this app"
 answer = _apply({key: str(int(value) if isinstance(value, bool) else value)})
 if answer != "ok": return answer
 return None if cfg[key] == value else "Not accepted"

try:
 import app_settings
 app_settings.hook = {"get": lambda: cfg, "set": _app_settings_set}
except ImportError: pass






STEP_MS = {1: 50, 2: 40, 3: 32, 4: 26, 5: 21}


FEED_STEP_MS = {1: 80, 2: 70, 3: 60, 4: 52, 5: 48}
LISTEN_MS = 150


PERF = {"hist": [0] * 8, "slow": [], "work": 0, "steps": [], "finish": [], "jobs": [], "g": GSTAT, "big": {}}
_LATE = (3, 6, 12, 25, 50, 100, 250)

def _button():
 b = check_if_button_pressed()
 if b == 1:
  cfg["mode"] = MODES[(MODES.index(cfg["mode"]) + 1) % len(MODES)]
  save_cfg()
  build_mode()
  return True
 if b == 2: load_settings.app_running = False
 return False

setup_palette()
start_fetch()
fetch["next_step"] = 0
build_mode()
gc.collect()
seen_version = fetch["version"]

frame = 0
fps_t0 = time.monotonic()
next_t = prev_t = last_listen = last_btn = ticks_ms()
op, op_ms = "", 0
while load_settings.app_running:

 while True:
  t = ticks_ms()
  left = ticks_diff(next_t, t)
  if left <= 0 and ticks_diff(t, last_listen) < 4 * LISTEN_MS and ticks_diff(t, last_btn) < 120: break
  k = ""
  since = ticks_diff(t, last_listen)


  if (left > 8 and since >= LISTEN_MS) or since >= 4 * LISTEN_MS:
   last_listen = t
   ampule.listen(socket)
   k = "web"
  elif (left > 3 and ticks_diff(t, last_btn) >= 30) or ticks_diff(t, last_btn) >= 120:
   last_btn = t
   if _button(): next_t = ticks_ms()
   k = "button"
  elif JOBS and left > 4:
   run_jobs(left - 1)
   k = "draw"
  elif left > 14:
   time.sleep(0.01)
   k = "sleep"
  if k:
   d = ticks_diff(ticks_ms(), t)
   if d > op_ms: op, op_ms = k, d


 t0 = ticks_ms()
 step = STEP_MS.get(cfg.get("speed", 3), 32)
 if cfg["mode"] == "feed": step = FEED_STEP_MS.get(cfg.get("speed", 3), 60)
 d = ticks_diff(t0, prev_t)
 prev_t = t0
 late = d - step
 b = 0
 while b < 7 and late > _LATE[b]: b += 1
 PERF["hist"][b] += 1
 if b >= 3:
  PERF["slow"].append([d, PERF["work"], op, op_ms])
  if len(PERF["slow"]) > 12: PERF["slow"].pop(0)
 if b >= 6:
  k = op if op_ms > 60 else ("frame" if PERF["work"] > 60 else "other")
  PERF["big"][k] = PERF["big"].get(k, 0) + 1
 op, op_ms = "", 0
 next_t += step
 if ticks_diff(t0, next_t) >= 0: next_t = t0 + step

 now = time.monotonic()
 frame += 1
 if frame % 100 == 0:
  fetch["fps"] = round(100 / max(0.001, now - fps_t0), 1)
  fps_t0 = now
 m = cfg["mode"]
 if m == "ticker": changed = ticker_tick(now, root)
 else: changed = feed_tick(now, root)
 if changed: display.refresh()
 PERF["work"] = ticks_diff(ticks_ms(), t0)


 if fetch_step(now):


  if fetch["version"] != seen_version:
   seen_version = fetch["version"]
   if m == "ticker" and TK.get("empty"): build_mode()
   elif m == "feed" and not FD["items"]: build_mode()
  next_t = prev_t = ticks_ms()
