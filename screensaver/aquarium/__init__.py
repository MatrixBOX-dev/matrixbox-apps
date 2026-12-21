from __main__ import *
import sys, time, random, math, displayio
import load_screen
from check_button import check_if_button_pressed
from load_screen import *
microcontroller.cpu.frequency = 240000000

# How the aquarium is drawn
# -------------------------
# displayio redraws every changed area of the screen on its own, through every
# layer under it. A layer that changes everywhere (a cleared bitmap, a palette
# change, a moved full-screen layer) costs a whole-screen redraw, so this
# effect keeps the changing parts small:
# - Water, far reef, sand and decorations are drawn once into one bitmap.
# - Kelp and grass sway by switching between frames drawn at the start.
# - Fish, bubbles, food and the chest lid are small sprites (TileGrids).
# - The light is three narrow rays, a two-row surface strip and a sand
#   shimmer layer, each with its own palette; one of them changes at a time.
# The system's shared window is hidden while the aquarium runs and is shown
# again when it ends.

W = display_width()
H = display_height()
BIG = W >= 96 and H >= 48
K = 1.0 if BIG else 0.5

_DEF_TYPES = "clown,tang,blue,pink,neon"
try:
    with open("aquarium/aquasettings.txt") as f:
        cfg = json.loads(f.read())
except:
    cfg = {"max_fish": 5, "fish_types": _DEF_TYPES,
"bubbles": True, "max_bubbles": 6, "caustics": True,
"bubble_rate": 2, "fish_rate": 2}

def save_cfg():
    with open("aquarium/aquasettings.txt", "w") as f:
        f.write(json.dumps(cfg))


SETTINGS_FRAGMENT = """<div class="card">
<div class="section-title">Fish</div>
<label>Fish Count</label>
<div class="range-wrap">
<input type="range" id="maxFish" min="0" max="10" value="5" oninput="g('fishVal').textContent=this.value" onchange="send('max_fish='+this.value)">
<span class="range-val" id="fishVal">5</span>
</div>

<label>Fish Types</label>
<div style="display:flex;flex-wrap:wrap;gap:6px;margin-top:4px" id="fishTypes">
<label style="display:flex;align-items:center;gap:6px;background:var(--surface2);padding:6px 10px;border-radius:8px;font-size:.85rem;text-transform:none;letter-spacing:0;margin:0;cursor:pointer"><input type="checkbox" value="clown" onchange="updateTypes()" style="accent-color:var(--accent)"> Clownfish</label>
<label style="display:flex;align-items:center;gap:6px;background:var(--surface2);padding:6px 10px;border-radius:8px;font-size:.85rem;text-transform:none;letter-spacing:0;margin:0;cursor:pointer"><input type="checkbox" value="tang" onchange="updateTypes()" style="accent-color:var(--accent)"> Yellow Tang</label>
<label style="display:flex;align-items:center;gap:6px;background:var(--surface2);padding:6px 10px;border-radius:8px;font-size:.85rem;text-transform:none;letter-spacing:0;margin:0;cursor:pointer"><input type="checkbox" value="blue" onchange="updateTypes()" style="accent-color:var(--accent)"> Blue Fish</label>
<label style="display:flex;align-items:center;gap:6px;background:var(--surface2);padding:6px 10px;border-radius:8px;font-size:.85rem;text-transform:none;letter-spacing:0;margin:0;cursor:pointer"><input type="checkbox" value="pink" onchange="updateTypes()" style="accent-color:var(--accent)"> Pink Fish</label>
<label style="display:flex;align-items:center;gap:6px;background:var(--surface2);padding:6px 10px;border-radius:8px;font-size:.85rem;text-transform:none;letter-spacing:0;margin:0;cursor:pointer"><input type="checkbox" value="neon" onchange="updateTypes()" style="accent-color:var(--accent)"> Neon Tetras</label>
</div>

<label style="margin-top:14px">Spawn Rate</label>
<div class="seg" id="fishRate">
<button data-v="1" onclick="setRate('fishRate',1);send('fish_rate=1')">Slow</button>
<button data-v="2" onclick="setRate('fishRate',2);send('fish_rate=2')">Medium</button>
<button data-v="3" onclick="setRate('fishRate',3);send('fish_rate=3')">Fast</button>
</div>
</div>

<div class="card">
<div class="section-title">Bubbles</div>
<div class="toggle-item"><span>Enable Bubbles</span><label class="sw"><input type="checkbox" id="bubbles" onchange="send('bubbles='+this.checked)"><span class="sl"></span></label></div>
<label>Max Bubbles</label>
<div class="range-wrap">
<input type="range" id="maxBub" min="0" max="12" value="6" oninput="g('bubVal').textContent=this.value" onchange="send('max_bubbles='+this.value)">
<span class="range-val" id="bubVal">6</span>
</div>
<label style="margin-top:14px">Bubble Rate</label>
<div class="seg" id="bubRate">
<button data-v="1" onclick="setRate('bubRate',1);send('bubble_rate=1')">Slow</button>
<button data-v="2" onclick="setRate('bubRate',2);send('bubble_rate=2')">Medium</button>
<button data-v="3" onclick="setRate('bubRate',3);send('bubble_rate=3')">Fast</button>
</div>
</div>

<div class="card">
<div class="section-title">Lighting</div>
<div class="toggle-item"><span>Caustic Light Effect</span><label class="sw"><input type="checkbox" id="caustics" onchange="send('caustics='+this.checked)"><span class="sl"></span></label></div>
</div>

<button class="btn btn-full" id="saveBtn" onclick="sv()">&#128190; Save Settings</button>

<script>
function g(id){return document.getElementById(id)}
function send(p){fetch("/settings?"+p,{method:"POST"}).then(r=>r.json()).catch(()=>{})}
function setRate(id,v){document.querySelectorAll("#"+id+" button").forEach(function(b){b.classList.toggle("on",parseInt(b.dataset.v)===v)})}
function updateTypes(){var t=[];document.querySelectorAll("#fishTypes input:checked").forEach(function(c){t.push(c.value)});if(t.length==0)return;send("fish_types="+t.join(","))}
function sv(){var b=g("saveBtn");b.textContent="Saved!";send("save=1");setTimeout(function(){b.innerHTML="&#128190; Save Settings"},1500)}
function load(){
 fetch("/settings/json").then(r=>r.json()).then(function(d){
  g("maxFish").value=d.max_fish||5;g("fishVal").textContent=d.max_fish||5;
  g("maxBub").value=d.max_bubbles||6;g("bubVal").textContent=d.max_bubbles||6;
  g("bubbles").checked=d.bubbles!==false;
  g("caustics").checked=d.caustics!==false;
  var ft=(d.fish_types||"clown,tang,blue,pink,neon").split(",");
  document.querySelectorAll("#fishTypes input").forEach(function(cb){cb.checked=ft.indexOf(cb.value)>=0});
  setRate("fishRate",d.fish_rate||2);
  setRate("bubRate",d.bubble_rate||2);
 });
}
load();
</script>"""



@ampule.route("/settings/json", method="GET")
def get_settings(request):
    return (200, {}, json.dumps(cfg))

@ampule.route("/settings", method="POST")
def aqua_post(request):
    global cfg
    if "max_fish" in request.params:
        v = int(request.params["max_fish"])
        if 0 <= v <= 10:
            cfg["max_fish"] = v
    if "fish_types" in request.params:
        cfg["fish_types"] = request.params["fish_types"]
    if "bubbles" in request.params:
        cfg["bubbles"] = request.params["bubbles"] == "true"
    if "max_bubbles" in request.params:
        v = int(request.params["max_bubbles"])
        if 0 <= v <= 12:
            cfg["max_bubbles"] = v
    if "caustics" in request.params:
        cfg["caustics"] = request.params["caustics"] == "true"
    if "bubble_rate" in request.params:
        v = int(request.params["bubble_rate"])
        if 1 <= v <= 3:
            cfg["bubble_rate"] = v
    if "fish_rate" in request.params:
        v = int(request.params["fish_rate"])
        if 1 <= v <= 3:
            cfg["fish_rate"] = v
    if "save" in request.params:
        save_cfg()
    return (200, {}, json.dumps(cfg))


# ---------- helpers ----------

def _mix(a, b, f):
    return (int(a[0] + (b[0] - a[0]) * f), int(a[1] + (b[1] - a[1]) * f), int(a[2] + (b[2] - a[2]) * f))

def _r(v):
    return int(v + 1000.5) - 1000

_BAYER = (0, 8, 2, 10, 12, 4, 14, 6, 3, 11, 1, 9, 15, 7, 13, 5)
def _bay(x, y):
    return (_BAYER[((y & 3) << 2) | (x & 3)] + 0.5) / 16

def _cl(x):
    return 0 if x < 0 else (W - 1 if x >= W else int(x))


# ---------- water ----------

W_TOP = (16, 80, 130)
W_MID = (4, 38, 82)
W_BOT = (1, 13, 38)
FAR_TINT = (6, 44, 88)
NB = 16

def _water(f):
    return _mix(W_TOP, W_MID, f * 2) if f < 0.5 else _mix(W_MID, W_BOT, f * 2 - 1)

WATER = [_water(i / (NB - 1)) for i in range(NB)]

def _band(y):
    f = y * (NB - 1) / (H - 1)
    b = int(f)
    return b, f - b

_q1 = random.uniform(0, 6.28)
_q2 = random.uniform(0, 6.28)
sand_top = [0] * W
for _x in range(W):
    _h = (8.5 + math.sin(_x * 0.05 + _q1) * 2.2 + math.sin(_x * 0.13 + _q2) * 1.0) * K
    sand_top[_x] = min(H - 3, H - int(_h))
SAND_MIN = min(sand_top)

# The scenery that never changes is one bitmap with one palette: water,
# far reef, sand and decorations. Moving and animated things are small
# separate sprites, so each frame only redraws small areas of the screen.

bg_bmp = displayio.Bitmap(W, H, 128)
bg_pal = displayio.Palette(128)
_ncol = [NB]
for _i in range(NB):
    bg_pal[_i] = WATER[_i]

def _col(c):
    i = _ncol[0]
    bg_pal[i] = c
    _ncol[0] = i + 1
    return i

def _dp(x, y, c):
    if 0 <= x < W and 0 <= y < H:
        bg_bmp[x, y] = c

for _y in range(H):
    _b, _fr = _band(_y)
    for _x in range(W):
        bg_bmp[_x, _y] = _b + 1 if (_b < NB - 1 and _fr > _bay(_x, _y)) else _b

# far reef
HILL1 = _col((7, 38, 70)); HILL2 = _col((3, 24, 50)); HILL2T = _col((10, 46, 74)); FARK = _col((6, 48, 62)); FARK2 = _col((9, 62, 72))
_t2 = [0] * W
for _x in range(W):
    _a = int(H * (0.56 + math.sin(_x * 0.045 + _q1) * 0.07 + math.sin(_x * 0.11 + _q2) * 0.04))
    _t2[_x] = int(H * (0.71 + math.sin(_x * 0.07 + _q2) * 0.06 + math.sin(_x * 0.19 + _q1) * 0.03))
    for _y in range(_a, min(_t2[_x], H)):
        _dp(_x, _y, HILL1)
    for _y in range(_t2[_x], H):
        _dp(_x, _y, HILL2T if _y == _t2[_x] else HILL2)
for _ in range(int(5 * W / 128) + 1):
    _x0 = random.randint(2, W - 3)
    _hh = int(H * random.uniform(0.15, 0.3))
    _ph = random.uniform(0, 6.28)
    _by = _t2[_x0] + 1
    for _i in range(_hh):
        _xx = _x0 + _r(math.sin(_i * 0.25 + _ph) * 1.2 * K)
        _dp(_xx, _by - _i, FARK)
        if _i % 3 == 1 and _i < _hh - 1:
            _dp(_xx + (1 if (_i // 3) & 1 else -1), _by - _i - 1, FARK2)

# sand
SAND_C = ((228, 196, 128), (196, 158, 96), (166, 128, 74), (128, 94, 52), (92, 64, 36))
S_CREST = _col(SAND_C[0]); S_L = _col(SAND_C[1]); S_M = _col(SAND_C[2]); S_D = _col(SAND_C[3]); S_DD = _col(SAND_C[4])
S_CAU = _col(SAND_C[2])
PEB = (_col((150, 148, 140)), _col((215, 210, 195)), _col((110, 80, 62)))
_caus_px = []
for _x in range(W):
    _st = sand_top[_x]
    _n = random.randint(0, 8)
    for _y in range(_st, H):
        _d = _y - _st
        _rr = random.random()
        if _d == 0:
            _c = S_CREST if _rr < 0.7 else S_L
        elif (_x + _d * 3 + _n) % 9 == 0:
            _c = S_D
        elif _d < 3:
            _c = S_L if _rr < 0.45 else S_M
        else:
            _c = S_M if _rr < 0.5 else (S_D if _rr < 0.85 else S_DD)
        if _d > 0 and _c != S_D and math.sin(_x * 0.42 + _y * 0.9) + math.sin(_x * 0.17 - _y * 0.6) > 0.9:
            _c = S_CAU
            _caus_px.append((_x, _y))
        bg_bmp[_x, _y] = _c
for _ in range(int(W * 0.25)):
    _x = random.randint(0, W - 1)
    _y = random.randint(sand_top[_x] + 1, H - 1) if sand_top[_x] + 1 < H else H - 1
    bg_bmp[_x, _y] = random.choice(PEB)

_used = []
def _slot(w, lo=1, hi=None):
    hi = W - w - 1 if hi is None else hi
    x = lo
    for _ in range(40):
        x = random.randint(lo, max(lo, hi))
        ok = True
        for a, b in _used:
            if not (x + w + 2 <= a or x >= b + 2):
                ok = False
                break
        if ok:
            break
    _used.append((x, x + w))
    return x

R_L = _col((150, 146, 140)); R_M = _col((104, 100, 102)); R_D = _col((62, 60, 66)); MOSS = _col((70, 122, 56))

def _rock(x0, w, h):
    cx = x0 + (w - 1) / 2
    by = sand_top[_cl(x0 + w // 2)] + 1
    for x in range(x0, x0 + w):
        for y in range(by - h, by + 1):
            nx = (x - cx) / (w / 2)
            ny = (y - by) / h
            if nx * nx + ny * ny <= 1.0:
                s = -nx * 0.5 - ny * 0.9 + random.uniform(-0.15, 0.15)
                c = R_L if s > 0.8 else (R_M if s > 0.3 else R_D)
                if ny < -0.7 and random.random() < 0.3:
                    c = MOSS
                _dp(x, y, c)
    for x in range(x0 + w, x0 + w + 2):
        _dp(x, sand_top[_cl(x)], S_D)

C_M = _col((232, 72, 98)); C_D = _col((164, 36, 64)); C_T = _col((255, 164, 174))

def _branch(x, y, ln, ang, dep, top):
    for i in range(int(ln)):
        x += math.sin(ang)
        y -= math.cos(ang)
        _dp(_r(x), _r(y), C_M)
        if dep == top:
            _dp(_r(x) + 1, _r(y), C_D)
    if dep > 0:
        _branch(x, y, ln * 0.72, ang - 0.4 - random.uniform(0, 0.3), dep - 1, top)
        _branch(x, y, ln * 0.72, ang + 0.4 + random.uniform(0, 0.3), dep - 1, top)
    else:
        _dp(_r(x), _r(y), C_T)

F_M = _col((150, 60, 192)); F_L = _col((204, 118, 236)); F_D = _col((96, 34, 130))

def _fan(cx, r):
    by = sand_top[_cl(cx)]
    for i in range(3):
        _dp(cx, by - i, F_D)
    oy = by - 2
    for y in range(oy - r, oy + 1):
        for x in range(cx - r, cx + r + 1):
            dx = x - cx
            dy = oy - y
            d = math.sqrt(dx * dx + dy * dy)
            if d <= r + 0.3 and abs(dx) <= dy * 1.1 + 0.5:
                if d > r - 1.0:
                    _dp(x, y, F_L)
                elif dx == 0 or (x + y) & 1 == 0:
                    _dp(x, y, F_M if d > 2 else F_D)

B_M = _col((178, 188, 88)); B_D = _col((118, 132, 54))

def _brain(cx, w, h):
    by = sand_top[_cl(cx)] + 1
    for x in range(cx - w // 2, cx + w // 2 + 1):
        for y in range(by - h, by + 1):
            nx = (x - cx) / (w / 2 + 0.5)
            ny = (y - by) / (h + 0.5)
            if nx * nx + ny * ny <= 1.0:
                _dp(x, y, B_D if math.sin(x * 1.4 + math.sin(y * 1.2) * 1.6) > 0.25 else B_M)

CH_C = ((130, 76, 30), (80, 42, 16), (170, 106, 46), (236, 182, 44), (255, 232, 130), (14, 10, 6))
WD = _col(CH_C[0]); WDD = _col(CH_C[1]); WDL = _col(CH_C[2]); GLD = _col(CH_C[3]); GLL = _col(CH_C[4]); BLK = _col(CH_C[5])
CW = 14 if BIG else 8
CBH = 7 if BIG else 4
LH = 6 if BIG else 3
chest_x = _slot(CW, int(W * 0.12), int(W * 0.5))
_cby = sand_top[_cl(chest_x + CW // 2)] + 1
chest_top = _cby - CBH + 1
for _x in range(CW):
    for _y in range(CBH):
        if _x == 0 or _x == CW - 1 or _y == CBH - 1:
            _c = WDD
        elif _y % 3 == 2:
            _c = WDD
        else:
            _c = WD if (_x + _y * 3) % 7 else WDL
        if BIG and _x in (2, CW - 3):
            _c = GLD
        _dp(chest_x + _x, chest_top + _y, _c)
_dp(chest_x + CW // 2 - 1, chest_top, GLD); _dp(chest_x + CW // 2, chest_top, GLD)
if BIG:
    _dp(chest_x + CW // 2 - 1, chest_top + 1, GLD); _dp(chest_x + CW // 2, chest_top + 1, BLK)

_rw = 9 if BIG else 5
_rock(_slot(_rw), _rw, 6 if BIG else 3)
_rw2 = 6 if BIG else 4
_rock(_slot(_rw2), _rw2, 4 if BIG else 2)
_x = _slot(5 if BIG else 3)
_branch(_x + 2, sand_top[_cl(_x + 2)], 5 * K + 1, random.uniform(-0.15, 0.15), 2 if BIG else 1, 2 if BIG else 1)
_x = _slot(13 if BIG else 7)
_fan(_x + (6 if BIG else 3), 6 if BIG else 3)
_x = _slot(9 if BIG else 5)
_brain(_x + (4 if BIG else 2), 9 if BIG else 5, 4 if BIG else 2)
stone_x = _slot(3)
_sb = sand_top[_cl(stone_x + 1)]
for _x in range(3):
    _dp(stone_x + _x, _sb, R_M)
_dp(stone_x + 1, _sb - 1, R_L)


# ---------- light: surface strip, sand shimmer, rays (each its own small layer) ----------

SURF = ((34, 104, 152), (62, 142, 190), (140, 214, 242), (62, 142, 190))
SURF2 = ((22, 88, 138), (30, 104, 152), (72, 152, 200), (30, 104, 152))
surf_bmp = displayio.Bitmap(W, 2, 8)
surf_pal = displayio.Palette(8)
for _x in range(W):
    _g = int((_x + math.sin(_x * 0.31) * 2.5 + 8) / 3)
    surf_bmp[_x, 0] = _g & 3
    surf_bmp[_x, 1] = 4 + ((_g + 2) & 3)

SANDCYC = (SAND_C[2], SAND_C[1], (236, 210, 150), SAND_C[1])
_ch = H - SAND_MIN
cau_bmp = displayio.Bitmap(W, _ch, 5)
cau_pal = displayio.Palette(5)
cau_pal.make_transparent(0)
for _x, _y in _caus_px:
    if bg_bmp[_x, _y] == S_CAU:
        cau_bmp[_x, _y - SAND_MIN] = 1 + (((_x >> 1) + _y) & 3)
_caus_px = None

RAY_C = (150, 215, 235)
_ray_h = SAND_MIN
_fade = H * 0.85
RAYW = (int(6 * K) + 1, int(2 * K) + 1, int(4 * K) + 1)

class Ray:
    def __init__(self, wd, x):
        self.bw = wd + int(_ray_h * 0.5) + 1
        self.bmp = displayio.Bitmap(self.bw, _ray_h, 1 + NB * 2)
        self.pal = displayio.Palette(1 + NB * 2)
        self.pal.make_transparent(0)
        for y in range(_ray_h):
            s = 1 - y / _fade
            if s <= 0:
                break
            b = _band(y)[0]
            sh = int(y * 0.5)
            for d in range(wd):
                v = s * 2 - (0.9 if (d < 1 or d >= wd - 1) else 0)
                l = int(v)
                if v - l > _bay(d + sh, y):
                    l += 1
                if l > 2:
                    l = 2
                if l > 0:
                    self.bmp[d + sh, y] = 1 + b * 2 + l - 1
        self.x = x
        self.ph = random.uniform(0, 6.28)
        self.tg = displayio.TileGrid(self.bmp, pixel_shader=self.pal, x=int(x))
        self.k = -1

    def shade(self, k):
        self.k = k
        p = self.pal
        for b in range(NB):
            wc = WATER[b]
            p[1 + b * 2] = _mix(wc, RAY_C, 0.07 * k)
            p[2 + b * 2] = _mix(wc, RAY_C, 0.15 * k)

    def step(self, t):
        self.x += 1
        if self.x > W:
            self.x = -self.bw
        self.tg.x = int(self.x)
        self.shade(0.95 + 0.35 * math.sin(t * 0.8 + self.ph) + 0.1 * math.sin(t * 3.1 + self.ph))

rays = []
for _i in range(len(RAYW)):
    _ry = Ray(RAYW[_i], _i * (W + 30) / len(RAYW) - 15)
    _ry.shade(1.0)
    rays.append(_ry)


# ---------- plants: sway frames drawn once, then just switched ----------

PLANT_PAL = displayio.Palette(6)
PLANT_PAL.make_transparent(0)
for _i, _c in enumerate(((14, 72, 30), (36, 132, 48), (100, 196, 78), (66, 160, 54), (28, 100, 36))):
    PLANT_PAL[_i + 1] = _c
NF = 24

class Plant:
    def __init__(self, x, kelp):
        self.ph = random.uniform(0, 6.28)
        if kelp:
            self.h = int(H * random.uniform(0.28, 0.55))
            self.amp = random.uniform(2.0, 3.5) * K
            self.sp = random.uniform(0.5, 0.9)
            pad = int(self.amp) + 4
        else:
            self.bl = []
            for dx in range(-2, 3):
                if random.random() < 0.8:
                    self.bl.append((dx, int(random.randint(3, 7) * K) + 1, random.uniform(0, 6.28), 4 if random.random() < 0.5 else 5))
            self.h = max([b[1] for b in self.bl] + [1])
            self.sp = 1.3
            pad = 4
        self.ox = pad
        self.tw = pad * 2 + 2
        self.th = self.h + 2
        self.bmp = displayio.Bitmap(self.tw * NF, self.th, 6)
        for f in range(NF):
            a = f * 6.2832 / NF
            if kelp:
                self._kelp(f, a)
            else:
                self._grass(f, a)
        by = sand_top[_cl(x)] + (1 if kelp else 0)
        self.tg = displayio.TileGrid(self.bmp, pixel_shader=PLANT_PAL, width=1, height=1, tile_width=self.tw, tile_height=self.th,
            x=x - self.ox, y=by - self.th + 1)
        self.f = 0

    def _p(self, f, x, y, c):
        x += self.ox
        if 0 <= x < self.tw and 0 <= y < self.th:
            self.bmp[f * self.tw + x, y] = c

    def _kelp(self, f, a):
        h = self.h
        thin = int(h * 0.75)
        b = self.th - 1
        for i in range(h):
            q = i / h
            px = _r(math.sin(a - i * 0.13) * self.amp * q * q)
            py = b - i
            if i < thin:
                self._p(f, px, py, 2); self._p(f, px + 1, py, 1)
            else:
                self._p(f, px, py, 3 if i >= h - 2 else 2)
            if i % 4 == 2 and 2 < i < h - 2:
                if (i >> 2) & 1:
                    self._p(f, px + 2, py, 2); self._p(f, px + 3, py - 1, 3)
                else:
                    self._p(f, px - 1, py, 2); self._p(f, px - 2, py - 1, 3)

    def _grass(self, f, a):
        b = self.th - 1
        for dx, hb, ph, c in self.bl:
            s = math.sin(a + ph) * 0.9
            for i in range(hb):
                q = i / hb
                self._p(f, dx + _r(s * q * q), b - i, c)

    def update(self, t):
        f = int((t * self.sp + self.ph) * NF / 6.2832) % NF
        if f != self.f:
            self.f = f
            self.tg[0] = f


# ---------- bubbles and food: small sprites from a pool ----------

bub_bmp = displayio.Bitmap(16, 4, 4)
bub_pal = displayio.Palette(4)
bub_pal.make_transparent(0)
bub_pal[1] = (100, 160, 215); bub_pal[2] = (165, 212, 245); bub_pal[3] = (240, 250, 255)
for _x, _y, _c in ((0, 0, 2),
    (4, 0, 1), (5, 0, 3), (4, 1, 1), (5, 1, 1),
    (9, 0, 3), (8, 1, 1), (10, 1, 2), (9, 2, 1),
    (13, 0, 2), (14, 0, 3), (12, 1, 1), (15, 1, 2), (12, 2, 1), (15, 2, 1), (13, 3, 1), (14, 3, 1)):
    bub_bmp[_x, _y] = _c
food_bmp = displayio.Bitmap(2, 1, 3)
food_pal = displayio.Palette(3)
food_pal.make_transparent(0)
food_pal[1] = (238, 128, 42); food_pal[2] = (176, 100, 42)
food_bmp[0, 0] = 1
food_bmp[1, 0] = 2

fx_group = displayio.Group()
_bpool = []
_fpool = []

def _sprite(pool, bmp, pal, tw, th):
    if pool:
        tg = pool.pop()
        tg.hidden = False
        return tg
    tg = displayio.TileGrid(bmp, pixel_shader=pal, width=1, height=1, tile_width=tw, tile_height=th)
    fx_group.append(tg)
    return tg

class Bubble:
    def __init__(self, x, y, size):
        self.x0 = x
        self.x = x
        self.y = y
        self.vy = -(5 + size * 3 + random.uniform(0, 3)) * K
        self.ph = random.uniform(0, 6.28)
        self.wf = random.uniform(2, 4)
        self.wa = random.uniform(0.3, 0.9) * K
        self.tg = _sprite(_bpool, bub_bmp, bub_pal, 4, 4)
        self.tg[0] = size

    def update(self, dt):
        self.y += self.vy * dt
        self.ph += self.wf * dt
        self.x = self.x0 + math.sin(self.ph) * self.wa
        if self.y <= 1:
            self.tg.hidden = True
            _bpool.append(self.tg)
            return False
        self.tg.x = _r(self.x)
        self.tg.y = int(self.y)
        return True

class Food:
    def __init__(self, x):
        self.x0 = x
        self.x = x
        self.y = 1.0
        self.vy = random.uniform(3, 5) * K
        self.ph = random.uniform(0, 6.28)
        self.rest = 0.0
        self.tg = _sprite(_fpool, food_bmp, food_pal, 1, 1)
        self.tg[0] = random.randint(0, 1)

    def update(self, dt):
        floor = sand_top[_cl(self.x)] - 1
        if self.y < floor:
            self.y += self.vy * dt
            self.ph += dt * 2
            self.x = self.x0 + math.sin(self.ph) * 1.2 * K
        else:
            self.y = floor
            self.rest += dt
        if self.rest >= 10:
            self.drop()
            return False
        self.tg.x = _r(self.x)
        self.tg.y = int(self.y)
        return True

    def drop(self):
        if not self.tg.hidden:
            self.tg.hidden = True
            _fpool.append(self.tg)


# ---------- chest lid ----------

lid_bmp = displayio.Bitmap(CW * 2, LH, 8)
lid_pal = displayio.Palette(8)
lid_pal.make_transparent(0)
for _i in range(6):
    lid_pal[_i + 1] = CH_C[_i]
lid_pal[7] = (255, 248, 200)
_ct = 4 if BIG else 2
for _x in range(CW):
    for _k in range(_ct):
        _y = LH - _ct + _k
        if _k == 0 and (_x == 0 or _x == CW - 1):
            continue
        _c = 2 if (_k == 0 or _k == _ct - 1 or _x == 0 or _x == CW - 1) else (1 if (_x + _k) % 5 else 3)
        if BIG and _x in (2, CW - 3):
            _c = 4
        lid_bmp[_x, _y] = _c
lid_bmp[CW // 2 - 1, LH - 1] = 4
lid_bmp[CW // 2, LH - 1] = 4
_ob = 2 if BIG else 1
for _x in range(1, CW - 1):
    for _k in range(_ob):
        lid_bmp[CW + _x, _k] = 4 if (BIG and _x in (2, CW - 3)) else 2
for _x in range(CW):
    if _x == 0 or _x == CW - 1:
        for _y in range(_ob, LH):
            lid_bmp[CW + _x, _y] = 2
    else:
        lid_bmp[CW + _x, LH - 1] = 5 if random.random() < 0.3 else 4
        if 2 <= _x < CW - 2 and LH >= 4:
            lid_bmp[CW + _x, LH - 2] = 7 if random.random() < 0.25 else 4
        if 4 <= _x < CW - 4 and LH >= 5:
            lid_bmp[CW + _x, LH - 3] = 5


# ---------- fish sprites ----------
# colours: 1 body 2 dark 3 light 4 white 5 black 6 fin 7 tail 8 accent (9 accent2)

SPECIES = {
"clown": {"L": 11, "H": 6, "T": 3, "TH": 2.3, "df": 1, "af": 1, "dr": (0.3, 0.8), "ar": (0.3, 0.65), "fork": False, "pw": 0.55,
    "c": ((255, 110, 14), (200, 60, 0), (255, 172, 72), (245, 245, 245), (16, 10, 8), (225, 84, 8), (240, 96, 12), (16, 10, 8))},
"tang": {"L": 9, "H": 8, "T": 3, "TH": 2.5, "df": 2, "af": 2, "dr": (0.12, 0.85), "ar": (0.12, 0.7), "fork": False, "pw": 0.45,
    "c": ((255, 214, 0), (210, 152, 0), (255, 246, 140), (250, 250, 240), (16, 12, 4), (240, 186, 0), (250, 200, 0), (250, 250, 240))},
"blue": {"L": 12, "H": 6, "T": 3, "TH": 2.5, "df": 1, "af": 1, "dr": (0.15, 0.85), "ar": (0.15, 0.6), "fork": False, "pw": 0.55,
    "c": ((34, 98, 255), (16, 48, 172), (112, 172, 255), (240, 240, 250), (8, 10, 26), (12, 30, 110), (255, 212, 0), (8, 10, 26))},
"pink": {"L": 10, "H": 5, "T": 4, "TH": 2.9, "df": 1, "af": 1, "dr": (0.2, 0.8), "ar": (0.3, 0.6), "fork": True, "pw": 0.6,
    "c": ((255, 86, 162), (196, 42, 122), (255, 172, 214), (250, 240, 250), (24, 8, 16), (214, 52, 176), (240, 72, 172), (255, 204, 60))},
"neon": {"L": 6, "H": 3, "T": 2, "TH": 1.5, "df": 0, "af": 0, "dr": (0, 0), "ar": (0, 0), "fork": False, "pw": 0.7,
    "c": ((150, 162, 184), (92, 98, 120), (192, 202, 218), (240, 240, 250), (10, 10, 14), (110, 120, 142), (122, 132, 154), (0, 222, 255), (232, 32, 44))},
}

def _fish_frames(kind, sp):
    L = sp["L"]; BH = sp["H"]; T = sp["T"]; TH = sp["TH"]; DF = sp["df"]; AF = sp["af"]
    Wd = T + L
    Hd = DF + BH + AF + 2
    cy = DF + 1 + (BH - 1) / 2
    frames = []
    for wag in (-1, 0, 1):
        g = [[0] * Wd for _ in range(Hd)]
        cols = []
        for i in range(L):
            u = (i + 0.5) / L
            s = math.sin(math.pi * (0.1 + 0.88 * u)) ** sp["pw"]
            hh = BH / 2 * max(s, 0.34)
            top = -1
            bot = -1
            for y in range(Hd):
                if abs(y - cy) < hh:
                    if top < 0:
                        top = y
                    bot = y
            cols.append((top, bot))
            for y in range(top, bot + 1):
                ry = (y - top) / max(1, bot - top)
                g[y][T + i] = 3 if y == top else (2 if ry > 0.68 else 1)
        for i in range(L):
            u = (i + 0.5) / L
            top, bot = cols[i]
            for amt, rng, sgn, edge in ((DF, sp["dr"], -1, top), (AF, sp["ar"], 1, bot)):
                if amt and rng[0] <= u <= rng[1]:
                    m = (rng[0] + rng[1]) / 2
                    hw = (rng[1] - rng[0]) / 2 + 0.001
                    fh = max(1, _r(amt * min(1, 1.5 * (1 - abs(u - m) / hw))))
                    for k in range(1, fh + 1):
                        g[edge + sgn * k][T + i] = 6
        for j in range(T):
            x = T - 1 - j
            v = (j + 1) / T
            c0 = cy + wag * v * 1.1
            spread = 0.9 + v * (TH - 0.9)
            for y in range(Hd):
                dy = abs(y - c0)
                if dy < spread:
                    if sp["fork"] and v > 0.5 and dy < spread * 0.45:
                        continue
                    g[y][x] = 7
        _pattern(kind, g, T, L, cols, cy, wag)
        ie = L - max(2, L // 5)
        top, bot = cols[ie]
        ey = top + max(1, _r((bot - top) * 0.3)) if bot - top >= 2 else top
        g[ey][T + ie] = 5
        if BH >= 5:
            ip = int(L * 0.58)
            py = int(cy + 0.5)
            g[py][T + ip] = 6
            g[py + (1 if wag == 1 else 0)][T + ip - 1] = 6
        frames.append(g)
    return frames

def _pattern(kind, g, T, L, cols, cy, wag):
    if kind == "clown":
        for uc, wd in ((0.16, 1), (0.48, 2), (0.8, 1)):
            ic = int(uc * L)
            for k in range(wd):
                top, bot = cols[ic + k]
                for y in range(top, bot + 1):
                    g[y][T + ic + k] = 4
            if L >= 10:
                for e in (ic - 1, ic + wd):
                    if 0 <= e < L:
                        top, bot = cols[e]
                        g[top][T + e] = 8
                        g[bot][T + e] = 8
        for y in range(len(g)):
            if g[y][0] == 7:
                g[y][0] = 8
            for x in range(T, T + L):
                if g[y][x] == 6 and (y == 0 or g[y - 1][x] == 0) and y < cy:
                    g[y][x] = 8
    elif kind == "tang":
        top, bot = cols[0]
        g[(top + bot) // 2][T] = 8
    elif kind == "blue":
        for i in range(L):
            u = (i + 0.5) / L
            top, bot = cols[i]
            for y in range(top, bot + 1):
                ry = (y - top) / max(1, bot - top)
                if (0.18 <= u <= 0.8 and 0.2 <= ry <= 0.5) or (0.1 <= u <= 0.36 and 0.5 < ry <= 0.8):
                    g[y][T + i] = 5
        col = [y for y in range(len(g)) if g[y][0] == 7]
        if len(col) >= 3:
            g[col[0]][0] = 8
            g[col[-1]][0] = 8
    elif kind == "pink":
        ie = L - max(2, L // 5)
        top, bot = cols[ie]
        for k in (1, 2):
            if 0 <= ie - k < L:
                t2, b2 = cols[ie - k]
                y = min(b2, top + 1 + k)
                g[y][T + ie - k] = 8
    elif kind == "neon":
        for i in range(L):
            u = (i + 0.5) / L
            top, bot = cols[i]
            mid = int(cy + 0.5) if bot - top >= 2 else top
            if u > 0.2:
                g[mid][T + i] = 8
            if u < 0.6 and bot > mid:
                g[bot][T + i] = 9

def _scaled(sp):
    if BIG:
        return sp
    s = dict(sp)
    s["L"] = max(4, _r(sp["L"] * 0.6))
    s["H"] = max(3, _r(sp["H"] * 0.6)) if sp["H"] > 3 else 2
    s["T"] = max(1, _r(sp["T"] * 0.6))
    s["TH"] = max(1.2, sp["TH"] * 0.6)
    s["df"] = sp["df"] // 2
    s["af"] = sp["af"] // 2
    return s

SPR = {}
for _k in SPECIES:
    _sp_ = _scaled(SPECIES[_k])
    _frs = _fish_frames(_k, _sp_)
    _hd = len(_frs[0]); _wd = len(_frs[0][0])
    _nc = len(_sp_["c"]) + 1
    _bm = displayio.Bitmap(_wd * 3, _hd, _nc)
    for _f in range(3):
        for _y in range(_hd):
            _row = _frs[_f][_y]
            for _x in range(_wd):
                if _row[_x]:
                    _bm[_f * _wd + _x, _y] = _row[_x]
    _pn = displayio.Palette(_nc); _pf = displayio.Palette(_nc)
    _pn.make_transparent(0); _pf.make_transparent(0)
    for _i, _c in enumerate(_sp_["c"]):
        _pn[_i + 1] = _c
        _pf[_i + 1] = _mix(_c, FAR_TINT, 0.45)
    SPR[_k] = (_bm, _pn, _pf, _wd, _hd)
_frs = None


far_group = displayio.Group()
near_group = displayio.Group()
food_list = []

class Fish:
    def __init__(self, kind, far, onscreen=False):
        bmp, pn, pf, self.w, self.h = SPR[kind]
        self.far = far
        self.layer = far_group if far else near_group
        self.tgs = []
        self.m = self.w / 2
        self._add(bmp, pf if far else pn)
        self.dir = random.choice((-1, 1))
        if onscreen:
            self.x = random.uniform(self.w, W - self.w)
        else:
            self.x = -self.m - 1 if self.dir == 1 else W + self.m + 1
        lo, hi = self._yband()
        self.y = random.uniform(lo, hi)
        self.ty = self.y
        self.sp = random.uniform(5, 9) * K * (0.7 if far else 1)
        self.vx = self.dir * self.sp
        self.anim = random.uniform(0, 4)
        self.ph = random.uniform(0, 6.28)
        self.pause = 0.0
        self.leaving = False
        self.target = None
        self.dead = False
        self.fr = 0
        self._flip()

    def _add(self, bmp, pal):
        tg = displayio.TileGrid(bmp, pixel_shader=pal, width=1, height=1, tile_width=self.w, tile_height=self.h)
        self.layer.append(tg)
        self.tgs.append(tg)

    def _yband(self):
        return (3 + self.h / 2, SAND_MIN - self.h / 2 - (14 * K if self.far else 1))

    def _flip(self):
        for tg in self.tgs:
            tg.flip_x = self.dir < 0

    def _turn(self, d):
        if d != self.dir:
            self.dir = d
            self._flip()

    def remove(self):
        for tg in self.tgs:
            self.layer.remove(tg)
        self.tgs = []

    def update(self, dt, t):
        m = self.m
        want = self.sp
        if self.target is not None and self.target not in food_list:
            self.target = None
        if self.target is None and food_list and not self.leaving:
            bd = 90 * K
            for fd in food_list:
                d = abs(fd.x - self.x) + abs(fd.y - self.y)
                if d < bd:
                    bd = d
                    self.target = fd
        if self.target is not None:
            fd = self.target
            dx = fd.x - (self.x + self.dir * self.w * 0.4)
            if abs(dx) > 1.5:
                self._turn(1 if dx > 0 else -1)
            want = self.sp * (2.2 if abs(dx) > 4 else 0.5)
            dy = fd.y - self.y
            st = 14 * K * dt
            self.y += dy if abs(dy) < st else (st if dy > 0 else -st)
            self.ty = self.y
            if abs(dx) < 2.5 and abs(fd.y - self.y) < self.h / 2 + 1:
                food_list.remove(fd)
                fd.drop()
                self.target = None
                self.pause = 0.8
        else:
            if self.pause > 0:
                self.pause -= dt
                want = self.sp * 0.15
            elif random.random() < dt * 0.05:
                self.pause = random.uniform(1, 3)
            if random.random() < dt * 0.04 and m < self.x < W - m:
                self._turn(-self.dir)
            if random.random() < dt * 0.15:
                lo, hi = self._yband()
                self.ty = random.uniform(lo, hi)
            self.y += (self.ty - self.y) * min(1, dt * 0.5)
            if not self.leaving and ((self.x < m + 1 and self.dir < 0) or (self.x > W - m - 1 and self.dir > 0)):
                if random.random() < 0.3:
                    self.leaving = True
                else:
                    self._turn(-self.dir)
        self.vx += (self.dir * want - self.vx) * min(1, dt * 2)
        self.x += self.vx * dt
        lo = 2 + self.h / 2
        hi = sand_top[_cl(self.x)] - self.h / 2 - 1
        if self.y < lo:
            self.y = lo
        if self.y > hi:
            self.y = hi
        self.anim += dt * (3 + abs(self.vx) * 0.6)
        if self.leaving and (self.x < -m - 2 or self.x > W + m + 2):
            self.dead = True
        self.place(t)

    def place(self, t):
        tg = self.tgs[0]
        fr = (0, 1, 2, 1)[int(self.anim) & 3]
        if fr != self.fr:
            self.fr = fr
            tg[0] = fr
        tg.x = _r(self.x - self.w / 2)
        tg.y = _r(self.y + math.sin(t * 1.3 + self.ph) * 0.6 - self.h / 2)

class School(Fish):
    def __init__(self, kind, far, onscreen=False):
        super().__init__(kind, far, onscreen)
        bmp, pn, pf, w, h = SPR[kind]
        self.offs = []
        for k in range(random.randint(4, 6)):
            self._add(bmp, pf if far else pn)
            self.offs.append((random.uniform(-16, 4) * K, random.uniform(-6, 6) * K, random.uniform(0, 6.28)))
        self.m = self.w / 2 + 16 * K
        self.sp *= 1.2
        self._flip()

    def _yband(self):
        return (3 + self.h / 2 + 6 * K, SAND_MIN - self.h / 2 - 6 * K - (14 * K if self.far else 1))

    def place(self, t):
        Fish.place(self, t)
        a = int(self.anim)
        for k in range(len(self.offs)):
            ox, oy, ph = self.offs[k]
            tg = self.tgs[k + 1]
            fr = (0, 1, 2, 1)[(a + k + 1) & 3]
            if tg[0] != fr:
                tg[0] = fr
            x = self.x + ox * self.dir + math.sin(t * 0.9 + ph) * 1.5 * K
            y = self.y + oy + math.sin(t * 1.1 + ph) * 1.2 * K
            hi = sand_top[_cl(x)] - self.h / 2 - 1
            if y > hi:
                y = hi
            tg.x = _r(x - self.w / 2)
            tg.y = _r(y - self.h / 2)

def _new_fish(onscreen=False):
    allowed = [k.strip() for k in cfg.get("fish_types", _DEF_TYPES).split(",") if k.strip() in SPECIES]
    if not allowed:
        allowed = list(SPECIES.keys())
    kind = random.choice(allowed)
    far = random.random() < 0.35
    if kind == "neon":
        return School(kind, far, onscreen)
    return Fish(kind, far, onscreen)



# ---------- plants ----------

plants = []
for _ in range(int(5 * W / 128) + 1):
    plants.append(Plant(_slot(2), True))
for _ in range(int(3 * W / 128) + 1):
    plants.append(Plant(random.randint(3, W - 4), False))


# ---------- put the layers on screen ----------

_tgg = load_screen.tile_groupgroup
_hid = []
for _i in range(len(_tgg)):
    _o = _tgg[_i]
    if not _o.hidden:
        _o.hidden = True
        _hid.append(_o)

bg_tg = displayio.TileGrid(bg_bmp, pixel_shader=bg_pal)
surf_tg = displayio.TileGrid(surf_bmp, pixel_shader=surf_pal)
cau_tg = displayio.TileGrid(cau_bmp, pixel_shader=cau_pal, y=SAND_MIN)
lid_tg = displayio.TileGrid(lid_bmp, pixel_shader=lid_pal, width=1, height=1, tile_width=CW, tile_height=LH, x=chest_x, y=chest_top - LH)
ray_group = displayio.Group()
for _ry in rays:
    ray_group.append(_ry.tg)
plant_group = displayio.Group()
for _p in plants:
    plant_group.append(_p.tg)
_mine = [bg_tg, ray_group, surf_tg, cau_tg, lid_tg, far_group, plant_group, fx_group, near_group]
for _o in _mine:
    _tgg.append(_o)

def _light(o):
    for i in range(4):
        surf_pal[i] = SURF[(i + o) & 3]
        surf_pal[4 + i] = SURF2[(i + o + 1) & 3]
        cau_pal[1 + i] = SANDCYC[(i + o) & 3]
_light(0)


fish_list = []
bubble_list = []
_mf = cfg.get("max_fish", 5)
for _ in range(min(_mf, _mf // 2 + 1)):
    fish_list.append(_new_fish(True))

now = time.monotonic()
last = now
t = 0.0
fish_timer = now + 2
bubble_timer = now
lid_open = False
lid_timer = now + random.uniform(8, 20)
burst = 0
burst_timer = 0.0
cyc = 0
cyc_t = 0.0
ray_t = 0.0
ray_i = 0
_caus = None

try:
    while load_settings.app_running:
        now = time.monotonic()
        dt = now - last
        last = now
        if dt > 0.1:
            dt = 0.1
        t += dt

        # lighting: one small layer changes at a time
        caus = cfg.get("caustics", True)
        if caus != _caus:
            _caus = caus
            ray_group.hidden = not caus
            cau_tg.hidden = not caus
            if not caus:
                for _i in range(4):
                    surf_pal[_i] = SURF[0]
                    surf_pal[4 + _i] = SURF2[0]
        if caus:
            if t >= cyc_t:
                cyc_t = t + 0.18
                cyc += 1
                _light(cyc)
            if t >= ray_t:
                ray_t = t + 0.4 / len(rays)
                ray_i = (ray_i + 1) % len(rays)
                rays[ray_i].step(t)

        for _p in plants:
            _p.update(t)

        # fish
        _mf = cfg.get("max_fish", 5)
        _fr = cfg.get("fish_rate", 2)
        if now > fish_timer and len(fish_list) < _mf:
            fish_list.append(_new_fish())
            fish_timer = now + random.uniform(5.5 - _fr * 1.5, 9.0 - _fr * 2.0)
        _act = 0
        for f in fish_list:
            if not f.leaving:
                _act += 1
        if _act > _mf:
            for f in fish_list:
                if not f.leaving:
                    f.leaving = True
                    f.target = None
                    break
        alive = []
        for f in fish_list:
            f.update(dt, t)
            if f.dead:
                f.remove()
            else:
                alive.append(f)
        fish_list = alive

        # chest
        if not lid_open and now > lid_timer:
            lid_open = True
            lid_tg[0] = 1
            lid_timer = now + 2.5
            burst = random.randint(5, 9)
        elif lid_open and now > lid_timer:
            lid_open = False
            lid_tg[0] = 0
            lid_timer = now + random.uniform(12, 30)

        # bubbles
        _bon = cfg.get("bubbles", True)
        _cap = cfg.get("max_bubbles", 6) * 3
        _br = cfg.get("bubble_rate", 2)
        if _bon and len(bubble_list) < _cap:
            if now > bubble_timer:
                _r0 = random.random()
                bubble_list.append(Bubble(stone_x + random.uniform(0, 1.5), sand_top[_cl(stone_x + 1)] - 2, 0 if _r0 < 0.55 else (1 if _r0 < 0.9 else 2)))
                bubble_timer = now + (0.9, 0.5, 0.28)[_br - 1] * random.uniform(0.6, 1.4)
            if burst > 0 and now > burst_timer:
                burst -= 1
                burst_timer = now + random.uniform(0.08, 0.25)
                _r0 = random.random()
                bubble_list.append(Bubble(chest_x + CW / 2 + random.uniform(-3, 2) * K, chest_top - 2, 1 if _r0 < 0.4 else (2 if _r0 < 0.8 or not BIG else 3)))
        balive = []
        for bu in bubble_list:
            if bu.update(dt):
                balive.append(bu)
        bubble_list = balive

        falive = []
        for fd in food_list:
            if fd.update(dt):
                falive.append(fd)
        food_list = falive

        refresh()
        ampule.listen(socket)

        b = check_if_button_pressed()
        if b == 1:
            _fx = random.uniform(10 * K, W - 10 * K)
            for _ in range(random.randint(3, 5)):
                food_list.append(Food(_fx + random.uniform(-6, 6) * K))
        elif b == 2:
            sys.exit()
finally:
    for _o in _mine:
        try:
            _tgg.remove(_o)
        except Exception:
            pass
    for _o in _hid:
        _o.hidden = False
