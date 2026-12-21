from  varinit import *
from functions import *
import web
#from code import exit

_HOST_CHARS = "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789.-"

def timer():
    html = web.timer(varinit.settings["language"], varinit.settings["timer"])
    return html

def mkhtml(checknet=0, version_message=False, reset_message=0):
    num = varinit.screen_selector
    varinit.reset_timer = time.monotonic()
    checknet = 1 if not functions.wifi.radio.connected else checknet
    varinit.checknet = checknet
    if version_message:
        varinit.version_msg = version_message

    if checknet and not varinit.saving_state:
        functions.screen_message(functions.prompt_text(dicts.language[varinit.settings["language"]]["display"]["select_network"]), color1=True)

    if reset_message:
        functions.screen_message(dicts.language[varinit.settings["language"]]["display"]["reboot"], color1="brightwhite")
        varinit.shared["loop_counter"] = -7

    varinit.netlist = functions.scan() if checknet > 0 else []

    if varinit.newstation:
        s = varinit.datadict[varinit.newstation]
        varinit.settings["stations"][num]["siteid"] = varinit.newstation
        varinit.settings["stations"][num]["mystation"] = s[0:15]

    h = web.html()
    varinit.html_cache = h
    return h

# -------------------------------------------------------------------------------------------------
# -------------------------------------------------------------------------------------------------
# -------------------------------------------------------------------------------------------------
# -------------------------------------------------------------------------------------------------

@ampule.route("/favicon.ico")
def favicon(request):
    return (404, {}, "")

def _page_post(request):
    import ipaddress
    functions.reset_scroll()
    print("Posted")
    pairs = request.body.split('&')
    parsed_data = {}
    for pair in pairs:
        key, value = pair.split('=')
        parsed_data[key] = value
    request.params = parsed_data
    print(parsed_data)
    
    functions.nightcheck(force = True)
    settings_output_one = ""
    settings_output_two = ""
    data = ""
    varinit.results = ""
    
    if not request.params: varinit.saving_state = False
    else:
        settings_output_one = dicts.language[varinit.settings["language"]]["display"]["saving"]
        num = varinit.screen_selector
        try: varinit.settings["stations"][num]["buses_option"] = "1" if "option2" in request.params["buses_option"] else "0"
        except: varinit.settings["stations"][num]["buses_option"] = varinit.settings["stations"][num]["buses_option"]
        
        varinit.shared["startup"] = 2
        
        try:
            if request.params["sstring"] == "":
                varinit.settings["stations"][num]["mystation"] = varinit.settings["stations"][num]["mystation"].split('(')[0]
                varinit.shared["loop_counter"] = -3
            else:
                
                varinit.shared["startup"] = 0
                settings_output_one = dicts.language[varinit.settings["language"]]["display"]["searching"]
                settings_output_two = str(request.params["sstring"].replace("+"," "))
                settings_output_two = dicts.url_decode(settings_output_two)
                settings_output_two = settings_output_two[:20]
                datalist = []
                #datastr = ""
                datastr = """<option value=""" + "\"" + "0" +  "\"" + """>""" + varinit.dicts.language[varinit.settings["language"]]["display"]["select_station"] + """</option>"""

                data  = functions.fetch_data(*functions.data_server(), args="/search_stop?country=" + varinit.settings["stations"][num]["country"] + "&operator=" + varinit.settings["stations"][num]["operator"] + "&station=" + request.params["sstring"] + functions.latin_arg(varinit.settings["stations"][num]["country"]))
                data = json.loads(data)                  
                try:
                    for stations in data:
                        datalist.append((stations, data[stations]))
                    datalist = sorted(datalist, key=lambda x: x[0])
                    for a in datalist:
                        name = str(a[0])
                        siteid = str(a[1])
                        varinit.datadict[siteid] = name
                        datastr += """<option value=""" + "\"" + siteid +  "\"" + """>""" + name + """</option>"""
                    try: 
                        varinit.settings["siteid"] = "000"
                        print(varinit.settings)
                    except Exception as e:
                        print(e)
                    #returndata = str(datalist)
                    
                except:
                    print("Error")
                    return (200, {}, mkhtml(0))
                
                varinit.currentfont = 1
                functions.sysprint(settings_output_one,10, cls=topbottom)
                functions.sysprint(settings_output_two,11)
                functions.refresh()
                time.sleep(0.1)  
            varinit.results = datastr
        except: pass
    
    print("Generating HTML:")
    __html = mkhtml(0)
    varinit.html_cache = __html
    functions.reset_scroll()
    varinit.saving_state = False
    return (200, {}, __html)

 



# -------------------------------------------------------------------------------------------------
# -------------------------------------------------------------------------------------------------
# -------------------------------------------------------------------------------------------------
# -------------------------------------------------------------------------------------------------
# -------------------------------------------------------------------------------------------------
# -------------------------------------------------------------------------------------------------
# --------------------------------- DEBUG FUNKTIONER ---- -----------------------------------------
# -------------------------------------------------------------------------------------------------
# -------------------------------------------------------------------------------------------------
# -------------------------------------------------------------------------------------------------
# -------------------------------------------------------------------------------------------------
# -------------------------------------------------------------------------------------------------
# -------------------------------------------------------------------------------------------------
# -------------------------------------------------------------------------------------------------
# -------------------------------------------------------------------------------------------------
  
   

def _switch_state(params, current, inverted=False):
    # A switch's new value: the state the page sent (on=1/0), or the old value flipped.
    on = params.get("on")
    if on in ("0", "1"): return (1 - int(on)) if inverted else int(on)
    return 1 - int(current)

def _after(what):
    if what in ("colours", "listcolours"): functions.colors()
    elif what == "ticker": functions.ticker_reset()
    elif what == "msgcolour": functions.ticker_color()
    if what in ("listcolours", "listredraw"):
        if int(varinit.settings["listmode"]): functions.switch(_screen=False)
    elif what: functions.switch(_screen=False)

def _simple_setting(params, num):
    # A request for one of SETTINGS: changes it and answers. None: not one of them.
    e = None
    for k in params:
        e = dicts.SETTINGS_BY_KEY.get(k)
        if e: break
    if not e: return None
    key, kind, data, after = e[:4]
    skey = e[4] if len(e) > 4 else key
    v = params[key]
    s = varinit.settings
    if kind in ("flip", "flip_inv"):
        if data == "state" and v in ("0", "1") and params.get("on") not in ("0", "1"): s[skey] = int(v)
        else: s[skey] = _switch_state(params, s.get(skey, dicts.settingstxt.get(skey, 0)), kind == "flip_inv")
    elif kind == "int":
        lo, hi, per_station = data
        try: n = int(v)
        except ValueError: return (200, {}, "")
        if (lo is not None and n < lo) or (hi is not None and n > hi): return (200, {}, "")
        if per_station: s["stations"][num][skey] = n
        else: s[skey] = n
    else:
        options, fallback = data
        if options and isinstance(options[0], int):
            try: v = int(v)
            except ValueError: v = None
        if v not in options: v = fallback
        if v is not None: s[skey] = v
    _after(after)
    return (200, {}, "")

def _page_get(request):
    print(request.params)
    num = varinit.screen_selector



    # early exit for bot/prefetch requests
    try: 
        if "Dalvik" in request.headers["user-agent"]: return (204, {}, "")
    except: pass
    try: 
        if "prefetch" in request.headers["purpose"]: return (204, {}, "")
    except: pass


    # The settings that follow one pattern are in dicts.SETTINGS; the others come below.
    _done = _simple_setting(request.params, num)
    if _done is not None: return _done
    if "set_timer" in request.params:
        #print(request.params["set_timer"])
        _split = request.params["start"].split("to%3D")
        start = _split[0].replace("%3A", ":")
        end = _split[1].replace("%3A", ":")
        #if functions.check_correct_time(start, end): varinit.settings["timer"][request.params["set_timer"]] = [start, end]
        # A day cannot run past midnight: the off time is later than the on time, 00:00 as
        # off time is midnight, and the same time twice means on all day. (The page checks too.)
        if end != "00:00" and end < start and len(start) == 5 and len(end) == 5:
            return (200, {}, "invalid")
        varinit.settings["timer"][request.params["set_timer"]] = [start, end]
        
        return (200, {}, "")
    
    elif "cleartimer" in request.params: 
        for i in varinit.settings["timer"]:
            varinit.settings["timer"][i] = ["00:00", "00:00"]

        #varinit.settings["timer"] = dicts.settingstxt["timer"]
        print("Timer reset!")
        return (200, {}, mkhtml())
    
    elif "timer" in request.params: 
        varinit.currentfont = 1
        return (200, {}, timer())
    elif "width" in request.params:
        
        if request.params["width"] == "xs": varinit.settings["long"] = -1
        elif request.params["width"] == "x": varinit.settings["long"] = 0
        elif request.params["width"] == "xl":
            varinit.settings["long"] = 1
            # Station 3 defaults to an inactive sentinel (siteid "00"), so
            # switching a fresh setup to 3 columns would otherwise show an
            # unconfigured, empty third station. Seed it from station 1
            # (already configured on any device in real use) instead.
            station_3 = varinit.settings["stations"]["3"]
            if station_3["siteid"] in ("00", "0", "000", "") or not station_3["operator"]:
                varinit.settings["stations"]["3"] = dict(varinit.settings["stations"]["1"])
        else: return (200, {}, mkhtml())

        functions.switch(_screen=False)
        return (200, {}, mkhtml())

    elif "checknet" in request.params: 
        varinit.currentfont = 1
        return (200, {}, mkhtml(1))
    elif "operator" in request.params:
        varinit.results = ""
        stn = varinit.settings["stations"][num]
        stn["siteid"] = "0"
        stn["operator"] = request.params["operator"].lower()
        if "country" in request.params:
            varinit.deviations_list = []
            functions.ticker_reset()
            stn["country"] = request.params["country"].lower()
            if stn["country"] == "bg": varinit.dicts.load_cyrillic()
            if stn["country"] == "jp": varinit.dicts.load_japanese()
        return (200, {}, "")
    elif "country" in request.params:
        varinit.results = ""
        varinit.settings["stations"][num]["siteid"] = "0"
        varinit.settings["stations"][num]["operator"] = ""
        
        if request.params["country"].lower() == "no":
            varinit.settings["stations"][num]["operator"] = "no"
            varinit.settings["stations"][num]["siteid"] = "0"
        if request.params["country"].lower() == "dk":
            varinit.settings["stations"][num]["operator"] = "dk"
            varinit.settings["stations"][num]["siteid"] = "0"
        
        varinit.settings["stations"][num]["country"] = request.params["country"].lower()
        if request.params["country"].lower() == "bg": varinit.dicts.load_cyrillic()
        if request.params["country"].lower() == "jp": varinit.dicts.load_japanese()
        return (200, {}, "")
    elif "newstation" in request.params: 
        try: 
            station_decoded = str(request.params["newstation"])
            station_decoded = dicts.url_decode(station_decoded)
            if station_decoded in varinit.datadict:
                name = str(varinit.datadict[station_decoded])
            else:
                # The page searched straight from the browser, so the board never saw the
                # result list: the page sends the station's name along with its id.
                from ampule import url_decoder
                name = url_decoder(request.params["name"])
            varinit.settings["stations"][num]["mystation"] = name.split(",")[0].split("(")[0]
        except: pass
        print("New: ------ ", request.params["newstation"])
        functions.screen_message(varinit.settings["stations"][num]["mystation"], color1=True)
        try: varinit.settings["stations"][num]["siteid"] = request.params["newstation"]
        except: pass
        functions.reset_scroll(_delay=1)
        return (200, {}, "")
    
    elif "ssid" in request.params:
        varinit.settings["ssid"] = request.params["ssid"]
        varinit.settings["ssid"] = dicts.url_decode(varinit.settings["ssid"])
        return (200, {}, "")
    elif "data_server" in request.params:
        # "host" or "host:port"; "default" restores data.t-skylt.se:90, empty is ignored
        value = request.params["data_server"]
        value = dicts.url_decode(value)
        value = value.strip().replace("http://", "").rstrip("/")
        if value.lower() == "default":
            varinit.settings["data_host"], varinit.settings["data_port"] = "", 90
        elif value:
            host, port = (value.split(":", 1) + [""])[:2]
            try: port = int(port) if port else 90
            except ValueError: port = 0
            # strict host/port: the value is echoed back into the settings page HTML
            if 0 < len(host) <= 253 and not host.strip(_HOST_CHARS) and 0 < port < 65536:
                varinit.settings["data_host"], varinit.settings["data_port"] = host, port
            else: print("Invalid data server:", value)
        return (200, {}, "")
    elif "user" in request.params:
        varinit.settings["user"] = request.params["user"]
        varinit.settings["user"] = dicts.url_decode(varinit.settings["user"])
        return (200, {}, "")
    elif "password" in request.params:
        varinit.settings["password"] = request.params["password"]
        varinit.settings["password"] = dicts.url_decode(varinit.settings["password"])
        #functions.sysprint(str(dicts.language[varinit.settings["language"]]["display"]["connecting"]),10,cls=topbottom)
        #functions.sysprint(str(varinit.settings["ssid"]),11, _refresh=True, _delay=1)
        return (200, {}, "")
    elif "connect_wifi" in request.params:
        functions.screen_message(dicts.language[varinit.settings["language"]]["display"]["connecting"], varinit.settings["ssid"], _delay=1)
        functions.wifiattempt()
        if functions.wifi.radio.connected == True: functions.savesettings()
        x = json.dumps(functions.wifi.radio.connected)
        return (200, {}, x)
    elif "save" in request.params:
        functions.savesettings()
        x = json.dumps(functions.wifi.radio.connected)
        return (200, {}, x)
    elif "button_mode" in request.params:
        # 0 = Turn off, 1 = Switch mode (dropdown on the page); "switch" flips it (older pages)
        v = request.params["button_mode"]
        if v in ("0", "1"): varinit.settings["button_mode"] = int(v)
        else: varinit.settings["button_mode"] = 1 - int(varinit.settings.get("button_mode", 0))
        return (200, {}, "")
    elif "buses_option" in request.params:
        varinit.settings["stations"][num]["buses_option"] = request.params["buses_option"]
        varinit.use_cached_data = True
        functions.switch(_screen=False)
        return (200, {}, "")
    elif "type" in request.params:
        _k = request.params["type"].upper()
        varinit.settings["stations"][num][_k] = _switch_state(request.params, varinit.settings["stations"][num][_k])
        varinit.use_cached_data = True
        functions.switch(_screen=False)
        return (200, {}, "")
    elif "line" in request.params:
        _k = request.params["line"]
        varinit.settings["stations"][num][_k] = _switch_state(request.params, varinit.settings["stations"][num][_k])
        varinit.use_cached_data = True
        functions.switch(_screen=False)
        return (200, {}, "")
    elif "screen" in request.params:
        varinit.screen_selector = request.params["screen"]
        functions.switch(_screen=False)
        return (200, {}, "")
    elif "offset" in request.params:
        varinit.settings["stations"][num]["offset"] = int(request.params["offset"])
        if functions.merged_list():
            # one list: the same "Hide within" for every station
            for _n in varinit.settings["stations"]: varinit.settings["stations"][_n]["offset"] = int(request.params["offset"])
        functions.switch(_screen=False)
        return (200, {}, "")
    elif "startTime" in request.params:
        print(request.params)
        print(varinit.settings["timer"])
        varinit.settings["timer"][request.params["weekday"]] = {"start":request.params["startTime"], "end":request.params["endTime"]}
        print(varinit.settings["timer"])
        return (200, {}, mkhtml())
    elif "listmode" in request.params: 
        if varinit.display.width > 64 and varinit.display.height <= 32:
            varinit.settings["listmode"] = 1 - int(varinit.settings["listmode"])
        functions.switch(_screen = True)
        return (200, {}, "")
    elif "skin" in request.params:
        varinit.on_off_counter = 0
        functions.nightcheck()
        functions.refresh()

        functions.set_skin(request.params["skin"])
        functions.switch(_screen=False)

        varinit.on_off_counter = 1
        functions.nightcheck()
        functions.refresh()
        # The page shows a bar while a skin downloads and needs to know how it ended.
        _sk = request.params["skin"]
        if _sk not in ("scroll", "list") and varinit.active_skin_id != _sk: return (200, {}, "failed")
        return (200, {}, "")
    elif "skin_delete" in request.params:
        varinit.on_off_counter = 0
        functions.nightcheck()
        functions.refresh()

        import skinloader
        skinloader.delete(request.params["skin_delete"])
        varinit.on_off_counter = 1
        functions.nightcheck()
        functions.refresh()
        # The page shows a bar while the skin is deleted, then swaps in the new list.
        return (200, {}, web.skin_list_html())
    elif "custom_scroll_text" in request.params:
        text = str(request.params["custom_scroll_text"])
        text = dicts.url_decode(text)
        varinit.settings["custom_scroll_text"] = text
        functions.switch(_screen=False)
        return (200, {}, "")
    elif "dk_api_key" in request.params:
        key = str(request.params["dk_api_key"])
        key = dicts.url_decode(key)
        varinit.settings["dk_api_key"] = key.strip()[:64]
        functions.switch(_screen=False)
        return (200, {}, "")
    elif "mins_color" in request.params or "line_color" in request.params:
        # White / Gray / Orange. The old on/off values follow along (on = not orange),
        # because other parts of the app still read them.
        k = "mins_color" if "mins_color" in request.params else "line_color"
        v = request.params[k]
        if v not in ("white", "gray", "orange", "amber"): v = "gray"
        varinit.settings[k] = v
        varinit.settings["listcolor_time" if k == "mins_color" else "listcolor"] = 0 if v == "orange" else 1
        functions.switch(_screen=False)
        return (200, {}, "")
    elif "font_size" in request.params:
        fs = request.params.get("font_size", "small")
        varinit.settings["mini"] = 1 if fs == "mini" else 0
        varinit.settings["large_list"] = 1 if fs == "large" else 0
        functions.colors()
        functions.switch(_screen=False)
        return (200, {}, "")
    elif "strip_dest" in request.params:
        try:
            strip_dest = []
            parts = request.params["strip_dest"]
            parts = dicts.url_decode(parts)
            for part in parts.split(","):
                part = part.strip()
                if part: strip_dest.append(part)
            # Longest first: "Brandenburg an der Havel" has to go before "Brandenburg" does.
            strip_dest.sort(key=lambda p: -len(p))
            varinit.settings["strip_dest"] = strip_dest
            functions.switch(_screen=False)
        except Exception as e:
            print(e)
        return (200, {}, "")
    elif "dest_abbrev" in request.params:
        try:
            dest_abbrev = []
            parts = request.params["dest_abbrev"]
            parts = dicts.url_decode(parts)
            for part in parts.split(","):
                part = part.strip()
                if "=" in part:
                    long, short = part.split("=", 1)
                    long = long.strip()
                    if long: dest_abbrev.append([long, short.strip()])
            varinit.settings["dest_abbrev"] = dest_abbrev
            functions.switch(_screen=False)
        except Exception as e:
            print(e)
        return (200, {}, "")
    elif "show_lines" in request.params:
        try:
            show_lines = []
            lines = request.params["show_lines"].replace("%20", "")
            for line in lines.split(","):
                # the filter compares in lower case, so "U2" has to be stored as "u2"
                line = line.replace("+", "").strip().lower()
                if line: show_lines.append(line)
            varinit.settings["show_lines"] = show_lines
            functions.switch(_screen=False)
        except Exception as e: 
            print(e)
        return (200, {}, "")
    elif "mins" in request.params:
        varinit.settings["mins"] = str(request.params["mins"])
        varinit.settings["mins"] = dicts.url_decode(varinit.settings["mins"])
        # At most 5 characters (" min", " Min."): a longer text pushes the names off the row.
        varinit.settings["mins"] = varinit.settings["mins"][:5]
        functions.switch(_screen=False)
        return (200, {}, "")
    elif "power" in request.params:
        # WiFi power moved to the system's settings (a page from before may still send it).
        return (200, {}, "")
    elif "rotate" in request.params:
        current = varinit.display.rotation
        new_r = (current + 90) % 360
        varinit.display.rotation = new_r
        varinit.settings["rotation"] = new_r
        varinit.if_long = varinit.display.width
        varinit.if_tall = varinit.display.height
        varinit.rotated = new_r in (90, 270)
        if varinit.rotated:
            # 90 and 270 degrees: only the list. A skin leaves the screen; the chosen display
            # style stays in the settings for 0 and 180 degrees.
            varinit.settings["listmode"] = 1
            if varinit.active_skin_ns:
                try: varinit.active_skin_ns["on_exit"]()
                except Exception as e: print("Skin on_exit error:", e)
            varinit.active_skin_id = None
            varinit.active_skin_ns = None
            varinit.scroll2_on = False
        else:
            # Back at 0 or 180 degrees: the chosen display style again.
            functions.set_skin(functions.get_skin())
        functions.colors()
        functions.switch(force=True)
        return (200, {}, "")
    if functions.wifi.radio.connected == True: functions.reset_scroll()
    print("mkhtml 0")
    #return (200, {}, mkhtml(0))
    if varinit.html_cache and functions.wifi.radio.connected == False:
        print("Using cached HTML")
        return (200, {}, varinit.html_cache)
    else: 
        print("Generating new HTML")
        varinit.html_cache = mkhtml(0)
        return (200, {}, varinit.html_cache)
        

def _saving(handler, request):
    """Runs a request of the settings page and then saves what it changed (there is no Save
    button). A plain page load changes nothing and writes nothing. The first request only
    notes what the settings are, so the file is not written before something changed."""
    if functions._saved_text is None: functions._saved_text = functions.settings_text()
    # A POST carries its values in the body: they are read inside the handler.
    changing = bool(request.params) or handler is _page_post
    answer = handler(request)
    if changing and not functions.autosave():
        return (500, {}, "Could not save")
    return answer

@ampule.route("/", method="POST")
def huvudsidan_post(request):
    return _saving(_page_post, request)

@ampule.route("/", method="GET")
def huvudsidan(request):
    return _saving(_page_get, request)

# The phone app changes settings through the system (lib/app_settings.py, system 1.031 and later),
# by the keys in settings.json, which are the keys in settings.txt. A change goes the same way as
# one from this app's page: SETTINGS decides what it means and what is drawn again, then it saves.
_BY_STORED = {}
for _e in dicts.SETTINGS: _BY_STORED[_e[4] if len(_e) > 4 else _e[0]] = _e

# "stations" (a custom setting: the phone app's stop screen) comes as {"1": {..}, "2": {..}}, with
# only the stops and fields that change. The fields are those of settings.txt: country, operator,
# siteid with mystation (the name), METRO BUS TRAIN TRAM SHIP, red green blue (SL), offset, direction.
_STOP_SWITCHES = ("METRO", "BUS", "TRAIN", "TRAM", "SHIP", "red", "green", "blue")

def _stop_slots():
    # The stops the board can show with "Multiple stations": 3 on the XS (merged list), on the XL
    # 2 or 3 ("Number of stations" on its page), 2 on the others.
    if varinit.if_long <= 64 or (varinit.if_long > 128 and int(varinit.settings.get("long", 0)) == 1): return ("1", "2", "3")
    return ("1", "2")

def _style_offered():
    # As on the page: the display style can be chosen on boards up to 64 pixels high that are
    # wider than the XS, and not while turned 90 or 270 degrees (then it is always the list).
    return functions.skins_allowed() and varinit.display.height <= 64 and not varinit.rotated

_DAYS = ("Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday")

def _colour_of(key, old_key):
    # Line and minutes colour: white, gray, orange or amber. Before 1.0xx only on/off (old_key).
    v = varinit.settings.get(key)
    if v in ("white", "gray", "orange", "amber"): return v
    return "gray" if int(varinit.settings.get(old_key, 0)) else "orange"

def _day_text(v):
    # A day of the on/off schedule as the phone shows it: "07:00-22:00", "" = on all day.
    if isinstance(v, (list, tuple)) and len(v) == 2 and v[0] != v[1]: return str(v[0]) + "-" + str(v[1])
    if isinstance(v, dict) and v.get("start") and v.get("start") != v.get("end"): return str(v["start"]) + "-" + str(v["end"])
    return ""

def _phone_values():
    # What the phone app sees: the settings, with only the stops this board can show, the display
    # style in use, and which settings do not apply on this board (as the page leaves them out).
    s = varinit.settings
    skin = functions.get_skin()
    hidden = [] if _style_offered() else ["skin"]
    if not _font_offered(): hidden.append("font_size")
    if varinit.if_long <= 64 or varinit.rotated: hidden.append("merged_list")
    if varinit.if_long <= 128: hidden.append("long")
    if not (varinit.if_long > 64 and varinit.display.height <= 32): hidden.append("button_mode")
    if skin in ("tfl_dlr", "ubahn"): hidden += ["show_clock_row", "clock_row_align", "clock_row_color"]
    if not any(st.get("country") == "dk" and str(st.get("operator", "")).lower() == "dk_rt"
               for n, st in s["stations"].items() if n in _stop_slots()): hidden.append("dk_api_key")
    skins = [["list", "List"], ["scroll", "SL Scroll (Stockholm)"]]
    try:
        import skinloader
        skins += [[k, v["label"]] for k, v in skinloader.PLUGIN_SKINS.items()]
    except Exception: pass
    v = dict(s, stations={n: s["stations"][n] for n in _stop_slots()}, skin=skin,
             font_size=_font_size(), _hidden=hidden, _options={"skin": skins},
             long=1 if int(s.get("long", 0)) == 1 else 0,
             scroll=3 if str(s.get("scroll", 0)) == "2" else int(s.get("scroll", 0)),
             line_color=_colour_of("line_color", "listcolor"), mins_color=_colour_of("mins_color", "listcolor_time"),
             dest_abbrev=[str(p[0]) + "=" + str(p[1]) for p in s.get("dest_abbrev", []) if isinstance(p, list) and len(p) == 2],
             clock_row_color="orange" if s.get("clock_row_color") == "yellow" else s.get("clock_row_color", "white"))
    t = s.get("timer") if isinstance(s.get("timer"), dict) else {}
    for d in _DAYS: v["timer_" + d] = _day_text(t.get(d))
    return v

def _font_size():
    s = varinit.settings
    return "mini" if int(s.get("mini", 0)) else ("large" if int(s.get("large_list", 0)) else "small")

def _font_offered():
    # As on the page: not on the XS, and only where the list is drawn with it (the list display
    # style, and not stops side by side, which always use the smallest font). Turned 90 or 270
    # degrees it is always the list.
    s = varinit.settings
    if varinit.rotated: return True
    if varinit.if_long <= 64 or functions.get_skin() != "list": return False
    return not (int(s.get("multiple", 0)) and not int(s.get("merged_list", 0)))

def _set_font(value):
    # "font_size": the list's font, as the page's List font does.
    if not _font_offered(): return "The list font is not used on this board now"
    if value not in ("mini", "small", "large"): return "Choose mini, small or large"
    varinit.settings["mini"] = 1 if value == "mini" else 0
    varinit.settings["large_list"] = 1 if value == "large" else 0
    functions.colors()
    functions.switch(_screen=False)
    return None

def _set_style(value):
    # "skin": the display style, the same steps as the page's Display style. A downloadable style
    # is fetched the first time (that takes a while).
    if not _style_offered(): return "This board has no display style to choose"
    import skinloader
    if value not in ("list", "scroll") and value not in skinloader.PLUGIN_SKINS: return "Unknown display style"
    if value == functions.get_skin(): return None
    varinit.on_off_counter = 0
    functions.nightcheck()
    functions.refresh()
    functions.set_skin(value)
    functions.switch(_screen=False)
    varinit.on_off_counter = 1
    functions.nightcheck()
    functions.refresh()
    return None if functions.get_skin() == value else "Not accepted"

def _set_stations(value):
    if not isinstance(value, dict) or not value: return "Send the stops as {\"1\": {..}}"
    for n, ch in value.items():
        if n not in _stop_slots(): return "No stop " + str(n) + " on this board"
        if not isinstance(ch, dict): return "Stop " + n + ": send its fields as {..}"
        stn = varinit.settings["stations"][n]
        co = str(ch.get("country", stn["country"])).lower()
        op = str(ch.get("operator", stn["operator"])).lower()
        if co not in web.country_and_operators: return "Unknown country " + co
        if ("country" in ch or "operator" in ch) and op not in [o[0] for o in web.country_and_operators[co]]:
            return "Unknown traffic operator " + op + " in " + web.country_names.get(co, co)
        if ("country" in ch or "operator" in ch) and "siteid" not in ch:
            return "Choose a stop of the new traffic operator too"
        for k in _STOP_SWITCHES:
            if k in ch and ch[k] not in (0, 1, True, False): return k + " must be on or off"
        if "offset" in ch and (not isinstance(ch["offset"], int) or not 0 <= ch["offset"] <= 30): return "offset must be 0 to 30 minutes"
        if "direction" in ch and ch["direction"] not in (0, 1, 2): return "direction must be 0, 1 or 2"
        if "siteid" in ch:
            sid, name = ch.get("siteid"), ch.get("mystation")
            if not isinstance(sid, str) or not 0 < len(sid) <= 64: return "siteid must be the stop's id"
            if not isinstance(name, str) or not 0 < len(name) <= 80: return "Send the stop's name as mystation"
    for n, ch in value.items():
        stn = varinit.settings["stations"][n]
        new_stop = False
        if "country" in ch and ch["country"].lower() != stn["country"]:
            stn["country"] = ch["country"].lower()
            varinit.deviations_list = []; functions.ticker_reset()
            if stn["country"] == "bg": varinit.dicts.load_cyrillic()
            if stn["country"] == "jp": varinit.dicts.load_japanese()
            new_stop = True
        if "operator" in ch: new_stop = new_stop or ch["operator"].lower() != stn["operator"]; stn["operator"] = ch["operator"].lower()
        if "siteid" in ch:
            new_stop = new_stop or ch["siteid"] != stn["siteid"]
            stn["siteid"] = ch["siteid"]
            stn["mystation"] = ch["mystation"].split(",")[0].split("(")[0].strip()      # as the page does
        for k in _STOP_SWITCHES:
            if k in ch: stn[k] = int(bool(ch[k]))
        if "direction" in ch: stn["direction"] = ch["direction"]
        if "offset" in ch:
            stn["offset"] = ch["offset"]
            if functions.merged_list():       # one list: the same "Hide within" for every stop
                for _n in varinit.settings["stations"]: varinit.settings["stations"][_n]["offset"] = ch["offset"]
        if new_stop:
            functions.screen_message(stn["mystation"], color1=True)
            functions.reset_scroll(_delay=1)
        else:
            varinit.use_cached_data = True
    functions.switch(_screen=False)
    return None

# Settings the page changes with a request of its own (not in SETTINGS): the phone's value is
# turned into that request and goes through _page_get, so it is checked and drawn the same way.
_SAFE = "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789-_.~ "

def _enc(v):
    # For the requests whose handler decodes %XX (dicts.url_decode): the text exactly as typed.
    return "".join(c if c in _SAFE else "".join("%%%02X" % b for b in c.encode()) for c in str(v))

def _texts(v):
    if not isinstance(v, list): raise ValueError("Send a list")
    return [str(x).strip() for x in v if str(x).strip()]

def _day_params(day, v):
    v = str(v).strip().replace(" ", "")
    if not v: start = end = "00:00"
    else:
        if "-" not in v: raise ValueError("Write the hours as 07:00-22:00")
        start, end = v.split("-", 1)
        for t in (start, end):
            if len(t) != 5 or t[2] != ":" or not (t[:2] + t[3:]).isdigit() or int(t[:2]) > 23 or int(t[3:]) > 59:
                raise ValueError("Write the hours as 07:00-22:00")
    return {"set_timer": day, "start": start + "to%3D" + end.replace(":", "%3A")}

_VIA_PAGE = {
    "mins": lambda v: {"mins": _enc(str(v)[:5])},
    "line_color": lambda v: {"line_color": str(v)},
    "mins_color": lambda v: {"mins_color": str(v)},
    "button_mode": lambda v: {"button_mode": str(int(v))},
    "long": lambda v: {"width": "xl" if int(v) == 1 else "x"},
    "show_lines": lambda v: {"show_lines": ",".join(_texts(v))},
    "strip_dest": lambda v: {"strip_dest": ",".join(_enc(x) for x in _texts(v))},
    "dest_abbrev": lambda v: {"dest_abbrev": ",".join(_enc(x) for x in _texts(v) if "=" in x)},
    "dk_api_key": lambda v: {"dk_api_key": _enc(str(v)[:64])},
    "custom_scroll_text": lambda v: {"custom_scroll_text": _enc(str(v)[:200])},
}
for _d in _DAYS: _VIA_PAGE["timer_" + _d] = (lambda d: lambda v: _day_params(d, v))(_d)

class _PhoneRequest:
    headers = {}
    def __init__(self, params): self.params = params

def _app_settings_set(key, value):
    if key in _VIA_PAGE:
        try: params = _VIA_PAGE[key](value)
        except (ValueError, TypeError) as e: return str(e) or "Not accepted"
        if functions._saved_text is None: functions._saved_text = functions.settings_text()
        answer = _page_get(_PhoneRequest(params))
        if isinstance(answer, tuple) and answer[2] == "invalid": return "The off time must be later than the on time"
        if not functions.autosave(): return "Could not save"
        return None
    if key in ("stations", "skin", "font_size"):
        if functions._saved_text is None: functions._saved_text = functions.settings_text()
        why = {"stations": _set_stations, "skin": _set_style, "font_size": _set_font}[key](value)
        if why: return why
        if not functions.autosave(): return "Could not save"
        return None
    e = _BY_STORED.get(key)
    if not e: return "Not a setting of this app"
    if functions._saved_text is None: functions._saved_text = functions.settings_text()
    if e[1] in ("flip", "flip_inv"):
        on = int(bool(value))
        params = {e[0]: "1", "on": str(1 - on if e[1] == "flip_inv" else on)}
    else:
        params = {e[0]: str(value)}
    _simple_setting(params, varinit.screen_selector)
    if varinit.settings.get(key) != value: return "Not accepted"
    if not functions.autosave(): return "Could not save"
    return None

try:
    import app_settings
    app_settings.hook = {"get": _phone_values, "set": _app_settings_set}
except ImportError: pass      # a system before 1.031

@ampule.route("/checknet")
def checknet_route(request):
    varinit.checknet = 1
    netlist = functions.scan()
    varinit.netlist = netlist
    opts = "<option value='" + str(varinit.settings["ssid"]) + "' selected>" + str(varinit.settings["ssid"]) + "</option>"
    for n in netlist:
        ns = str(n)
        opts += "<option value='" + ns + "'>" + ns + "</option>"
    return (200, {}, opts)

@ampule.route("/search")
def search_station(request):
    num = varinit.screen_selector
    sstring = request.params.get("sstring", "") if hasattr(request.params, 'get') else ""
    if not sstring:
        try: sstring = request.params["sstring"]
        except: return (200, {}, "")
    # a skin owning its own (non data.t-skylt.se) station directory can provide its
    # own search_station(query) hook instead; it builds its own <option> HTML and
    # populates varinit.datadict itself, same contract as the fallback below.
    if varinit.active_skin_ns and "search_station" in varinit.active_skin_ns:
        try:
            datastr = varinit.active_skin_ns["search_station"](sstring)
            varinit.results = datastr
            return (200, {}, datastr)
        except Exception as e:
            print("Skin search error:", e)
            return (200, {}, "")
    datastr = '<option value="0">' + varinit.dicts.language[varinit.settings["language"]]["display"]["select_station"] + '</option>'
    try:
        _stn = varinit.settings["stations"][num]
        _dk_key = str(varinit.settings.get("dk_api_key", "")).strip()
        if _dk_key and _stn["country"].lower() == "dk" and _stn["operator"].lower() == "dk_rt":
            data = functions.dk_search_stop(sstring, _dk_key)
        else:
            data = functions.fetch_data(*functions.data_server(), args="/search_stop?country=" + _stn["country"] + "&operator=" + _stn["operator"] + "&station=" + sstring + functions.latin_arg(_stn["country"]))
            data = json.loads(data)
        datalist = []
        for stations in data:
            datalist.append((stations, data[stations]))
        datalist = sorted(datalist, key=lambda x: x[0])
        for a in datalist:
            name = str(a[0])
            siteid = str(a[1])
            varinit.datadict[siteid] = name
            datastr += '<option value="' + siteid + '">' + name + '</option>'
    except Exception as e:
        print("Search error:", e)
    varinit.results = datastr
    return (200, {}, datastr)

@ampule.route("/setdns")
def _dns(request):
    print("================== DNS ==================")
    print(request.params)
    try:
        if request.params["clear"] == "true":
            import os
            os.remove("no_dhcp")
            print("Flushed manual DHCP settings")
    except Exception as e:
        print("FLUSHING IP: Read only!! + ", e)
    
    functions.reset()
    return (200, {}, mkhtml())
    
@ampule.route("/dns")
def enable_dns(request):
    varinit.dns = True
    return (200, {}, mkhtml())



@ampule.route("/setdns", method="POST")
def _dns_save(request):
    print("================== DNS / POST ==================")
    import ipaddress
    pairs = request.body.split('&')
    parsed_data = {}
    for pair in pairs:
        key, value = pair.split('=')
        parsed_data[key] = value
    request.params = parsed_data
    print(request.params)
    
    functions.cls(topbottom)
    functions.refresh()
    try:
        with open("no_dhcp", "w") as f:
            f.write(json.dumps(request.params))
    except Exception as e:
        print("SETTINGS IP: Read only + ", e)
    functions.wifiattempt()
    return (200, {}, mkhtml())
 
 




@ampule.route('/settings')
def _settings(request):
    return (200, {}, str(varinit.settings))

@ampule.route('/generate_204')
def _android(request):
    print(varinit.settings)
    return (204, {}, "")

@ampule.route("/exit", method="GET")
def webinterface(request):
    varinit.exit = True
    #functions.reset()
    #print(varinit.exit)
#   varinit.exit = True
#    return (200, {}, """<meta http-equiv="refresh" content="0; url=../" />""")
    return (302, {"Location": "/"}, "")
