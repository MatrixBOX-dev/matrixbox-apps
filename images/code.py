from __main__ import *
from load_screen import *
import sys, board, json, gc
import bitmaptools
import gifio
import time
from check_button import check_if_button_pressed

# Shows the GIFs in images/ (gifio). The page scales every picture and GIF to
# the panel and uploads it as a GIF of the panel's size.
# Uploads go through the file manager's chunked upload route (see gif.html);
# this file only checks, stores and shows the uploaded file.

IMAGE_EXTS = (".gif",)
exit = False
brightness = 1.0  # 0.0-1.0
MAX_GIF_BRIGHTNESS = 0.5
selected_gif = None
odg = None           # OnDiskGif being played
next_due = 0.0       # monotonic time when the GIF's next frame is due
dim_bmp = None       # RAM copy of the GIF frame, after brightness
black_bmp = None
brightness_changed = False
reload_pending = False
SLIDE_CHOICES = (0, 3, 5, 10, 30)
slideshow = 0        # seconds per image, 0 = off. Each image is shown at least this long and an
                     # animated GIF always plays to its end before the next image comes.
shown_since = 0.0    # monotonic time the image on the panel came
frames_shown = 0     # frames of it played since then
prompt_shown = False # "Upload image" is on the panel
clock_window = displayio.TileGrid(window, pixel_shader=palette)
splash = displayio.Group(scale=1)
splash.append(clock_window)
display.root_group = splash
clearscreen()
for _d in ("images", "images/.src"):
    # images/.src keeps a copy of each picture in its own shape (a bit bigger than the panel),
    # so the page can make the shown image again when "Whole picture"/"Fill the panel" changes.
    try:
        os.stat(_d)
    except OSError:
        os.mkdir(_d)
SRC = "images/.src/"
fits = {}            # name -> "fit" or "fill": how the shown image was made from its copy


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
    # request.params values are still URL-encoded, so decode them here.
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
                                 # how bright the panel is compared with Full, for the page's preview
                                 "level": brightness_factor() / MAX_GIF_BRIGHTNESS,
                                 # bit depth and the panel's colour steps, for Smooth shades
                                 "depth": panel_steps()[0], "steps": panel_steps()[1]}))

@ampule.route("/gifs/file", method="GET")
def webinterface_image_file(request):
    # The page's preview of the image on the panel (or, with src=1, the copy the page makes it from).
    # The whole file is read at once: the board has the RAM for it.
    name = safe_name(ampule.url_decoder(request.params.get("name", "")))
    if not name:
        return (404, {}, "")
    try:
        with open((SRC if request.params.get("src") else "images/") + name, "rb") as f:
            data = f.read()
    except OSError:
        return (404, {}, "")
    # An upload can replace a file under the same name, so the browser asks again every time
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
    # Returns the absolute path the browser uploads to (/system/fm/upload).
    # The upload goes to a ".part" name, which list_images() ignores, so a
    # half-sent file never shows up in the list.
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
    # Keeps an uploaded file (web page and phone app): the copy (src) in images/.src, else the image,
    # checked, then shown. fit: the shape it was made in ("fit"/"fill"), None when it has no copy.
    global _index, files
    folder = SRC if src else "images/"
    final = folder + name
    try:
        os.stat(part)
    except OSError:
        return {"ok": False, "error": "Upload not found"}
    try:
        if not src:          # the copy is never shown; the page checks it when it reads it
            validate_image(part)
    except Exception as e:
        print("Upload check failed:", e)
        try:
            os.remove(part)
        except OSError:
            pass
        return {"ok": False, "error": "Not a valid image: " + str(e)}
    # The file is valid, so it can replace an existing file of the same name.
    try:
        os.remove(final)     # rename does not overwrite on this firmware
    except OSError:
        pass
    os.rename(part, final)
    if src:
        return {"ok": True}
    if fit in ("fit", "fill"):
        fits[name] = fit
    else:
        # Sent as it is (it already had the panel's size): no copy, nothing to switch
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
    # Removes an image and its copy; returns an error text or None (web page and phone app).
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
        # The loop switches to another image: the open file is gone.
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
    # Shows images/<name>; returns an error text or None (web page and phone app).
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
        shown_since = time.monotonic()      # the image on the panel now gets the full time
        save_settings()

def set_brightness(value):
    global brightness, brightness_changed
    try:
        brightness = min(1.0, max(0.0, float(value)))
        brightness_changed = True
    except:
        pass
    save_settings()

# The phone app shows and changes the settings through the system (lib/app_settings.py,
# system 1.031 and later), by the keys in settings.json.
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
            # the phone's images screen: the panel's size (pictures are made for it) and the images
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

# Files from the phone app (system 1.044, lib/app_settings.py). The phone makes the pictures itself,
# as the web page does: a GIF of the panel's size (name, fit) and, before it, the copy (copy=1).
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
    # The shown image, or with copy=1 the copy it is made from (for the shape switch)
    name = safe_name(params.get("name", ""))
    if not name:
        return None
    return app_dir() + "/" + (SRC if params.get("copy") in ("1", "true") else "images/") + name

try:
    import app_settings
    app_settings.hook = {"get": _phone_values, "set": _phone_set,
                         "upload": _phone_upload, "action": _phone_action, "file": _phone_file}
except ImportError: pass      # a system before 1.031


# The steps the panel really shows for each colour at the present brightness and bit depth, for
# the page's "Smooth shades" (dithering). Measured by running the same alphablend the board uses
# on a test strip, because its scaling is not simply value * factor. Per channel: one [lowest,
# highest] 8-bit value per step, dark to light. Kept until brightness or bit depth changes.
_steps_cache = None

def panel_steps():
    global _steps_cache
    import load_screen
    depth = getattr(load_screen, "_bit_depth", 5)
    key = (brightness_factor(), depth)
    if _steps_cache and _steps_cache[0] == key:
        return _steps_cache[1]
    sw = lambda v: ((v & 255) << 8) | (v >> 8)          # RGB565_SWAPPED byte order
    src = displayio.Bitmap(64, 1, 65536)
    dst = displayio.Bitmap(64, 1, 65536)
    blk = displayio.Bitmap(64, 1, 65536)
    for i in range(64):
        src[i, 0] = sw((i >> 1) << 11 | i << 5 | (i >> 1))
    bitmaptools.alphablend(dst, src, blk, displayio.Colorspace.RGB565_SWAPPED, factor_1=key[0])
    out = {}
    for ch, bits, shift in (("r", 5, 11), ("g", 6, 5), ("b", 5, 0)):
        drop = max(0, bits - depth)                      # the panel keeps the top `depth` bits
        steps, last = [], None
        for i in range(64 if bits == 6 else 32):
            c = i if bits == 6 else i * 2                # pixel i holds g = i, r = b = i >> 1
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
    # The square root keeps the lower presets visible.
    return (brightness ** 0.5) * MAX_GIF_BRIGHTNESS

def apply_brightness(dst, src, black, value):
    # bitmaptools.blit() from an on-disk bitmap crashes the board with no
    # Python exception (adafruit/circuitpython#5916), so use alphablend.
    if not 0.0 <= value <= 1.0:
        raise ValueError("Brightness must be between 0 and 1")
    bitmaptools.alphablend(
        dst, src, black,
        displayio.Colorspace.RGB565_SWAPPED,
        factor_1=brightness_factor(),
    )

def validate_image(path):
    # Raises if `path` is not a playable GIF. Nothing is shown.
    gifio.OnDiskGif(path)
    gc.collect()

def load_gif(path):
    global odg, next_due, dim_bmp, black_bmp, shown_since, frames_shown
    new_odg = gifio.OnDiskGif(path)
    w = new_odg.bitmap.width
    h = new_odg.bitmap.height
    black = displayio.Bitmap(w, h, 65536)
    dim = displayio.Bitmap(w, h, 65536)
    delay = new_odg.next_frame()    # first frame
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
    # Shows `file`, or the selected image in images/ when none is given. remember=False (slideshow
    # steps): the image is not written to the settings file, so the flash is not written every few seconds.
    global selected_gif, files, prompt_shown
    if file is None:
        files = list_images()
        if not files:
            raise RuntimeError("No images in images/")
        file = "images/" + files[_index % len(files)]
    name = file.split("/")[-1]
    tile = load_gif(file)
    # The new tile is ready: swap it in.
    while len(splash) > 1:
        splash.pop()
    if prompt_shown:
        # Take "Upload image" away, or it shows around an image smaller than the panel.
        clearscreen(lines=True)
        prompt_shown = False
    splash.append(tile)
    if name != selected_gif:
        selected_gif = name
        if remember:
            save_settings()
    return name
def show_upload_prompt():
    # No images: "Upload image" in orange in the middle of the panel. The text is drawn anew
    # each time (pprint added a new line every time the last image was deleted).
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
    # Slideshow: the next image. An animation comes here only when its last frame has had its time
    # (all its frames, or whole rounds of them), a one-frame picture when its seconds are up.
    # True when another image is shown now.
    global _index, shown_since
    names = list_images()
    if len(names) < 2:
        shown_since = now
        return False
    _index = (_index + 1) % len(names)
    try:
        load_img(remember=False)      # starts the new image's time once it is on the panel
        return True
    except Exception as e:
        print("slideshow:", e)
        shown_since = now
        return False

# A double press on the button (system 1.061): the next image. The system's call only notes it; the main
# loop changes the image. It is saved as the image to show when it has been left alone for IMAGE_SAVE
# seconds (the display goes dark for a moment at a write), or when the app closes; not while the
# slideshow runs, as with its own steps.
IMAGE_SAVE = 10
image_due = False
image_save_at = None
count_at = 0.0

def double_hook():
    global image_due
    image_due = True

def offer_double(now):
    # Only while there is another image to change to: else a short press need not wait. (Images come
    # and go from the page and the phone app: counted now and then.)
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
        # Each GIF frame stays for its own delay (a GIF frame delay is in
        # seconds); the loop used to advance a frame on every pass.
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

    # Only the hold: a short press switches the display off and on, and is the system's (1.059)
    if check_if_button_pressed() == 2:
        if image_save_at is not None: save_settings()     # closed soon after a double press
        sys.exit()
