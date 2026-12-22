from __main__ import *
from load_screen import *
import sys, board, json, gc
import bitmaptools
import gifio
import time
from check_button import check_if_button_pressed






IMAGE_EXTS = (".gif",)
exit = False
brightness = 1.0
MAX_GIF_BRIGHTNESS = 0.5
selected_gif = None
odg = None
next_due = 0.0
dim_bmp = None
black_bmp = None
brightness_changed = False
reload_pending = False
SLIDE_CHOICES = (0, 3, 5, 10, 30)
slideshow = 0

shown_since = 0.0
frames_shown = 0
prompt_shown = False
clock_window = displayio.TileGrid(window, pixel_shader=palette)
splash = displayio.Group(scale=1)
splash.append(clock_window)
display.root_group = splash
clearscreen()
for _d in ("images", "images/.src"):


 try:
  os.stat(_d)
 except OSError:
  os.mkdir(_d)
SRC = "images/.src/"
fits = {}


def list_images():
 names = []
 for name in os.listdir("images"):
  if name.startswith("."):
   continue
  if name.lower().endswith(IMAGE_EXTS):
   names.append(name)
 return sorted(names)

files = list_images()
_index = 0


def safe_name(raw):

 name = ampule.url_decoder(raw or "").replace("\\", "/").split("/")[-1].strip()
 name = name.lstrip(".")
 if not name.lower().endswith(IMAGE_EXTS):
  return None
 return name

def app_dir():
 return os.getcwd().rstrip("/")

settings_error = None

def save_settings():
 global settings_error
 try:
  with open("gif_settings.json", "w") as f:
   f.write(json.dumps({"brightness": brightness, "selected_gif": selected_gif, "fits": fits,
"slideshow": slideshow}))
  settings_error = None
 except Exception as e:
  print("Could not save gif settings:", e)
  settings_error = "Settings not saved: " + str(e)

def load_settings():
 global brightness, selected_gif, fits, slideshow
 try:
  with open("gif_settings.json") as f:
   s = json.loads(f.read())
  brightness = s.get("brightness", 1.0)
  if brightness == 0.125:
   brightness = 0.25
  selected_gif = s.get("selected_gif")
  fits = s.get("fits") or {}
  slideshow = s.get("slideshow", 0) if s.get("slideshow", 0) in SLIDE_CHOICES else 0
 except:
  pass

load_settings()

if selected_gif and selected_gif in files:
 _index = files.index(selected_gif)


def has_src(name):
 try:
  os.stat(SRC + name)
  return True
 except OSError:
  return False

def warning_resp(resp):
 if settings_error:
  resp["warning"] = settings_error
 return (200, {}, json.dumps(resp))


@ampule.route("/exit", method="GET")
def webinterface(request):
 global exit
 exit = True
 return (302, {"Location": "/"}, "")

@ampule.route("/", method="GET")
def gif_webinterface(request):
 try:
  with open("gif.html") as f:
   html_body = f.read()
 except OSError:
  html_body = ""
 return (200, {}, header("Images", app=True) + html_body + footer())

@ampule.route("/state", method="GET")
def webinterface_state(request):
 return (200, {}, json.dumps({"brightness": brightness, "current": selected_gif, "slideshow": slideshow,
"fit": fits.get(selected_gif, "fit"), "src": bool(selected_gif) and has_src(selected_gif),
"width": display.width, "height": display.height,

"level": brightness_factor() / MAX_GIF_BRIGHTNESS,

"depth": panel_steps()[0], "steps": panel_steps()[1]}))

@ampule.route("/gifs/file", method="GET")
def webinterface_image_file(request):


 name = safe_name(ampule.url_decoder(request.params.get("name", "")))
 if not name:
  return (404, {}, "")
 try:
  with open((SRC if request.params.get("src") else "images/") + name, "rb") as f:
   data = f.read()
 except OSError:
  return (404, {}, "")

 return (200, {"Content-Type": "image/gif", "Cache-Control": "no-cache"}, data)

@ampule.route("/gifs", method="GET")
def webinterface_list_images(request):
 items = []
 for name in list_images():
  try:
   size = os.stat("images/" + name)[6]
  except Exception:
   size = 0
  items.append({"n": name, "s": size, "f": fits.get(name, "fit")})
 return (200, {}, json.dumps(items))

@ampule.route("/gifs/stage", method="POST")
def webinterface_stage(request):



 name = safe_name(ampule.url_decoder(request.params.get("name", "")))
 if not name:
  return (200, {}, json.dumps({"error": "Only .gif files"}))
 part = app_dir() + ("/" + SRC if request.params.get("src") else "/images/") + name + ".part"
 try:
  os.remove(part)
 except OSError:
  pass
 return (200, {}, json.dumps({"path": part}))

@ampule.route("/gifs/commit", method="POST")
def webinterface_commit(request):
 name = safe_name(ampule.url_decoder(request.params.get("name", "")))
 if not name:
  return (200, {}, json.dumps({"ok": False, "error": "Only .gif files"}))
 src = request.params.get("src")
 r = store_image(name, (SRC if src else "images/") + name + ".part", src, request.params.get("fit"))
 return (200, {}, json.dumps(r)) if not r.get("ok") or src else warning_resp(r)

def store_image(name, part, src, fit):


 global _index, files
 folder = SRC if src else "images/"
 final = folder + name
 try:
  os.stat(part)
 except OSError:
  return {"ok": False, "error": "Upload not found"}
 try:
  if not src:
   validate_image(part)
 except Exception as e:
  print("Upload check failed:", e)
  try:
   os.remove(part)
  except OSError:
   pass
  return {"ok": False, "error": "Not a valid image: " + str(e)}

 try:
  os.remove(final)
 except OSError:
  pass
 os.rename(part, final)
 if src:
  return {"ok": True}
 if fit in ("fit", "fill"):
  fits[name] = fit
 else:

  fits.pop(name, None)
  try:
   os.remove(SRC + name)
  except OSError:
   pass
 save_settings()
 try:
  load_img(final)
 except Exception as e:
  print("Show failed:", e)
  return {"ok": False, "error": "Saved, but could not show it: " + str(e)}
 files = list_images()
 if name in files:
  _index = files.index(name)
 return {"ok": True, "name": name}

@ampule.route("/gifs/delete", method="POST")
def webinterface_delete_image(request):
 name = safe_name(ampule.url_decoder(request.params.get("name", "")))
 if not name:
  return (200, {}, json.dumps({"ok": False, "error": "Invalid name"}))
 err = delete_image(name)
 return (200, {}, json.dumps({"ok": False, "error": err} if err else {"ok": True}))

def delete_image(name):

 global reload_pending
 try:
  os.remove("images/" + name)
 except Exception as e:
  return str(e)
 try:
  os.remove(SRC + name)
 except OSError:
  pass
 if fits.pop(name, None):
  save_settings()
 if name == selected_gif:

  reload_pending = True

@ampule.route("/gifs/select", method="POST")
def webinterface_select_image(request):
 name = safe_name(ampule.url_decoder(request.params.get("name", "")))
 if not name:
  return (200, {}, json.dumps({"ok": False, "error": "Invalid name"}))
 err = select_image(name)
 if err:
  return (200, {}, json.dumps({"ok": False, "error": err}))
 return warning_resp({"ok": True})

def select_image(name):

 global _index, files
 try:
  files = list_images()
  load_img("images/" + name)
  if name in files:
   _index = files.index(name)
 except Exception as e:
  return str(e)

@ampule.route('/', method="POST")
def webinterface_post(request):
 global _index, reload_pending
 if "next" in request.params:
  _index += 1
  reload_pending = True
  return warning_resp({"ok": True})

 if "brightness" in request.params:
  set_brightness(request.params["brightness"])
  return warning_resp({"ok": True})

 if "slideshow" in request.params:
  err = set_slideshow(request.params["slideshow"])
  if err:
   return (200, {}, json.dumps({"ok": False, "error": err}))
  return warning_resp({"ok": True})

 return (200, {}, """<meta http-equiv="refresh" content="0; url=./" />""")

def set_slideshow(value):
 global slideshow, shown_since
 try:
  v = int(value)
 except (TypeError, ValueError):
  v = -1
 if v not in SLIDE_CHOICES:
  return "Slideshow: one of " + ", ".join(str(c) for c in SLIDE_CHOICES) + " seconds (0 = off)"
 if v != slideshow:
  slideshow = v
  shown_since = time.monotonic()
  save_settings()

def set_brightness(value):
 global brightness, brightness_changed
 try:
  brightness = min(1.0, max(0.0, float(value)))
  brightness_changed = True
 except:
  pass
 save_settings()



def _phone_values():
 names = list_images()
 items = []
 for n in names:
  try:
   size = os.stat("images/" + n)[6]
  except OSError:
   size = 0
  items.append({"name": n, "size": size, "fit": fits.get(n, "fit"), "copy": has_src(n)})
 return {"brightness": brightness, "selected_gif": selected_gif, "slideshow": slideshow,

"images": {"width": display.width, "height": display.height, "items": items},
"_options": {"selected_gif": [[n, n] for n in names]}}

def _phone_set(key, value):
 if key == "brightness":
  set_brightness(value)
  return settings_error
 if key == "selected_gif":
  if value not in list_images():
   return "No such image"
  return select_image(value) or settings_error
 if key == "images":
  return "Pictures are sent with /system/app-upload"
 if key == "slideshow":
  return set_slideshow(value) or settings_error
 return "Not a setting of this app"



def _phone_upload(params, path):
 name = safe_name(params.get("name", ""))
 if not name:
  return "Only .gif files"
 src = params.get("copy") in ("1", "true")
 r = store_image(name, path, src, params.get("fit"))
 if not r.get("ok"):
  return r.get("error", "Upload failed")
 if settings_error:
  r["warning"] = settings_error
 r.pop("ok", None)
 return r

def _phone_action(action, body):
 name = safe_name(str(body.get("name", "")))
 if action == "delete":
  if not name or name not in list_images():
   return "No such image"
  return delete_image(name)
 return "Unknown action"

def _phone_file(params):

 name = safe_name(params.get("name", ""))
 if not name:
  return None
 return app_dir() + "/" + (SRC if params.get("copy") in ("1", "true") else "images/") + name

try:
 import app_settings
 app_settings.hook = {"get": _phone_values, "set": _phone_set,
"upload": _phone_upload, "action": _phone_action, "file": _phone_file}
except ImportError: pass






_steps_cache = None

def panel_steps():
 global _steps_cache
 import load_screen
 depth = getattr(load_screen, "_bit_depth", 5)
 key = (brightness_factor(), depth)
 if _steps_cache and _steps_cache[0] == key:
  return _steps_cache[1]
 sw = lambda v: ((v & 255) << 8) | (v >> 8)
 src = displayio.Bitmap(64, 1, 65536)
 dst = displayio.Bitmap(64, 1, 65536)
 blk = displayio.Bitmap(64, 1, 65536)
 for i in range(64):
  src[i, 0] = sw((i >> 1) << 11 | i << 5 | (i >> 1))
 bitmaptools.alphablend(dst, src, blk, displayio.Colorspace.RGB565_SWAPPED, factor_1=key[0])
 out = {}
 for ch, bits, shift in (("r", 5, 11), ("g", 6, 5), ("b", 5, 0)):
  drop = max(0, bits - depth)
  steps, last = [], None
  for i in range(64 if bits == 6 else 32):
   c = i if bits == 6 else i * 2
   level = ((sw(dst[c, 0]) >> shift) & ((1 << bits) - 1)) >> drop
   lo = i << (8 - bits)
   if level != last:
    steps.append([lo, lo + (1 << (8 - bits)) - 1])
    last = level
   else:
    steps[-1][1] = lo + (1 << (8 - bits)) - 1
  out[ch] = steps
 del src, dst, blk
 _steps_cache = (key, (depth, out))
 return _steps_cache[1]

def brightness_factor():

 return (brightness ** 0.5) * MAX_GIF_BRIGHTNESS

def apply_brightness(dst, src, black, value):


 if not 0.0 <= value <= 1.0:
  raise ValueError("Brightness must be between 0 and 1")
 bitmaptools.alphablend(
dst, src, black,
displayio.Colorspace.RGB565_SWAPPED,
factor_1=brightness_factor(),
)

def validate_image(path):

 gifio.OnDiskGif(path)
 gc.collect()

def load_gif(path):
 global odg, next_due, dim_bmp, black_bmp, shown_since, frames_shown
 new_odg = gifio.OnDiskGif(path)
 w = new_odg.bitmap.width
 h = new_odg.bitmap.height
 black = displayio.Bitmap(w, h, 65536)
 dim = displayio.Bitmap(w, h, 65536)
 delay = new_odg.next_frame()
 apply_brightness(dim, new_odg.bitmap, black, brightness)
 tile = displayio.TileGrid(
dim,
pixel_shader=displayio.ColorConverter(
input_colorspace=displayio.Colorspace.RGB565_SWAPPED,
dither=True,
),
)
 odg = new_odg
 dim_bmp = dim
 black_bmp = black
 next_due = time.monotonic() + (delay or 0.1)
 shown_since = time.monotonic()
 frames_shown = 1
 return tile

def load_img(file=None, remember=True):


 global selected_gif, files, prompt_shown
 if file is None:
  files = list_images()
  if not files:
   raise RuntimeError("No images in images/")
  file = "images/" + files[_index % len(files)]
 name = file.split("/")[-1]
 tile = load_gif(file)

 while len(splash) > 1:
  splash.pop()
 if prompt_shown:

  clearscreen(lines=True)
  prompt_shown = False
 splash.append(tile)
 if name != selected_gif:
  selected_gif = name
  if remember:
   save_settings()
 return name
def show_upload_prompt():


 global odg, prompt_shown
 odg = None
 while len(splash) > 1:
  splash.pop()
 clearscreen(lines=True)
 pcenter([("Upload image", "orange")])
 prompt_shown = True

if not list_images():
 show_upload_prompt()
else:
 load_img()
time.sleep(0.5)

def slide_due(now):
 return slideshow and now - shown_since >= slideshow

def slide_next(now):



 global _index, shown_since
 names = list_images()
 if len(names) < 2:
  shown_since = now
  return False
 _index = (_index + 1) % len(names)
 try:
  load_img(remember=False)
  return True
 except Exception as e:
  print("slideshow:", e)
  shown_since = now
  return False





IMAGE_SAVE = 10
image_due = False
image_save_at = None
count_at = 0.0

def double_hook():
 global image_due
 image_due = True

def offer_double(now):


 global count_at
 if now < count_at: return
 count_at = now + 2
 sys.modules["load_settings"].double_hook = double_hook if len(list_images()) > 1 else None

def next_image(now):
 global image_due, image_save_at
 image_due = False
 if slide_next(now) and not slideshow: image_save_at = now + IMAGE_SAVE

while not exit:
 ampule.listen(socket)
 time.sleep(0.01)
 if reload_pending:
  reload_pending = False
  try:
   if list_images():
    load_img()
   else:
    show_upload_prompt()
  except Exception as e:
   print("reload failed:", e)
 now = time.monotonic()
 if odg is not None and now >= next_due:


  count = odg.frame_count
  if not (count > 1 and slide_due(now) and frames_shown % count == 0 and slide_next(now)):
   try:
    delay = odg.next_frame()
    frames_shown += 1
    next_due = now + (delay or 0.1)
    apply_brightness(dim_bmp, odg.bitmap, black_bmp, brightness)
   except Exception as e:
    print("next_frame error:", e)
    next_due = now + 1.0
 if odg is not None and odg.frame_count <= 1 and slide_due(now):
  slide_next(now)
 if brightness_changed:
  brightness_changed = False
  try:
   if odg is not None:
    apply_brightness(dim_bmp, odg.bitmap, black_bmp, brightness)
  except Exception as e:
   print("brightness error:", e)
 offer_double(now)
 if image_due:
  next_image(now)
 elif image_save_at is not None and now >= image_save_at:
  image_save_at = None
  save_settings()
 refresh()


 if check_if_button_pressed() == 2:
  if image_save_at is not None: save_settings()
  sys.exit()
