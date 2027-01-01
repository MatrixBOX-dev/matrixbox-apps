from __main__ import wifi, pool
import varinit, createhtml, microcontroller, json, ipaddress
from varinit import *
import random, gc, math

mac = [hex(i) for i in wifi.radio.mac_address]
id = "".join(mac)

ap_name = "matrixbox-" + "".join(mac).replace("0x","")[:3]


def cls(__screen, _refresh=False):
 __screen.fill(0)
 if _refresh: refresh()
def reset():
 displayio.release_displays()
 microcontroller.reset()
def _draws_mini():


 if varinit.settings["long"] == -1 or varinit.currentfont == 2: return True
 _keep = varinit.rotated and getattr(varinit, "list_small_rot", False)
 return (varinit.rotated or varinit.display.width <= 64) and not _keep

def strlen(_string):

 if isinstance(_string, str) and _draws_mini(): _string = _string.lower()
 font = fonts[varinit.currentfont]
 total = 0
 for c in _string:



  if c == LOGO_CHAR and LOGO_CHAR not in font: c = "%"
  if c not in font: c = "_"
  total += font[c][0]
 return total

LOGO_CHAR = "Ⓜ"
LOGO_CHAR = "🇹"
LIST_ICON_W = (11, 11, 7)

def temperature_check():
 if round(microcontroller.cpu.temperature) > varinit.temperature_threshold:
  print("Temp-warning: ", round(microcontroller.cpu.temperature))
  if not varinit.temperature_timer: varinit.temperature_timer = time.monotonic()
  elif time.monotonic() > varinit.temperature_timer + 60*2:
   print("Temperature fail! Restarting...")
   import safemode
 else: varinit.temperature_timer = False

def ad_message():
 varinit.ad_timer = time.monotonic()
 data = fetch_data(host="data.t-skylt.se", port=89, args="/settings?ad")
 ad = json.loads(data)

 if len(ad) > 2 and isinstance(ad[2], int) and 1 <= ad[2] <= 60: varinit.ad_delay = ad[2]
 return str(ad[1]) if ad[0] else False







import sys
_sched = sys.modules.get("screen_schedule")

def _hand_over_timer(head, date):







 if varinit.settings.get("timer_moved"): return
 try:
  if _sched is None: return
  t = varinit.settings.get("timer")
  days = [createhtml._day_text(t.get(d)) for d in createhtml._DAYS] if isinstance(t, dict) else []
  if not any(days):
   varinit.settings["timer_moved"] = 1
   return
  if not any(_sched.days()):
   zone, off = "Europe/Stockholm", 60
   if "X-Time-Zone:" in head: zone = head.split("X-Time-Zone:", 1)[1].split("\r\n")[0].strip()
   else:
    z = (date.strip().split() or [""])[-1]
    if len(z) == 5 and z[0] in "+-": off = (int(z[1:3]) * 60 + int(z[3:5])) * (-1 if z[0] == "-" else 1)
   why = _sched.update({"on": 1, "days": days, "tz": zone, "offset": off})
   if why:
    print("schedule hand-over:", why)
    return
   print("Schedule handed over to the system:", days, zone)
 except Exception as e:
  print("schedule hand-over:", e)
 varinit.settings["timer_moved"] = 1
 try: autosave()
 except Exception as e: print("schedule hand-over:", e)

def _hand_over_wifi_power():



 if varinit.settings.get("tx_power_moved"): return
 try:
  _p = float(varinit.settings.get("tx_power", 20))
  if 7 <= _p < 20:
   import __main__
   __main__.settings["wifi_power"] = _p
   wifi.radio.tx_power = _p
   try: __main__.savesettings(__main__.settings)
   except Exception as e: print("wifi power hand-over:", e)
 except Exception as e:
  print("tx_power:", e)
 varinit.settings["tx_power_moved"] = 1
 try: autosave()
 except Exception as e: print("tx_power:", e)

def _power(name, *args):




 try:
  f = getattr(__import__("load_screen").display, name, None)
  if f: f(*args)
 except Exception as e: print("power guard:", e)

def version_delay(slowdown=False):
 try:
  if slowdown:
   if slowdown == 1:
    if varinit.cpver == 9 and varinit.if_long > 128: microcontroller.cpu.frequency = 80000000
   elif slowdown == 2:
    if varinit.cpver == 9 and varinit.if_long > 128: microcontroller.cpu.frequency = 160000000
   return
 except: pass

 _hand_over_wifi_power()

 varinit.button_delay = 20000
 _full_speed()
 return 100

def _full_speed():



 try:
  if microcontroller.cpu.frequency != 160000000: microcontroller.cpu.frequency = 160000000
 except: pass

def reset_scroll(_delay=0):
 varinit.deviations_timer = time.monotonic()
 varinit.shared["scroll_timer"] = 0
 time.sleep(_delay)
 if varinit.first_start: return
 varinit.shared["loop_counter"] = 0

def line_len():


 if not int(varinit.settings.get("show_line_id", 1)): return 0
 return int(varinit.settings["line_length"])

def _D():
 return dicts.language[varinit.settings["language"]]["display"]

def own_no_dep():

 return str(varinit.settings.get("no_more_departures") or "").strip()

def no_dep_shown():

 return own_no_dep() or status_text(_D()["no_more_departures"])

def is_no_dep(s):


 own = own_no_dep()
 if not own: return _D()["no_more_departures"] in str(s)
 return (own in str(s)) if len(own) > 3 else (str(s).strip() == own)



_nodep_first, _nodep_rest = set(), set()

def _nodep_wrapped(lines):
 if len(lines) > 1:
  _nodep_first.add(lines[0])
  for l in lines[1:]: _nodep_rest.add(l)

def nodep_reset():
 _nodep_first.clear(); _nodep_rest.clear()

def _plain_width(text, font, lower=False):
 total = 0
 for ch in text:
  if lower: ch = ch.lower()
  if ch not in font: ch = "_"
  total += font[ch][0]
 return total

def status_text(msg):

 m = str(msg).strip()
 if m.startswith("^"): m = m[1:].strip()
 while m and m[-1] in ":. ": m = m[:-1]
 return m + "..."

def prompt_text(msg):

 m = str(msg).strip()
 while m and m[-1] in ":. ": m = m[:-1]
 return m + " >"

def _prompt(msg):
 return [["1", prompt_text(msg), "", "", ""]]

def _status(msg):

 return [["1", status_text(msg), "", "", ""]]

def _fault_texts():
 return (status_text(_D().get("no_connection", "No connection")), status_text(_D().get("data_error", "Data error")), "-", "*")

def gui_notify(text, kind="info"):

 try:
  import load_settings
  load_settings.notify(text, kind)
 except Exception as e: print("notify:", e)

def hide_scroll_layers():

 try:
  for _dtg in varinit.dest_tgs: _dtg.hidden = True
  varinit.overlay_tg.hidden = True
 except: pass
 ticker_hide()

def _blit_text(bmp, text, font, x, y, color=1):


 lower = font is fonts[2] if len(fonts) > 2 else False
 t = 1 if color == 0 else 0
 values = 1 << getattr(bmp, "bits_per_value", 4)
 for ch in text:
  if lower: ch = ch.lower()
  if ch not in font: ch = "_"
  g = font[ch]
  if not isinstance(g[1], int): continue
  b = mxdraw.glyph(font, ch, color, t, values)
  if b is not None: mxdraw.blit(bmp, b, x, y, t)
  x += g[0]
 return x

def _text_width(text, font):
 lower = font is fonts[2] if len(fonts) > 2 else False
 total = 0
 for ch in text:
  if lower: ch = ch.lower()
  if ch not in font: ch = "_"
  g = font[ch]
  if isinstance(g[1], int): total += g[0]
 return total

def show_station_name(seconds=3):




 name = str(varinit.settings["stations"]["1"]["mystation"]).strip()
 if not name: return
 xs = varinit.display.width <= 64
 font = fonts[2] if (xs and len(fonts) > 2) else fonts[1]
 width = varinit.display.width
 while name and _text_width(name, font) > width: name = name[:-1]
 hide_scroll_layers()
 cls(topbottom)
 x = (width - _text_width(name, font)) // 2
 y = (varinit.display.height - font["fontheight"]) // 2 - varinit.tg3.y
 _blit_text(topbottom, name, font, x, max(0, y), 1)
 refresh()
 if varinit.list_fetching:
  varinit.station_name_until = time.monotonic() + seconds
  return
 time.sleep(seconds)
 cls(topbottom)

def _list_rows():

 s = varinit.settings
 mini = bool(s["mini"])
 if (varinit.rotated and varinit.display.width < 64) or (varinit.display.width <= 64 and not varinit.rotated) or side_by_side(): mini = True
 if s["long"] == -1 and not varinit.rotated: mini = True
 large = not mini and int(s.get("large_list", 0))
 step = 6 if mini else (13 if large else 8)
 rows = varinit.display.height // step


 if large: rows = (varinit.display.height + 1) // step
 return max(1, rows), step, (2 if mini else (0 if large else 1))

def _wrap_text(text, width):

 _nd = is_no_dep(text)
 if _nd and not own_no_dep(): return [str(text)]
 lines, cur = [], ""
 for word in str(text).split():
  trial = (cur + " " + word) if cur else word
  if cur and strlen(trial) > width:
   lines.append(cur); cur = word
  else: cur = trial
 if cur: lines.append(cur)
 if _nd: _nodep_wrapped(lines)
 return lines or [""]




TICKER_REFETCH = 600
TICKER_STEP = 0.03

def scroll_factor():



 try: return 2 if int(varinit.settings.get("scroll", 0)) == 1 else 1
 except: return 1
_ticker = {"msgs": [], "idx": 0, "fetched": -100000, "w": 0, "x": 0, "loaded": False, "step_at": 0, "gap_at": 0,
"ad": None,
"ad_on": False}








FETCH_HOLD = 25
NAME_HOLD = 10
FETCH_EARLY = 6
GAP_MAX = 3
_smooth = {"idle": False, "fails": 0, "off": False, "dest_at": 0,
"stopped": 0,
"fn": None,
"poll": 0.01}

def ticker_moving():
 try: return bool(_ticker["loaded"] and not varinit.ticker_tg.hidden and not _ticker["gap_at"])
 except: return False

def _ticker_in_gap():
 try: return bool(_ticker["loaded"] and not varinit.ticker_tg.hidden and _ticker["gap_at"])
 except: return False

def _dest_moving(now):

 try:
  if not int(varinit.settings.get("dest_scroll", 1)): return False
  for _rs in varinit.dest_scroll_state.values():
   if _rs["overflow"] > 0 and now > _rs.get("pause_end", 0) - 0.5: return True
 except: pass
 return False

def list_update_due():

 now = time.monotonic()
 due = varinit.shared["scroll_timer"] + varinit.updatedelay
 if _ticker_in_gap(): return now > due - FETCH_EARLY
 if now <= due: return False
 if ticker_moving(): return now > due + FETCH_HOLD
 if _dest_moving(now): return now > due + NAME_HOLD
 return True

DEST_STEP = 0.04

def _ease(k):

 return (1 - math.cos(math.pi * k)) / 2

def _scroll_pos(rs, now):

 ov = rs["overflow"]
 k = max(0, min(1, (now - rs["pause_end"]) / (max(ov, 10) * DEST_STEP * scroll_factor())))
 e = round(ov * _ease(k))
 return (e if rs["dir"] > 0 else ov - e), k

def _scroll_keep(old, key, text, overflow, start_x):




 best = None
 for k in old:
  if k // 100 == key // 100 and old[k]["text"] == text and old[k]["overflow"] > 0:

   if best is None or (k < key, abs(k - key)) < (best < key, abs(best - key)): best = k
 if best is None or overflow <= 0:
  return {"overflow": overflow, "pos": 0, "dir": 1, "text": text,
"pause_end": time.monotonic() + 2.0, "start_x": start_x}
 st = old.pop(best)
 st["start_x"] = start_x
 if st["overflow"] != overflow:
  st["overflow"] = overflow
  st["pos"] = _scroll_pos(st, _smooth["stopped"])[0]
 return st

def _scroll_resume():

 now = time.monotonic()
 for rs in varinit.dest_scroll_state.values():
  t = rs["pause_end"]
  rs["pause_end"] = max(t, min(now, t + now - _smooth["stopped"]))

def dest_scroll_tick():



 try:
  if not int(varinit.settings.get("dest_scroll", 1)): return
  _nt = time.monotonic()
  if _nt < _smooth["dest_at"]: return
  _scrolled = False
  for _rx, _rs in varinit.dest_scroll_state.items():
   _ov = _rs["overflow"]
   if _ov <= 0: continue
   if _nt < _rs["pause_end"]: continue
   _pos, _k = _scroll_pos(_rs, _nt)
   if _pos != _rs["pos"]:
    _rs["pos"] = _pos
    if "bmp" in _rs: _copy_window(topbottom, _rs["bmp"], _rs["start_x"], _rs["y"], _pos, _rs["w"])
    else: varinit.dest_tgs[_rx].x = _rs["start_x"] - _pos
    _scrolled = True
   if _k >= 1:
    _rs["dir"] = -_rs["dir"]
    _rs["pause_end"] = _nt + 1.5
  if _scrolled: refresh()
  _smooth["dest_at"] = _nt + 0.04
 except: pass




try: import bitmaptools
except: bitmaptools = None
import mxdraw
CELL_W = 200
_cell_bmps = {}

def _copy_window(dst, src, x, y, x1, w):

 try:
  x2 = min(x1 + w, src.width)
  if bitmaptools: bitmaptools.blit(dst, src, x, y, x1=x1, y1=0, x2=x2, y2=src.height)
  else: dst.blit(x, y, src, x1=x1, y1=0, x2=x2, y2=src.height)
  return True
 except Exception as e:
  print("copy window:", e)
  return False

def _cell_bmp(key, height):
 b = _cell_bmps.get(key)
 if b is None or b.height != height:
  b = displayio.Bitmap(CELL_W, height, 10)
  _cell_bmps[key] = b
 return b

def _fetch_idle():

 if _smooth["fn"]: return _smooth["fn"]()
 ticker_tick(_hold=False)
 dest_scroll_tick()

def _msgs_on():


 try: return bool(int(varinit.settings.get("show_msgs", 0)))
 except: return False

def ticker_wanted():

 try:
  if getattr(varinit, "ticker_tg", None) is None or varinit.shared["nightcount"] >= 2: return False
  return bool(_ticker["ad"] or _ticker["ad_on"] or _msgs_on())
 except Exception as e:
  print("ticker:", e)
  return False

def ticker_hide():
 try: varinit.ticker_tg.hidden = True
 except: pass

def ticker_reset():

 _ticker["msgs"] = []; _ticker["idx"] = 0; _ticker["fetched"] = -100000; _ticker["loaded"] = False; _ticker["ad_on"] = False
 ticker_hide()

_ticker_set = None

def ticker_color():


 global _ticker_set
 try:
  c = varinit.settings.get("msgs_color", "white")
  f = int(varinit.settings["brightness"]) + 1
  col = {"white": (100,100,100), "gray": (32,32,32), "amber": (f*40,f*20,0)}.get(c, (f*50,f*20,0))
  if col == _ticker_set: return
  varinit.ticker_palette[1] = col
  _ticker_set = col
 except: pass

def _ticker_fetch():
 if not _msgs_on(): return
 now = time.monotonic()


 try:
  stn = varinit.settings["stations"]["1"]
  _key = (stn["country"], stn["operator"], str(stn["siteid"]))
 except Exception: _key = None
 if _key != _ticker.get("key"):
  _ticker["key"] = _key
  _ticker["msgs"] = []; _ticker["idx"] = 0; _ticker["loaded"] = False; _ticker["fetched"] = -100000
 if now < _ticker["fetched"] + TICKER_REFETCH: return
 _ticker["fetched"] = now
 try:
  data = json.loads(fetch_data(*data_server(), args="/get_deviations?country=" + stn["country"] + "&operator=" + stn["operator"] + "&station=" + str(stn["siteid"])))
  msgs = [" ".join(str(m).split()) for m in data if str(m).strip()] if isinstance(data, list) else []
  if msgs != _ticker["msgs"]:
   _ticker["msgs"] = msgs; _ticker["idx"] = 0; _ticker["loaded"] = False
 except Exception as e:
  print("ticker fetch:", e)
  _ticker["fetched"] = now - TICKER_REFETCH + 60

def _ticker_load():

 if _ticker["ad"]:
  text = _ticker["ad"]; _ticker["ad"] = None; _ticker["ad_on"] = True
 else:
  _ticker["ad_on"] = False
  msgs = _ticker["msgs"] if _msgs_on() else []
  if not msgs: return False
  text = msgs[_ticker["idx"] % len(msgs)]
  _ticker["idx"] = (_ticker["idx"] + 1) % len(msgs)
 bmp = varinit.ticker_bmp
 _fi = _list_rows()[2]
 if _fi >= len(fonts): _fi = 1
 _ticker["font"] = _fi
 font = fonts[_fi]
 while text and _text_width(text, font) > bmp.width: text = text[:-1]
 bmp.fill(0)
 _ticker["w"] = _blit_text(bmp, text, font, 0, 0, 1)
 _ticker["x"] = varinit.display.width
 _ticker["gap_at"] = 0
 varinit.ticker_tg.x = _ticker["x"]
 _ticker["loaded"] = True
 return True

def ticker_rows(trainlist):


 if not ticker_wanted() or not isinstance(trainlist, list) or not trainlist or not isinstance(trainlist[0], list):
  ticker_hide()
  return False
 _ticker_fetch()
 if not (_ticker["ad"] or _ticker["ad_on"] or (_ticker["msgs"] and _msgs_on())):
  ticker_hide()
  return False
 rows, step, _fi = _list_rows()
 if not _ticker["loaded"] or _ticker.get("font") != _fi: _ticker_load()
 ticker_color()


 if step == 13: varinit.ticker_tg.y = (rows - 1) * step if rows * step > varinit.display.height else varinit.display.height - step
 else: varinit.ticker_tg.y = (1 if step == 6 else 0) + (rows - 1) * step
 varinit.ticker_tg.hidden = False
 return True

def ticker_tick(_hold=True):



 try:
  tg = varinit.ticker_tg
  if tg.hidden or not _ticker["loaded"]: return
  now = time.monotonic()
  if now < _ticker["step_at"]: return
  _ticker["step_at"] = now + TICKER_STEP * scroll_factor()
  if _ticker["x"] < -_ticker["w"]:
   if not _hold: return
   if not _ticker["gap_at"]: _ticker["gap_at"] = now
   _soon = now > varinit.shared["scroll_timer"] + varinit.updatedelay - FETCH_EARLY
   if _soon and now < _ticker["gap_at"] + GAP_MAX: return
   _ticker["gap_at"] = 0
   if not _ticker_load():

    _ticker["loaded"] = False; tg.hidden = True
    varinit.shared["scroll_timer"] = now - varinit.updatedelay
    return
  else:
   _ticker["x"] -= 1
   tg.x = _ticker["x"]
  refresh()
 except Exception as e: print("ticker tick:", e)

def _msg_font():

 mini = varinit.settings["long"] == -1 or varinit.rotated or varinit.display.width <= 64
 return mini, (fonts[2] if (mini and len(fonts) > 2) else fonts[1])

def _msg_lines(text, mini, font, width):

 def _w(t):
  if mini: t = t.lower()
  return sum(font[c][0] if c in font else font["_"][0] for c in t)


 _nd = is_no_dep(text)
 if _nd and not own_no_dep(): return [str(text)]
 lines, cur = [], ""
 for word in str(text).split():
  trial = (cur + " " + word) if cur else word
  if cur and _w(trial) > width:
   lines.append(cur); cur = word
  else: cur = trial
 if cur: lines.append(cur)
 if _nd: _nodep_wrapped(lines)
 return lines or [""]

def draw_centered(texts, colors=None, top_min=0, _refresh=True):



 mini, font = _msg_font()
 W, H = varinit.display.width, varinit.display.height
 step = 6 if mini else 8
 rows = []
 for i, t in enumerate(texts):
  c = colors[i] if colors and i < len(colors) else True
  for l in _msg_lines(t, mini, font, W): rows.append((l, c))
 rows = rows[:max(1, (H - top_min) // step)]
 fh = font["fontheight"]
 y0 = max(top_min, (H - ((len(rows) - 1) * step + fh)) // 2 + 1)
 if y0 + (len(rows) - 1) * step + fh > H: y0 = max(0, H - (len(rows) - 1) * step - fh)
 for i, (l, c) in enumerate(rows):
  _w = sum(font[ch][0] if ch in font else font["_"][0] for ch in (l.lower() if mini else l))


  _base = varinit.tg3.y if int(varinit.settings.get("listmode", 0)) else 0
  renderstring(l, 100 + i, smallfont=True, sys_msg=c, mini=mini, start_x=max(0, (W - _w) // 2),
target_offs=y0 + i * step - _base)
 if _refresh: refresh()

def screen_message(line1, line2=None, color1="white", color2=True, _delay=0):


 hide_scroll_layers()
 cls(top); cls(bottom); cls(topbottom)
 if line2 is None: draw_centered([str(line1)], [color1])
 else: draw_centered([str(line1), str(line2)], [color1, color2])
 if _delay: time.sleep(_delay)

def wifi_error_text(e):
 s = str(e).lower()
 if "no network with" in s: return "Network not found"
 if "authentication" in s: return "Wrong password"
 return "Connect failed"

def show_status(text):


 draw_centered([str(text)])

def sysprint(_string, line, color=True, cls=False, shading=False, _refresh=True, ontop=False, _delay=0, start_x=0):
 _invertcolor = 2 if shading else 0
 renderstring(_string + " ", line, smallfont=True, sys_msg=color, shading=shading, shade=False, invertcolor=_invertcolor, _cls=cls, ontop=ontop,
start_x=start_x, clear_from=0)
 refresh() if _refresh else None
 time.sleep(_delay)

def switch(_screen=True, _cls=False, force=False, wifi_screen=False, animate=False):


 def bounce(direction):
  if not animate:

   varinit.tg1.y += 32 * direction
   varinit.tg2.y += 32 * direction
   varinit.tg3.y += 32 * direction
   refresh()
   return
  for x in range(32):
   varinit.tg1.y -= -direction
   varinit.tg2.y -= -direction
   varinit.tg3.y -= -direction
   refresh()
 if _cls: cls(_cls)
 if _screen:
  direction = -1 if force and not varinit.tg3.y == 0 or not varinit.tg3.y == 0 else 1
  if direction == -1:
   cls(topbottom)
   if wifi_screen: update_screen()
  else:
   renderstring(_top_colour() + varinit.text[4]+ varinit.settings["stations"]["1"]["mystation"][:16], 1, 0,large=True, _cls=top)
  bounce(direction)
 cls(bottom, _refresh=True)
 reset_scroll()


 if varinit.active_skin_ns:
  try: varinit.active_skin_ns["refresh_settings"]()
  except Exception as e: print("Skin refresh_settings error:", e)

def merged_list():


 if not int(varinit.settings.get("multiple", 0)): return False
 if varinit.display.width <= 64 or varinit.rotated: return True
 return bool(int(varinit.settings.get("merged_list", 0)))

def side_by_side():

 return bool(int(varinit.settings.get("multiple", 0))) and not merged_list()

def merge_stations():

 if (varinit.display.width <= 64 and not varinit.rotated) or int(varinit.settings.get("long", 0)) == 1: return ("1", "2", "3")
 return ("1", "2")

def skins_allowed():

 return varinit.if_long > 64

def get_skin():


 if varinit.rotated: return "list"
 _skin = varinit.settings.get("skin", "list" if int(varinit.settings.get("listmode", 0)) else "scroll")
 if _skin == "cyrillic": _skin = "list"
 if _skin not in ("scroll", "list") and not skins_allowed(): return "list"
 return _skin

def set_skin(skin_id):

 varinit.scroll2_on = False
 if skin_id != "list":


  hide_scroll_layers()
  varinit.dest_scroll_state = {}
  cls(topbottom)
 if skin_id == "scroll":



  varinit.currentfont = 0
  varinit.font = varinit.fonts[0]
  varinit.tg1.y, varinit.tg2.y, varinit.tg3.y = 0, 16, 32
  varinit.tg2.x = varinit.if_long
  varinit.use_cached_data = True
 if varinit.active_skin_ns and skin_id != varinit.active_skin_id and "on_exit" in varinit.active_skin_ns:
  try: varinit.active_skin_ns["on_exit"]()
  except Exception as e: print("Skin on_exit error:", e)
 if skin_id not in ("scroll", "list") and not skins_allowed():
  print("Skins are not available on this board size:", skin_id)
  skin_id = "list"
 varinit.settings["skin"] = skin_id
 varinit.settings["listmode"] = 0 if skin_id == "scroll" else 1
 if skin_id == "list":



  try:
   if varinit.tg1b is not None: varinit.tg1b.hidden = True; varinit.tg2b.hidden = True
  except Exception: pass
  cls(topbottom)
  varinit.list_fresh = True
 if skin_id in ("scroll", "list"):
  varinit.active_skin_id = None
  varinit.active_skin_ns = None
  return
 import skinloader
 def _say(text):


  varinit.on_off_counter = 1
  screen_message(text)
 try:
  if not skinloader.is_downloaded(skin_id):
   _say("Downloading skin...")
  elif skin_id not in varinit.skin_update_checked and skinloader.check_for_update(skin_id):
   _say("Updating skin...")
   skinloader.update(skin_id)
  varinit.skin_update_checked.add(skin_id)
  ns = skinloader.load(skin_id)
  varinit.active_skin_ns = ns
  varinit.active_skin_id = skin_id
  varinit.shared["scroll_timer"] = ns["on_enter"]()
 except Exception as e:
  print("Skin load error:", e)
  varinit.active_skin_id = None
  varinit.active_skin_ns = None
  varinit.settings["skin"] = "list"
  varinit.settings["listmode"] = 1

def load_text():


 http = "IP: "
 _logo = ""
 return [_logo+dicts.language[settings["language"]]["display"]["sign"],
"WIFI: " + settings["ssid"] + "      ",
dicts.language[settings["language"]]["display"]["your_settings"],
http,
_logo,
"",
no_dep_shown() + " "*200,
dicts.language[settings["language"]]["display"]["check_connection"] + ": http://",
"",
dicts.language[settings["language"]]["display"]["_north_south"],
dicts.language[settings["language"]]["display"]["_north"],
dicts.language[settings["language"]]["display"]["_south"]]

_colours_set = None

def colors():






 global _colours_set
 varinit.group.hidden = False
 factor = int(varinit.settings["brightness"])+1


 _color = (factor*50,factor*20,0)

 _amber = (factor*40,factor*20,0)

 _dest = {"white": (100,100,100), "gray": (32,32,32), "amber": _amber}.get(varinit.settings.get("dest_color"), _color)
 _now = (_color, _amber, _dest)
 ticker_color()
 if _now == _colours_set: return
 _colours_set = _now
 varinit.palette[1] = _color
 varinit.palette[9] = _amber
 try: varinit.dest_palette[1] = _dest
 except: pass
 try:
  varinit.overlay_palette[1] = _color
  varinit.overlay_palette[2] = (32,32,32)
  varinit.overlay_palette[9] = _amber
 except: pass
 _power("measure")

def get_deviations():
 country = varinit.settings["stations"]["1"]["country"]
 operator = varinit.settings["stations"]["1"]["operator"]
 siteid = varinit.settings["stations"]["1"]["siteid"]
 if not len(varinit.deviations_list):
  data = fetch_data(*data_server(), args="/get_deviations?country=" + country + "&operator=" + operator + "&station=" + siteid)
  data = json.loads(data)
  varinit.deviations_list = data
 print(*varinit.deviations_list, sep='\n')
 return varinit.deviations_list.pop(0)

def convert_date(dt):
 if_gmt = 60 * (60*2) if "GMT" in dt else 0
 print("■ RFC1123: ", dt)
 try: varinit.today = dt.split(",")[0].replace(" ", "")
 except: pass
 for x in dicts.weekday:
  try: dt = dt.split(x)[1][2:]
  except: continue
 _date = dt.split()[0][:2]
 __month = dt.split(_date + " ")[1][:3]
 _month = dicts.month[__month]
 _year = dt.split(__month + " ")[1][:4]


 _hour, _minute, _second = dt.split(_year + " ")[1][:8].split(":")

 if not varinit.first_start: varinit._currenttime = (_hour + ":" + _minute)
 _newtime = time.mktime(time.struct_time((int(_year), int(_month), int(_date), int(_hour), int(_minute), int(_second), 0, 0, -1)))
 return _newtime + if_gmt

def manual_dns():
 try:
  print("Attempting manual DNS settings:")
  with open("no_dhcp") as f: no_dhcp = json.loads(f.read())
  for lines in no_dhcp: print(lines, no_dhcp[lines])
  print("---------------------------------------")
  wifi.radio.stop_dhcp()
  new_ip = no_dhcp["ip"]
  new_netmask = no_dhcp["netmask"]
  new_gateway = no_dhcp["gateway"]
  new_dns = no_dhcp["dns"] if len(no_dhcp["dns"]) > 5 else "8.8.8.8"
  wifi.radio.set_ipv4_address(ipv4=ipaddress.IPv4Address(new_ip), netmask=ipaddress.IPv4Address(new_netmask), gateway=ipaddress.IPv4Address(new_gateway), ipv4_dns=ipaddress.IPv4Address(new_dns))
  print("Setting new IP: ", new_ip)
 except: pass

def wifiattempt(errmsg=True, _timeout=None, skipversion=False):
 _timeout = 5
 if "no_dhcp" in os.listdir(): manual_dns()

 if wifi.radio.connected == True: return


 import __main__
 varinit.settings["ssid"] = __main__.settings.get("ssid", varinit.settings["ssid"])
 varinit.settings["password"] = __main__.settings.get("password", varinit.settings["password"])
 try:
  wifi.radio.enabled = True
  wifi.radio.connect(ssid=varinit.settings["ssid"], password=varinit.settings["password"].replace("%23","#"), timeout=_timeout)
  print("Connected to ", varinit.settings["ssid"])
  if not varinit.first_start: screen_message(_D()["connecting"], varinit.settings["ssid"])
 except Exception as e:
  print("WIFI fail for " + varinit.settings["ssid"] + ": ", e)
  varinit.network_delay = 20 if "authentication" in str(e).lower() else 5
  if errmsg:
   if not varinit.first_start: screen_message(wifi_error_text(e), _delay=1)

def start_ap():
 try:

  ap_name = "matrixbox-" + "".join([hex(i) for i in wifi.radio.mac_address]).replace("0x","")[:3]
  ap_name = str(ap_name)
  wifi.radio.start_ap(ssid=ap_name)

  print("Started AP: ", varinit.ap_name)
 except Exception as e: print("Failed to start AP: ", e)

def scan():
 netlist = []
 for networks in wifi.radio.start_scanning_networks(start_channel=1, stop_channel=14):
  if not networks.ssid == varinit.settings["ssid"]: netlist.append(networks.ssid)
  print(networks.ssid)
 wifi.radio.stop_scanning_networks()
 return(netlist)

def disp_init():
 global _colours_set, _ticker_set
 _colours_set = _ticker_set = None
 varinit.tg1, varinit.tg2 = displayio.TileGrid(top, pixel_shader=palette), displayio.TileGrid(bottom, pixel_shader=palette)
 varinit.tg3 = displayio.TileGrid(topbottom, pixel_shader=palette)
 varinit.group = displayio.Group()
 tg1group, tg2group = displayio.Group(), displayio.Group()
 tg1group.append(varinit.tg1); tg2group.append(varinit.tg2)
 varinit.group.append(tg1group); varinit.group.append(tg2group)
 tg3group = displayio.Group()
 tg3group.append(varinit.tg3)
 varinit.group.append(tg3group)
 varinit.tg1.x = 0; varinit.tg1.y = 0
 varinit.tg2.x = varinit.if_long; varinit.tg2.y = 16
 varinit.tg3.y = 32
 varinit.palette[2] = (32,32,32)
 varinit.palette[8] = (100,100,100)
 varinit.palette[3] = 0x000765
 varinit.palette[4] = (100,0,0)
 varinit.palette[5] = (20,20,20)
 varinit.palette[6] = (20,20,20)
 varinit.palette[7] = (0,20,0)
 varinit.display.root_group = varinit.group
 varinit.text = load_text()

 _max_rows = max(8, varinit.if_tall // 6)
 _dest_bmp_w = max(400, varinit.if_long * 3)
 _dest_palette = displayio.Palette(2)
 _dest_palette[0] = 0x000000
 _dest_palette.make_transparent(0)
 _dest_palette[1] = 0xFF6600
 varinit.dest_palette = _dest_palette
 varinit.dest_bmps = [displayio.Bitmap(_dest_bmp_w, 13, 2) for _ in range(_max_rows)]
 varinit.dest_tgs = [displayio.TileGrid(varinit.dest_bmps[i], pixel_shader=_dest_palette, x=0, y=0) for i in range(_max_rows)]
 _dest_tg_group = displayio.Group()
 for _dtg in varinit.dest_tgs:
  _dtg.hidden = True
  _dest_tg_group.append(_dtg)
 varinit.group.append(_dest_tg_group)



 varinit.overlay_palette = displayio.Palette(11)
 for _i in range(10): varinit.overlay_palette[_i] = varinit.palette[_i]
 varinit.overlay_palette[10] = 0x000000
 varinit.overlay_palette.make_transparent(0)
 varinit.overlay_bmp = displayio.Bitmap(topbottom.width, topbottom.height, 11)
 varinit.overlay_tg = displayio.TileGrid(varinit.overlay_bmp, pixel_shader=varinit.overlay_palette, x=0, y=0)
 varinit.overlay_tg.hidden = True
 _overlay_group = displayio.Group()
 _overlay_group.append(varinit.overlay_tg)
 varinit.group.append(_overlay_group)
 varinit.dest_scroll_state = {}

 varinit.ticker_tg = None
 if True:
  try:
   varinit.ticker_palette = displayio.Palette(2)
   varinit.ticker_palette[0] = 0x000000
   varinit.ticker_palette[1] = varinit.palette[1]
   varinit.ticker_bmp = displayio.Bitmap(1600, 13, 2)
   varinit.ticker_tg = displayio.TileGrid(varinit.ticker_bmp, pixel_shader=varinit.ticker_palette, x=varinit.display.width, y=0)
   varinit.ticker_tg.hidden = True
   _ticker_group = displayio.Group()
   _ticker_group.append(varinit.ticker_tg)
   varinit.group.append(_ticker_group)
   _ticker["loaded"] = False
  except Exception as e:
   print("ticker init:", e)
   varinit.ticker_tg = None



def refresh(times = 2):
 _layers_visibility()
 if "S2" in os.uname().machine:
  display.refresh(minimum_frames_per_second=0)
  return

 if cpver == 9 and microcontroller.cpu.frequency >= 160000000:
  if varinit.if_long > 128: return display.refresh(minimum_frames_per_second=0)
  if varinit.tg2.x > 64:
   time.sleep(0.001)
  display.refresh(minimum_frames_per_second=0)
  delay = 0.002
  if int(varinit.settings["scroll"]) != 1: return
  if varinit.tg2.x > 64:
   time.sleep(0.001)
  for i in range(3):
   if varinit.cpver == 9: time.sleep(delay)
   display.refresh(minimum_frames_per_second=0)
 else:
  for i in range(times): display.refresh(minimum_frames_per_second=0)

def lights(switch):
 varinit.group.hidden = True
 if switch: colors()

def nightcheck(force=False):


 if force: return lights(True)
 elif varinit.on_off_counter == 0 or int(varinit.settings["sleep"]) == 1 and varinit.shared["nightcount"] > 1:
  if not varinit.group.hidden: return lights(False)
 else: lights(True)

def data_server():


 return varinit.settings.get("data_host") or "data.t-skylt.se", int(varinit.settings.get("data_port") or 90)





_DK_API = "https://www.rejseplanen.dk/api/"

_DK_TYPE_MAP = {
"m": "metro", "metro": "metro",
"regional": "train", "re": "train", "express": "train", "lyn": "train",
"reg": "train", "ic": "train", "s-tog": "train", "tog": "train",
"exb": "bus", "nb": "bus", "tb": "bus", "hv-bus": "bus",
"f": "ship", "let": "tram",
}

def _dk_map_type(t):
 if t in _DK_TYPE_MAP: return _DK_TYPE_MAP[t]
 if "bus" in t: return "bus"
 if "ic" in t: return "train"
 if "letbane" in t: return "tram"
 return t

def _dk_get_json(path):
 from __main__ import requests
 r = requests.get(_DK_API + path, timeout=10)
 try: body = r.text
 finally:
  try: r.close()
  except Exception: pass
 return json.loads(body)

def dk_load_departures(stop_id, api_key):
 x = _dk_get_json("departureBoard?accessId=" + api_key + "&line=True&format=json&id=" + str(stop_id))
 results = []
 for dep in x.get("Departure", []):
  try:
   pas = dep["ProductAtStop"]
   kind = _dk_map_type(pas["catOutL"].lower())
   try: line = pas["line"]
   except Exception: line = pas["operatorInfo"]["name"]
   time_str = dep.get("rtTime") or dep["time"]
   results.append({
"destination": dep["direction"].replace("via ", ""),
"direction_code": "0",
"expected": (dep["date"] + "T" + time_str + ":00")[:19],
"line": {"id": line.replace("-", "."), "transport_mode": kind.upper()},
"deviations": [],
"id": line,
})
  except Exception as e:
   print("dk skip:", e)
 print("DK departures:", len(results))
 return {"departures": results}

def _mini_list():


 try:
  if not int(varinit.settings.get("listmode", 0)): return False
  if varinit.rotated: return bool(int(varinit.settings.get("mini", 0)))
  return varinit.display.width <= 64 or bool(int(varinit.settings.get("mini", 0)))
 except Exception: return False

def latin_arg(country):



 try: return "&latin=1" if str(country).lower() == "jp" and (int(varinit.settings.get("romaji", 0)) or _mini_list()) else ""
 except Exception: return ""

def dk_search_stop(name, api_key):

 q = str(name).strip().replace(" ", "%20")
 x = _dk_get_json("location.name?format=json&accessId=" + api_key + "&input=" + q)
 print("DK search:", q, "| response keys:", list(x.keys()) if isinstance(x, dict) else type(x))
 if isinstance(x, dict) and "errorCode" in x:
  print("DK API error:", x.get("errorCode"), x.get("errorText"))
 out = {}
 for item in x.get("stopLocationOrCoordLocation", []):
  st = item.get("StopLocation")
  if st and st.get("name") and st.get("extId"):
   out[st["name"]] = st["extId"]
 print("DK stops found:", len(out))
 return out

def _fetch_raw(host, port, request, idle=None):





 pieces = []
 try:
  with pool.socket() as s:
   s.settimeout(varinit.socket_timeout)
   s.connect((host, port))
   if idle: idle()
   s.sendall(request)
   buff = bytearray(512)
   if idle:
    s.settimeout(_smooth["poll"])
    _end = time.monotonic() + varinit.socket_timeout
    while True:
     try: data = s.recv_into(buff)
     except OSError as e:
      _no = e.args[0] if e.args else None
      if _no in (11, 116) and time.monotonic() < _end:
       idle()
       continue
      raise
     if not data: break
     pieces.append(bytes(buff[:data]))
     idle()
   else:
    data = s.recv_into(buff)
    while data:
     pieces.append(bytes(buff[:data]))
     data = s.recv_into(buff)
 except Exception as e:
  print("Socket error: ", e)
 except: print("Socket error")
 cache = bytearray(1024 + sum(len(p) for p in pieces))
 pos = 1024
 for p in pieces:
  cache[pos:pos + len(p)] = p
  pos += len(p)
 return cache

def fetch_data(host, port=80, args="", headers = "", filetype="text"):


 if varinit.display.height > 32: _power("measure")
 if varinit.if_long > 128 and not int(varinit.settings["listmode"]): version_delay(slowdown=1)

 data = ""
 cache = ""
 try: _from = binascii.hexlify(varinit.settings["stations"]["1"]["mystation"]).decode("utf-8")
 except: _from = binascii.hexlify(bytearray(varinit.settings["stations"]["1"]["mystation"])).decode("utf-8")
 headers = "User-Agent: " + str(id) + "\r\n"
 headers += "Accept: application/json\r\n" + "Content-Type: application/json\r\n" + "Host: " + host + "\r\n" + "Version: " + str(varinit.settings["version"]) + "\r\n"
 headers += "Uptime: " + str(round((time.monotonic() - varinit.starttime)/60)) + "\r\n"
 headers += "OS-Version: " + str(varinit.cpver) + "\r\n"
 headers += "Country: " + str(varinit.settings["stations"]["1"]["country"]) + "\r\n"
 headers += "Operator: " + str(varinit.settings["stations"]["1"]["operator"]) + "\r\n"
 headers += "Siteid: " + str(varinit.settings["stations"]["1"]["siteid"]) + "\r\n"
 headers += "From: " + str(_from) + "\r\n"
 headers += "Version: " + "d" + str(varinit.version) + "\r\n"
 headers += "User: " + str(varinit.settings["user"]) + "\r\n"
 headers += "Temperature: " + str(round(microcontroller.cpu.temperature))
 _bg_tick()
 print("-Fetching------------------------------------------------ ")
 print("■ HOST: ", host)
 print("■ ARGS: ", args)
 print("■ PORT: ", port)
 print("■ FILETYPE: ", filetype)
 request = b"GET " + args + " HTTP/1.0\r\n" + headers + "\r\n\r\n"



 _idle = (_smooth["fn"] or _fetch_idle) if (_smooth["idle"] and not _smooth["off"]) else None
 cache = _fetch_raw(host, port, request, _idle)
 if _idle:
  if b"\r\n\r\n" in cache: _smooth["fails"] = 0
  else:
   print("Stepped read failed, plain read")
   cache = _fetch_raw(host, port, request, None)
   if b"\r\n\r\n" in cache:
    _smooth["fails"] += 1
    if _smooth["fails"] >= 3: _smooth["off"] = True; print("Stepped read switched off")
 try:
  if filetype == "binary":
   separator = b'\r\n\r\n'
   index = cache.find(separator)
   if index != -1: cache = cache[index+len(separator):]
   return cache


  _hdr = cache.find(b"\r\n\r\n")
  x = cache[:_hdr].decode("utf-8") if _hdr >= 0 else cache.decode("utf-8")
  _bg_tick()
  if _hdr < 0: raise ValueError("no end of the headers")
  data = cache[_hdr + 4:].decode("utf-8")
  if _smooth["fn"]: _smooth["body"] = (cache, _hdr + 4, data)
  _bg_tick()
 except: print("Reading error")

 try:
  date = x.split("Date:",1)[1]
  date = date.split("\r\n")[0]
  varinit.currenttime = convert_date(date)
  varinit.server_time = (time.monotonic(), varinit.currenttime)
  if not varinit.settings.get("timer_moved") and "/get_departures" in str(args): _hand_over_timer(x, date)
 except: pass
 print("--------------------------------------------------------- ")
 if varinit.if_long > 128 and not int(varinit.settings["listmode"]): version_delay(slowdown=2)

 return data

def sort_by_minutes(lst):
 def get_minutes(sub_lst): return int(sub_lst[3].split()[0])
 lst.sort(key=get_minutes)
 return lst

def sort_by_hours(lst):
 def __sort(lst):
  return sorted(lst, key=lambda x: x[3])

 if "23:" in str(lst):
  lst = json.dumps(lst)
  lst = json.loads(lst.replace("00:", "24:"))
  lst = __sort(lst)
  lst = json.dumps(lst)
  lst = json.loads(lst.replace("24:", "00:"))
  return lst
 return __sort(lst)


def _converttime(ts, age = 0): return time.mktime(time.struct_time((int(ts[:4]),int(ts[5:7]),int(ts[8:10]),int(ts[11:13]),int(ts[14:16]),int(ts[17:19]) + int(age),0,-1,-1)))

def _server_msg_row(data):




 varinit.server_msg = not str(data["msg"]).startswith("Loading")

 if own_no_dep() and str(data["msg"]).strip().rstrip(".").lower() == "no departures":
  return [["1", own_no_dep(), "","",""]]
 return [["1", data["msg"], "","",""]]

def traffic_parser(data, traffic_type, num="1"):

 stn = varinit.settings["stations"][num]
 direction = int(stn["direction"])
 night_buses_only = 0
 if traffic_type in ("TRAIN", "BUS", "TRAM") and direction:
  direction = 3 - direction

 print(" >>", traffic_type)
 dataout = []
 _maxdest = int(varinit.settings["maxdest"])
 if int(varinit.settings["listmode"]): _maxdest = varinit.if_tall // 8


 clocktime = varinit.settings["clocktime"]
 rt_indicator = varinit.settings["rt_indicator"]
 offset = int(stn["offset"])

 if merged_list():
  try: offset = int(varinit.settings["stations"]["1"]["offset"])
  except Exception: pass
 try:
  if not data["departures"] and "msg" in data:
   return _server_msg_row(data)
 except: pass
 for all in data["departures"]:
  _bg_tick()
  if len(dataout) > _maxdest: break
  line = all["line"]
  if traffic_type != line["transport_mode"]: continue
  if traffic_type == "BUS" and stn["operator"] == "sl" and night_buses_only:
   if str(line["id"])[-2:-1] != "9":
    continue
  if len(str(varinit.settings["show_lines"])) > 4:
   print(str(varinit.settings["show_lines"]))
   if not all["line"]["id"].lower() in varinit.settings["show_lines"]: continue
  difference = _converttime(all["expected"]) - varinit.currenttime
  if difference < 0: continue
  minsleft = str(round(difference/60))
  if int(minsleft) > offset:
   if line["transport_mode"] == "ZET":
    if int(line["id"]) < 18:
     line["transport_mode"] = "TRAM"
    else: line["transport_mode"] = "BUS"

   if not int(all["direction_code"]) or not int(direction) or int(direction) == int(all["direction_code"]):
    _minsleft = str(all["expected"].split("T")[1][:5]) if clocktime else minsleft
    if line["id"] == "0": line["id"] = ""
    try:
     delay = all["deviations"][0] if rt_indicator else ""
    except: delay = ""

    _late = all.get("delay") or ""
    if isinstance(_late, int): _late = ("+" if _late >= 0 else "") + str(_late)
    dep = ["0", str(line["id"]), all["destination"], _minsleft, str(all["direction_code"]), all.get("color", ""), str(_late), delay,

str(all.get("platform") or ""), str(all["expected"].split("T")[1][:5]),

str(line["transport_mode"]),

str(all.get("crowding") or ""),

_converttime(all["expected"])]
    _strip_dest = varinit.settings.get("strip_dest", [])
    if isinstance(_strip_dest, list):
     for _sd in sorted(_strip_dest, key=lambda p: -len(str(p))):
      if _sd: dep[2] = dep[2].replace(_sd, "").strip()
    if traffic_type != "METRO":
     if line["transport_mode"] == traffic_type:
      dep[2] = dep[2].split('(')[0]
      dataout.append(dep)
    elif line["transport_mode"] == traffic_type:
     if stn["operator"] != "sl":
      dataout.append(dep)
     else:
      line_id = int(line["id"])
      if (int(stn["green"]) and line_id in (17, 18, 19)) or \
(int(stn["red"]) and line_id in (13, 14)) or \
(int(stn["blue"]) and line_id in (10, 11)):
       dataout.append(dep)
 return dataout

def _loads_stepwise(raw):



 try:
  _body = _smooth.pop("body", None)
  if _body is not None and _body[2] is raw: b, off = _body[0], _body[1]
  else: b, off = (raw.encode() if isinstance(raw, str) else bytes(raw)), 0
  i = b.find(b'"departures"', off)
  a = b.find(b'[', i) if i >= 0 else -1
  if a < 0: return json.loads(raw)
  items = []; pos = a + 1; n = len(b)
  while True:
   while pos < n and b[pos] in (32, 9, 10, 13, 44): pos += 1
   if pos >= n: return json.loads(raw)
   if b[pos] == 93: break
   if b[pos] != 123: return json.loads(raw)
   end = _obj_end(b, pos)
   if end < 0: return json.loads(raw)
   _bg_tick()
   items.append(json.loads(b[pos:end + 1].decode()))
   pos = end + 1
   _bg_tick()
  data = json.loads((b[off:a] + b"[]" + b[pos + 1:]).decode())
  data["departures"] = items
  return data
 except Exception as e:
  print("stepwise json:", e)
  return json.loads(raw)

def _obj_end(b, i):

 depth = 0
 while True:
  q = b.find(b'"', i); o = b.find(b'{', i); c = b.find(b'}', i)
  if c < 0: return -1
  k = c
  if 0 <= o < k: k = o
  if 0 <= q < k: k = q
  if k == q:
   e = q + 1
   while True:
    e = b.find(b'"', e)
    if e < 0: return -1
    j = e - 1; nb = 0
    while b[j] == 92: nb += 1; j -= 1
    if nb % 2 == 0: break
    e += 1
   i = e + 1
  elif k == o: depth += 1; i = o + 1
  else:
   depth -= 1
   if depth == 0: return c
   i = c + 1

FETCH_FAILS_BEFORE_FAULT = 3
FETCH_STALE_SECONDS = 300

def _held_departures(num):



 fails = varinit.fetch_fails.get(num, 0) + 1
 varinit.fetch_fails[num] = fails
 at = varinit.cached_departure_at.get(num)
 if at is None or num not in varinit.cached_departure_data: return None
 if fails >= FETCH_FAILS_BEFORE_FAULT and time.monotonic() - at > FETCH_STALE_SECONDS: return None
 st = varinit.server_time
 if st:
  try: varinit.currenttime = st[1] + int(time.monotonic() - st[0])
  except Exception as e: print("held clock:", e)
 print("■ Fetch failed (" + str(fails) + "), keeping loaded departures for station", num)
 return varinit.cached_departure_data[num]

def get_departure(num = "1", dataout = [["1", "Data error...","","",""]], _single=False):
 varinit.server_msg = False
 _before = None

 if num == "1" and not _single and merged_list(): return merge_departures(merge_stations())
 if varinit.settings["stations"][num]["siteid"] == "00" or not varinit.settings["stations"][num]["operator"]: return _prompt(dicts.language[varinit.settings["language"]]["settings"]["select_operator"])
 if varinit.settings["stations"][num]["siteid"] == "0": return _prompt(_D().get("search_station", "Search station"))
 if varinit.settings["stations"][num]["siteid"] == "000": return _prompt(_D()["select_station"])
 if time.monotonic() > varinit.show_station_timer + varinit.show_station_interval and not varinit.shared["nightcount"]:
  if "demo" in os.listdir() or int(settings["show_my_station"]):
   _out = varinit.text[4]+ settings["stations"][num]["mystation"]
   if "demo" in os.listdir(): _out = "%-Skylt.se"
   if not varinit.settings["listmode"]:

    if get_skin() == "scroll": varinit.scroll_name_due = True
    else: renderstring(_top_colour() + _out, 1, 0, _cls=top, _refresh=True)
   elif "demo" not in os.listdir(): show_station_name()
  varinit.show_station_timer = time.monotonic()
 if varinit.use_cached_data and num in varinit.cached_departure_data:
  data = varinit.cached_departure_data[num]
  varinit.use_cached_data = False
  print("■ Using cached data for station", num)
 else:
  _held = False
  try:
   _bg_tick()
   temperature_check()
   _bg_tick()
   _stn = varinit.settings["stations"][num]
   _dk_key = str(varinit.settings.get("dk_api_key", "")).strip()
   if _dk_key and _stn["country"].lower() == "dk" and _stn["operator"].lower() == "dk_rt":

    data = dk_load_departures(str(_stn["siteid"]), _dk_key)
   else:
    _data = fetch_data(*data_server(), args='/get_departures?country=' + _stn["country"] + '&operator=' + _stn["operator"] + "&station=" + str(_stn["siteid"]) + latin_arg(_stn["country"]))
    if _data:
     _bg_tick()
     data = _loads_stepwise(_data) if _smooth["fn"] else json.loads(_data)
     _bg_tick()
    else:
     data = _held_departures(num)
     if data is None:
      varinit.active_message = True
      return _status(_D().get("no_connection", "No connection"))
     _held = True
  except Exception as e:
   print(e)
   errno = type(e).__name__
   print("Avkodningsfel: ", errno)
   _debug = False
   try: _debug = bool(varinit.settings["debug"])
   except: pass
   data = None if _debug else _held_departures(num)
   if data is None:
    cls(topbottom)
    varinit.active_message = True
    if _debug: return [["1", str(errno) + " " + str(e),"","",""]]
    return _status(_D().get("data_error", "Data error"))
   _held = True
  except:
   print("Avkodningsfel.")
   data = _held_departures(num)
   if data is None:
    cls(topbottom)
    varinit.active_message = True
    return _status(_D().get("data_error", "Data error"))
   _held = True
  if not _held:
   _before = (varinit.cached_departure_data.get(num), varinit.cached_departure_at.get(num), varinit.fetch_fails.get(num, 0))
   varinit.cached_departure_data[num] = data
   varinit.cached_departure_at[num] = time.monotonic()
   varinit.fetch_fails[num] = 0
 while True:
  try:
   dataout = []
   print("■", varinit.settings["stations"][num]["mystation"], varinit.settings["stations"][num]["siteid"])

   if not [t for t in varinit.traffic_dict if int(varinit.settings["stations"][num][t])]:
    return _prompt(_D().get("select_traffic", "Select traffic type"))
   for t_types in varinit.traffic_dict:
    if varinit.settings["stations"][num][t_types]: dataout.extend(traffic_parser(data, t_types, num))
   if not varinit.settings["clocktime"]: dataout = sort_by_minutes(dataout)[slice(varinit.settings["maxdest"])]
   else: dataout = sort_by_hours(dataout)[slice(varinit.settings["maxdest"])]
   print(*dataout, sep='\n')
   return dataout
  except Exception as e:
   print(e)
   try:
    if not data["departures"] and "msg" in data:
     cls(topbottom)
     return _server_msg_row(data)
   except: pass



   if _before is not None:
    print("■ Answer not readable:", type(e).__name__, e)
    if _before[0] is None:
     varinit.cached_departure_data.pop(num, None); varinit.cached_departure_at.pop(num, None)
    else:
     varinit.cached_departure_data[num] = _before[0]; varinit.cached_departure_at[num] = _before[1]
    varinit.fetch_fails[num] = _before[2]
    _before = None; data = None
    gc.collect()
    data = _held_departures(num)
    if data is not None: continue
   cls(topbottom)

   if get_skin() == "scroll" and varinit.display.width > 64: return [["1", "***", "", "", ""]]
   return _status(dicts.language[varinit.settings["language"]]["settings"]["no_data"])

def merge_departures(nums):


 combined = []
 fallback_msg = None
 for num in nums:
  stn = varinit.settings["stations"].get(num)
  if not stn: continue
  if stn["siteid"] in ("00", "0", "000", "") or not stn["operator"]: continue
  rows = get_departure(num=num, _single=True)
  if rows and rows[0][0] == "1":
   fallback_msg = rows
   continue
  combined.extend(rows)
 if not combined:
  if fallback_msg: return fallback_msg
  return [["1", no_dep_shown(), "", "", ""]]
 if not varinit.settings["clocktime"]: combined = sort_by_minutes(combined)
 else: combined = sort_by_hours(combined)
 return combined[slice(varinit.settings["maxdest"])]

def abbreviate_dest(text, max_px):

 if strlen(text) <= max_px: return text
 for pair in varinit.settings.get("dest_abbrev", []):
  if not isinstance(pair, list) or len(pair) != 2: continue
  long, short = pair
  if long and long in text:
   text = text.replace(long, short)
   if strlen(text) <= max_px: return text
 return text




_SEG_CODE = {"white": 8, "gray": 2, "orange": 1, "amber": 9}

_SEG_CHARS = {chr(0xE100 + _i): _i for _i in (1, 2, 8, 9)}

def _seg_char(idx):
 return chr(0xE100 + idx)

def _msg_colour():

 return _seg_char(_SEG_CODE.get(varinit.settings.get("msgs_color", "white"), 8))

def _top_colour():


 return _seg_char(_SEG_CODE.get(varinit.settings.get("dest_color"), 1))

def _seg_colour(setting, old_key, old_default):

 _v = varinit.settings.get(setting)
 if _v in _SEG_CODE: return _SEG_CODE[_v]
 return 2 if int(varinit.settings.get(old_key, old_default)) else 1

_top_defer = None

def reformat_data(trainlist, colored=False):
 def top_screen_filter(tlist):
  try: tlist[1] = tlist[1][:line_len()]
  except: pass
  if not varinit.settings["clocktime"]: tlist[3] += varinit.settings["mins"]
  if len(tlist) > 7 and tlist[7]: tlist[3] = tlist[7] + tlist[3]
  gap = 9
  if varinit.if_long == 128:
   gap = 3
   if tlist[2] in station_names_dict:
    tlist[2] = station_names_dict[tlist[2]]
   else:
    _w = strlen(tlist[2])
    for items in dicts.replace_list_destinations:
     if _w > 75:
      _bg_tick()
      _r = tlist[2].replace(items[0], items[1])
      if _r != tlist[2]: tlist[2] = _r; _w = strlen(_r)



  def _strlen_top(s):
   f = fonts[0]
   total = 0
   for c in s:
    if c in f:
     total += f[c][0]
    else:
     total += f["_"][0]
   return total

  max_left_w = max(0, varinit.if_long - _strlen_top(tlist[3]))


  _lw_top = _strlen_top(tlist[1])
  _need = _lw_top + _strlen_top(tlist[2])
  while gap > 1 and _need + gap > max_left_w:
   gap -= 1
   _bg_tick()

  max_dest_w = max_left_w - (_lw_top + gap)
  if max_dest_w < 0:
   max_dest_w = 0

  if _strlen_top(tlist[2]) > max_dest_w:
   if max_dest_w <= 0:
    tlist[2] = ""
   else:
    trimmed = tlist[2]
    while trimmed and _strlen_top(trimmed + ".") > max_dest_w:
     trimmed = trimmed[:-1]
     _bg_tick()
    tlist[2] = trimmed + ("." if trimmed and trimmed != tlist[2] else "")

  if int(trainlist[0][0]): return trainlist

  offs = max(0, varinit.if_long - strlen(tlist[3]))

  _mc = _seg_char(2 if varinit.rotated else _seg_colour("mins_color", "listcolor_time", 0))
  _lc = _seg_char(_seg_colour("line_color", "listcolor", 1))
  _dc = _seg_char(_SEG_CODE.get(varinit.settings.get("dest_color"), 1))


  if _top_defer is not None:
   _top_defer.append((_mc + tlist[3], offs, False)); _top_defer.append((_lc + tlist[1], 0, False))
   _top_defer.append((_dc + tlist[2], gap, True))
  else:
   renderstring(_mc + tlist[3], 1, start_x=offs, clear_from=0)
   _e = renderstring(_lc + tlist[1], 1)
   renderstring(_dc + tlist[2], 1, start_x=_e + gap, clear_from=_e)

  return trainlist[1:]


 spacing = "" if varinit.if_long == 128 else BLANK * 2
 long_buffer = BLANK * 120 if varinit.if_long > 128 else ""
 if not len(trainlist):
  if _top_defer is not None:
   _top_defer.append(None)
   return varinit.text[6]
  cls(top)
  cls(bottom)
  return varinit.text[6]
 if trainlist[0][0] == "1":
  if not trainlist[0][2]: return trainlist[0][1]
  return trainlist[0][1] + "  " + trainlist[0][2] + "  " + trainlist[0][3]
 elif int(varinit.settings["listmode"]): return trainlist
 else:

  _lc, _dc, _mc = ("", "", "")
  if colored:
   _lc = _seg_char(_seg_colour("line_color", "listcolor", 1))
   _dc = _seg_char(_SEG_CODE.get(varinit.settings.get("dest_color"), 1))
   _mc = _seg_char(2 if varinit.rotated else _seg_colour("mins_color", "listcolor_time", 0))
  _parts = []
  for a in top_screen_filter(trainlist[0]):
   _bg_tick()
   _parts.append("  ".join([_lc + a[1][:line_len()] + (spacing * 2), _dc + a[2] + (6 * spacing), _mc + (a[7] if len(a) > 7 else "") + a[3] + (varinit.settings["mins"] if not varinit.settings["clocktime"] else "") + (spacing * 10)]))


  pages = _scroll_pages(_parts, long_buffer, "         ")
  _page["n"] = len(pages)
  return long_buffer + pages[_page["pick"] % len(pages)]






_page = {"pick": 0, "n": 1}

def _draw_width(text):

 mini = varinit.settings["long"] == -1 or varinit.rotated or varinit.display.width <= 64
 font = fonts[2] if mini and len(fonts) > 2 else fonts[0]
 total = 0
 for c in text:
  if c in _SEG_CHARS: continue
  if mini: c = c.lower()
  if c == LOGO_CHAR and LOGO_CHAR not in font: c = "%"
  if c not in font: c = "_"
  g = font[c]
  total += g[0] if isinstance(g[1], int) else len(g[1])
 return total

def _scroll_pages(parts, lead, sep):

 limit = bottom.width - _draw_width(lead)
 sw = _draw_width(sep)
 pages, cur, w = [], [], 0
 for p in parts:
  _bg_tick()
  pw = _draw_width(p)
  if cur and w + sw + pw > limit:
   pages.append(sep.join(cur)); cur, w = [], 0
  w = pw if not cur else w + sw + pw
  cur.append(p)
 if cur or not pages: pages.append(sep.join(cur))
 return pages

def renderstring(_string, *args, **kwargs):

 res = [0]
 for _ in _render_iter(res, _string, *args, **kwargs): pass
 return res[0]






_GLYPHS = {}
GLYPHS_MAX = 600

def _fast_target(bmp):
 if bitmaptools is None: return False
 for b in (top, bottom, topbottom, varinit.top2, varinit.bottom2, getattr(varinit, "overlay_bmp", None)):
  if b is bmp: return True
 for b in _scroll_name["bmp"].values():
  if b is bmp: return True
 for b in _sf["spare"].values():
  if b is bmp: return True
 return False

def _glyph(font, character, _map, inv):


 long1 = varinit.settings["long"] == 1
 fno = -1
 for i in range(len(fonts)):
  if fonts[i] is font: fno = i
 if fno < 0: return False
 key = (fno, character, _map, inv, long1)
 if key in _GLYPHS: return _GLYPHS[key]
 if len(_GLYPHS) >= GLYPHS_MAX: _GLYPHS.clear()
 fg = font[character]
 gw, fh = fg[0], font["fontheight"]
 g = None
 if gw > 0:
  g = displayio.Bitmap(gw, fh, 10)
  color = 0
  for width in range(gw):
   for height in range(fh):
    if isinstance(fg[1], int):
     try: color = (fg[height+1] >> (gw - width)) & 1
     except: pass
     if inv: color = 1 - color
     if _map: color = _map[1] if int(color) else _map[0]
     c = color
    else:
     c = int(fg[height+1][width])
     if long1 and c == 5: c = 1
    try: g[width, height] = c
    except: pass
 _GLYPHS[key] = g
 return g

def _glyph_blit(bmp, g, x, y, clip_x):
 x1, x2 = 0, g.width
 if clip_x is not None and clip_x - x < x2: x2 = clip_x - x
 if x + x2 > bmp.width: x2 = bmp.width - x
 if x < 0: x1 = -x
 if x2 <= x1 or y >= bmp.height: return
 bitmaptools.blit(bmp, g, x + x1, y, x1=x1, y1=0, x2=x2, y2=g.height)

def _clear_cols(bmp, x1, x2, y, h, clip_x=None):

 if clip_x is not None and x2 > clip_x: x2 = clip_x
 if x2 > bmp.width: x2 = bmp.width
 if x1 < 0: x1 = 0
 y2 = y + h
 if y2 > bmp.height: y2 = bmp.height
 if y < 0: y = 0
 if x2 <= x1 or y2 <= y: return
 try:
  bitmaptools.fill_region(bmp, x1, y, x2, y2, 0)
 except Exception:
  for _x in range(x1, x2):
   for _y in range(y, y2):
    try: bmp[_x, _y] = 0
    except: pass

def _render_iter(res, _string, screen_partition = 0, min = 0, slow = 0, invertcolor = 0, shading=False, smallfont=False, sys_msg=False, shade=False, large=False, _cls=False, _refresh=False, ontop=False, block=False, logo=False, mini=False, start_x=0, clip_x=None, target_bmp=None, target_offs=None, clear_from=None, pad_after=0):
 dicts.fetch_missing(_string)


 if varinit.settings["long"] == -1:
  mini = True


 _keep = varinit.rotated and getattr(varinit, "list_small_rot", False)
 if varinit.rotated and not _keep:
  mini = True
 if varinit.display.width <= 64 and not _keep:
  mini = True

 if sys_msg: font_before = varinit.currentfont
 cls(_cls) if _cls else None

 if is_no_dep(_string) or str(_string).strip() in _nodep_first: varinit.shared["nightcount"] += 1
 elif str(_string).strip() in _nodep_rest: pass
 elif str(_string).strip() in _fault_texts(): pass
 else:
  varinit.shared["nightcount"] = 0
 nightcheck()
 _color = False
 offs = 2
 pixwidth = start_x

 if not ontop and not varinit.settings["listmode"] and sys_msg:
  varinit.currentfont = 1
  varinit.tg3.y = 0

 if ontop:
  screen_partition = 1
  if varinit.settings["listmode"]: offs = 0
 elif smallfont: varinit.currentfont = 1
 elif large: varinit.currentfont = 0


 if varinit.currentfont or screen_partition > 2: screen_location = [topbottom, topbottom, topbottom, topbottom]
 elif varinit.scroll_target: screen_location = [varinit.scroll_target[1], varinit.scroll_target[0], varinit.scroll_target[0], varinit.scroll_target[1]]
 else: screen_location = [bottom, top, top, bottom]

 if screen_partition > 2:
  _row_step = 6 if mini else (13 if varinit.currentfont == 0 else 8)
  offs = int(str(screen_partition)[1:]) * _row_step
  screen_partition = 0


 if sys_msg == "red": _color = (0,4)
 elif sys_msg == "blue": _color = (0,3)
 elif sys_msg == "green": _color = (0,7)
 elif sys_msg == "white": _color = (0,2)
 elif sys_msg == "brightwhite": _color = (0,8)
 elif sys_msg == "yellow": _color = (0,1)
 elif sys_msg == "amber": _color = (0,9)

 font = fonts[varinit.currentfont]
 if smallfont == True: font = fonts[1]
 shade = False
 shading_width = 15
 _write_bmp = target_bmp if target_bmp is not None else screen_location[screen_partition]
 _write_offs = target_offs if target_offs is not None else offs
 _fast = not slow and _fast_target(_write_bmp)

 if not sys_msg and int(varinit.settings["listcolor"]): shade = True
 if not sys_msg and wifi.radio.connected == False:
  shade = True
  shading_width = 8





 _fh = fonts[2]["fontheight"] if mini else font["fontheight"]
 if clear_from is not None and start_x > clear_from:
  _clear_cols(_write_bmp, clear_from, start_x, _write_offs, _fh, clip_x)
 _seg_pal = None
 for character in _string:
  if character in _SEG_CHARS:
   _seg_pal = _SEG_CHARS[character]
   continue
  if mini:
   character = character.lower()
   varinit.currentfont = 2
   font = fonts[varinit.currentfont]




  if character == LOGO_CHAR and LOGO_CHAR not in font: character = "%"
  if not character in font: character = "_"
  _map = _color if _seg_pal is None else (0, _seg_pal)
  _g = _glyph(font, character, _map, invertcolor == 2) if _fast else False
  if _g is not False:
   if _g is not None: _glyph_blit(_write_bmp, _g, pixwidth, _write_offs, clip_x)
  else:
   for width in range(font[character][0]):
    for height in range(font["fontheight"]):
     invertedwidth = font[character][0] - width
     if isinstance(font[character][1],int):
      try: color = (font[character][height+1] >> invertedwidth) & 1
      except: color = color



      if invertcolor == 2: color = 1 - color
      if _map:
       if not int(color): color = _map[0]
       else: color = _map[1]
      if clip_x is None or width + pixwidth < clip_x:
       try: _write_bmp[width+pixwidth,(height)+_write_offs] = color
       except: pass
     else:
      __color = int(font[character][height+1][width])
      if varinit.settings["long"] == 1:
       if __color == 5: __color = 1

      if clip_x is None or width + pixwidth < clip_x:
       try: _write_bmp[width+pixwidth,(height)+_write_offs] = __color
       except: pass
    if slow: varinit.display.refresh(minimum_frames_per_second=0)
  if isinstance(font[character][1],int):
   pixwidth += font[character][0]
  else: pixwidth += len(font[character][1])
  yield
 if pad_after > 0:
  _clear_cols(_write_bmp, pixwidth, pixwidth + pad_after, _write_offs, _fh, clip_x)
  pixwidth += pad_after
 if _refresh: refresh()
 if sys_msg: varinit.currentfont = font_before
 res[0] = pixwidth





SCROLL_NAME_SECS = 3
_scroll_name = {"until": 0, "tg": {}, "bmp": {}, "text": {}}

def _name_layer(num):
 tg = _scroll_name["tg"].get(num)
 if tg is None:
  if num == "1": _g = varinit.group[0]
  else: _g = getattr(varinit, "scroll2_group", None)
  if _g is None: return None
  bmp = displayio.Bitmap(min(top.width, varinit.if_long), 16, 10)
  tg = displayio.TileGrid(bmp, pixel_shader=palette, x=0, y=0 if num == "1" else 32)
  tg.hidden = True
  _g.append(tg)
  _scroll_name["tg"][num] = tg; _scroll_name["bmp"][num] = bmp
 return tg

def _scroll_name_iter(num):


 if "demo" in os.listdir(): name = "%-Skylt.se" if num == "1" else ""
 else: name = str(varinit.settings["stations"][num]["mystation"]).strip()
 tg = _name_layer(num)
 if tg is None or not name: return
 key = _top_colour() + name
 if _scroll_name["text"].get(num) == key: return
 bmp = _scroll_name["bmp"][num]
 font = fonts[0]
 w = bmp.width
 while name and _text_width(name, font) > w - 4: name = name[:-1]
 bmp.fill(0)
 _scroll_name["text"][num] = None
 for _ in _render_iter([0], _top_colour() + name, 1, 0, large=True, target_bmp=bmp,
start_x=max(0, (w - _text_width(name, font)) // 2)): yield
 _scroll_name["text"][num] = key

def _scroll_name_draw(num):
 if "n" + num in _sf["jobs"]:
  while "n" + num in _sf["jobs"]: _job_step("n" + num)
 else:
  for _ in _scroll_name_iter(num): pass
 tg = _scroll_name["tg"].get(num)
 if tg is not None and _scroll_name["text"].get(num): tg.hidden = False

def scroll_name_show():
 varinit.scroll_name_due = False
 _scroll_name["until"] = time.monotonic() + SCROLL_NAME_SECS
 _scroll_name_draw("1")
 if scroll_two() and varinit.scroll2_on: _scroll_name_draw("2")

def scroll_name_hide():
 _scroll_name["until"] = 0
 for tg in _scroll_name["tg"].values(): tg.hidden = True

def _scroll_name_tick():
 if time.monotonic() >= _scroll_name["until"]: scroll_name_hide()

def scroll_two():


 return bool(side_by_side() and varinit.display.width == 128
and varinit.display.height == 64 and not varinit.rotated)

def _scroll2_layers():
 if varinit.tg2b is not None: return
 varinit.top2 = displayio.Bitmap(top.width, 16, 10)
 varinit.bottom2 = displayio.Bitmap(bottom.width, 16, 10)
 varinit.tg1b = displayio.TileGrid(varinit.top2, pixel_shader=palette, x=0, y=32)
 varinit.tg2b = displayio.TileGrid(varinit.bottom2, pixel_shader=palette, x=varinit.if_long, y=48)
 varinit.tg1b.hidden = True; varinit.tg2b.hidden = True
 _g = displayio.Group()
 _g.append(varinit.tg1b); _g.append(varinit.tg2b)
 varinit.scroll2_group = _g

 _above = []
 while len(varinit.group) > 3: _above.insert(0, varinit.group.pop())
 varinit.group.append(_g)
 for _layer in _above: varinit.group.append(_layer)

def scroll_second(message=None):


 if message is not None: _sf["msg4"] = str(message)











SCROLL_FRAME = 0.04
SCROLL_PREP = 10
GC_EVERY = 20
_sf = {"next": None, "jobs": {}, "pending": {}, "prepped": {}, "busy": False, "gc_at": 0, "spare": {},
"prep_due": None, "prep_left": 0, "hold": False, "intro_until": None, "refresh8": 22 * 8,
"s2_at": None, "s2_data": None, "msg4": None, "show4": None,
"page": {}, "pages": {}, "pdata": {}, "top_shown": {}, "top_next": {}, "live_at": {}}



try: from supervisor import ticks_ms as _ticks
except ImportError: _ticks = lambda: (time.monotonic_ns() // 1000000) & 0x1FFFFFFF
def _tdiff(a, b): return ((a - b + 0x10000000) & 0x1FFFFFFF) - 0x10000000
def _tadd(a, ms): return (a + ms) & 0x1FFFFFFF

MAX_SLACK_MS = 6
MAX_MIN_MS = 16

def _period_ms():

 if _speed() == 3: return max(MAX_MIN_MS, (_sf["refresh8"] >> 3) + MAX_SLACK_MS)
 return int(SCROLL_FRAME * 1000) * scroll_factor()

def _speed():

 try: v = int(varinit.settings.get("scroll", 0))
 except: return 0
 return 3 if v == 2 else v

def _px_secs():

 return _period_ms() / 1000

def _row_tg(r): return varinit.tg2 if r == "1" else varinit.tg2b
def _row_sum(r): return varinit.scrollsum if r == "1" else varinit.scrollsum2
def _set_sum(r, w):
 if r == "1": varinit.scrollsum = w
 else: varinit.scrollsum2 = w

def _layers_visibility():

 if varinit.tg2b is not None:
  _h = not (varinit.scroll2_on and varinit.tg3.y == 32)
  if varinit.tg2b.hidden != _h: varinit.tg1b.hidden = _h; varinit.tg2b.hidden = _h
  if _h and "2" in _scroll_name["tg"]: _scroll_name["tg"]["2"].hidden = True
 if _scroll_name["until"] and varinit.tg3.y != 32: scroll_name_hide()



JOB_KEYS = ("1", "2", "1t", "2t", "n1", "n2")

def _job_start(r, text, bmp):
 bmp.fill(0)
 res = [0]
 _sf["jobs"][r] = (_render_iter(res, text, large=True, target_bmp=bmp), res)
 _set_sum(r, 100000)
 until = _tadd(_ticks(), 3)
 while r in _sf["jobs"] and _tdiff(until, _ticks()) > 0: _job_step(r)

def _job_step(key):
 gen, res = _sf["jobs"][key]
 try:
  next(gen); next(gen)
 except StopIteration:
  del _sf["jobs"][key]
  if res is not None: _set_sum(key, res[0])

def _jobs_work(until):

 jobs = _sf["jobs"]
 while jobs:
  for key in JOB_KEYS:
   if key in jobs:
    if _tdiff(until, _ticks()) <= 0: return
    gen, res = jobs[key]
    try:
     next(gen); next(gen)
    except StopIteration:
     del jobs[key]
     if res is not None: _set_sum(key, res[0])

def _spare(r):
 b = _sf["spare"].get(r)
 if b is None:
  b = displayio.Bitmap(top.width, 16, 10)
  _sf["spare"][r] = b
 return b

def _top_bmp(r): return top if r == "1" else varinit.top2

def _ops_iter(ops, bmp):

 bmp.fill(0)
 _e = [0]
 for op in ops:
  if op is None: bmp.fill(0); continue
  _text, _x, _after = op
  if _after: _x += _e[0]
  for _ in _render_iter(_e, _text, 1, target_bmp=bmp, start_x=_x, clear_from=(_e[0] if _after else 0)): yield

def _compose(r, kind, data):


 global _top_defer
 ops = None
 if kind in ("msg", "dev"):

  text = reformat_data([["1", str(data), "***", "", ""]], colored=(r == "2" and kind == "msg"))
  if kind == "dev": text = _msg_colour() + text
 elif r == "2" and not data:
  text = varinit.text[6]; ops = []
  _sf["pages"][r] = 1
 else:
  _top_defer = []
  try: text = _dep_line(data, r, deferred=True)
  finally: ops = _top_defer; _top_defer = None
  if r == "1" and not ops: ops = None
 if ops is not None: _sf["jobs"][r + "t"] = (_ops_iter(ops, _spare(r)), None)
 else: _sf["top_next"].pop(r, None)
 return text, ops is not None

def _frame_due(now, period):

 nxt = _sf["next"]
 if nxt is None or not -period <= _tdiff(now, nxt) <= 3 * period: return now
 return nxt

def scroll_timed():



 period = _period_ms()
 nxt = _frame_due(_ticks(), period)
 rest = _tdiff(nxt, _ticks())
 if rest > 12: time.sleep((rest - 10) / 1000)
 while _tdiff(nxt, _ticks()) > 0: pass
 _sf["next"] = _tadd(nxt, period)
 _scroll_step()


 _x = varinit.tg2.x
 if _x > _sf.get("pw_x", _x): _sf["pw_due"] = True
 _sf["pw_x"] = _x
 if _x <= 0 and _sf.get("pw_due"):
  _sf["pw_due"] = False
  _power("measure")



 lc = varinit.shared["loop_counter"]
 if lc >= 0 and (lc == 0 or not _live_on()) and time.monotonic() > varinit.shared["scroll_timer"] + varinit.updatedelay:
  _sf["page"].pop("1", None)
  scroll_mode()
 elif varinit.tg2.x < -varinit.scrollsum: scroll_mode()
 elif varinit.shared["loop_counter"] > 0: _live_top("1")

def scroll_frame():


 if varinit.display.height <= 32: return scroll_timed()
 period = _period_ms()
 nxt = _frame_due(_ticks(), period)
 if _sf["jobs"]:
  _jobs_work(_tadd(nxt, -3))


  if _sf["jobs"] and _speed() == 3: _jobs_work(_tadd(_ticks(), 2))
 rest = _tdiff(nxt, _ticks())


 if rest > 12: time.sleep((rest - 10) / 1000)
 while _tdiff(nxt, _ticks()) > 0: pass
 _sf["next"] = _tadd(nxt, period)
 _scroll_step()
 _scroll_rows(True)


 r = _sf.get("prep_due")
 if r:
  _sf["prep_due"] = None
  _prep_guarded(r, _sf.get("prep_left", 0))

def _scroll_idle():



 try:
  now = _ticks()
  period = _period_ms()
  nxt = _frame_due(now, period)
  rest = _tdiff(nxt, now)
  if rest > 0:
   if _sf["jobs"] and rest > 3: _jobs_work(_tadd(now, min(2, rest - 3)))
   return
  _sf["next"] = _tadd(nxt, period)
  _scroll_step()
 except Exception as e: print("Scroll, frame during a fetch:", e)

def _bg_tick():
 f = _smooth.get("fn")
 if f: f()

def _scroll_step():
 _px = 0 if _sf["hold"] else 1
 varinit.tg2.x -= _px
 if varinit.scroll2_on and varinit.tg2b is not None: varinit.tg2b.x -= _px
 if _scroll_name["until"]: _scroll_name_tick()
 _layers_visibility()
 t = _ticks()
 display.refresh(minimum_frames_per_second=0)

 _sf["refresh8"] += _tdiff(_ticks(), t) - (_sf["refresh8"] >> 3)

def _scroll_rows(prep):
 lc = varinit.shared["loop_counter"]
 if lc <= 0:
  varinit.scroll2_on = bool(_sf.get("intro2"))
  if _sf["busy"]: return
  _intro = intro_active()
  if _intro:


   if _sf["intro_until"] is not None: _done = time.monotonic() >= _sf["intro_until"]
   else: _done = varinit.tg2.x < -varinit.scrollsum
   if not _done: return
  if lc == 0 and prep and (_intro or time.monotonic() > varinit.shared["scroll_timer"] + varinit.updatedelay
or varinit.tg2.x < -varinit.scrollsum):


   varinit.shared["loop_counter"] = 1
   for k in ("1", "1t"): _sf["jobs"].pop(k, None)
   _sf["pending"].pop("1", None); _sf["prepped"]["1"] = True
   _sf["page"].pop("1", None); _sf["pages"].pop("1", None)
   varinit.shared["scroll_timer"] = 0
   _prep_guarded("1", 0)
   if _intro: intro_end()
   _row_end("1")
  elif varinit.tg2.x < -varinit.scrollsum and not (_sf.get("intro2") and varinit.tg2b.x >= -varinit.scrollsum2):
   scroll_mode()
  return
 _row_logic("1", prep)
 if not scroll_two():
  varinit.scroll2_on = False
  return
 if varinit.scroll2_on: _row_logic("2", prep)
 elif prep and not _sf["busy"]:

  _scroll2_layers()
  _sf["s2_at"] = None; _sf["show4"] = None
  _sf["jobs"].pop("2", None); _sf["pending"].pop("2", None)
  _sf["page"].pop("2", None); _sf["pages"].pop("2", None)
  _prep_guarded("2", 0)
  varinit.scroll2_on = True
  _row_end("2")

def _row_logic(r, prep):
 _live_top(r)
 if r in _sf["jobs"]: return
 left = _row_tg(r).x + _row_sum(r)
 if left < 0:
  _row_end(r)
  return
 if prep and not _sf["busy"] and not _sf["prepped"].get(r) and r not in _sf["pending"] \
and not _sf.get("prep_due") and left * _px_secs() <= SCROLL_PREP:
  _sf["prepped"][r] = True
  _sf["prep_due"] = r; _sf["prep_left"] = left

def _prep_guarded(r, left):
 _sf["busy"] = True
 _smooth["fn"] = _scroll_idle; _smooth["idle"] = True; _smooth["poll"] = 0.003
 try:
  c = _prep(r, left)
  if c:
   text, has_top = _compose(r, c[0], c[1])
   _sf["pending"][r] = (c[0], text, has_top, c[2], c[3])
  if int(varinit.settings.get("show_my_station", 0)) and ("n" + r) not in _sf["jobs"]:
   _sf["jobs"]["n" + r] = (_scroll_name_iter(r), None)
 except Exception as e: print("Scroll, next text:", e)
 finally:
  _sf["busy"] = False
  _smooth["fn"] = None; _smooth["idle"] = False; _smooth["poll"] = 0.01

def _rows_copy(data):

 try: return [list(x) for x in data]
 except Exception: return data

MSG_EVERY = 3

def _top_key(data):

 try:
  a = data[0]
  if str(a[0]) == "1" or len(a) < 13: return None
  return (a[1], a[2], a[3], a[12])
 except Exception: return None

SCROLL_MAX = 7

def _dep_line(data, r="1", deferred=False):



 data = data[:SCROLL_MAX + 1]
 _sf["pdata"][r] = _rows_copy(data)
 pick = _sf["page"].get(r, 0)
 _page["pick"] = pick; _page["n"] = 1
 try: text = reformat_data(data, colored=True)
 finally: _page["pick"] = 0
 n = _page["n"]; _page["n"] = 1
 _sf["pages"][r] = n
 _sf["page"][r] = (pick + 1) % n if n > 1 else 0
 key = _top_key(_sf["pdata"][r])
 if deferred: _sf["top_next"][r] = key
 else: _sf["top_shown"][r] = key
 return text

LIVE_EVERY = 1

def _live_on():




 return bool(int(varinit.settings.get("live_scroll", 0)))

def _top_now(r):


 rows = _sf["pdata"].get(r)
 st = varinit.server_time
 if not rows or not st: return None
 now = st[1] + int(time.monotonic() - st[0])
 try: offset = int(varinit.settings["stations"][r]["offset"])
 except Exception: offset = 0
 for row in rows:
  if not isinstance(row, list) or str(row[0]) == "1" or len(row) < 13: return None
  diff = row[12] - now
  if diff < 0: continue
  m = round(diff / 60)
  if m <= offset: continue
  row = list(row)
  if not varinit.settings["clocktime"]: row[3] = str(m)
  return row
 return False

def _live_top(r):



 try:
  now = time.monotonic()
  if now < _sf["live_at"].get(r, 0): return
  _sf["live_at"][r] = now + LIVE_EVERY
  if not _live_on(): return
  shown = _sf["top_shown"].get(r)
  if shown is None or _sf["busy"] or _top_defer is not None or intro_active(): return
  row = _top_now(r)
  if row is None: return
  key = None if row is False else (row[1], row[2], row[3], row[12])
  if key == shown: return
  if row is False:
   _sf["top_shown"][r] = None
   cls(_top_bmp(r))
   return
  _sf["top_shown"][r] = key
  if r == "2": varinit.scroll_target = (varinit.top2, varinit.bottom2)
  pick, n = _page["pick"], _page["n"]
  try: reformat_data([row], colored=True)
  finally:
   _page["pick"], _page["n"] = pick, n
   if r == "2": varinit.scroll_target = None
 except Exception as e: print("Live top row:", e)

def _rows_now(r):




 rows = _sf["pdata"].get(r)
 if not rows: return None
 rows = _rows_copy(rows)
 st = varinit.server_time
 if not _live_on() or not st or not isinstance(rows[0], list) or str(rows[0][0]) == "1": return rows
 now = st[1] + int(time.monotonic() - st[0])
 try: offset = int(varinit.settings["stations"][r]["offset"])
 except Exception: offset = 0
 clock = varinit.settings["clocktime"]
 out = []
 for row in rows:
  if len(row) < 13: out.append(row); continue
  diff = row[12] - now
  if diff < 0: continue
  m = round(diff / 60)
  if m <= offset: continue
  if not clock: row[3] = str(m)
  out.append(row)
 return out

def _rows_changed(rows, r):

 old = _sf["pdata"].get(r) or []
 if len(rows) != len(old): return True
 for a, b in zip(rows, old):
  if a[3] != b[3]: return True
 return False

def _rows_next(r):


 rows = _rows_now(r)
 if not rows: return None
 if _sf["pages"].get(r, 1) > 1 or _rows_changed(rows, r): return rows
 return None

def _prep(r, left):


 now = time.monotonic()
 if r == "2":
  if _sf["msg4"] is not None:
   m = _sf["msg4"]; _sf["msg4"] = None
   return ("dev", m, False, False)
  if _sf["s2_at"] is None or now - _sf["s2_at"] >= varinit.updatedelay:

   before = varinit.active_message; varinit.active_message = False
   try: data = get_departure(num="2")
   finally: status = varinit.active_message; varinit.active_message = before
   _sf["s2_at"] = None if status else time.monotonic()
   _sf["s2_data"] = _rows_copy(data)
  elif _sf["show4"] in ("msg", "dev"): data, status = _rows_copy(_sf["s2_data"]), False
  else:

   data = _rows_next("2")
   if data is None: return None
   status = False
  return ("dep", data, status, False)
 after_msg = varinit.active_message

 _sf["passes"] = _sf.get("passes", 0) + 1
 _dev = not after_msg and _sf["passes"] >= MSG_EVERY and int(varinit.settings["show_msgs"]) \
and varinit.shared["nightcount"] < 2


 _pass = (varinit.if_long + varinit.scrollsum) * _px_secs()
 if not _dev and not after_msg and now + (left * _px_secs()) + _pass / 2 <= varinit.shared["scroll_timer"] + varinit.updatedelay:

  rows = _rows_next("1")
  return None if rows is None else ("dep", rows, False, False)
 if not after_msg:
  if now > varinit.ad_timer + varinit.ad_delay * 60 and varinit.shared["nightcount"] < 2:

   try:
    ad = ad_message()
    if ad:
     if scroll_two(): _sf["msg4"] = str(ad)
     else: return ("dev", ad, False, False)
   except Exception as e: print("Scroll, ad:", e)
  elif _dev:
   _sf["passes"] = 0
   if scroll_two():

    try: _sf["msg4"] = str(get_deviations())
    except Exception as e: print("Scroll, message:", e)
    varinit.deviations_timer = now
   else:
    try: m = get_deviations()
    except: m = " "
    varinit.deviations_timer = now
    return ("dev", m, False, False)
 before = varinit.active_message; varinit.active_message = False
 try: data = get_departure(num="1")
 finally: status = varinit.active_message; varinit.active_message = before
 return ("dep", data, status, after_msg)

def _row_end(r):

 _row_tg(r).x = varinit.if_long
 _sf["prepped"][r] = False
 c = _sf["pending"].pop(r, None)
 if r == "1":
  nightcheck()
  varinit.tg1.y, varinit.tg2.y, varinit.tg3.y = 0, 16, 32
  cls(topbottom)
 if c is None: return
 kind, text, has_top, status, after_msg = c
 if has_top:
  while r + "t" in _sf["jobs"]: _job_step(r + "t")
  _copy_window(_top_bmp(r), _spare(r), 0, 0, 0, top.width)
  if r in _sf["top_next"]: _sf["top_shown"][r] = _sf["top_next"].pop(r)
 if r == "2":
  _sf["show4"] = kind
  _job_start("2", text, varinit.bottom2)
  return
 if after_msg or varinit.active_message:
  varinit.active_message = False
  varinit.deviations_timer = time.monotonic()
 varinit.active_message = True if kind in ("msg", "dev") else status
 _job_start("1", text, bottom)
 varinit.shared["scroll_timer"] = time.monotonic() + random.randint(0, 10)
 if varinit.scroll_name_due: scroll_name_show()



 if time.monotonic() - _sf["gc_at"] >= GC_EVERY:
  _sf["gc_at"] = time.monotonic()
  gc.collect()

def _intro_stations():

 if merged_list(): nums = merge_stations()
 elif scroll_two(): nums = ("1", "2")
 else: nums = ("1",)
 out = []
 for n in nums:
  st = varinit.settings["stations"].get(n)
  if not st: continue
  if n != "1" and (str(st.get("siteid", "")) in ("", "0", "00", "000") or not str(st.get("mystation", "")).strip()): continue
  out.append(n)
 return out

INTRO_SECS = 3
INTRO_DOT = "  *  "

def _intro_fit(text, w):
 _f = fonts[0]
 while text and _text_width(text, _f) > w: text = text[:-1]
 return text

def _intro_line(bmp, text, tg, y):

 _w = varinit.display.width
 text = _intro_fit(text, _w - 2)
 x = max(0, (_w - _text_width(text, fonts[0])) // 2)
 renderstring(_top_colour() + text, 1, 0, large=True, _cls=bmp, target_bmp=bmp, start_x=x)
 tg.x = 0; tg.y = y

def intro_names():



 names = [str(varinit.settings["stations"][n]["mystation"]).strip() for n in _intro_stations()]
 names = [n for n in names if n] or [""]
 _sf["top_shown"].clear()
 _h = varinit.display.height; _w = varinit.display.width
 cls(top); cls(bottom)
 varinit.scrollsum = 0
 _sf["hold"] = True; _sf["intro_until"] = time.monotonic() + INTRO_SECS
 if _h >= 64:
  names = names[:3]
  y0 = (_h - 16 * len(names)) // 2
  rows = [(top, varinit.tg1)]
  if len(names) > 1:


   _scroll2_layers()
   for k in ("2", "2t"): _sf["jobs"].pop(k, None)
   _sf["pending"].pop("2", None); _sf["prepped"]["2"] = False
   cls(varinit.top2); cls(varinit.bottom2)
   rows += [(varinit.top2, varinit.tg1b), (varinit.bottom2, varinit.tg2b)]
   _sf["intro2"] = True; varinit.scroll2_on = True
  for i, n in enumerate(names): _intro_line(rows[i][0], n, rows[i][1], y0 + 16 * i)
 elif len(names) == 2:
  _intro_line(top, names[0], varinit.tg1, 0)
  _intro_line(bottom, names[1], varinit.tg2, 16)
 else:
  line = INTRO_DOT.join(names)
  if _text_width(line, fonts[0]) <= _w - 2: _intro_line(top, line, varinit.tg1, 8)
  else:

   _sf["hold"] = False; _sf["intro_until"] = None; _sf["intro_pass"] = True
   varinit.tg2.y = 8
   varinit.scrollsum = renderstring(_top_colour() + line, large=True, _cls=bottom)
   varinit.tg2.x = varinit.if_long

def intro_active():
 return _sf.get("intro_until") is not None or bool(_sf.get("intro_pass"))

def intro_end():

 _sf["hold"] = False; _sf["intro_until"] = None; _sf["intro_pass"] = False
 varinit.tg1.x = 0; varinit.tg1.y = 0; varinit.tg2.y = 16
 if varinit.tg1b is not None: varinit.tg1b.y = 32; varinit.tg2b.y = 48; varinit.tg2b.x = varinit.if_long
 if _sf.get("intro2"):
  _sf["intro2"] = False; varinit.scroll2_on = False
  cls(varinit.top2); cls(varinit.bottom2)

def tidy_memory():






 gc.collect()

def scroll_mode():




 for k in ("1", "1t"): _sf["jobs"].pop(k, None)
 _sf["pending"].pop("1", None); _sf["prepped"]["1"] = False
 _full_speed()
 if varinit.if_long > 128: version_delay(slowdown=2)
 nightcheck()
 varinit.tg1.y, varinit.tg2.y, varinit.tg3.y = 0, 16, 32
 cls(topbottom)
 if intro_active(): intro_end()
 lc = varinit.shared["loop_counter"]
 _intro = False
 if lc <= 0: _sf["top_shown"].clear(); _sf["page"].pop("1", None)
 if lc == -7: reset()
 elif lc == -5:
  varinit.font = varinit.fonts[0]
  wifiattempt()

  varinit.first_start = False
  if varinit.settings["long"] == -1:
   varinit.settings["listmode"] = 1

  if "textfil.txt" in os.listdir(): varinit.scrollsum = -varinit.if_long - 1
  else: _intro = True
 elif lc == -4 and "textfil.txt" in os.listdir():
  try:
   varinit.scrollsum = renderstring(varinit.textfil.pop(0), _cls=bottom)
  except:
   renderstring("Loading text...", 1, 0, large=True, _cls=top)
   varinit.scrollsum = renderstring("***", _cls=bottom)
   with open("textfil.txt") as f:
    varinit.textfil = f.read().splitlines()
   print(varinit.textfil)
   renderstring("", 1, 0, large=True, _cls=top)
  varinit.shared["loop_counter"] = -5
  print("TEXT")
 elif lc in (-4, -3): _intro = True
 if _intro:
  intro_names()
  varinit.shared["loop_counter"] = -1
 if not intro_active(): varinit.tg2.x = varinit.if_long
 varinit.shared["loop_counter"]+=1
 if varinit.shared["loop_counter"] > 0:
  if varinit.active_message == True:
   reset_scroll()
   varinit.active_message = False
  elif time.monotonic() > varinit.shared["scroll_timer"] + updatedelay:
   cls(bottom, _refresh=True)
   tidy_memory()
   if time.monotonic() > varinit.ad_timer + varinit.ad_delay * 60 and varinit.shared["nightcount"] < 2:
    try:
     ad = ad_message()
     if ad and scroll_two():
      scroll_second(message=ad)
      varinit.scrollsum = renderstring(_dep_line(get_departure()), large=True)
     elif ad:
      varinit.scrollsum = renderstring(_msg_colour() + reformat_data([["1", ad,"***","",""]]), large=True, _cls=bottom)
      varinit.active_message = True
     else: varinit.scrollsum = renderstring(_dep_line(get_departure()), large=True)
    except: varinit.scrollsum = renderstring(_dep_line(get_departure()), large=True)

   elif time.monotonic() > varinit.deviations_timer + (varinit.deviations_delay * 60) \
and int(varinit.settings["show_msgs"]) and varinit.shared["nightcount"] < 2 \
and scroll_two():

    try: scroll_second(message=get_deviations())
    except Exception as e: print("Scroll, message:", e)
    varinit.deviations_timer = time.monotonic()
    varinit.scrollsum = renderstring(_dep_line(get_departure()), large=True)
   elif time.monotonic() > varinit.deviations_timer + (varinit.deviations_delay * 60) \
and int(varinit.settings["show_msgs"]) and varinit.shared["nightcount"] < 2:
    try: varinit.scrollsum = renderstring(_msg_colour() + reformat_data([["1", get_deviations(),"***","",""]]), large=True, _cls=bottom)
    except: varinit.scrollsum = renderstring(reformat_data([["1", " ","***","",""]]), large=True, _cls=bottom)
    varinit.deviations_timer = time.monotonic()
    varinit.active_message = True
   else: varinit.scrollsum = renderstring(_dep_line(get_departure()), large=True)
   rnd = random.randint(0, 10)
   varinit.shared["scroll_timer"] = time.monotonic() + rnd
   print("RND: ", rnd)
   if varinit.scroll_name_due: scroll_name_show()
  else:

   rows = _rows_next("1")
   if rows is not None:
    cls(bottom)
    varinit.scrollsum = renderstring(_dep_line(rows), large=True)

CLOCK_ROW_MARK = "__clock__"
MSG_ROW_MARK = "__msg__"

def clock_parts():

 t = time.localtime(varinit.currenttime)
 def _z(n):
  s = str(n)
  return "0" + s if len(s) == 1 else s

 return _z(t[3]) + ":" + _z(t[4]), ""

def apply_clock_row(trainlist, is_clock_station=True):





 _tick = ticker_rows(trainlist)
 _clock = int(varinit.settings.get("show_clock_row", 0))
 if not _clock and not _tick: return trainlist

 if isinstance(trainlist, str):
  trainlist = [["", "", trainlist.strip()[:120], "", MSG_ROW_MARK]]
 if not isinstance(trainlist, list) or not trainlist: return trainlist
 if not isinstance(trainlist[0], list): return trainlist
 n = max(1, int(varinit.settings.get("maxdest", 1)))


 n = max(1, min(n, _list_rows()[0] - (1 if _tick else 0) - (1 if _clock else 0)))
 if not _clock: return trainlist[:n]
 kept = trainlist[:n]
 _left, _right = clock_parts() if is_clock_station else ("", "")
 kept.insert(0, ["0", "", _left, _right, CLOCK_ROW_MARK])
 return kept

def _mask_overlay(x0, x1, y0, y1):

 _bmp = varinit.overlay_bmp
 x0 = max(0, x0); x1 = min(x1, _bmp.width); y1 = min(y1, _bmp.height)
 if x1 <= x0 or y1 <= y0: return

 _piece = displayio.Bitmap(x1 - x0, y1 - y0, 11)
 _piece.fill(10)
 mxdraw.blit(_piece, _bmp, 0, 0, 0, x0, y0, x1, y1)
 mxdraw.blit(_bmp, _piece, x0, y0)

def _recent(num, secs=90):


 try:
  if num in varinit.cached_departure_data and time.monotonic() - varinit.cached_departure_at.get(num, -1e9) < secs:
   varinit.use_cached_data = True
   return True
 except Exception: pass
 return False




_plat = {"color": None, "chars": {}}
PLAT_SIGNS_MAX = 40
def _plat_char(text, color):
 _chars = _plat["chars"]
 if _plat["color"] != color or len(_chars) >= PLAT_SIGNS_MAX:
  _used = list(_chars.values())
  for _k in [_k for _k in _GLYPHS if _k[1] in _used]: del _GLYPHS[_k]
  for _c in _used: dicts.font_small.pop(_c, None)
  _chars = _plat["chars"] = {}
  _plat["color"] = color
 _c = _chars.get(text)
 if _c is None:
  _c = chr(0xE200 + len(_chars))
  dicts.font_small[_c] = dicts.make_plat_sign(text, color)
  _chars[text] = _c
 return _c

def list_mode(mini=False, half=False):

 try: return _list_mode(mini, half)
 finally: varinit.list_small_rot = False

class _ListView:



 pass


def _list_time(c, row, plain):





 t = row[3]
 lead = 0
 _clk = varinit.settings["clocktime"]
 if not _clk and not plain and not c._time_left:
  _ref = strlen("00")
  if strlen(t) < _ref: lead = _ref - strlen(t)
 _suffix = varinit.settings["mins"] if ((t or lead) and not _clk and not plain) else ""
 t += _suffix
 if len(row) > 7 and row[7] and not plain:
  t = row[7] + t
 if c.half: t = t.replace(" " + _suffix, "")
 if c._crowd[0] and not plain: t = dicts.CROWD_PAD + t
 return t, lead


def _list_time_px(tl):

 return tl[1] + strlen(tl[0])


def _list_time_empty(t, lead):


 if t[:1] == dicts.CROWD_PAD: return 0
 return lead + strlen(t[:len(t) - len(t.lstrip(" "))])


def _list_clear():
 cls(topbottom)

 _os = {}
 try:
  _os = varinit.dest_scroll_state
  if _os: _smooth["stopped"] = time.monotonic()
  for _dtg in varinit.dest_tgs: _dtg.hidden = True
  varinit.overlay_tg.hidden = True
  varinit.overlay_bmp.fill(0)
  varinit.dest_scroll_state = {}
 except: pass
 return _os


def _list_layout(mini, half):

 mini = varinit.settings["mini"]



 if varinit.rotated:


  half = False
  if varinit.display.width < 64: mini = True
 elif varinit.display.width <= 64:
  mini = True
  half = False
 elif side_by_side():
  half = True
  mini = True
 if varinit.settings["long"] == -1 and not varinit.rotated:
  mini = True
  half = True



 if varinit.if_long > 128: version_delay(slowdown=1)
 large_list = not mini and not half and not varinit.rotated and int(varinit.settings.get("large_list", 0))

 _show_line = line_len() > 0


 _crowd_on = bool(int(varinit.settings.get("crowd_icons", 0))) and not half and not varinit.rotated
 _crowd = [False]
 if _crowd_on:

  _cc = _SEG_CODE.get(varinit.settings.get("crowd_color"), 1)
  if getattr(varinit, "crowd_made", None) != _cc:
   try:
    dicts.make_crowd_icons(_cc, 0)
    for _k in [_k for _k in _GLYPHS if _k[1] in (dicts.CROWD_PAD, dicts.CROWD_NONE) or _k[1] in dicts.CROWD_ICONS.values()]: del _GLYPHS[_k]
    varinit.crowd_made = _cc
   except Exception as e:
    print("Crowding icons not made:", e); _crowd_on = False


 _plat_on = bool(int(varinit.settings.get("platform", 0))) and not (mini or half or large_list or varinit.rotated)
 _plat_cc = _SEG_CODE.get(varinit.settings.get("platform_color"), 1)
 xs_line_id = varinit.display.width <= 64 and _show_line
 multi_station_line_id = half and varinit.display.width > 64 and _show_line


 _icon_w = LIST_ICON_W[2 if mini else (0 if large_list else 1)] if (int(varinit.settings.get("list_icons", 0))
) else 0
 if _icon_w and large_list: _icon_w += 1

 _small_gap = 2 if not (mini or large_list or half or _icon_w) else 1
 varinit.currentfont = 1
 if mini: varinit.currentfont = 2
 elif large_list: varinit.currentfont = 0
 varinit.list_small_rot = bool(varinit.rotated and not mini)
 extrarow = 1 if mini else 0
 varinit.tg1.y, varinit.tg2.y, varinit.tg3.y = extrarow + 0-32, extrarow + 16-32, extrarow + 0

 _dest_scroll = int(varinit.settings.get("dest_scroll", 1))

 _line_left = varinit.settings.get("line_align", "left") != "right"
 _time_left = varinit.settings.get("time_align", "right") == "left"
 _r = 1
 try:
  if side_by_side():
   if varinit.settings["long"] == 0: _r = 2
   if varinit.settings["long"] == 1: _r = 3
  else: _r = 1
 except: pass







 col_w = varinit.if_long // _r
 COL_MARGIN = 2
 c = _ListView()
 c.mini, c.half, c.large_list, c._show_line, c._crowd_on, c._crowd = mini, half, large_list, _show_line, _crowd_on, _crowd
 c._plat_on, c._plat_cc, c.xs_line_id, c.multi_station_line_id, c._icon_w, c._small_gap = _plat_on, _plat_cc, xs_line_id, multi_station_line_id, _icon_w, _small_gap
 c.extrarow, c._dest_scroll, c._line_left, c._time_left, c._r, c.col_w = extrarow, _dest_scroll, _line_left, _time_left, _r, col_w
 c.COL_MARGIN = COL_MARGIN
 return c


def _list_fetch(c):

 half, _r = c.half, c._r


 _old_scroll = {}

 if varinit.shared["startup"] or varinit.shared["loop_counter"] == -7:
  _old_scroll = _list_clear()
  ticker_hide()


 varinit.shared["startup"] = False
 if varinit.shared["loop_counter"] == -7: reset()
 if time.monotonic() > varinit.ad_timer + varinit.ad_delay * 60 and varinit.shared["nightcount"] < 2:

  try:
   ad = ad_message()
   if ad: _ticker["ad"] = " ".join(str(ad).split())
  except Exception as e: print("ad:", e)





 merge_list_mode = merged_list()
 _fresh = getattr(varinit, "list_fresh", False)
 varinit.list_fresh = False
 _smooth["idle"] = True
 varinit.list_fetching = True
 try:
  if ticker_wanted(): _ticker_fetch()
  if merge_list_mode:
   print("Fetching merged stops")
   _data = reformat_data(merge_departures(merge_stations()))
   i = 0
  elif half:

   if not hasattr(varinit, "fetch_cycle"): varinit.fetch_cycle = 0
   if _fresh:


    for _n in range(2, _r + 1):
     _recent(str(_n))
     varinit.traindata[_n] = apply_clock_row(reformat_data(get_departure(num=str(_n))), is_clock_station=False)
    varinit.fetch_cycle = 0
   i = varinit.fetch_cycle % _r
   print("Fetching: ", i+1)
   if _fresh: _recent(str(i + 1))
   _data = reformat_data(get_departure(num = str(i+1)))
   varinit.fetch_cycle = (varinit.fetch_cycle + 1) % _r
  else:
   print("Fetching: ", 1)
   if _fresh: _recent("1")
   _data = reformat_data(get_departure(num = "1"))
   i = 0
 finally:
  _smooth["idle"] = False
  varinit.list_fetching = False

 _wait = varinit.station_name_until - time.monotonic()
 if _wait > 0: time.sleep(min(_wait, 5))
 varinit.station_name_until = 0

 _old_scroll = _list_clear() or _old_scroll
 varinit.traindata[i+1] = apply_clock_row(_data, is_clock_station=(i == 0))
 return _old_scroll


def _list_column(c, record, trainlist):

 large_list, multi_station_line_id, xs_line_id, half, col_w, _r = c.large_list, c.multi_station_line_id, c.xs_line_id, c.half, c.col_w, c._r
 COL_MARGIN, _crowd_on, _crowd, _plat_on, _time_left = c.COL_MARGIN, c._crowd_on, c._crowd, c._plat_on, c._time_left


 _lr = _list_rows()
 _vis = trainlist[:_lr[0] + (1 if varinit.display.height > _lr[0] * _lr[1] else 0)] if isinstance(trainlist, list) else trainlist
 if (large_list or multi_station_line_id) and isinstance(trainlist, list):
  _max_lw = 0
  for _a in _vis:
   if isinstance(_a, list) and len(_a) > 1:
    _w = strlen(_a[1][:line_len()])
    if _w > _max_lw: _max_lw = _w
  if large_list: line_col = (_max_lw + 2) if (_max_lw and line_len()) else 0
  else: line_col = _max_lw + 1 if _max_lw else 0
 else:
  line_col = 0

 _xs_max_lw = 0
 if xs_line_id and isinstance(trainlist, list):
  for _a in _vis:
   if isinstance(_a, list) and len(_a) > 1:
    _w = strlen(_a[1][:line_len()])
    if _w > _xs_max_lw: _xs_max_lw = _w



 _norm_max_lw = 0
 if isinstance(trainlist, list):
  for _a in _vis:
   if isinstance(_a, list) and len(_a) > 1:
    _w = strlen(_a[1][:line_len()])
    if _w > _norm_max_lw: _norm_max_lw = _w



 multiple_offset = (int(record) - 1) * col_w if half else 0
 _col_l = multiple_offset + (COL_MARGIN if (half and int(record) > 1) else 0)
 _col_r = (multiple_offset + col_w - (COL_MARGIN if int(record) < _r else 0)) if half else varinit.if_long


 if isinstance(trainlist, list) and (half or len(trainlist) > 1 or varinit.display.width <= 64):
  _wr = []
  for _a in trainlist:
   if isinstance(_a, list) and len(_a) > 4 and _a[4] == MSG_ROW_MARK:
    _aw = (_col_r - _col_l - 1) if half else ((varinit.display.width if varinit.display.width <= 64 else varinit.if_long) - 1)
    for _l in _wrap_text(_a[2], _aw): _wr.append(["", "", _l, "", MSG_ROW_MARK])
   else: _wr.append(_a)
  trainlist = _wr


 _crowd[0] = False
 if _crowd_on and isinstance(trainlist, list):
  for _a in _vis:
   if isinstance(_a, list) and len(_a) > 11 and _a[11] in dicts.CROWD_ICONS: _crowd[0] = True; break




 _plat_w = 0
 if _plat_on and isinstance(trainlist, list):
  try:
   for _a in _vis:
    if isinstance(_a, list) and len(_a) > 8 and not (len(_a) > 4 and _a[4] in (CLOCK_ROW_MARK, MSG_ROW_MARK)):
     _p = dicts.plat_text(_a[8])
     if _p: _plat_w = max(_plat_w, dicts.plat_width(_p))
  except Exception as e:
   print("Platform signs not made:", e); _plat_w = 0
 _crowd_shift = 0
 _plat_r = 0
 if _crowd[0] or _plat_w:
  _lead = -1
  _t_w = 0
  for _a in _vis:
   if isinstance(_a, list) and len(_a) > 3 and not (len(_a) > 4 and _a[4] in (CLOCK_ROW_MARK, MSG_ROW_MARK)):
    _m, _ml = _list_time(c, _a, False)
    _t_w = max(_t_w, _ml + strlen(_m))
    _w = _list_time_empty(_m.replace(dicts.CROWD_PAD, ""), _ml)
    if _lead < 0 or _w < _lead: _lead = _w
  if _lead < 0: _lead = 0
  if _crowd[0]: _crowd_shift = _lead


  _plat_r = varinit.if_long - _t_w + _lead - 2
 _plat_l = _plat_r - _plat_w + 1


 _time_w = 0
 if _time_left and isinstance(trainlist, list):
  for _a in trainlist[:_lr[0] + 1]:
   if isinstance(_a, list) and len(_a) > 3 and not (len(_a) > 4 and _a[4] in (CLOCK_ROW_MARK, MSG_ROW_MARK)):
    _w = _list_time_px(_list_time(c, _a, False))
    if _w > _time_w: _time_w = _w



 _centre_msgs = []
 _kinds = [(_a[4] if (isinstance(_a, list) and len(_a) > 4) else None) for _a in trainlist] if isinstance(trainlist, list) else []
 if not half and _kinds and MSG_ROW_MARK in _kinds and not [_k for _k in _kinds if _k not in (CLOCK_ROW_MARK, MSG_ROW_MARK)]:
  _centre_msgs = [" ".join(_a[2] for _a in trainlist if _a[4] == MSG_ROW_MARK)]
  trainlist = [_a for _a in trainlist if _a[4] == CLOCK_ROW_MARK]
 c._lr, c._vis, c.line_col, c._xs_max_lw, c._norm_max_lw, c.multiple_offset = _lr, _vis, line_col, _xs_max_lw, _norm_max_lw, multiple_offset
 c._col_l, c._col_r, c._plat_w, c._crowd_shift, c._plat_r, c._plat_l = _col_l, _col_r, _plat_w, _crowd_shift, _plat_r, _plat_l
 c._time_w, c._centre_msgs = _time_w, _centre_msgs
 return trainlist


def _list_row(c, record, x, all, _old_scroll):

 mini, half, large_list, _show_line, _crowd, _plat_cc = c.mini, c.half, c.large_list, c._show_line, c._crowd, c._plat_cc
 xs_line_id, multi_station_line_id, _icon_w, _small_gap, extrarow, _dest_scroll = c.xs_line_id, c.multi_station_line_id, c._icon_w, c._small_gap, c.extrarow, c._dest_scroll
 _line_left, line_col, _xs_max_lw, _norm_max_lw, multiple_offset, _col_l = c._line_left, c.line_col, c._xs_max_lw, c._norm_max_lw, c.multiple_offset, c._col_l
 _col_r, _plat_w, _crowd_shift, _plat_r, _plat_l, _time_w = c._col_r, c._plat_w, c._crowd_shift, c._plat_r, c._plat_l, c._time_w
 _centre_msgs = c._centre_msgs
 is_clock_row = len(all) > 4 and all[4] == CLOCK_ROW_MARK
 is_msg_row = len(all) > 4 and all[4] == MSG_ROW_MARK
 _iw = 0 if (is_clock_row or is_msg_row) else _icon_w
 if is_clock_row and int(record) != 1: return
 all[2] = all[2].split('(')[0].split(" via")[0]
 _strip_dest = varinit.settings.get("strip_dest", [])
 if isinstance(_strip_dest, list):
  for _sd in sorted(_strip_dest, key=lambda p: -len(str(p))):
   if _sd: all[2] = all[2].replace(_sd, "").strip()





 all[3], _t_lead = _list_time(c, all, is_clock_row or is_msg_row)
 _t_tail = 0


 if _time_w and not (is_clock_row or is_msg_row):
  _t_tail = max(0, _time_w - (_t_lead + strlen(all[3])))
 _t_px = _t_lead + strlen(all[3]) + _t_tail
 _t_any = bool(all[3] or _t_lead or _t_tail)

 _full_dest_w = 0
 _max_px = 0
 _line_col_w = 0
 _cell_scroll = False
 if varinit.rotated or varinit.display.width <= 64:
  _w = varinit.if_long if varinit.rotated else varinit.display.width
  _max_px = _w - _t_px
  if xs_line_id and not (is_clock_row or is_msg_row):
   _max_px -= _xs_max_lw + (1 if mini else 2)
  _max_px -= _iw
  all[2] = abbreviate_dest(all[2], _max_px)
  if (_dest_scroll and not (is_clock_row or is_msg_row)
and strlen(all[2]) > max(0, _max_px)):
   _full_dest_w = strlen(all[2])
  else:
   while len(all[2]) > 0 and strlen(all[2]) > _max_px:
    all[2] = all[2][:-1]
 elif large_list:
  _max_px = varinit.if_long - _t_px - (0 if (is_clock_row or is_msg_row) else line_col) - _iw


  if _crowd[0] and not (is_clock_row or is_msg_row): _max_px += _crowd_shift
  _font = fonts[varinit.currentfont]
  _lw = lambda _s: sum(_font.get(c, _font['_'])[0] for c in _s)
  if _dest_scroll and not (is_clock_row or is_msg_row) and _lw(all[2]) > max(0, _max_px):
   _full_dest_w = _lw(all[2])
  else:
   all[2] = abbreviate_dest(all[2], _max_px)
   while len(all[2]) > 0 and _lw(all[2]) > max(0, _max_px):
    all[2] = all[2][:-1]
 elif not half:
  _line_col_w = 0 if (is_clock_row or is_msg_row or not line_len()) else _norm_max_lw + _small_gap
  _max_px = varinit.if_long - _t_px - _line_col_w - 1 - _iw

  if _plat_w and not (is_clock_row or is_msg_row): _max_px = _plat_l - _line_col_w - _iw - 2
  _full_dest_w = strlen(all[2])
  if not (_dest_scroll and _full_dest_w > max(0, _max_px)):
   all[2] = abbreviate_dest(all[2], _max_px)
   while len(all[2]) > 0 and strlen(all[2]) > max(0, _max_px):
    all[2] = all[2][:-1]
 if half:
  if is_clock_row:


   _max_px = varinit.if_long - _t_px - 1
   while len(all[2]) > 0 and strlen(all[2]) > max(0, _max_px):
    all[2] = all[2][:-1]
  else:

   _lead = line_col if (multi_station_line_id and not is_msg_row) else 0
   _max_px = (_col_r - _t_px) - (_col_l + _lead) - (1 if _t_any else 0) - _iw


   if _t_any: _max_px += _list_time_empty(all[3], _t_lead)
   if _dest_scroll and not is_msg_row and _max_px >= 10 and strlen(all[2]) > _max_px:
    _cell_scroll = True
    while len(all[2]) > 0 and strlen(all[2]) > CELL_W: all[2] = all[2][:-1]
   else:
    while len(all[2]) > 0 and strlen(all[2]) > max(0, _max_px):
     all[2] = all[2][:-1]
 mins = all[2]

 if mini: all[2] = mins
 all[1] = all[1][:line_len()]

 line = all[1]
 dest = all[2]

 if varinit.rotated:
  offs = varinit.if_long - _t_px
 elif varinit.display.width <= 64:
  offs = varinit.display.width - _t_px
 else: offs = varinit.if_long - _t_px
 if half: offs = _col_r - multiple_offset - _t_px

 inv = 0

 mins_start_x = multiple_offset + offs



 _cmap = {"white": "brightwhite", "gray": "white", "orange": "yellow", "amber": "amber"}
 min_color = _cmap.get(varinit.settings.get("mins_color"), "white" if varinit.settings.get("listcolor_time", 0) else "yellow")
 lin_color = _cmap.get(varinit.settings.get("line_color"), "white" if varinit.settings["listcolor"] else "yellow")

 icon_color = _cmap.get(varinit.settings.get("icon_color"), "yellow")

 _cg = ""
 if _crowd[0] and not (is_clock_row or is_msg_row):
  _cg = dicts.CROWD_ICONS.get(all[11] if len(all) > 11 else "", dicts.CROWD_NONE)

 _pg = ""
 _pg_x = 0
 if _plat_w and not (is_clock_row or is_msg_row) and len(all) > 8:
  _p = dicts.plat_text(all[8])
  if _p:
   try:
    _pg = _plat_char(_p, _plat_cc)
    _pg_x = _plat_r - dicts.plat_width(_p) + 1
   except Exception as e: print("Platform sign:", e); _pg = ""

 dest_color = False if is_msg_row else {"white": "brightwhite", "gray": "white", "amber": "amber"}.get(varinit.settings.get("dest_color"), False)
 clock_color = {"gray": "white", "orange": "yellow", "yellow": "yellow", "amber": "amber"}.get(varinit.settings.get("clock_row_color", "white"), "brightwhite")


 if varinit.rotated or varinit.display.width <= 64:
  added_space_w = 0
  _line_w = 0
  line = ""
  if xs_line_id:
   line = all[1][:line_len()]
   added_space_w = _xs_max_lw + (1 if mini else 2)
   _line_w = _xs_max_lw
 elif mini:
  added_space_w = _norm_max_lw + 1
  _line_w = _norm_max_lw
  if half:
   added_space_w = (_col_l - multiple_offset) + (line_col if multi_station_line_id else 0)
   _line_w = (line_col - 1) if (multi_station_line_id and line_col) else 0
 elif large_list:
  added_space_w = line_col
  _line_w = (line_col - 2) if line_col else 0
 else:
  added_space_w = _norm_max_lw + _small_gap
  _line_w = _norm_max_lw
 if not line_len():
  added_space_w = (_col_l - multiple_offset) if half else 0
  _line_w = 0
  line = ""


 _line_x = _col_l + (0 if _line_left else max(0, _line_w - strlen(line)))

 if is_clock_row:
  _clock_align = varinit.settings.get("clock_row_align", "center")
  _clock_avail = varinit.display.width if varinit.display.width <= 64 else varinit.if_long
  _clock_pad = max(0, _clock_avail - strlen(dest))
  if _clock_align == "center": _clock_pad = _clock_pad // 2
  elif _clock_align == "left": _clock_pad = 0
  added_space_w = _clock_pad
  line = ""
 elif is_msg_row:
  added_space_w = (_col_l - multiple_offset) if half else 0
  line = ""


 _icon = ""
 _icon_x = multiple_offset + added_space_w
 if _iw:
  _icon = dicts.LIST_ICONS.get(all[10], "") if len(all) > 10 else ""
  added_space_w += _iw

 _use_tg = (_dest_scroll and not half
and x < len(varinit.dest_tgs)
and _full_dest_w > max(0, _max_px))
 if _use_tg:


  _row_step = 6 if mini else (13 if large_list else 8)
  _xs = varinit.display.width <= 64
  _tg_x = multiple_offset + added_space_w



  _mins_lit = mins_start_x + _list_time_empty(all[3], _t_lead) + 1
  if large_list and _crowd[0]: _mins_lit = mins_start_x + _crowd_shift + 1
  _clip_r = max(_tg_x + 1, _mins_lit - (3 if large_list else 2))
  if _plat_w: _clip_r = max(_tg_x + 1, _plat_l - 2)
  varinit.dest_bmps[x].fill(0)
  _dest_px = renderstring(dest, 100+x, 0, 0, inv, mini=mini,
target_bmp=varinit.dest_bmps[x], target_offs=0)
  _overflow = _dest_px - (_clip_r - _tg_x)
  _st = _scroll_keep(_old_scroll, x, dest, _overflow, _tg_x)
  varinit.dest_scroll_state[x] = _st
  varinit.dest_tgs[x].x = _tg_x - _st["pos"]
  varinit.dest_tgs[x].y = extrarow + x * _row_step
  varinit.dest_tgs[x].hidden = False
  renderstring(all[3], 100+x, 0, 0, inv, mini=mini,
sys_msg=min_color, target_bmp=varinit.overlay_bmp, start_x=mins_start_x + _t_lead,
clear_from=mins_start_x, pad_after=_t_tail)
  if _cg:
   renderstring(_cg, 100+x, 0, 0, inv, mini=mini,
target_bmp=varinit.overlay_bmp, start_x=mins_start_x + _crowd_shift)
  if _pg:
   renderstring(_pg, 100+x, 0, 0, inv, mini=mini,
target_bmp=varinit.overlay_bmp, start_x=_pg_x)
  if _show_line:
   renderstring(line, 100+x, 0, 0, inv, mini=mini,
sys_msg=lin_color, target_bmp=varinit.overlay_bmp, start_x=_line_x)
  if _icon:
   renderstring(_icon, 100+x, 0, 0, inv, mini=mini,
sys_msg=icon_color, target_bmp=varinit.overlay_bmp, start_x=_icon_x)
  _mask_overlay(_clip_r, varinit.display.width if _xs else varinit.if_long, x * _row_step, (x + 1) * _row_step)



  _mask_overlay(multiple_offset, _tg_x + 1, x * _row_step, (x + 1) * _row_step)
  varinit.overlay_tg.y = extrarow
  varinit.overlay_tg.hidden = False
 else:
  renderstring(all[3], 100+x, 0, 0, inv, mini=mini, sys_msg=min_color, start_x=mins_start_x + _t_lead,
clear_from=mins_start_x, pad_after=_t_tail)
  if _cg: renderstring(_cg, 100+x, 0, 0, inv, mini=mini, start_x=mins_start_x + _crowd_shift)
  _drawn = False
  if _cell_scroll:


   _row_step = 6 if mini else 8
   _key = int(record) * 100 + x
   _cb = _cell_bmp(_key, _row_step)
   _cb.fill(0)
   _dest_px = renderstring(dest, 100+x, 0, 0, inv, mini=mini, sys_msg=dest_color, target_bmp=_cb, target_offs=0)
   _tg_x = multiple_offset + added_space_w
   _overflow = _dest_px - _max_px
   _st = _scroll_keep(_old_scroll, _key, dest, _overflow, _tg_x)
   _st["bmp"] = _cb; _st["w"] = _max_px; _st["y"] = x * _row_step
   if _overflow > 0 and _copy_window(topbottom, _cb, _tg_x, x * _row_step, _st["pos"], _max_px):
    varinit.dest_scroll_state[_key] = _st
    _drawn = True
   else:
    while len(dest) > 0 and strlen(dest) > max(0, _max_px): dest = dest[:-1]
  if not _drawn:
   renderstring(dest, 100+x, 0, 0, inv, mini=mini, sys_msg=(clock_color if is_clock_row else dest_color), start_x=multiple_offset + added_space_w)
  if _show_line:
   renderstring(line, 100+x, 0, 0, inv, mini=mini, sys_msg=lin_color, start_x=_line_x)
  if _icon:
   renderstring(_icon, 100+x, 0, 0, inv, mini=mini, sys_msg=icon_color, start_x=_icon_x)
  if _pg: renderstring(_pg, 100+x, 0, 0, inv, mini=mini, start_x=_pg_x)


def _list_mode(mini=False, half=False):
 c = _list_layout(mini, half)
 _old_scroll = _list_fetch(c)
 try:
  for record in varinit.traindata:
   print(record)
   trainlist = varinit.traindata[record]
   if isinstance(trainlist, list):
    trainlist = [row[:] for row in trainlist if isinstance(row, list)]
   if int(record) > c._r: continue
   if not c.half and "str" in str(type(trainlist)):
    show_status(trainlist.strip())
    if is_no_dep(trainlist): return time.monotonic()
    if varinit.server_msg: return time.monotonic()
    return time.monotonic() - varinit.updatedelay + 2
   elif "str" in str(type(trainlist)):
    print(trainlist)

    trainlist = [["","",trainlist.strip()[:120],"",MSG_ROW_MARK]]




   trainlist = _list_column(c, record, trainlist)
   for x, all in enumerate(trainlist): _list_row(c, record, x, all, _old_scroll)
   if c._centre_msgs:
    draw_centered(c._centre_msgs, top_min=c._lr[1] + 2, _refresh=False)

 except Exception as e: print("ERROR ", e)
 _scroll_resume()



 _power("measure")
 refresh()

 return time.monotonic()

def update_screen():

 lastrow = 103 if int(varinit.settings["long"]) == -1 else 102

 if wifi.radio.connected == True: return


 macid = "matrixbox-" + "".join([hex(i) for i in wifi.radio.mac_address]).replace("0x","")[:3]
 _mini = varinit.settings["long"] == -1 or varinit.rotated or varinit.display.width <= 64
 _step1 = _D().get("wifi_step1", "1. Connect to WiFi")

 indent = _plain_width(_step1[:_step1.find(" ") + 1], fonts[2] if (_mini and len(fonts) > 2) else fonts[1], _mini)
 hide_scroll_layers()
 cls(top); cls(bottom)
 sysprint(_D().get("wifi_step1", "1. Connect to WiFi"), 100, color="white", cls=topbottom, _refresh=False)
 sysprint(str(macid), 101, _refresh=False, start_x=indent)
 sysprint(_D().get("wifi_step2", "2. Browse to"), lastrow, color="white", _refresh=False)
 sysprint("IP: " + str(wifi.radio.ipv4_address_ap), lastrow+1, _refresh=True, start_x=indent)








LOW_FETCH_INTERVAL = 300
varinit.low_state = ""
varinit.low_next = 0

def dark_reason():
 if _sched is not None and _sched.dark(): return "off"
 try:
  if int(varinit.settings["sleep"]) == 1 and varinit.shared["nightcount"] > 1: return "sleep"
 except: pass
 return ""

def low_fetch():

 now = time.monotonic()
 if not varinit.settings.get("timer_moved") and now - varinit.starttime > 120: _hand_over_timer("", "")
 reason = dark_reason()
 if reason != varinit.low_state:
  print("Low fetch state:", reason or "ended")
  if reason and not varinit.low_state: varinit.low_next = now + LOW_FETCH_INTERVAL
  if not reason and varinit.low_state != "sleep":
   varinit.shared["scroll_timer"] = 0
  varinit.low_state = reason
  nightcheck(); refresh()
 if not reason: return False
 if reason == "sleep" and now >= varinit.low_next:
  varinit.low_next = now + LOW_FETCH_INTERVAL
  varinit.shared["scroll_timer"] = now - varinit.updatedelay - 1
  return False
 return True

def wake_hook():


 if int(varinit.settings["sleep"]) != 1 or varinit.shared["nightcount"] <= 1: return False
 varinit.shared["nightcount"] = 0
 nightcheck(); refresh()
 return True

try:
 import load_settings as _ls
 _ls.wake_hook = wake_hook
except Exception as e: print("wake_hook:", e)





VIEW_SAVE = 10
view_due = False
_view_save_at = None

def double_hook():
 global view_due
 view_due = True

def offer_double():


 try: _ls.double_hook = double_hook if varinit.if_long > 64 and not varinit.rotated and get_skin() in ("list", "scroll") else None
 except Exception as e: print("double_hook:", e)

def view_save():

 if _view_save_at is not None: autosave()

def view_tick():

 global view_due, _view_save_at
 offer_double()
 if view_due:
  view_due = False
  if get_skin() in ("list", "scroll") and not varinit.rotated and varinit.if_long > 64:
   set_skin("scroll" if get_skin() == "list" else "list")
   switch(_screen=False)
   _view_save_at = time.monotonic() + VIEW_SAVE
 elif _view_save_at is not None and time.monotonic() > _view_save_at:
  _view_save_at = None
  autosave()

def savesettings(_settings=varinit.settings, saved=None):


 _was_hidden = varinit.group.hidden
 if not _was_hidden:
  screen_message(saved or _D()["saving"], _delay=2)
 varinit.group.hidden = True; refresh()
 try:
  with open("settings.txt", "w") as f:
   f.write(json.dumps(_settings))
  print("Saved!")
 except Exception as e:
  print("Save failed:", e)
  gui_notify("Settings could not be saved: the drive is read-only (unlocked over USB?)", "error")
 varinit.group.hidden = _was_hidden; refresh()
 reset_scroll(_delay=0.5)

_saved_text = None

def settings_text():
 try: return json.dumps(varinit.settings)
 except Exception as e:
  print("settings:", e)
  return None

def autosave():




 global _saved_text
 text = settings_text()
 if text is None or text == _saved_text: return True

 try:
  _was_hidden = varinit.group.hidden
  varinit.group.hidden = True; refresh()
 except Exception as e:
  print("autosave, display:", e)
  _was_hidden = None
 ok = True
 try:
  with open("settings.txt", "w") as f:
   f.write(text)
  _saved_text = text
 except Exception as e:
  ok = False
  print("Save failed:", e)
  gui_notify("Settings could not be saved: the drive is read-only (unlocked over USB?)", "error")
 try:
  if _was_hidden is not None:
   varinit.group.hidden = _was_hidden; refresh()
 except Exception as e:
  print("autosave, display:", e)
 return ok

try:
 import font_mini
 dicts.font_mini = font_mini.font_mini
 varinit.fonts.append(font_mini.font_mini)

except:
 print("Not imported: font_mini")
 print("Attempting download...")
