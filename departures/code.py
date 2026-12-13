import os
from __main__ import *
stop_wifi = True
from functions import *
from check_button import *
varinit.last_button_state = last_button_state
varinit.button = button
varinit.gbutton = gbutton
varinit.debounce_delay = debounce_delay

def check_button():
 b = check_if_button_pressed()
 if b == 1:
  if int(varinit.settings.get("button_mode", 0)):
   varinit.deviations_timer = time.monotonic()
   if varinit.display.width > 64 and varinit.display.height <= 32:
    varinit.settings["listmode"] = 1 - int(varinit.settings["listmode"])
   functions.switch(_screen=True)
  else:
   nightcheck(_switch=True, turnon=varinit.group.hidden); refresh()
 elif b == 2:
  varinit.exit = True
delay = version_delay()

from functions import refresh


if not varinit.settings.get("dest_scroll_std"):
 varinit.settings["dest_scroll"] = 1
 varinit.settings["dest_scroll_std"] = 1
disp_init()
if varinit.display.width <= 64 or varinit.display.height > 32:
 varinit.settings["listmode"] = 1

if varinit.display.width > 64 and get_skin() == "scroll": varinit.settings["listmode"] = 0
scroll_mode()

try:
 if wifi.radio.connected == True:
  with open("/settings.txt") as f:
   data = json.loads(f.read())
   for line in data:
    if line == "ssid": varinit.settings["ssid"] = data["ssid"]
    if line == "password": varinit.settings["password"] = data["password"]
except Exception as e:
 print("Error loading underlying WIFI settings:", e)

while not varinit.exit:
 while wifi.radio.connected == False and not varinit.exit:
  try: wifi.radio.stop_ap()
  except: pass

  start_ap()
  stop_wifi = False
  if varinit.tg3.y == 32: functions.switch(force=True, wifi_screen=True)
  varinit.reset_timer = time.monotonic()
  while wifi.radio.connected == False and not varinit.exit:

   if time.monotonic() > varinit.reset_timer + varinit.network_delay and not time_button():
    varinit.reset_timer = time.monotonic()
    wifiattempt(errmsg=False, _timeout=10, skipversion=True)
    update_screen()
   ampule.listen(socket)


   if check_if_button_pressed() == 2: varinit.exit = True

 if varinit.settings["listmode"] and not varinit.tg3.y == 0: functions.switch(force=False, _cls=bottom, animate=False)
 varinit.first_start = False
 if stop_wifi and not __import__("__main__").settings.get("keep_setup_network", 1): wifi.radio.stop_ap()
 x = 1; _skin = get_skin()
 while wifi.radio.connected == True and not varinit.exit:


  x = (x + 1) % 4
  if not x % 2:
   if not x or _skin != "scroll": ampule.listen(socket)
   check_button()
  if low_fetch():
   time.sleep(0.02)
   continue
  _skin = get_skin()
  if _skin not in ("scroll", "list") and varinit.active_skin_id != _skin:
   set_skin(_skin)
   _skin = get_skin()
  if _skin == "list":

   if functions.list_update_due(): varinit.shared["scroll_timer"] = list_mode()
  elif _skin == "scroll":

   if varinit.display.width > 64: functions.scroll_frame()
  elif varinit.active_skin_ns:
   _ns = varinit.active_skin_ns
   if not _ns["animate_tick"]():
    if time.monotonic() > varinit.shared["scroll_timer"] + updatedelay: varinit.shared["scroll_timer"] = _ns["render"]()

  if _skin == "list": ticker_tick()
  else: ticker_hide()

  if _skin == "list": functions.dest_scroll_tick()
