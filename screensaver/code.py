from __main__ import *
import sys

EFFECTS = []

for directory in os.listdir():
    if "." not in directory:
        EFFECTS.append(directory)

EFFECTS.sort()

# Load saved choice
try:
    with open("sv_settings.json") as f:
        _sv_cfg = json.loads(f.read())
except:
    _sv_cfg = {"effect": "starcloud"}

def _save_sv():
    try:
        with open("sv_settings.json", "w") as f:
            f.write(json.dumps(_sv_cfg))
    except:
        pass  # Read-only filesystem — effect change still works in memory

# Global switch flag (True = switch effect, False = exit app)
_sv_switch = False
# The app's name as the system set it (the phone app checks it to see that this app runs)
_sv_app = load_settings.app_running or True

_SELECT_STYLE = ("width:100%;background:var(--surface2);border:1.5px solid var(--border);"
                 "border-radius:var(--r);padding:10px 12px;color:var(--text);"
                 "font-size:.93rem;outline:none;-webkit-appearance:none")

# Web UI
@ampule.route("/", method="GET")
def sv_index(request):
    try:
        effect = _sv_cfg.get("effect", "starcloud")
        opts = ""
        for e in EFFECTS:
            sel = " selected" if e == effect else ""
            opts += "<option value='" + e + "'" + sel + ">" + e[0].upper() + e[1:] + "</option>"
        dropdown = ("<div class='card'><div class='section-title'>Effect</div>"
                    "<select style='" + _SELECT_STYLE + "' onchange='svSwitch(this.value)'>"
                    + opts + "</select></div>")
        mod = sys.modules.get(effect)
        fragment = getattr(mod, "SETTINGS_FRAGMENT", "") if mod else ""
        script = ("<script>function svSwitch(v){fetch('/?effect='+v,{method:'POST'})"
                  ".then(function(){setTimeout(function(){location.reload()},1500)})}</script>")
        return (200, {}, header("Screensaver", app=True) + dropdown + fragment + script + footer())
    except Exception as e:
        return (200, {}, "ERR: " + str(e))

@ampule.route("/", method="POST")
def sv_post(request):
    global _sv_switch
    if request.params and "effect" in request.params:
        e = request.params["effect"]
        if e in EFFECTS:
            _sv_cfg["effect"] = e
            _save_sv()
            _sv_switch = True
            load_settings.app_running = False
    return (200, {}, "{}")

@ampule.route("/exit", method="GET")
def sv_exit(request):
    load_settings.app_running = False
    return (200, {}, """<meta http-equiv="refresh" content="0; url=../" />""")

# Manager routes only; effects append their own and we reset to this before each
# import so a previous effect's stale routes can't shadow the live handlers.
_base_routes = ampule.routes[:]

# The phone app changes settings through the system (lib/app_settings.py, system 1.031 and later),
# by the keys in settings.json, through the same handlers as this page. An effect's own settings
# change only while it runs. "fish_list" is the phone's view of "fish_types" (a text with commas).
class _Req:
    params = {}

_AQ_KEYS = ("max_fish", "fish_types", "bubbles", "max_bubbles", "caustics", "bubble_rate", "fish_rate")

def _saved(path):
    try:
        with open(path) as f:
            return json.loads(f.read())
    except:
        return {}

def _phone_values():
    # the running effect's settings come from the effect itself, the other effect's from its saved file
    v = dict(_sv_cfg)
    e = _sv_cfg.get("effect", "starcloud")
    m = sys.modules.get(e)
    aq = m.cfg if m and e == "aquarium" else _saved("aquarium/aquasettings.txt")
    fw = m.fw_settings if m and e == "fireworks" else _saved("fireworks/fwsettings.txt")
    fi = m.fire.settings() if m and e == "fire" else _saved("fire/firesettings.txt")
    v.update(fw)
    v.update(fi)
    v.update(aq)
    if "fish_types" in aq:
        v["fish_list"] = [x for x in aq["fish_types"].split(",") if x]
    return v

def _phone_set(key, value):
    r = _Req()
    if key == "effect":
        if value != _sv_cfg.get("effect"):
            r.params = {"effect": value}
            sv_post(r)
        return None
    if key == "fish_list":
        if not value: return "Choose at least one kind of fish"
        key, value = "fish_types", ",".join(value)
    e = _sv_cfg.get("effect")
    m = sys.modules.get(e)
    if m and e == "aquarium" and key in _AQ_KEYS:
        r.params = {key: str(value).lower(), "save": "1"}
        m.aqua_post(r)
    elif m and e == "fireworks" and key in m.fw_settings:
        r.params = {"k": key, "v": str(value)}
        m.set_param(r)
        m.save_settings(r)
    elif m and e == "fire" and key == "fire_color":
        if not m.fire.choose_color(value): return "Unknown color"
    else:
        return "Choose this effect first"
    return None

try:
    import app_settings
    app_settings.hook = {"get": _phone_values, "set": _phone_set}
except ImportError: pass      # a system before 1.031

# Run the selected effect; loop to support live switching
while True:
    _sv_switch = False
    load_settings.app_running = _sv_app

    effect = _sv_cfg.get("effect", "starcloud")
    if effect not in EFFECTS:
        effect = "starcloud"

    # Remove cached modules so re-import re-runs their code
    for _m in EFFECTS:
        if _m in sys.modules:
            del sys.modules[_m]

    ampule.routes[:] = _base_routes  # drop the previous effect's routes

    if effect == "aquarium":
        import aquarium
    elif effect == "fire":
        import fire
    elif effect == "fireworks":
        import fireworks
    elif effect == "rain":
        import rain
    elif effect == "space":
        import space
    else:
        import starcloud

    if not _sv_switch:
        break  # Normal exit (button press or /exit)
