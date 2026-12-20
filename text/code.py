import sys, json, time
import displayio
import gc
import wifi
import storage

import load_screen
from __main__ import *








display = load_screen.display
window = load_screen.window
palette = load_screen.palette
matrix = load_screen.matrix
rf_group = load_screen.rf_group
tile_groupgroup = load_screen.tile_groupgroup

microcontroller.cpu.frequency = 240000000
exit = False


DISPLAY_WIDTH = load_screen.display.width
DISPLAY_HEIGHT = load_screen.display.height
TALL = DISPLAY_HEIGHT > DISPLAY_WIDTH













SETTINGS_FILE = "text.txt"

FONTS = {"mini": font_mini, "small": font_small, "large": font_large}
_NO_HYPHEN = " -/.,:;!?\"'()[]0123456789"
MODES = ("s", "h", "v")
ALIGNS = ("left", "center", "right")
VALIGNS = ("top", "middle", "bottom")
MAX_SCALE = 6
MIN_SPEED, MAX_SPEED = 1, 200
MAX_COLORS = 7
MAX_RUNS = 500




_MIN_CHANNEL = 11

def _min_channel():
 return 16 if getattr(load_screen, "_bit_depth", 5) <= 4 else _MIN_CHANNEL


LEGACY_COLORS = {"yellow": "#cccc00", "white": "#cccccc", "brightwhite": "#ffffff", "blue": "#0088ff",
"red": "#ff2222", "green": "#00dd00", "orange": "#ff8800", "pink": "#ff66aa",
"light_blue": "#66aaff", "grey": "#444444"}
_LEGACY_SHADOW_INDEX = 13

_FOREGROUND = 1
_SHADOW = 2
_FIRST_CUSTOM = 3

with open("text.html") as f: html_body = f.read()


def parse_hex_color(raw):

 raw = raw.replace("%23", "").replace("#", "").lower()
 if len(raw) != 6:
  return None

 try:
  int(raw, 16)
 except ValueError:
  return None

 return "#" + raw


def display_rgb(hex_color):

 channels = (int(hex_color[i:i + 2], 16) for i in (1, 3, 5))

 low = _min_channel()
 return tuple(c if c == 0 else max(c, low) for c in channels)


def clamp(value, low, high):
 return max(low, min(high, value))


def color_distance(first, second):
 return sum((a - b) ** 2 for a, b in zip(display_rgb(first), display_rgb(second)))


class TextLayout:




 @staticmethod
 def prepare(text, lowercase):


  if not lowercase:
   return text

  return "".join(char.lower() if len(char.lower()) == 1 else char for char in text)


 @staticmethod
 def glyph_for(font, char):
  glyph = font.get(char)
  if glyph is None:
   glyph = font.get("_")

  return glyph


 @staticmethod
 def pixel_set(glyph, row, column):
  data = glyph[row + 1]
  if isinstance(data, int):

   return (data >> (glyph[0] - column)) & 1

  return column < len(data) and data[column] != "0"


 @staticmethod
 def text_width(text, font):
  width = 0
  for char in text:
   glyph = TextLayout.glyph_for(font, char)
   if glyph:
    width += glyph[0]

  return width


 @staticmethod
 def ink_box(text, font, shadow):


  height = font["fontheight"]
  left = top = 1 << 30
  right = bottom = -1
  x = 0
  for char in text:
   glyph = TextLayout.glyph_for(font, char)
   if not glyph:
    continue

   rows = min(height, len(glyph) - 1)
   for row in range(rows):
    for column in range(glyph[0]):
     if TextLayout.pixel_set(glyph, row, column):
      left = min(left, x + column)
      right = max(right, x + column + 1)
      top = min(top, row)
      bottom = max(bottom, row + 1)

   x += glyph[0]

  if right < 0:
   return None

  if shadow:
   right += 1
   bottom += 1

  return left, top, right, bottom


 @staticmethod
 def draw(bitmap, x, y, text, colors, font, shadow_color):


  passes = ((1, shadow_color), (0, None)) if shadow_color else ((0, None),)
  height = font["fontheight"]
  for shift, shared in passes:
   cursor = x + shift
   for index, char in enumerate(text):
    glyph = TextLayout.glyph_for(font, char)
    if not glyph:
     continue

    value = shared if shared is not None else colors[index]

    rows = min(height, len(glyph) - 1)
    for row in range(rows):
     pixel_y = y + shift + row
     if not 0 <= pixel_y < bitmap.height:
      continue

     for column in range(glyph[0]):
      pixel_x = cursor + column
      if 0 <= pixel_x < bitmap.width and TextLayout.pixel_set(glyph, row, column):
       bitmap[pixel_x, pixel_y] = value

    cursor += glyph[0]


 @staticmethod
 def wrap(line, font, max_width, shadow):




  extra = 1 if shadow else 0

  def fits(start, end, add=""):
   return TextLayout.text_width(line[start:end] + add, font) + extra <= max_width

  slices = []
  start = end = 0
  word_start = 0
  for word in line.split(" "):
   word_end = word_start + len(word)
   candidate_start = word_start if start == end else start
   if fits(candidate_start, word_end) or start == end and word_start == word_end:
    start, end = candidate_start, word_end
    word_start = word_end + 1
    continue

   if start != end:
    slices.append((start, end, False))

   start, end = word_start, word_end
   while end - start > 1 and not fits(start, end):
    cut = end - 1
    while cut > start + 1 and not fits(start, cut, "-"):
     cut -= 1

    hyphen = cut > start + 1 and line[cut - 1] not in _NO_HYPHEN and line[cut] not in _NO_HYPHEN
    if not hyphen:
     cut = end - 1
     while cut > start + 1 and not fits(start, cut):
      cut -= 1

    slices.append((start, cut, hyphen))
    start = cut

   word_start = word_end + 1

  slices.append((start, end, False))

  return slices


 @staticmethod
 def _align_x(box, align):
  left, _, right, _ = box
  if align == "right":
   return -right

  if align == "center":
   return -((left + right) // 2)

  return -left


 @staticmethod
 def place_block(lines, font, shadow, align, pitch):


  placed = []
  for index, (text, colors) in enumerate(lines):
   box = TextLayout.ink_box(text, font, shadow)
   if box:
    placed.append((text, colors, TextLayout._align_x(box, align), index * pitch))

  return placed


 @staticmethod
 def bounds(placed, font, shadow):

  result = None
  for text, _, x, y in placed:
   box = TextLayout.ink_box(text, font, shadow)
   if not box:
    continue

   box = (box[0] + x, box[1] + y, box[2] + x, box[3] + y)
   if result is None:
    result = box
   else:
    result = (min(result[0], box[0]), min(result[1], box[1]),
max(result[2], box[2]), max(result[3], box[3]))

  return result


 @staticmethod
 def render(placed, font, box, make_bitmap, shadow_color):

  left, top, right, bottom = box
  bitmap = make_bitmap(max(1, right - left), max(1, bottom - top))
  for text, colors, x, y in placed:
   TextLayout.draw(bitmap, x - left, y - top, text, colors, font, shadow_color)

  return bitmap


 @staticmethod
 def aligned_offset(free, align):

  if align in ("right", "bottom"):
   return free

  if align in ("center", "middle"):
   return free // 2

  return 0


 @staticmethod
 def color_slots(runs, length, default_index, first_index, slot_count, distance):


  indexes = [default_index] * length
  slots = []
  for start, end, color in runs:
   if color in slots:
    slot = slots.index(color)
   elif len(slots) < slot_count:
    slots.append(color)
    slot = len(slots) - 1
   else:
    slot = min(range(len(slots)), key=lambda index: distance(slots[index], color))

   for position in range(max(0, start), min(end, length)):
    indexes[position] = first_index + slot

  return indexes, slots


class TextDisplay:



 def __init__(self):
  self.state = {
"text": "http://" + str(wifi.radio.ipv4_address),
"mode": "h", "font": "large", "scale": 1,
"align": "center", "valign": "top", "offset_x": 0, "offset_y": 0,
"speed": 60, "reverse": 1, "color": "#ffffff", "shadow": "#000000",
"colors": [],
}
  self.palette = displayio.Palette(_FIRST_CUSTOM + MAX_COLORS)
  self.palette[0] = 0x000000
  self.slot_colors = []
  self.motion_group = None
  self.block_width = 1
  self.block_height = 1
  self.position = 0.0



 def apply(self, changes):

  state = self.state
  before = dict(state)
  if "text" in changes and "colors" not in changes:

   changes = dict(changes)
   changes["colors"] = []

  for key, value in changes.items():
   try:
    self._apply_one(state, key, value)
   except (ValueError, TypeError):
    print("text: ignored", key, "=", value)

  redraw_keys = ("text", "colors", "mode", "font", "scale", "align")
  if any(state[key] != before[key] for key in redraw_keys) or self._has_shadow(state) != self._has_shadow(before):
   self.rebuild()
   return

  self._apply_colors()
  if state["reverse"] != before["reverse"]:
   self._reset_motion()

  self._place()

 @staticmethod
 def _apply_one(state, key, value):
  if key == "text":
   state["text"] = str(value).replace("\r", "")
  elif key == "mode":
   state["mode"] = "s" if value == "t" else value if value in MODES else state["mode"]
  elif key == "font" and value in FONTS:
   state["font"] = value
  elif key == "scale":
   state["scale"] = clamp(int(value), 1, MAX_SCALE)
  elif key == "align" and value in ALIGNS:
   state["align"] = value
  elif key == "valign" and value in VALIGNS:
   state["valign"] = value
  elif key == "offset_x":
   state["offset_x"] = clamp(int(value), -DISPLAY_WIDTH, DISPLAY_WIDTH)
  elif key == "offset_y":
   state["offset_y"] = clamp(int(value), -DISPLAY_HEIGHT, DISPLAY_HEIGHT)
  elif key == "speed":
   state["speed"] = clamp(int(value), MIN_SPEED, MAX_SPEED)
  elif key == "reverse":
   state["reverse"] = 1 if int(value) else 0
  elif key in ("color", "shadow"):
   color = parse_hex_color(str(value))
   if color:
    state[key] = color
  elif key == "colors":
   runs = []
   for start, end, color in value[:MAX_RUNS]:
    color = parse_hex_color(str(color))
    if color and 0 <= int(start) < int(end):
     runs.append([int(start), int(end), color])

   runs.sort(key=lambda run: run[0])
   state["colors"] = runs

 @staticmethod
 def _has_shadow(state):

  return state["shadow"] != "#000000"

 def to_json(self):
  info = dict(self.state)
  info["w"] = DISPLAY_WIDTH
  info["h"] = DISPLAY_HEIGHT

  return json.dumps(info)

 def save(self):

  try:






   saved = dict(self.state)
   saved["version"] = 2
   with open(SETTINGS_FILE, "w") as f:
    f.write(json.dumps(saved))
  except Exception as e:
   print("text: save failed:", e)
   try:
    if storage.getmount("/").readonly:
     return "the storage is read-only (USB connected?)"
   except Exception:
    pass

   return str(e)

  return None

 def load(self):
  try:
   with open(SETTINGS_FILE) as f:
    saved = json.load(f)
  except Exception as e:
   print("text: load failed (using defaults):", e)
   return

  if saved.get("version") != 2:
   saved = self._migrate(saved)

  for key, value in saved.items():
   if key in self.state:
    try:
     self._apply_one(self.state, key, value)
    except (ValueError, TypeError):
     pass

 @staticmethod
 def _migrate(saved):

  migrated = {}
  for key in ("mode", "font", "align", "scale", "reverse", "text"):
   if key in saved:
    migrated[key] = saved[key]

  if "offset" in saved:
   migrated["offset_y"] = saved["offset"]

  if saved.get("custom_rgb"):
   migrated["color"] = "#%02x%02x%02x" % tuple(saved["custom_rgb"])
  elif saved.get("color") in LEGACY_COLORS:
   migrated["color"] = LEGACY_COLORS[saved["color"]]

  if saved.get("custom_shadow_rgb") and saved.get("shadow") == _LEGACY_SHADOW_INDEX:
   migrated["shadow"] = "#%02x%02x%02x" % tuple(saved["custom_shadow_rgb"])

  if saved.get("mode") == "t" and saved.get("tw"):

   text = ""
   runs = []
   for line_index, line in enumerate(saved["tw"]):
    if line_index:
     text += "\n"

    for segment in line:
     part = segment.get("t", "")
     name = segment.get("c")
     color = LEGACY_COLORS.get(name) if name != "white" else None
     if name and name[0] == "#":
      color = parse_hex_color(name)

     if color and part:
      runs.append([len(text), len(text) + len(part), color])

     text += part

   migrated["text"] = text
   migrated["colors"] = runs

  return migrated



 def rebuild(self):
  state = self.state
  font = FONTS[state["font"]]
  scale = state["scale"]
  shadow = self._has_shadow(state)
  text = TextLayout.prepare(state["text"], state["font"] == "mini")
  colors, self.slot_colors = TextLayout.color_slots(
state["colors"], len(text), _FOREGROUND, _FIRST_CUSTOM, MAX_COLORS, color_distance,
)
  lines = []
  start = 0
  for line in text.split("\n"):
   lines.append((start, start + len(line)))
   start += len(line) + 1

  line_height = font["fontheight"] + 1

  if state["mode"] == "h":

   unwrapped = [(text[start:end], colors[start:end]) for start, end in lines]
   placed = TextLayout.place_block(unwrapped, font, shadow, state["align"], line_height)
  else:
   wrapped = []
   for line_start, line_end in lines:
    slices = TextLayout.wrap(text[line_start:line_end], font, DISPLAY_WIDTH // scale, shadow)
    for start, end, hyphen in slices:
     part = text[line_start + start:line_start + end]
     part_colors = colors[line_start + start:line_start + end]
     if hyphen:
      part, part_colors = part + "-", part_colors + part_colors[-1:]
     wrapped.append((part, part_colors))



   pitch = line_height if state["mode"] == "s" or TALL else max(DISPLAY_HEIGHT // scale, line_height)
   placed = TextLayout.place_block(wrapped, font, shadow, state["align"], pitch)

  box = TextLayout.bounds(placed, font, shadow) or (0, 0, 1, 1)
  self.motion_group = None
  display.root_group = displayio.Group()
  gc.collect()
  bitmap = TextLayout.render(
placed, font, box, lambda w, h: displayio.Bitmap(w, h, _FIRST_CUSTOM + MAX_COLORS),
_SHADOW if shadow else 0,
)
  self.block_width = bitmap.width * scale
  self.block_height = bitmap.height * scale



  self.motion_group = displayio.Group(scale=scale)
  self.motion_group.append(displayio.TileGrid(bitmap, pixel_shader=self.palette))
  root = displayio.Group()
  root.append(self.motion_group)
  root.hidden = load_settings.led_off
  display.root_group = root

  self._apply_colors()
  self._reset_motion()
  self._place()

 def _apply_colors(self):
  self.palette[_FOREGROUND] = display_rgb(self.state["color"])
  self.palette[_SHADOW] = display_rgb(self.state["shadow"])
  for slot in range(MAX_COLORS):
   color = self.slot_colors[slot] if slot < len(self.slot_colors) else "#000000"
   self.palette[_FIRST_CUSTOM + slot] = display_rgb(color)

 def _horizontal_start(self):
  state = self.state
  free = DISPLAY_WIDTH - self.block_width
  if free < 0:
   return state["offset_x"]

  return TextLayout.aligned_offset(free, state["align"]) + state["offset_x"]

 def _vertical_start(self):
  state = self.state
  free = DISPLAY_HEIGHT - self.block_height
  if free < 0:

   return free + state["offset_y"]

  return TextLayout.aligned_offset(free, state["valign"]) + state["offset_y"]

 def _reset_motion(self):

  mode, reverse = self.state["mode"], self.state["reverse"]
  if mode == "h":
   self.position = DISPLAY_WIDTH if reverse else -self.block_width
  elif mode == "v":
   self.position = DISPLAY_HEIGHT if reverse else -self.block_height

 def _place(self):
  if self.motion_group is None:
   return

  mode = self.state["mode"]
  self.motion_group.x = int(self.position) if mode == "h" else self._horizontal_start()
  self.motion_group.y = int(self.position) if mode == "v" else self._vertical_start()

 def step(self, seconds):

  mode = self.state["mode"]
  if mode == "s":
   return

  if mode == "h":
   screen, block = DISPLAY_WIDTH, self.block_width
  else:
   screen, block = DISPLAY_HEIGHT, self.block_height

  distance = self.state["speed"] * seconds
  if self.state["reverse"]:
   self.position -= distance
   if self.position <= -block:
    self.position += screen + block
  else:
   self.position += distance
   if self.position >= screen:
    self.position -= screen + block

  self._place()

 def next_mode(self):
  self.apply({"mode": MODES[(MODES.index(self.state["mode"]) + 1) % len(MODES)]})


text_display = TextDisplay()





_JSON = {"Content-Type": "application/json"}


@ampule.route("/exit", method="GET")
def web_exit(request):
 global exit
 exit = True
 return (302, {"Location": "/"}, "")


@ampule.route("/state", method="GET")
def web_state(request):
 return (200, _JSON, text_display.to_json())


@ampule.route("/state", method="POST")
def web_update(request):
 try:
  text_display.apply(json.loads(request.body or "{}"))
 except ValueError as e:
  return (400, _JSON, json.dumps({"error": str(e)}))

 return (200, _JSON, text_display.to_json())


@ampule.route("/save", method="POST")
def web_save(request):
 error = text_display.save()
 if error:
  return (500, _JSON, json.dumps({"error": error}))

 return (200, _JSON, '{"saved":true}')


@ampule.route("/glyphs", method="GET")
def web_glyphs(request):

 font = FONTS.get(request.params.get("font"), font_large)
 chars = ampule.url_decoder(request.params.get("c", "")) + "_"
 glyphs = {}
 for char in chars:
  if char in font:
   glyphs[char] = font[char]

 return (200, _JSON, json.dumps({"height": font["fontheight"], "glyphs": glyphs}))


@ampule.route("/", method="GET")
def web_page(request):
 return (200, {}, header("Text", app=True) + html_body + footer())


@ampule.route("/", method="POST")
def web_legacy(request):

 params = request.params
 changes = {}
 if "text" in params:
  changes["text"] = ampule.url_decoder(params["text"]).replace("\\n", "\n")
 if "mode" in params:
  changes["mode"] = params["mode"]
 if "scroll" in params:
  changes["mode"] = "h" if text_display.state["mode"] == "s" else "s"
 if "size" in params:
  changes["font"] = params["size"]
 for key in ("align", "scale", "reverse", "speed", "valign", "offset_x", "offset_y"):
  if key in params:
   changes[key] = params[key]
 if "offset" in params:
  changes["offset_y"] = params["offset"]
 if "rgb" in params:
  changes["color"] = params["rgb"]
 if "shadow_rgb" in params:
  changes["shadow"] = params["shadow_rgb"]
 if params.get("color") in LEGACY_COLORS:
  changes["color"] = LEGACY_COLORS[params["color"]]
 if params.get("shadow_color") in LEGACY_COLORS:
  changes["shadow"] = LEGACY_COLORS[params["shadow_color"]]
 if "btc" in params:
  changes["text"] = btc_text()

 text_display.apply(changes)
 text_display.save()

 return (200, {}, "OK")





def btc_text():
 try:
  data = requests.get(
"https://min-api.cryptocompare.com/data/generateAvg?fsym=BTC&tsym=USD&e=coinbase"
).text
  data = json.loads(data)

  return "₿ $" + data["DISPLAY"]["PRICE"].replace("$ ", "").split(".")[0]
 except Exception as e:
  return str(e)





SPLASH_TEXT = "text"
SPLASH_SCALE = 1
_SPLASH_GREY = 14

def splash():


 font = font_large
 text_w = strlen(SPLASH_TEXT, font) + 1
 palette[_SPLASH_GREY] = (25, 25, 25)


 view_w = DISPLAY_WIDTH // SPLASH_SCALE
 view_h = DISPLAY_HEIGHT // SPLASH_SCALE
 bmp = displayio.Bitmap(text_w, view_h, 16)
 pprint(
SPLASH_TEXT, line=0, font=font, color="orange", _refresh=False,
window=bmp, block=True, shadow_color=_SPLASH_GREY,
top_offset=max(0, (view_h - font["fontheight"]) // 2 - 1),
)
 tg = displayio.TileGrid(bmp, pixel_shader=palette, x=view_w, y=0)
 group = displayio.Group(scale=SPLASH_SCALE)
 group.append(tg)
 display.root_group = group

 for x in range(view_w, -text_w - 1, -1):
  tg.x = x
  display.refresh()
  if check_if_button_pressed():
   break





clearscreen()
splash()
text_display.load()
text_display.rebuild()



_PHONE_KEYS = ("text", "mode", "font", "scale", "align", "valign", "offset_x",
"offset_y", "speed", "reverse", "color", "shadow")

def _phone_values():
 return dict((key, text_display.state[key]) for key in _PHONE_KEYS)

def _phone_set(key, value):
 if key not in _PHONE_KEYS:
  return "Not a setting of this app"
 text_display.apply({key: value})
 return text_display.save()

try:
 import app_settings
 app_settings.hook = {"get": _phone_values, "set": _phone_set}
except ImportError: pass





last_frame = time.monotonic_ns()
while not exit:
 ampule.listen(socket)



 now = time.monotonic_ns()
 text_display.step(min((now - last_frame) / 1e9, 0.1))
 last_frame = now
 refresh()

 button = check_if_button_pressed()
 if button == 1:
  text_display.next_mode()
 if button == 2:
  sys.exit()

clearscreen()
