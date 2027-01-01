import json, time, gc, math, os, struct
import storage
import displayio
from __main__ import *
import load_settings
from check_button import check_if_button_pressed
import sys as _sys



_sched = _sys.modules.get("screen_schedule")
def asleep(): return _sched is not None and _sched.dark()
from web_interface import navbar as web_navbar, css as web_css, _html_cls


try: from web_interface import css_link as web_css_link
except ImportError: web_css_link = None












import load_screen
import mxdraw
window = load_screen.window
display = load_screen.display
palette = load_screen.palette
matrix = load_screen.matrix
rf_group = load_screen.rf_group
tile_groupgroup = load_screen.tile_groupgroup

microcontroller.cpu.frequency = 240000000
























_DIM_FACTOR = 3
_DIM_MIN = 22
_ORIGINAL_PALETTE = {
0: (0, 0, 0), 1: (50, 50, 0), 2: (15, 15, 15), 3: (0, 59, 122),
4: (100, 0, 0), 5: (20, 20, 20), 6: (20, 20, 40), 7: (0, 100, 10),
8: (0, 0, 100), 9: (0, 30, 3), 11: (50, 30, 0), 12: (0, 0, 100),
}
def _dim_rgb(rgb):
 if all(c == 0 for c in rgb):
  return rgb
 scaled = tuple(c / _DIM_FACTOR for c in rgb)
 if max(scaled) >= _DIM_MIN:
  return tuple(round(c) for c in scaled)
 factor = _DIM_MIN / max(rgb)
 return tuple(round(c * factor) for c in rgb)

for _i, _rgb in _ORIGINAL_PALETTE.items():
 palette[_i] = _dim_rgb(_rgb)
del _i, _rgb






palette[6] = (32, 32, 32)




_ROADS_GREY = (16, 16, 16)



_WEAK_2X = "S3-Zero" in os.uname().machine and display.width * display.height >= 128 * 64
_land = 32

def _show():






 global _land
 br = _sys.modules.get("brightness") if _WEAK_2X else None
 if br and hasattr(br, "look"):
  f = br.factor()
  h = 8 - min(5, load_screen._bit_depth)
  level = lambda v: max(1, int((v >> h) * f + 0.5))
  v = 32
  while v < 128 and level(v) <= level(_ROADS_GREY[0]): v += 8
  if v != _land:
   _land = v
   palette[6] = (v, v, v)
  br.look()
 display.refresh()



SETTINGS_FILE = "flights_settings.json"
REFRESH_CHOICES = (120, 300, 600)
MAX_PLANES_CHOICES = (5, 10, 15, 20, 30, 50, 0)

def _nearest(v, choices, standard):

 try: v = float(v)
 except Exception: return standard
 return min(choices, key=lambda c: abs(c - v))





COUNTRIES = {
"se": ("Sweden", "https://api.swedavia.se/flightinfo/v2"),
}


NO_KEY_ERR = "no API key"

DEFAULT_SETTINGS = {
"mode": "map",
"country": "se",
"airport": "ARN",
"refresh": 120,
"max_planes": 0,
"hide_ground": 0,
"api_key": "",
"font": "small",
"show_title": 1,
"tz_offset": 1,

"map_lat": 59.0406,
"map_lon": 15.0293,
"map_zoom": 5,
"map_radius_nm": 150,




"opensky_client_id": "",
"opensky_client_secret": "",
}

settings_pv = dict(DEFAULT_SETTINGS)




settings_note = ""


MAP_PROXY_URL = "http://data.t-skylt.se:8099"

SETTINGS_TMP = SETTINGS_FILE + ".new"
_saved = None

def _fs_readonly():
 try:
  return storage.getmount("/").readonly
 except Exception:
  return False

def save_settings():








 global settings_note, _saved
 data = json.dumps(settings_pv)
 if data == _saved:


  return True, settings_note
 if _fs_readonly():
  settings_note = "NOT SAVED: filesystem is read-only (USB drive mode). Reboot the MatrixBOX without holding the button."
  print("flights:", settings_note)
  return False, settings_note
 err = "unknown error"
 for attempt in range(2):
  try:
   with open(SETTINGS_TMP, "w") as f:
    f.write(data)
   with open(SETTINGS_TMP) as f:
    if f.read() != data:
     raise OSError("read-back mismatch")
   try: os.remove(SETTINGS_FILE)
   except OSError: pass
   os.rename(SETTINGS_TMP, SETTINGS_FILE)
   _saved = data
   settings_note = "Settings saved."
   return True, settings_note
  except Exception as e:
   err = type(e).__name__ + " " + str(e)
   print("flights save_settings error (attempt", attempt, "):", err)
 settings_note = "NOT SAVED: " + err
 return False, settings_note

def load_pv_settings():
 global settings_note, _saved
 saved = None
 why = ""


 for name in (SETTINGS_FILE, SETTINGS_TMP):
  try:
   with open(name) as f:
    saved = json.load(f)
   break
  except Exception as e:
   why = why or (name + ": " + type(e).__name__)
 if saved is not None:
  for k in DEFAULT_SETTINGS:
   if k in saved:
    settings_pv[k] = saved[k]
  settings_note = "Loaded saved settings."
 else:
  settings_note = "Using defaults (" + why + ")"
 print("flights:", settings_note, "mode =", settings_pv["mode"])

 settings_pv["mode"] = "map"
 settings_pv["refresh"] = _nearest(settings_pv.get("refresh"), REFRESH_CHOICES, 120)
 settings_pv["max_planes"] = _nearest(settings_pv.get("max_planes"), MAX_PLANES_CHOICES, 0)

 for k in ("api_key", "airport"):
  settings_pv[k] = ampule.url_decoder(str(settings_pv.get(k, "")))


 if saved is not None and saved == settings_pv:
  _saved = json.dumps(settings_pv)

load_pv_settings()



DISPLAY_WIDTH  = load_screen.display.width
DISPLAY_HEIGHT = load_screen.display.height

_FONT_MAP  = {"mini": font_mini, "small": font_small, "large": font_large}
_COLOR_MAP = {"white": 5, "yellow": 1, "red": 4, "green": 7, "black": 0, "orange": 11}
_MODE_LABEL = {"departures": "DEP", "arrivals": "ARR", "both": "D+A"}

def _cur_font():
 return _FONT_MAP.get(settings_pv.get("font", "small"), font_small)

def _row_height():

 fh = _cur_font()["fontheight"]
 return fh + (1 if settings_pv.get("font") == "mini" else 0)

def _rows():
 return DISPLAY_HEIGHT // _row_height()

def _render_row(string, y_px, color="white", font=None):

 if font is None:
  font = _cur_font()
 fh  = font["fontheight"]
 c   = _COLOR_MAP.get(color, 5)
 px  = 0
 for ch in str(string):
  if ch not in font:
   if ch == " ":
    px += max(2, fh // 2)
   if px >= window.width:
    break
   continue
  gw = font[ch][0]
  t = 1 if c == 0 else 0
  g = mxdraw.glyph(font, ch, c, t)
  if g is not None: mxdraw.blit(window, g, px, y_px, t)
  px += gw
  if px >= window.width:
   break



_CITY = {
"ARN":"Stockholm", "CPH":"Copenhagen", "OSL":"Oslo",     "HEL":"Helsinki",
"LHR":"London",    "LGW":"Gatwick",    "STN":"Stansted",  "MAN":"Manchester",
"CDG":"Paris",     "ORY":"Paris-Orly",  "AMS":"Amsterdam","BRU":"Brussels",
"FRA":"Frankfurt", "MUC":"Munich",      "DUS":"Dusseldorf","HAM":"Hamburg",
"MAD":"Madrid",    "BCN":"Barcelona",   "LIS":"Lisbon",   "OPO":"Porto",
"FCO":"Rome",      "MXP":"Milan",       "VCE":"Venice",   "NAP":"Naples",
"ATH":"Athens",    "IST":"Istanbul",    "DXB":"Dubai",    "DOH":"Doha",
"JFK":"New York",  "EWR":"Newark",      "BOS":"Boston",   "ORD":"Chicago",
"LAX":"Los Angeles","SFO":"San Francisco","YYZ":"Toronto","YVR":"Vancouver",
"NRT":"Tokyo",     "HND":"Tokyo-Haneda","ICN":"Seoul",    "PEK":"Beijing",
"PVG":"Shanghai",  "SIN":"Singapore",   "BKK":"Bangkok",  "KUL":"Kuala Lumpur",
"SYD":"Sydney",    "MEL":"Melbourne",   "DEN":"Denver",   "MIA":"Miami",
"GVA":"Geneva",    "ZRH":"Zurich",      "VIE":"Vienna",   "PRG":"Prague",
"WAW":"Warsaw",    "BUD":"Budapest",    "BEG":"Belgrade", "SOF":"Sofia",
"OTP":"Bucharest", "KBP":"Kyiv",        "LED":"St Petersburg","SVO":"Moscow",
"TXL":"Berlin",    "BER":"Berlin",      "CGN":"Cologne",  "STR":"Stuttgart",
"PMI":"Mallorca",  "AGP":"Malaga",      "ALC":"Alicante", "TFS":"Tenerife",
"LPA":"Gran Canaria","HER":"Heraklion",  "RHO":"Rhodes",  "CFU":"Corfu",
"SKG":"Thessaloniki","JMK":"Mykonos",   "JSI":"Skiathos", "KGS":"Kos",
"RIX":"Riga",      "TLL":"Tallinn",     "VNO":"Vilnius",  "GDN":"Gdansk",
}
flights = []
last_fetch = 0
fetch_error = ""



planes = []
last_planes_fetch = 0
planes_error = ""
basemap_error = ""




last_planes_raw_count = None
last_planes_bbox = None






last_opensky_rate_remaining = None
last_opensky_rate_retry_after = None




_planes_fetched_at = 0.0





_planes_viewport_key = None

def _viewport_key():
 return (round(settings_pv.get("map_lat", 0), 4),
round(settings_pv.get("map_lon", 0), 4),
settings_pv.get("map_zoom", 8))



_utc_epoch = 0
_utc_mono  = 0.0

_MONTHS = {"Jan":1,"Feb":2,"Mar":3,"Apr":4,"May":5,"Jun":6,
"Jul":7,"Aug":8,"Sep":9,"Oct":10,"Nov":11,"Dec":12}

def _sync_time(date_hdr):


 global _utc_epoch, _utc_mono
 try:
  p = date_hdr.split()
  hh, mi, ss = [int(x) for x in p[4].split(":")]
  _utc_epoch = time.mktime(
(int(p[3]), _MONTHS[p[2]], int(p[1]), hh, mi, ss, 0, 0, 0))
  _utc_mono  = time.monotonic()
  return True
 except:
  return False

def _local_epoch():


 off = settings_pv.get("tz_offset", 0) * 3600
 if _utc_epoch:
  return _utc_epoch + off + int(time.monotonic() - _utc_mono)
 return time.mktime(time.localtime()) + off

def _local_now():

 return time.localtime(_local_epoch())

def _date_str(t):
 return "{:04d}-{:02d}-{:02d}".format(t[0], t[1], t[2])

def _now_hhmm():

 try:
  t = _local_now()
  return "{:02d}:{:02d}".format(t[3], t[4])
 except:
  return ""

def _filter_future(raw, now_hhmm):

 if not now_hhmm:
  return raw
 result = []
 for f in raw:
  if f["time"] >= now_hhmm:
   result.append(f)
 return result

def _utc_to_local_hhmm(t_val):

 try:
  h = (int(t_val[11:13]) + settings_pv.get("tz_offset", 0)) % 24
  return "{:02d}:".format(h) + t_val[14:16]
 except:
  return "??:??"

def _base_endpoint():


 return COUNTRIES.get(settings_pv.get("country", "se"), COUNTRIES["se"])[1]





































_pool = globals().get("pool")
_session = None

def _get_session():
 global _pool, _session
 if _pool is None:
  import socketpool
  _pool = socketpool.SocketPool(wifi.radio)
 if _session is None:
  import ssl
  import adafruit_requests as requests_lib
  _session = requests_lib.Session(_pool, ssl.create_default_context())
 return _session

def _invalidate_session():




















 global _session
 _session = None
 if _pool is not None:
  try:
   import adafruit_connection_manager
   adafruit_connection_manager.connection_manager_close_all(_pool)
  except Exception as e:
   print("flights socket cleanup error:", type(e).__name__, e)

def _release_sockets():













 if _pool is None:
  return
 try:
  import adafruit_connection_manager
  adafruit_connection_manager.connection_manager_close_all(_pool)
 except Exception:
  pass
 gc.collect()















_basemap_cache_key = None
_basemap_data = None



_basemap_dirty = True
_basemap_next_try = 0

def _basemap_key():
 return [round(settings_pv.get("map_lat", 0), 4),
round(settings_pv.get("map_lon", 0), 4),
_zoom(),
DISPLAY_WIDTH, DISPLAY_HEIGHT]

def fetch_basemap(force=False):




 global basemap_error, _basemap_cache_key, _basemap_dirty, _basemap_next_try
 global _basemap_data
 proxy = MAP_PROXY_URL

 key = _basemap_key()
 if not force and _basemap_data is not None and _basemap_cache_key == key:
  return True
 if not force and time.monotonic() < _basemap_next_try:
  return False
 _basemap_next_try = 0

 r = None
 try:
  session = _get_session()

  url = "{}/basemap?lat={}&lon={}&zoom={}&w={}&h={}&grayscale=1".format(
proxy, key[0], key[1], key[2], key[3], key[4])
  r = session.get(url, timeout=20)
  if r.status_code != 200:
   basemap_error = "HTTP " + str(r.status_code)
   _basemap_next_try = time.monotonic() + 10
   return False
  data = r.content
  r.close()
  r = None
  if data[0:2] != b"BM":
   raise ValueError("proxy did not return a BMP")
  _basemap_data = data
  _basemap_cache_key = key
  _basemap_dirty = True
  basemap_error = ""
  return True
 except Exception as e:
  basemap_error = str(e)
  _basemap_next_try = time.monotonic() + 10
  _invalidate_session()
  print("flights basemap fetch error:", type(e).__name__, e)
  return False
 finally:



  if r is not None:
   try: r.close()
   except Exception: pass
  _release_sockets()









OPENSKY_TOKEN_URL = ("https://auth.opensky-network.org/auth/realms/"
"opensky-network/protocol/openid-connect/token")


_OPENSKY_TOKEN_MARGIN_S = 60

_opensky_token = None
_opensky_token_expiry = 0.0
_opensky_auth_error = ""

def _url_form_encode(s):





 out = []
 for ch in str(s):
  if ch.isalpha() or ch.isdigit() or ch in "-_.~":
   out.append(ch)
  elif ch == " ":
   out.append("+")
  else:
   for b in ch.encode("utf-8"):
    out.append("%{:02X}".format(b))
 return "".join(out)

def _opensky_invalidate_token():
 global _opensky_token, _opensky_token_expiry
 _opensky_token = None
 _opensky_token_expiry = 0.0

def _get_opensky_token():




 global _opensky_token, _opensky_token_expiry, _opensky_auth_error
 client_id     = settings_pv.get("opensky_client_id", "").strip()
 client_secret = settings_pv.get("opensky_client_secret", "").strip()
 if not client_id or not client_secret:
  _opensky_invalidate_token()
  _opensky_auth_error = ""
  return None
 now = time.monotonic()
 if _opensky_token and now < _opensky_token_expiry:
  return _opensky_token
 r = None
 try:
  session = _get_session()
  body = "grant_type=client_credentials&client_id={}&client_secret={}".format(
_url_form_encode(client_id), _url_form_encode(client_secret))
  r = session.post(OPENSKY_TOKEN_URL, data=body,
headers={"Content-Type": "application/x-www-form-urlencoded"},
timeout=15)
  if r.status_code != 200:
   _opensky_auth_error = "auth HTTP " + str(r.status_code)
   _opensky_invalidate_token()
   return None
  resp = r.json()
  r.close()
  r = None
  token = resp.get("access_token")
  if not token:
   _opensky_auth_error = "auth: no access_token in response"
   _opensky_invalidate_token()
   return None
  expires_in = resp.get("expires_in") or 1800
  _opensky_token = token
  _opensky_token_expiry = now + max(10, int(expires_in) - _OPENSKY_TOKEN_MARGIN_S)
  _opensky_auth_error = ""
  return token
 except Exception as e:
  _opensky_auth_error = "auth: " + type(e).__name__ + " " + str(e)
  _opensky_invalidate_token()
  _invalidate_session()
  print("flights OpenSky auth error:", type(e).__name__, e)
  return None
 finally:
  if r is not None:
   try: r.close()
   except Exception: pass
  _release_sockets()

_direct_at = 0

def _planes_from_server():



 r = None
 try:
  lamin, lomin, lamax, lomax = _viewport_bbox()
  url = "{}/planes?rows=1&max={}&lamin={}&lomin={}&lamax={}&lomax={}{}".format(
MAP_PROXY_URL, _PLANE_MAX, lamin, lomin, lamax, lomax,
"&ground=0" if settings_pv.get("hide_ground") else "")
  r = _get_session().get(url, timeout=15)
  if r.status_code != 200:
   return None
  data = r.json()
  r.close()
  r = None

  out = [{"lat": float(a[0]), "lon": float(a[1]), "track": float(a[2]), "velocity": float(a[3]),
"icao": "", "ground": bool(a[4]), "kind": 1 if a[5] == "h" else 2 if a[5] == "p" else 0}
for a in data["planes"]]
  return out, float(data.get("age", 0))
 except Exception as e:
  _invalidate_session()
  print("flights server planes error:", type(e).__name__, e)
  return None
 finally:
  if r is not None:
   try: r.close()
   except Exception: pass
  _release_sockets()

def _fetch_kinds(new):



 near = [p for p in new if p["icao"] and len(p["icao"]) == 6][:_KINDS_MAX]
 if not near: return
 old = {p["icao"]: p["kind"] for p in planes if p["kind"]}
 for p in near: p["kind"] = old.get(p["icao"], 0)
 r = None
 try:
  r = _get_session().get(MAP_PROXY_URL + "/types?ids=" + "".join([p["icao"] for p in near]), timeout=10)
  if r.status_code == 200:
   kinds = r.text
   if len(kinds) == len(near):
    for p, k in zip(near, kinds): p["kind"] = "-hp".find(k) if k in "hp" else 0
 except Exception as e:
  _invalidate_session()
  print("flights kinds fetch error:", type(e).__name__, e)
 finally:
  if r is not None:
   try: r.close()
   except Exception: pass

def fetch_planes():









 global planes, planes_error, last_planes_fetch, last_planes_raw_count
 global last_planes_bbox, _planes_fetched_at, _planes_viewport_key
 global last_opensky_rate_remaining, last_opensky_rate_retry_after, _direct_at
 got = _planes_from_server()
 if got is not None:
  out, age = got

  lat0, lon0 = settings_pv["map_lat"], settings_pv["map_lon"]
  k = math.cos(math.radians(lat0))
  out.sort(key=lambda a: (a["lat"] - lat0) ** 2 + ((a["lon"] - lon0) * k) ** 2)
  planes = out
  planes_error = ""
  _planes_fetched_at = time.monotonic() - age
  _planes_viewport_key = _viewport_key()
  last_planes_raw_count = len(out)
  last_planes_bbox = tuple(round(v, 3) for v in _viewport_bbox())
  last_opensky_rate_remaining = last_opensky_rate_retry_after = None
  last_planes_fetch = time.monotonic()
  return


 if _direct_at and time.monotonic() - _direct_at < 600 and _planes_viewport_key == _viewport_key():
  last_planes_fetch = time.monotonic()
  return
 _direct_at = time.monotonic()
 r = None
 ok = False
 try:
  session = _get_session()
  lamin, lomin, lamax, lomax = _viewport_bbox()
  last_planes_bbox = (round(lamin, 3), round(lomin, 3), round(lamax, 3), round(lomax, 3))
  url = "https://opensky-network.org/api/states/all?lamin={}&lomin={}&lamax={}&lomax={}".format(
lamin, lomin, lamax, lomax)
  token = _get_opensky_token()
  headers = {"Authorization": "Bearer " + token} if token else {}
  r = session.get(url, headers=headers, timeout=15)
  if r.status_code == 401 and token:



   r.close()
   r = None
   _opensky_invalidate_token()
   token = _get_opensky_token()
   r = session.get(url, headers={"Authorization": "Bearer " + token} if token else {},
timeout=15)



  rl = r.headers.get("x-rate-limit-remaining")
  last_opensky_rate_remaining = int(rl) if rl is not None and rl.lstrip("-").isdigit() else None
  ra = r.headers.get("x-rate-limit-retry-after-seconds")
  last_opensky_rate_retry_after = int(ra) if ra is not None and ra.lstrip("-").isdigit() else None
  if r.status_code == 200:
   data = r.json()
   r.close()
   r = None
   states = data.get("states") or []
   last_planes_raw_count = len(states)
   out = []



   for sv in states:
    try:
     sv_lon, sv_lat, sv_track = sv[5], sv[6], sv[10]
     if sv_lat is None or sv_lon is None:
      continue
     out.append({
"lat":      float(sv_lat),
"lon":      float(sv_lon),
"track":    float(sv_track or 0),
"velocity": float(sv[9] or 0),
"icao":     sv[0],
"ground":   bool(sv[8]),
"kind":     0,
})
    except:
     continue

   lat0, lon0 = settings_pv["map_lat"], settings_pv["map_lon"]
   k = math.cos(math.radians(lat0))
   out.sort(key=lambda a: (a["lat"] - lat0) ** 2 + ((a["lon"] - lon0) * k) ** 2)
   data = states = None
   _release_sockets()
   _fetch_kinds(out)
   planes = out
   planes_error = ""


   _planes_fetched_at = time.monotonic()
   _planes_viewport_key = _viewport_key()
   ok = True
  else:
   planes_error = "HTTP " + str(r.status_code)
   if r.status_code == 429 and last_opensky_rate_retry_after is not None:
    planes_error += " (retry after {}s)".format(last_opensky_rate_retry_after)
   last_planes_raw_count = None
 except Exception as e:
  planes_error = str(e)
  last_planes_raw_count = None
  _invalidate_session()
  print("flights planes fetch error:", type(e).__name__, e)
 finally:
  if r is not None:
   try: r.close()
   except Exception: pass
  _release_sockets()
 now = time.monotonic()
 if ok:
  last_planes_fetch = now
 else:




  last_planes_fetch = now - settings_pv["refresh"] + 5

_EARTH_RADIUS_M = 6371000.0

def _extrapolate_position(p, elapsed_s):








 velocity = p.get("velocity") or 0.0

 if p["ground"] or velocity <= 0 or elapsed_s <= 0:
  return p["lat"], p["lon"]
 dist_m = velocity * elapsed_s
 track_rad = math.radians(p["track"])
 dlat = (dist_m * math.cos(track_rad)) / _EARTH_RADIUS_M
 lat_rad = math.radians(p["lat"])
 dlon = (dist_m * math.sin(track_rad)) / (_EARTH_RADIUS_M * max(0.01, math.cos(lat_rad)))
 return p["lat"] + math.degrees(dlat), p["lon"] + math.degrees(dlon)





VIEW_OUT = 2
def _zoom():
 return max(2, int(settings_pv.get("map_zoom", 8)) - VIEW_OUT)

def _merc_xy(lat, lon, zoom):

 lat = max(min(lat, 85.05112878), -85.05112878)
 n = 256 * (2 ** zoom)
 x = (lon + 180.0) / 360.0 * n
 sin_lat = math.sin(math.radians(lat))
 y = (0.5 - math.log((1 + sin_lat) / (1 - sin_lat)) / (4 * math.pi)) * n
 return x, y

def _project(lat, lon):












 zoom = _zoom()
 cx, cy = _merc_xy(settings_pv.get("map_lat", 0), settings_pv.get("map_lon", 0), zoom)
 px, py = _merc_xy(lat, lon, zoom)
 return int(px - cx + DISPLAY_WIDTH / 2), int(py - cy + DISPLAY_HEIGHT / 2)

def _merc_to_latlon(x, y, zoom):

 n = 256 * (2 ** zoom)
 lon = x / n * 360.0 - 180.0



 z = math.pi * (1 - 2 * y / n)
 lat_rad = 2 * math.atan(math.exp(z)) - math.pi / 2
 return math.degrees(lat_rad), lon

def _viewport_bbox(pad=1.3):













 zoom = _zoom()
 lat0 = settings_pv.get("map_lat", 0)
 lon0 = settings_pv.get("map_lon", 0)
 cx, cy = _merc_xy(lat0, lon0, zoom)
 half_w = DISPLAY_WIDTH / 2 * pad
 half_h = DISPLAY_HEIGHT / 2 * pad
 lat1, lon1 = _merc_to_latlon(cx - half_w, cy - half_h, zoom)
 lat2, lon2 = _merc_to_latlon(cx + half_w, cy + half_h, zoom)
 lamin, lamax = min(lat1, lat2), max(lat1, lat2)
 lomin, lomax = min(lon1, lon2), max(lon1, lon2)
 max_deg = settings_pv.get("map_radius_nm", 150) / 60.0
 lamin = max(lamin, lat0 - max_deg)
 lamax = min(lamax, lat0 + max_deg)
 lomin = max(lomin, lon0 - max_deg)
 lomax = min(lomax, lon0 + max_deg)
 return lamin, lomin, lamax, lomax

def _draw_basemap():




















 palette[5] = _ROADS_GREY
 try:
  data = _basemap_data
  if data is None or data[0:2] != b"BM":
   raise ValueError("no basemap in memory")
  data_start = struct.unpack_from("<I", data, 10)[0]
  width      = struct.unpack_from("<i", data, 18)[0]
  height_raw = struct.unpack_from("<i", data, 22)[0]
  bpp        = struct.unpack_from("<H", data, 28)[0]
  compression = struct.unpack_from("<I", data, 30)[0]
  if bpp != 8 or compression != 0:
   raise ValueError("expected uncompressed 8-bit indexed BMP")
  top_down = height_raw < 0
  height = abs(height_raw)
  row_stride = (width + 3) & ~3



  w = min(width, DISPLAY_WIDTH)
  h = min(height, DISPLAY_HEIGHT)
  for row in range(h):
   file_row = row if top_down else (height - 1 - row)
   mxdraw.pixels(window, data, 0, row, w, 1, data_start + file_row * row_stride)
 except Exception as e:
  print("flights basemap draw error:", type(e).__name__, e)
  window.fill(0)
  return False
 return True































_PLANE_ICON_SIZE = 11
_PLANE_ICON_DIRS = 8
_PLANE_SLOTS = 20
_PLANE_MAX = 150



_PLANE_N = (
"...........",
".....#.....",
".....#.....",
".....#.....",
".....#.....",
"...#####...",
"..#######..",
".....#.....",
"....###....",
"...........",
"...........",
)
_PLANE_NE = (
"...........",
"...........",
"........#..",
".......#...",
"..#####....",
"....###....",
"..#.###....",
"...#..#....",
"....#.#....",
"...........",
"...........",
)



_HELI_N = (
"...........",
"..#.....#..",
"...#...#...",
"....###....",
"....###....",
"....###....",
"...#.#.#...",
"..#..#..#..",
".....#.....",
"....###....",
"...........",
)
_HELI_NE = (
"...........",
"......#....",
"......#....",
".....###...",
"...#######.",
".....###...",
"....#.#....",
".#.#..#....",
"..#........",
"...#.......",
"...........",
)

_PROP_N = (
"...........",
"...........",
"...........",
".....#.....",
"..#######..",
".....#.....",
".....#.....",
"....###....",
"...........",
"...........",
"...........",
)
_PROP_NE = (
"...........",
"...........",
"....#......",
".....#.#...",
".....##....",
".....###...",
"..#.#...#..",
"...#.......",
"....#......",
"...........",
"...........",
)

_KINDS = ((_PLANE_N, _PLANE_NE), (_HELI_N, _HELI_NE), (_PROP_N, _PROP_NE))
_KINDS_MAX = 200


_PLANE_COLOR = (80, 20, 0)
_GROUND_COLOR = (48, 16, 0)

def _rot90(rows):

 n = len(rows)
 return tuple("".join(rows[n - 1 - x][y] for x in range(n)) for y in range(n))

def _plane_patterns(n, ne):

 out = []
 for _ in range(4):
  out.append(n)
  out.append(ne)
  n, ne = _rot90(n), _rot90(ne)
 return out

_plane_bitmap = None
_plane_palette = None
_plane_tilegrids = []
_plane_size = _PLANE_ICON_SIZE

def _remove_plane_layer():



 global _plane_bitmap
 while len(tile_groupgroup) > 1:
  tile_groupgroup.pop()
 _plane_tilegrids.clear()
 _plane_bitmap = None

def _init_plane_sprites():





 global _plane_bitmap, _plane_tilegrids, _plane_size, _plane_palette
 if _plane_bitmap is not None:
  return
 _remove_plane_layer()
 size = _PLANE_ICON_SIZE
 _plane_size = size

 _plane_bitmap = displayio.Bitmap(size * _PLANE_ICON_DIRS, size * 2 * len(_KINDS), 3)
 for k, (north, northeast) in enumerate(_KINDS):
  for d, pattern in enumerate(_plane_patterns(north, northeast)):
   for y, row in enumerate(pattern):
    for x, ch in enumerate(row):
     if ch == "#":
      _plane_bitmap[d * size + x, 2 * k * size + y] = 1
      _plane_bitmap[d * size + x, (2 * k + 1) * size + y] = 2
 plane_palette = displayio.Palette(3)
 plane_palette[0] = 0x000000
 plane_palette.make_transparent(0)


 plane_palette[1] = _PLANE_COLOR
 plane_palette[2] = _GROUND_COLOR
 _plane_palette = plane_palette
 _add_plane_slots(_PLANE_SLOTS)

def _add_plane_slots(count):

 while len(_plane_tilegrids) < min(count, _PLANE_MAX):
  tg = displayio.TileGrid(
_plane_bitmap, pixel_shader=_plane_palette,
tile_width=_plane_size, tile_height=_plane_size)
  tg.hidden = True
  tile_groupgroup.append(tg)
  _plane_tilegrids.append(tg)

def _shown_planes():



 most = min(settings_pv.get("max_planes", 0) or _PLANE_MAX, _PLANE_MAX)
 if settings_pv.get("hide_ground"):
  return [p for p in planes if not p["ground"]][:most]
 near = planes[:most]
 return [p for p in near if p["ground"]] + [p for p in near if not p["ground"]]

def _update_plane_sprites():
















 _init_plane_sprites()
 stale = _planes_viewport_key is None or _planes_viewport_key != _viewport_key()
 shown = [] if stale else _shown_planes()
 n = len(shown)
 if n > len(_plane_tilegrids):
  _add_plane_slots(n)
 elapsed = time.monotonic() - _planes_fetched_at
 for i in range(len(_plane_tilegrids)):
  tg = _plane_tilegrids[i]
  if i < n:
   p = shown[i]
   lat, lon = _extrapolate_position(p, elapsed)
   x, y = _project(lat, lon)
   tg.x = x - _plane_size // 2
   tg.y = y - _plane_size // 2
   bucket = int(round((p["track"] % 360) / 45.0)) % _PLANE_ICON_DIRS
   tg[0] = (2 * p["kind"] + (1 if p["ground"] else 0)) * _PLANE_ICON_DIRS + bucket
   tg.hidden = False
  else:
   tg.hidden = True






_last_overlay_msg = None

_strlen = strlen

def _wrap_text(s, font, width):

 sp = 0 if " " in font else max(2, font["fontheight"] // 2)
 strlen = lambda t, f: _strlen(t, f) + t.count(" ") * sp
 out, cur = [], ""
 for word in str(s).split(" "):
  t = (cur + " " + word) if cur else word
  if cur and strlen(t, font) > width:
   out.append(cur)
   t = word
  while strlen(t, font) > width and len(t) > 1:
   n = len(t) - 1
   while n > 1 and strlen(t[:n], font) > width: n -= 1
   out.append(t[:n])
   t = t[n:]
  cur = t
 if cur: out.append(cur)
 return out

def render_map():



 global _basemap_dirty, _last_overlay_msg
 ok = fetch_basemap()
 msg = (basemap_error or "No basemap") if not ok else (planes_error or None)
 if _basemap_dirty or msg != _last_overlay_msg:
  if ok:
   _draw_basemap()
  else:
   window.fill(0)
  if msg:

   y, fh = 0, _cur_font()["fontheight"]
   for ln in _wrap_text(msg, _cur_font(), DISPLAY_WIDTH):
    if y >= DISPLAY_HEIGHT: break
    _render_row(ln, y, color="red")
    y += fh + 1
  _basemap_dirty = False
  _last_overlay_msg = msg
 _update_plane_sprites()
 _show()

def fetch_flights():
 global flights, last_fetch, fetch_error
 api_endpoint = _base_endpoint()
 api_key      = settings_pv.get("api_key", "").strip()
 if not api_key:


  flights = []
  last_fetch = time.monotonic()
  fetch_error = NO_KEY_ERR
  return

 try:
  session  = _get_session()


  airport  = settings_pv["airport"]
  mode     = settings_pv["mode"]
  base     = _base_endpoint()

  headers = {
"Accept": "application/json",
"Cache-Control": "no-cache",
"Ocp-Apim-Subscription-Key": api_key,
}

  modes = ["arrivals", "departures"] if mode == "both" else [mode]

  def _parse_items(data, m, out):
   for item in data.get("flights", []):
    leg = item.get("flightLegIdentifier", {})
    loc = item.get("locationAndStatus", {})
    if not isinstance(loc, dict):
     loc = {}
    if loc.get("flightLegStatus") == "DEL":
     continue

    if m == "departures":
     dest  = leg.get("arrivalAirportIata", "???")
     t_val = str((item.get("departureTime") or {}).get("scheduledUtc", ""))
    else:
     dest  = leg.get("departureAirportIata", "???")
     t_val = str((item.get("arrivalTime") or {}).get("scheduledUtc", ""))


    remarks = item.get("remarksEnglish", [])
    if remarks and isinstance(remarks, list):
     status = remarks[0].get("text", "")
    else:
     status = loc.get("flightLegStatusEnglish", "")

    out.append({
"flight": str(item.get("flightId", "???")),
"dest":   dest,
"time":   _utc_to_local_hhmm(t_val),
"status": status,
})

  raw = []
  for m in modes:
   data = None
   status_code = 0
   for attempt in (0, 1):
    date_str = _date_str(_local_now())
    url      = base + "/" + airport + "/" + m + "/" + date_str
    had_sync = bool(_utc_epoch)
    r        = session.get(url, headers=headers, timeout=15)

    _sync_time(r.headers.get("date") or r.headers.get("Date", ""))
    status_code = r.status_code
    print("flights GET", url, "->", status_code)
    if status_code == 200:
     data = r.json()
     r.close()
     break
    r.close()
    if had_sync:
     break

   if data is None:
    raise Exception("HTTP " + str(status_code))
   _parse_items(data, m, raw)
   data = None
   gc.collect()

  raw.sort(key=lambda x: x["time"])
  now_hhmm = _now_hhmm()
  today    = _filter_future(raw, now_hhmm)
  print("flights:", len(raw), "flights today,", len(today),
"upcoming after", now_hhmm)



  if len(today) < _rows():
   date2 = _date_str(time.localtime(_local_epoch() + 86400))
   raw2  = []
   for m in modes:
    url = base + "/" + airport + "/" + m + "/" + date2
    r   = session.get(url, headers=headers, timeout=15)
    print("flights GET", url, "->", r.status_code)
    if r.status_code == 200:
     _parse_items(r.json(), m, raw2)
    r.close()
   raw2.sort(key=lambda x: x["time"])
   for f2 in raw2:
    f2["day"] = 1
   take = max(0, 20 - len(today))
   today += raw2[:take]
   print("flights: added", min(take, len(raw2)),
"flights from tomorrow", date2)

  flights = today
  last_fetch = time.monotonic()
  fetch_error = ""
  gc.collect()

 except Exception as e:
  fetch_error = str(e)
  _invalidate_session()
  print("flights fetch error:", type(e).__name__, e)





  last_fetch = time.monotonic() - settings_pv["refresh"] + 10
 finally:
  _release_sockets()


BOARD_FLIGHTS = 4
_last_board_hhmm = ""

def _upcoming_flights(limit):





 now_hhmm = _now_hhmm()
 out = []
 for fl in flights:
  if fl.get("day", 0) == 1 or not now_hhmm or fl["time"] >= now_hhmm:
   out.append(fl)
   if len(out) >= limit:
    break
 return out

def render():
 global _last_board_hhmm, _basemap_dirty
 f      = _cur_font()
 row_h  = _row_height()
 rows   = _rows()
 show_title = settings_pv.get("show_title", 1)
 window.fill(0)
 _last_board_hhmm = _now_hhmm()
 _basemap_dirty = True


 for tg in _plane_tilegrids:
  tg.hidden = True

 if show_title:
  visible = rows - 1
  mode_label = _MODE_LABEL.get(settings_pv["mode"], settings_pv["mode"].upper())
  header = settings_pv["airport"] + " " + mode_label
  _render_row(header, (rows - 1) * row_h, color="yellow", font=f)
 else:
  visible = rows

 shown = _upcoming_flights(max(1, min(BOARD_FLIGHTS, visible)))

 if not shown:
  if fetch_error == NO_KEY_ERR:
   msg = "Add API key"
  elif fetch_error:
   msg = "No data"
  elif last_fetch:
   msg = "No flights"
  else:
   msg = "Loading..."
  _render_row(msg, 0, color="white", font=f)
  _show()
  return

 for i, flight in enumerate(shown):
  line_text = _flight_line(flight)
  y = i * row_h

  color = "white"
  status = flight.get("status", "").lower()
  if "delay" in status or "late" in status:
   color = "yellow"
  elif "cancel" in status:
   color = "red"

  _render_row(line_text, y, color=color, font=f)

 _show()

def _pad(s, n):
 s = s[:n]
 return s + " " * (n - len(s))


_STATUS_ABBREV = {
"on time":   "",
"landed":    "LND",
"boarding":  "BRD",
"delayed":   "DLY",
"cancelled": "CXL",
"canceled":  "CXL",
"diverted":  "DIV",
"expected":  "EXP",
"departed":  "DEP",
}

def _abbrev_status(s):
 sl = s.lower().strip()
 for key, abbr in _STATUS_ABBREV.items():
  if key in sl:
   return abbr
 return s[:3].upper() if s else ""

def _flight_line(flight):


 t      = flight["time"][:5]
 iata   = flight["dest"]
 rem    = _abbrev_status(flight.get("status", ""))
 font_name = settings_pv.get("font", "small")
 if font_name == "mini":
  via = _CITY.get(iata[:3].upper(), iata)
  flt = flight["flight"]
  if rem:
   return t + " " + via + " " + flt + " " + rem
  return t + " " + via + " " + flt
 else:
  via = iata[:3]
  flt = _pad(flight["flight"].replace(" ", ""), 5)
  if rem:
   return t + " " + via + " " + flt + " " + rem
  return t + " " + via + " " + flt


with open("flights.html") as f:
 _html_tpl = f.read()

def _options(choices, current, label):

 return "".join('<option value="%d"%s>%s</option>' % (c, " selected" if c == current else "", label(c)) for c in choices)

def _attr(s):

 return str(s).replace("&", "&amp;").replace('"', "&quot;").replace("<", "&lt;").replace(">", "&gt;")

def make_html():
 mode = settings_pv["mode"]
 cur_fnt = settings_pv.get("font", "small")
 sel_mini  = "selected" if cur_fnt == "mini"  else ""
 sel_small = "selected" if cur_fnt == "small" else ""
 sel_large = "selected" if cur_fnt == "large" else ""
 chk_title = "checked" if settings_pv.get("show_title", 1) else ""
 tz_off    = str(settings_pv.get("tz_offset", 0))
 if settings_pv["mode"] == "map":
  status_txt = "Basemap: " + (basemap_error or "OK") + " | Planes: " + \
(planes_error or (str(len(planes)) + " nearby"))




  if last_planes_raw_count is not None:
   status_txt += " (raw: {} in bbox {})".format(last_planes_raw_count, last_planes_bbox)




  if last_opensky_rate_remaining is not None:
   status_txt += " | OpenSky credits left: " + str(last_opensky_rate_remaining)



  if settings_pv.get("opensky_client_id", "").strip():
   status_txt += " | OpenSky auth: " + (_opensky_auth_error or "OK")
 else:
  status_txt = "Last fetch: " + str(int(time.monotonic() - last_fetch)) + "s ago" if last_fetch else "Not fetched yet"
  if fetch_error == NO_KEY_ERR:
   status_txt = "No API key yet. Paste your key under Airport board."
  elif fetch_error:
   status_txt = "Error: " + fetch_error

 is_map = (mode == "map")
 country_code = settings_pv.get("country", "se")
 if country_code not in COUNTRIES:
  country_code = "se"
 country_list = "".join(
"<a href='#' data-c='" + c + "' onclick=\"pickCountry('" + c + "','" + COUNTRIES[c][0] + "');return false\">" + COUNTRIES[c][0] + "</a>"
for c in sorted(COUNTRIES, key=lambda c: COUNTRIES[c][0]))
 body = (_html_tpl
.replace("{MODE}",      mode)
.replace("{COUNTRY}",   country_code)
.replace("{COUNTRY_NAME}", COUNTRIES[country_code][0])
.replace("{COUNTRY_LIST}", country_list)
.replace("{MAP_ON}",    "on" if is_map else "")
.replace("{BOARD_ON}",  "" if is_map else "on")
.replace("{MAP_HIDE}",  "" if is_map else "hidden")
.replace("{BOARD_HIDE}", "hidden" if is_map else "")
.replace("{DEP_ON}",    "on" if mode == "departures" else "")
.replace("{ARR_ON}",    "on" if mode == "arrivals" else "")
.replace("{BOTH_ON}",   "on" if mode == "both" else "")
.replace("{AIRPORT}",   settings_pv["airport"])
.replace("{REFRESH_OPTIONS}", _options(REFRESH_CHOICES, settings_pv["refresh"], lambda v: "%d minute%s" % (v // 60, "" if v == 60 else "s")))
.replace("{MAX_PLANES_OPTIONS}", _options(MAX_PLANES_CHOICES, settings_pv.get("max_planes", 0), lambda v: str(v) if v else "All"))
.replace("{HIDE_GROUND}", "checked" if settings_pv.get("hide_ground") else "")
.replace("{SEL_MINI}",  sel_mini)
.replace("{SEL_SMALL}", sel_small)
.replace("{SEL_LARGE}", sel_large)
.replace("{CHK_TITLE}",  chk_title)
.replace("{TZ_OFFSET}",  tz_off)
.replace("{APIKEY}",    _attr(settings_pv.get("api_key", "")))
.replace("{MAP_LAT}",     str(settings_pv.get("map_lat", 0)))
.replace("{MAP_LON}",     str(settings_pv.get("map_lon", 0)))
.replace("{MAP_ZOOM}",    str(settings_pv.get("map_zoom", 8)))
.replace("{MAP_RADIUS}",  str(settings_pv.get("map_radius_nm", 150)))
.replace("{OPENSKY_CLIENT_ID}",     settings_pv.get("opensky_client_id", ""))
.replace("{OPENSKY_CLIENT_SECRET}", settings_pv.get("opensky_client_secret", ""))
.replace("{NOTE}",      settings_note)
.replace("{STATUS}",    status_txt))


 return ("<!DOCTYPE html><html lang=\"en\"" + _html_cls() + "><head><meta charset=\"UTF-8\">"
"<meta name=\"viewport\" content=\"width=device-width, initial-scale=1.0\">"
"<link rel=\"icon\" type=\"image/svg+xml\" href=\"/system/favicon.svg?v=4\">"
"<title>Flights</title>" + (web_css_link() if web_css_link else "<style>" + web_css() + "</style>") + "</head><body>"
+ web_navbar("Flights", app=True) + "<div class=\"page\">"
+ body + "</div></body></html>")

_pending_planes = False
_pending_redraw = False

@ampule.route("/", method="GET")
def index(request):
 return _apply(request.params)

def _apply(p):

 global _pending_planes, _pending_redraw, _basemap_next_try
 changed = False










 old_mode = settings_pv["mode"]
 old_hide = settings_pv.get("hide_ground", 0)
 old_viewport = _viewport_key(), settings_pv.get("map_radius_nm", 150)
 old_opensky_creds = (settings_pv.get("opensky_client_id", ""),
settings_pv.get("opensky_client_secret", ""))
 if "airport" in p:

  settings_pv["airport"] = ampule.url_decoder(p["airport"]).strip().upper()[:4]; changed = True


 if "mode" in p and p["mode"] == "map":
  settings_pv["mode"] = "map"; changed = True
 if "refresh" in p:
  try: settings_pv["refresh"] = _nearest(int(p["refresh"]), REFRESH_CHOICES, 120); changed = True
  except: pass
 if "max_planes" in p:
  try: settings_pv["max_planes"] = _nearest(int(p["max_planes"]), MAX_PLANES_CHOICES, 10); changed = True
  except: pass
 if "hide_ground" in p:
  settings_pv["hide_ground"] = 1 if p["hide_ground"] == "1" else 0; changed = True
 if "font" in p and p["font"] in ("mini", "small", "large"):
  settings_pv["font"] = p["font"]; changed = True
 if "show_title" in p:
  settings_pv["show_title"] = 1 if p["show_title"] == "1" else 0; changed = True
 if "tz" in p:
  try: settings_pv["tz_offset"] = max(-12, min(14, int(p["tz"]))); changed = True
  except: pass
 if "country" in p and p["country"] in COUNTRIES:
  settings_pv["country"] = p["country"]; changed = True
 if "apikey" in p:
  settings_pv["api_key"] = ampule.url_decoder(p["apikey"]).strip(); changed = True
 if "map_lat" in p:
  try: settings_pv["map_lat"] = max(-85.0, min(85.0, float(p["map_lat"]))); changed = True
  except: pass
 if "map_lon" in p:
  try: settings_pv["map_lon"] = max(-180.0, min(180.0, float(p["map_lon"]))); changed = True
  except: pass
 if "map_zoom" in p:
  try: settings_pv["map_zoom"] = max(2 + VIEW_OUT, min(14, int(float(p["map_zoom"])))); changed = True
  except: pass
 if "map_radius" in p:
  try: settings_pv["map_radius_nm"] = max(5, min(250, int(float(p["map_radius"])))); changed = True
  except: pass
 if "opensky_client_id" in p:
  settings_pv["opensky_client_id"] = ampule.url_decoder(p["opensky_client_id"]).strip(); changed = True
 if "opensky_client_secret" in p:
  settings_pv["opensky_client_secret"] = ampule.url_decoder(p["opensky_client_secret"]).strip(); changed = True
 if changed:
  if json.dumps(settings_pv) == _saved:


   return (200, {}, "OK: no change")
  save_ok, save_msg = save_settings()







  if settings_pv["mode"] == "map":
   new_viewport = _viewport_key(), settings_pv.get("map_radius_nm", 150)
   mode_just_became_map = (old_mode != "map")
   new_opensky_creds = (settings_pv.get("opensky_client_id", ""),
settings_pv.get("opensky_client_secret", ""))






   if (new_viewport != old_viewport or mode_just_became_map
or _planes_viewport_key is None
or new_opensky_creds != old_opensky_creds
or settings_pv.get("hide_ground", 0) != old_hide):
    _pending_planes = True
  _pending_redraw = True
  _basemap_next_try = 0


  return (200 if save_ok else 500, {}, ("OK: " if save_ok else "ERR: ") + save_msg)
 return (200, {}, make_html())

@ampule.route("/settings", method="GET")
def get_settings(request):

 return (200, {"Content-Type": "application/json"}, json.dumps(settings_pv))

@ampule.route("/exit", method="GET")
def do_exit(request):
 load_settings.app_running = False

 return (302, {"Location": "/"}, "")





_PARAM = {"map_radius_nm": "map_radius", "refresh": "refresh", "max_planes": "max_planes", "hide_ground": "hide_ground",
"opensky_client_id": "opensky_client_id", "opensky_client_secret": "opensky_client_secret"}

def _enc(text):

 return "".join(c if c.isalpha() and ord(c) < 128 or c.isdigit() or c in "-_." else "".join("%%%02X" % b for b in c.encode()) for c in str(text))

def _phone_values():

 return dict(settings_pv, map_view={"lat": settings_pv["map_lat"], "lon": settings_pv["map_lon"],
"zoom": _zoom(),
"width": DISPLAY_WIDTH, "height": DISPLAY_HEIGHT})

def _app_settings_set(key, value):
 if key == "map_view":
  try: q = {"map_lat": str(float(value["lat"])), "map_lon": str(float(value["lon"])), "map_zoom": str(int(value.get("zoom", _zoom())) + VIEW_OUT)}
  except Exception: return "Send the map as {lat, lon, zoom}"
 elif key in _PARAM: q = {_PARAM[key]: _enc(int(value) if isinstance(value, bool) else value)}
 else: return "Not a setting of this app"
 answer = _apply(q)
 if answer[0] != 200 or str(answer[2]).startswith("ERR"): return str(answer[2])
 return None

try:
 import app_settings
 app_settings.hook = {"get": _phone_values, "set": _app_settings_set}
except ImportError: pass


def _leaving():




 for _ in range(2):
  if check_if_button_pressed() == 2:
   load_settings.app_running = False
 return not load_settings.app_running


window.fill(0)
display.refresh()

if _leaving():
 pass
elif settings_pv["mode"] == "map":
 fetch_planes()
 if not _leaving():
  render_map()
else:
 fetch_flights()
 if not _leaving():
  render()
last_board_check = time.monotonic()
last_map_tick = time.monotonic()
MAP_TICK_INTERVAL = 1.0
_dark = False

while load_settings.app_running:
 now    = time.monotonic()
 mode   = settings_pv["mode"]

 if check_if_button_pressed() == 2:
  load_settings.app_running = False
  break



 if getattr(load_settings, "led_off", False) or asleep():
  _dark = True
  try:
   ampule.listen(socket)
  except: pass
  time.sleep(0.05)
  continue
 if _dark:
  _dark = False
  last_fetch = 0
  last_planes_fetch = 0




 if _pending_redraw:
  _pending_redraw = False
  if mode == "map":
   if _pending_planes:
    _pending_planes = False
    fetch_planes()
    if _leaving(): break
   render_map()
   last_map_tick = time.monotonic()
  else:
   _pending_planes = False
   fetch_flights()
   render()
  now = time.monotonic()

 if mode == "map":










  if (now - last_planes_fetch) >= settings_pv["refresh"]:
   fetch_planes()
   if _leaving(): break
  if (now - last_map_tick) >= MAP_TICK_INTERVAL:
   render_map()
   last_map_tick = now
 else:

  if (now - last_fetch) >= settings_pv["refresh"]:
   fetch_flights()
   render()
   last_board_check = now



  elif (now - last_board_check) >= 1.0:
   last_board_check = now
   if _now_hhmm() != _last_board_hhmm:
    render()


 try:
  ampule.listen(socket)
 except: pass

 time.sleep(0.05)



_remove_plane_layer()
window.fill(0)
try: display.refresh()
except Exception: pass
_release_sockets()
