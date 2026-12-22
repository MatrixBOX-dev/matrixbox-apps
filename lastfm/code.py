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




_sched = sys.modules.get("screen_schedule")
def asleep(): return _sched is not None and _sched.dark()
SLEEP_POLL = 300

SETTINGS_FILE = "lastfm_settings.json"
POLL_INTERVAL = 5

SCROLL_SPEED = 1
SCROLL_MARGIN = 4
TOP_MARGIN = 2
HOLD_START = 1.2
HOLD_END = 1.2
LINE_GAP = 0

LAYOUT_SINGLE = "single"
LAYOUT_DOUBLE = "double"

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
"align": "center",
"idle_timeout": 10,
}



ARTIST_SLOT = 5
SONG_SLOT = 7
DASH_SLOT = 8
SHADOW_SLOT = 9


DISP_W = load_screen.display.width
DISP_H = load_screen.display.height
TALL = DISP_H > DISP_W
FONT_H = font_large["fontheight"]
LINE_H = FONT_H + 1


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


_saved = None


def save_config(config: dict) -> bool:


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


 fits = lambda t: strlen(t, font) + 1 <= width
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
   h = cur.rfind("-", 0, len(cur) - 1)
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
_saved = json.dumps(config)
apply_colors()
lines = []
needs_rebuild = False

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
  needs_rebuild = True

 if "idle_timeout" in p:
  try:
   config["idle_timeout"] = int(p["idle_timeout"])
  except ValueError:
   config["idle_timeout"] = 0



 apply_colors()
 render()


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




_CHOICES = {"layout": (LAYOUT_SINGLE, LAYOUT_DOUBLE), "align": ("left", "center")}


def _phone_values() -> dict:
 return dict(config, api_key="")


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
 pass


def poll() -> bool:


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
last_active = time.monotonic()
last_poll = time.monotonic()
scroll_phase = "start"
phase_until = last_poll + HOLD_START

if poll():
 render()

while load_settings.app_running:
 ampule.listen(socket)

 if check_if_button_pressed() == 2:
  sys.exit()

 now = time.monotonic()
 redraw = False

 if needs_rebuild:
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

   render()
   redraw = poll()
  else:
   redraw = True
 else:
  if now >= phase_until:
   for line in lines:
    line["off"] = 0

   scroll_phase = "start"
   phase_until = now + HOLD_START
   redraw = True

 timeout = config["idle_timeout"] * 60
 if timeout > 0 and now - last_active >= timeout:
  sys.exit()

 if redraw:
  render()

 time.sleep(0.03 if scroll_phase == "scroll" else 0.1)
