import json
css = ""
try: from css import _app_css as css   # this app's own rules; the rest is the system stylesheet
except: pass
from dicts import language, SETTINGS_BY_KEY, settingstxt
from web_components import icon

# Countries and their traffic operators: in operators.json, which the phone app reads too
# (through the system's app-settings route, as the data of the "stations" setting).
with open("operators.json") as _f:
    _ops = json.loads(_f.read())
country_names = _ops["countries"]
country_and_operators = _ops["operators"]
del _ops

# Where users register for their own Rejseplanen API key.
DK_REGISTER_URL = "https://labs.rejseplan.dk/hc/da"


def _ascii_json(text):
    """The JSON text with every letter outside ASCII written as \\uXXXX. Only the strings in it
    that have such letters are gone through letter by letter: that is slow and leaves a lot of
    garbage in the memory (3.5 s for the list of operators, 0.8 s this way)."""
    return '"'.join([w if len(w.encode("utf-8")) == len(w) else _ascii_word(w) for w in text.split('"')])

def _ascii_word(text):
    out = []
    start = 0
    for i, ch in enumerate(text):
        if ord(ch) > 127:
            out.append(text[start:i])
            out.append("\\u{:04x}".format(ord(ch)))
            start = i + 1
    out.append(text[start:])
    return "".join(out)

def _attr(text):
    # A saved text as the value of an input. These fields send what they hold when they are left,
    # so they must hold the saved text: it was only a grey placeholder before, and a field that
    # was tapped and left sent "" and wiped the setting.
    return str(text).replace("&", "&amp;").replace('"', "&quot;").replace("<", "&lt;").replace(">", "&gt;")


def _opt(val, cur, label):
    s = " selected" if str(val) == str(cur) else ""
    return "<option value='" + str(val) + "'" + s + ">" + label + "</option>"


def _chk(name, val, url, label, nb=False):
    # nb: no separator line under the row (it belongs with the row below it)
    c = " checked" if int(val) else ""
    return ('<div class="toggle-row' + (" nb" if nb else "") + '"><label for="' + name + '" class="toggle-label">' + label + '</label>'
            '<label class="switch"><input type="checkbox" id="' + name + '" data-u="' + url + '"' + c + '><span class="slider"></span></label></div>')


def _toggle2(name, val, url, label_left, label_right, caption=""):
    c = " checked" if int(val) else ""
    cap = '<label for="' + name + '" class="toggle-label">' + caption + '</label>' if caption else ""
    return ('<div class="toggle-row">' + cap +
            '<input type="checkbox" id="' + name + '" class="seg-toggle-cb" data-u="' + url + '"' + c + '>'
            '<label for="' + name + '" class="seg-toggle"><div>' + label_left + '</div><div>' + label_right + '</div></label>'
            '</div>')


# Switches and lists for the settings in dicts.SETTINGS: the address, the choices and the
# standard value come from the table, so the page and the board cannot disagree on them.
_COLOUR_LABELS = {"white": "White", "gray": "Gray", "orange": "Orange", "amber": "Amber",
                  "left": "Left", "center": "Center", "right": "Right"}

def _val(key):
    import varinit
    e = SETTINGS_BY_KEY[key]
    skey = e[4] if len(e) > 4 else key
    return varinit.settings.get(skey, settingstxt.get(skey, 0))

def _sw(key, label, nb=False, el_id=None):
    # a switch; "flip_inv" settings show the opposite of what they store
    v = int(_val(key))
    if SETTINGS_BY_KEY[key][1] == "flip_inv": v = 1 - v
    return _chk(el_id or key, v, "/?" + key + "=1", label, nb)

def _swcol(key, label, el_id=None):
    # a switch as one column of a two-column row (see _pair): label above, switch below
    v = int(_val(key))
    if SETTINGS_BY_KEY[key][1] == "flip_inv": v = 1 - v
    name = el_id or key
    return ('<div class="col"><label for="' + name + '">' + label + '</label>'
            '<label class="switch"><input type="checkbox" id="' + name + '" data-u="/?' + key + '=1"'
            + (" checked" if v else "") + '><span class="slider"></span></label></div>')

def _sw2(key, label_left, label_right, caption=""):
    return _toggle2(key, _val(key), "/?" + key + "=1", label_left, label_right, caption)

def _selrow(label, sid, opts, disabled=False, nb=False):
    return ('<div class="toggle-row' + (" nb" if nb else "") + '"><label for="' + sid + '" class="toggle-label">' + label + '</label>'
            '<select id="' + sid + '" class="form-control" style="width:130px" data-p="' + sid + '" data-e="change"'
            + (" disabled" if disabled else "") + '>' + opts + '</select></div>')

def _choices(key, cur=None):
    if cur is None: cur = _val(key)
    return "".join(_opt(o, cur, _COLOUR_LABELS.get(o, str(o))) for o in SETTINGS_BY_KEY[key][2][0])

def _sel(key, label, nb=False, cur=None):
    return _selrow(label, key, _choices(key, cur), nb=nb)

def _selcol(label, sid, opts, disabled=False, hidden=False):
    # a label above a select, for one column of a two-column row (see _pair): the layout of
    # Scroll speed and Number of departures
    return ('<div class="col" id="' + sid + '_col"' + (' style="display:none"' if hidden else '') + '>'
            '<label for="' + sid + '">' + label + '</label>'
            '<select id="' + sid + '" class="form-control" data-p="' + sid + '" data-e="change"'
            + (" disabled" if disabled else "") + '>' + opts + '</select></div>')

def _selc(key, label, cur=None, hidden=False):
    return _selcol(label, key, _choices(key, cur), hidden=hidden)

def _pair(*cols):
    # two or more columns on one line; "" when there are none
    cols = [c for c in cols if c]
    return ('<div class="form-row" style="margin-top:12px">' + "".join(cols) + '</div>') if cols else ""


def _rssi(functions):
    try:
        ai = functions.wifi.radio.ap_info
        return ai.rssi if ai else -100
    except Exception:
        return -100


def _sig_bars(rssi):
    n = 5 if rssi > -45 else 4 if rssi > -55 else 3 if rssi > -65 else 2 if rssi > -75 else 1 if rssi > -85 else 0
    bars = "".join('<i class="' + ("on" if i < n else "") + '"></i>' for i in range(5))
    return '<span class="sig" id="sig" title="' + str(rssi) + ' dBm">' + bars + "</span>"


PAGE_TPL = """<!DOCTYPE html>
<html{HTML_CLASS}><head><meta name="viewport" content="width=device-width,initial-scale=1" charset="UTF-8">
<link rel="icon" type="image/svg+xml" href="/system/favicon.svg?v=4">
<title>{TITLE}</title>{CSS_LINK}<style>{CSS}</style></head><body>
{NAVBAR}
<div class="page">
<div class="card signup-card" id="signup-card">
<div class="form-row" style="align-items:center">
<div class="col"><input type="email" id="signup-email" class="form-control" value="{USER_EMAIL}" placeholder="your.name@example.com" autocomplete="email" aria-label="Email address"></div>
<a class="btn" href="http://subscription.matrixbox.app/" target="_blank" rel="noopener noreferrer">Sign up</a>
</div>
</div>
<form method="post" action="/">
<div class="card">
<div class="section-title">{T_STATION_DISPLAY}</div>
<div class="form-row" style="margin-top:12px">
<div id="operator_picker" style="{OPERATOR_PICKER_DISP}">
<label>{T_COUNTRY}</label>
<div class="dropdown" id="opdd"><button type="button" class="dropbtn" id="opbtn" {OPBTN_PULSE} onclick="toggleDropdown(event)">{COUNTRY_NAME}{OPERATOR}</button>
<div class="dropdown-content">{COMBINED_LIST}</div></div>
<div id="ophealth" style="display:none;margin-top:8px;font-size:.85rem"></div>
</div>
{DSA_PROVIDER_SECTION}
{DK_KEY_SECTION}
</div>
<label style="margin-top:14px">{T_SEARCH_STATION}</label>
<div class="form-row">
<div class="col">
<input type="text" id="sstring" class="form-control" name="sstring" placeholder="{STATION_PH}" {SEARCH_DIS} {SSTRING_PULSE} onkeydown="if(event.key==='Enter'){event.preventDefault();doSearch()}">
</div>
<button type="button" class="btn" id="searchbtn" onclick="doSearch()" {SEARCH_DIS}>{T_SEARCH}</button>
</div>
<label style="margin-top:14px">{T_SELECT_STATION}</label>
<select id="newstation" class="form-control" name="newstation" data-p="newstation" data-e="change" {RESULT_DIS} {RESULT_STYLE} onchange="this.style.animation=''">{RESULTS}</select>
<div style="margin-top:6px">{MULTIPLE_SECTION}</div>
<div id="screenbtns" style="{SCREEN_BTN_DISP}display:flex;align-items:center;gap:6px;margin-top:6px">
<span style="font-size:.68rem;color:var(--muted);text-transform:uppercase;letter-spacing:.5px;margin-right:4px">{T_EDITING_STATION}</span>
{SCREEN_BUTTONS}
</div>
<div class="sep" style="margin-top:14px"></div>
<div class="tt-grid" style="margin-top:6px">
{METRO_SECTION}
{BUS_SECTION}
{TRAIN_CHK}
{TRAM_SECTION}
{SHIP_SECTION}
</div>
{SL_SECTION}
{ROMAJI_SECTION}
</div>
<div class="card">
<div class="section-title">{T_APPEARANCE}</div>
{SKIN_SECTION}
{VBZ_SETTINGS_SECTION}
{UBAHN_SETTINGS_SECTION}
{SLSCROLL_SETTINGS_SECTION}
{CLOCK_ROW_HTML}
<div class="toggle-row"><span class="toggle-label">Display on/off schedule<br><small>The hours the display is on are now set in the board's Settings, for every app.</small></span><button type="button" class="btn btn-sm btn-dark" onclick="location.href='/system/settings'">Settings</button></div>
{SLEEP_CHK}
<div class="grp" style="margin-top:14px">
<div class="form-row">{SCROLL_SECTION}<div class="col">
<label for="maxdest">{T_NO_DEPARTURES}</label>
<select id="maxdest" name="maxdest" class="form-control" data-p="maxdest" data-e="change">{MAXDEST_OPTIONS}</select>
</div></div></div>
<div class="grp">
<div class="form-row" style="align-items:flex-start"><div class="col">
<label for="offset">{T_HIDE_DEPARTURES}</label>
<select id="offset" name="offset" class="form-control" data-p="offset" data-e="change">{OFFSET_OPTIONS}</select>
</div><div class="col">{DIRECTION_SECTION}</div></div>
<small style="display:block;margin-top:6px">Direction works with SL (Stockholm), Vienna and, in Germany, VRR, KVV, VVO, GVH, BSVG, HVV and RMV. With most other operators every direction is shown, whatever is chosen here.</small></div>
<div class="sep" style="margin-top:14px"></div>
{LIST_ICONS_CHK}
{SHOW_LINE_ID_CHK}
{DEST_SCROLL_CHK}
{CLOCKTIME_CHK}
<div class="toggle-row nb"><span class="toggle-label">{T_MINS}<br><small>The text after the number of minutes. "min" is standard on the bigger boards; on the XS, leave it empty so only the number shows. At most 5 characters.</small></span><input type="text" id="mins" maxlength="5" class="form-control" style="width:160px" value="{MINS_VAL}" data-p="mins" data-e="blur" data-enc="1"></div>
{ALIGN_ROW}
{RT_INDICATOR_CHK}

<table>{DLR_SETTINGS_SECTION}</table>
{DISRUPTIONS}
{SHOW_STATION_CHK}
</div>
{COLOR_CARD}
<div class="card"><details>
<summary>{T_ADVANCED}</summary>
<div class="toggle-row"><span class="toggle-label">{T_ROTATION}</span><button type="button" class="btn btn-sm btn-dark" data-u="/?rotate=1" data-reload="1"><svg width="16" height="16" viewBox="0 0 20 16" aria-hidden="true"><path d="M14 4.5A5 5 0 1 0 15 9" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round"/><path d="M15 1.5v3.5h-3.5" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"/></svg>Rotate</button></div>
<div class="toggle-row"><span class="toggle-label">{T_LINE_LENGTH}<br><small>{T_LINE_LENGTH_HELP}</small></span><input type="text" id="line_length" class="form-control" style="width:80px" placeholder="{LINE_LENGTH_VAL}" data-p="line_length" data-e="blur"></div>
<div class="toggle-row" style="align-items:flex-start"><span class="toggle-label">{T_SHOW_LINES}<br><small>Line numbers separated by commas. All other lines are hidden. Typing here replaces the saved list; leave it empty to show every line again. Example: 4, 17, 55</small></span><input type="text" id="show_lines" class="form-control" style="width:160px;flex:none" value="{SHOW_LINES_VAL}" data-p="show_lines" data-e="blur"></div>
<div class="toggle-row" style="align-items:flex-start"><span class="toggle-label">Remove from destination names<br><small>Text to cut from destination names. Separate several with commas, no quote marks. Upper and lower case must match. Typing here replaces the saved list. Example: Brandenburg an der Havel, Brandenburg</small></span><input type="text" id="strip_dest" class="form-control" style="width:160px;flex:none" value="{STRIP_DEST_VAL}" data-p="strip_dest" data-e="blur" data-enc="1"></div>
<div class="toggle-row" style="align-items:flex-start"><span class="toggle-label">Destination abbreviations<br><small>Short forms used only when a name is too long to fit. Write Long=Short, separated by commas. Upper and lower case must match. Typing here replaces the saved list. Example: Hauptbahnhof=Hbf, Flughafen=Flugh.</small></span><input type="text" id="dest_abbrev" class="form-control" style="width:160px;flex:none" value="{DEST_ABBREV_VAL}" data-p="dest_abbrev" data-e="blur" data-enc="1"></div>
<div class="toggle-row" style="align-items:flex-start"><span class="toggle-label">No departures text<br><small>Your own text for when the stop has no departures, shown exactly as typed. Example: Inga fler avgångar. Leave it empty for the standard "No departures...". At most 60 characters.</small></span><input type="text" id="no_more_departures" maxlength="60" class="form-control" style="width:160px;flex:none" value="{NO_DEP_VAL}" placeholder="No departures..." data-p="no_more_departures" data-e="change" data-enc="1"></div>
<table id="skinlist" class="noline" style="width:100%">{SKIN_DELETE_SECTION}</table>
{DNS_SECTION}
</details></div>
<div class="card"><details>
<summary>{T_DEVELOPER}</summary>
<div class="toggle-row"><span class="toggle-label">Data server<br><small>host or host:port. Type "default" to restore data.t-skylt.se:90.</small></span><input type="text" id="data_server" class="form-control" style="width:160px" placeholder="{DATA_SERVER_VAL}" data-p="data_server" data-e="blur" data-enc="1"></div>
</details></div>
<div style="text-align:center;margin-top:14px"><small>Need help? Visit <a href="https://www.matrixbox.app" target="_blank" rel="noopener noreferrer">www.matrixbox.app</a> or email <a href="mailto:support@matrixbox.app">support@matrixbox.app</a></small></div>
<div id="opsdata" style="display:none">{OPS_JSON}</div>
<div id="stndata" style="display:none">{STN_JSON}</div>
<script>
function _ck(){var d=new Date(),h=d.getHours(),m=d.getMinutes();document.getElementById('clk').textContent=(h<10?'0':'')+h+':'+(m<10?'0':'')+m;}_ck();setInterval(_ck,15000);
var OPS=JSON.parse(document.getElementById('opsdata').textContent);var STN=JSON.parse(document.getElementById('stndata').textContent);
var CC='{CUR_CO}',CO='{CUR_OP}',ML='{MINI_LIST}';
function toggleDropdown(e){e.stopPropagation();var d=document.getElementById('opdd');d.classList.toggle('open');if(d.classList.contains('open')&&CC)pickC(CC);}
document.addEventListener('click',function(e){var dd=document.getElementById('opdd');if(dd&&!dd.contains(e.target))dd.classList.remove('open');});
function pickScr(n){fetch('/?screen='+n);var d=STN[n];if(!d)return;SCUR=String(n);document.querySelectorAll('.scr-btn').forEach(function(b){b.classList.toggle('act',b.textContent==String(n));});var co=d.co,op=d.op.toLowerCase();CC=co;CO=op;var el=document.querySelector('.dd-grid a[data-c="'+co+'"]');var f=el?el.textContent+' \u2013 ':'';var nm=d.op?d.op.toUpperCase():'OPERATOR';var ops=OPS[co]||[];for(var i=0;i<ops.length;i++){if(ops[i][0]===op){nm=ops[i][1];break;}}document.getElementById('opbtn').textContent=f+nm;document.getElementById('sstring').placeholder=d.ms||'';var cb={METRO:d.M,BUS:d.B,TRAIN:d.T,TRAM:d.R,SHIP:d.S,r:d.r,g:d.g,b:d.b};for(var k in cb){var e=document.getElementById(k);if(e)e.checked=!!cb[k];}var mf=document.getElementById('metrofilter');if(mf)mf.style.display=d.M?'':'none';var sl=document.getElementById('slsection');if(sl)sl.style.display=op==='sl'?'':'none';var rj=document.getElementById('romaji_row');if(rj)rj.style.display=co==='jp'?'':'none';var dk=document.getElementById('dk_key_section');if(dk)dk.style.display=(co==='dk'&&op==='dk_rt')?'':'none';var nb=document.getElementById('night_buses');if(nb)nb.checked=!!d.bo;var of2=document.getElementById('offset');if(of2)of2.value=d.of;var di=document.getElementById('direction');if(di)di.value=d.di;ophShow();}
// The page's copy of each station's settings follows every change, so switching station and back shows what was set.
var SCUR=(function(){var a=document.querySelector('.scr-btn.act');return a?a.textContent.trim():'1';})();
var STK={METRO:'M',BUS:'B',TRAIN:'T',TRAM:'R',SHIP:'S',r:'r',g:'g',b:'b',night_buses:'bo'};
Object.keys(STK).forEach(function(id){var e=document.getElementById(id);if(e)e.addEventListener('change',function(){var d=STN[SCUR];if(d)d[STK[id]]=e.checked?1:0;});});
[['offset','of'],['direction','di']].forEach(function(p){var e=document.getElementById(p[0]);if(e)e.addEventListener('change',function(){var v=isNaN(+e.value)?e.value:+e.value;var m=document.getElementById('merged_list');for(var k in STN){if(k===SCUR||(p[0]==='offset'&&m&&m.checked))STN[k][p[1]]=v;}});});
function pickC(c){var d=document.getElementById('ddops');d.innerHTML='';var ops=OPS[c]||[];for(var i=0;i<ops.length;i++){var a=document.createElement('a');a.href='#';a.textContent=ops[i][1];if(c===CC&&ops[i][0]===CO)a.className='dd-sel';(function(cc,code,name){a.onclick=function(e){e.preventDefault();chCO(cc,code,name);return false;};})(c,ops[i][0],ops[i][1]);d.appendChild(a);}document.querySelectorAll('.dd-grid a').forEach(function(im){im.classList.toggle('dd-sel',im.dataset.c===c);});}
function chCO(c,o,n){CC=c;CO=o;fetch('/?country='+c+'&operator='+o);var el=document.querySelector('.dd-grid a[data-c="'+c+'"]');var f=el?el.textContent+' \u2013 ':'';document.getElementById('opbtn').textContent=f+n;document.getElementById('opbtn').style.animation='';document.getElementById('sstring').style.animation='guide-pulse 2.5s ease-in-out infinite';var sl=document.getElementById('slsection');if(sl)sl.style.display=o==='sl'?'':'none';var rj=document.getElementById('romaji_row');if(rj)rj.style.display=c==='jp'?'':'none';var dk=document.getElementById('dk_key_section');if(dk)dk.style.display=(c==='dk'&&o==='dk_rt')?'':'none';document.getElementById('opdd').classList.remove('open');ophShow();}
// The chosen operator's health: a green, orange or red light, with a sentence when something is wrong. The browser reads one
// small public file from the server, once per page load; the board is not asked. No answer, an old file or an operator the
// file does not name: nothing is shown.
var OPH=null;
function ophShow(){var e=document.getElementById('ophealth');if(!e)return;var k=(CC+'/'+CO).toLowerCase(),i=OPH&&OPH.issues&&OPH.issues[k],ok=OPH&&OPH.ok&&OPH.ok.indexOf(k)>=0;if(!CC||!CO||(!i&&!ok)){e.style.display='none';return;}var s='';if(i&&i.since){var d=new Date(i.since*1000),z=function(n){return(n<10?'0':'')+n;};s=' <small>(since '+(d.toDateString()===new Date().toDateString()?'':d.getDate()+'/'+(d.getMonth()+1)+' ')+z(d.getHours())+':'+z(d.getMinutes())+')</small>';}e.innerHTML='<span style="display:inline-block;width:10px;height:10px;border-radius:50%;margin-right:6px;background:'+(i?(i.state==='down'?'#e5484d':'#ff8a1f'):'#30a46c')+'"></span>'+_esc(i?i.text:'No known problems with this operator')+s;e.style.display='';}
fetch('https://data.t-skylt.se/status/operators').then(function(r){return r.ok?r.json():null;}).then(function(j){if(j&&j.ts&&Date.now()/1000-j.ts<900){OPH=j;ophShow();}}).catch(function(){});
var DS='{SEARCH_DS}',SSEL='{T_SEL_STN}';
function _esc(t){return String(t).replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;').replace(/"/g,'&quot;');}
function _boardSearch(s){return fetch('/search?sstring='+encodeURIComponent(s)).then(function(r){return r.text();});}
function _rj(){var e=document.getElementById('romaji');return CC==='jp'&&((e&&e.checked)||ML==='1')?'&latin=1':'';}
function _webSearch(s){return fetch(DS+'/search_stop?country='+encodeURIComponent(CC)+'&operator='+encodeURIComponent(CO)+'&station='+encodeURIComponent(s)+_rj()).then(function(r){if(!r.ok)throw 0;return r.json();}).then(function(d){var k=Object.keys(d).sort(),h='<option value="0">'+_esc(SSEL)+'</option>';for(var i=0;i<k.length;i++)h+='<option value="'+_esc(d[k[i]])+'">'+_esc(k[i])+'</option>';return h;});}
function doSearch(){var s=document.getElementById('sstring').value;if(!s)return;var b=document.getElementById('searchbtn');b.disabled=true;b.innerHTML='<span class="spin"></span>';var direct=DS&&currentSkin===SKIN0&&!(CC==='dk'&&CO==='dk_rt');(direct?_webSearch(s).catch(function(){DS='';return _boardSearch(s);}):_boardSearch(s)).then(function(h){var sel=document.getElementById('newstation');sel.innerHTML=h;sel.disabled=false;sel.style.borderColor='#ff6060';sel.style.animation='guide-pulse 2.5s ease-in-out infinite';document.getElementById('sstring').style.animation='';b.disabled=false;b.textContent='{T_SEARCH}';}).catch(function(){b.disabled=false;b.textContent='{T_SEARCH}';});}

// The email address saves when the field is left (or Enter is pressed), if it changed.
var signupEmail=document.getElementById('signup-email'),signupWas=signupEmail.value.trim();
signupEmail.addEventListener('change',function(){var v=signupEmail.value.trim();if(v===signupWas)return;signupWas=v;_send('/?user='+encodeURIComponent(v));});
signupEmail.addEventListener('keydown',function(e){if(e.key==='Enter'){e.preventDefault();signupEmail.blur();}});

var currentSkin='{CURRENT_SKIN}',SKIN0=currentSkin;
var mc=document.getElementById('multiple');
function updateMultipleControls(){var enabled=!!(mc&&mc.checked);var sb=document.getElementById('screenbtns');if(sb)sb.style.visibility=enabled?'visible':'hidden';var sc=document.getElementById('stationcount');if(sc)sc.style.display=enabled?'':'none';var mr=document.getElementById('merged_row');if(mr)mr.style.display=enabled?'':'none';var ck=document.getElementById('clock_rows');if(ck)ck.style.display=(currentSkin==='tfl_dlr'||currentSkin==='ubahn')?'none':'';var ckc=document.getElementById('clock_row_color_col');if(ckc)ckc.style.display=(currentSkin==='tfl_dlr'||currentSkin==='ubahn')?'none':'';}
if(mc)mc.addEventListener('change',updateMultipleControls);
// List font: only for the list, and not with stations side by side (they always use the mini font)
var ml=document.getElementById('merged_list');
function updFont(){var fz=document.getElementById('font_size'),s2=document.getElementById('skin_select');if(fz&&s2&&s2.disabled){fz.disabled=false;return;}if(fz)fz.disabled=(s2&&s2.value!=='list')||!!(mc&&mc.checked&&!(ml&&ml.checked));}
if(mc)mc.addEventListener('change',updFont);if(ml)ml.addEventListener('change',updFont);
var sk=document.getElementById('skin_select');if(sk)sk.addEventListener('change',function(){currentSkin=sk.value;updFont();updateMultipleControls();var d=document.getElementById('dlr_settings_rows');if(d)d.style.display=sk.value==='tfl_dlr'?'':'none';var vb=document.getElementById('vbz_settings_rows');if(vb)vb.style.display=sk.value==='vbz'?'':'none';var ub=document.getElementById('ubahn_settings_rows');if(ub)ub.style.display=sk.value==='ubahn'?'':'none';var ss=document.getElementById('slscroll_settings_rows');if(ss)ss.style.display=sk.value==='scroll'?'':'none';var dp=document.getElementById('dsa_provider_picker');if(dp)dp.style.display=sk.value==='dsa'?'':'none';});
// Every change is sent to the board as it is made, and the board saves it (there is no Save
// button). A change that did not arrive, or could not be saved, says so and the page loads
// again, so the controls show what the board really has.
function _send(u){var p=fetch(u,{method:'GET'});p.then(function(r){if(!r.ok)throw 0;}).catch(function(){_toast('Could not save: the board did not answer','error');setTimeout(function(){location.reload();},2500);});return p;}
function setFont(v,el){_send('/?font_size='+v);var bs=el.parentNode.querySelectorAll('button');bs.forEach(function(b){b.classList.remove('on');});el.classList.add('on');}
function setColor(v,el){_send('/?color='+v);el.parentNode.querySelectorAll('.color-swatch-btn').forEach(function(b){b.classList.remove('active');});el.classList.add('active');}
document.querySelectorAll('[data-u],[data-p]').forEach(function(el){
el.addEventListener(el.dataset.e||'click',function(ev){
var u=el.dataset.u;
if(el.id==='METRO'){var mf=document.getElementById('metrofilter');if(mf)mf.style.display=el.checked?'':'none';}
if(u&&el.type==='checkbox')u+='&on='+(el.checked?1:0);
if(!u){var v=ev.target.value.replace(/#/g,'%23');if(el.dataset.enc)v=encodeURIComponent(v);u='/?'+el.dataset.p+'='+v;}
if(el.id==='newstation'){var so=el.options[el.selectedIndex];if(so)u+='&name='+encodeURIComponent(so.text);}
var p=_send(u);
if(el.id==='skin_select')_skinBusy(p,el);
if(el.dataset.reload)p.then(function(){location.reload();});
});});
function _skinBusy(p,sel){
var id=sel.value,dl=(sel.getAttribute('data-dl')||'').split(','),o=sel.options[sel.selectedIndex];
if(id==='scroll'||id==='list'||dl.indexOf(id)>=0)return;
var done=_busy('Downloading '+(o?o.text:'skin')+'... The board is busy until it is done.');
p.then(function(r){return r.text()}).then(function(t){
if(t.indexOf('failed')>=0)done('The skin could not be downloaded. Check the internet connection of the board and select it again.',true);
else{dl.push(id);sel.setAttribute('data-dl',dl.join(','));done('Skin downloaded.');}
}).catch(function(){done('No answer from the board while the skin was downloading.',true);});
}
function _busy(msg){
var b=document.getElementById('toasts');if(!b){b=document.createElement('div');b.id='toasts';document.body.appendChild(b);}
var d=document.createElement('div');d.className='toast';d.textContent=msg;b.appendChild(d);
return function(t,err){d.textContent=t;if(err)d.className='toast toast-error';d.onclick=function(){d.remove()};setTimeout(function(){d.remove()},err?12000:4000);};
}
function _skinDel(btn){
var id=btn.getAttribute('data-sid'),lab=btn.getAttribute('data-label');
if(!confirm('Are you sure you want to delete the skin '+lab+'? It will be downloaded again the next time it is selected.'))return;
btn.disabled=true;
var done=_busy('Deleting '+lab+'... The board is busy until it is done.');
fetch('/?skin_delete='+id).then(function(r){return r.text()}).then(function(t){
var tb=document.getElementById('skinlist');if(tb)tb.innerHTML=t;
if(t.indexOf('data-sid="'+id+'"')>=0){done('The skin '+lab+' could not be deleted.',true);return;}
var sel=document.getElementById('skin_select');
if(sel)sel.setAttribute('data-dl',(sel.getAttribute('data-dl')||'').split(',').filter(function(x){return x&&x!==id}).join(','));
done('Skin '+lab+' deleted.');
}).catch(function(){btn.disabled=false;done('No answer from the board while the skin was being deleted.',true);});
}
</script>
</form></div></body></html>"""

# Pre-split template at import time: list of (text_fragment, placeholder_key)
_PARTS = []
_tpl_pos = 0
_tpl_last = 0
while _tpl_pos < len(PAGE_TPL):
    _i = PAGE_TPL.find('{', _tpl_pos)
    if _i < 0: break
    _j = PAGE_TPL.find('}', _i + 1)
    if _j < 0: break
    _k = PAGE_TPL[_i+1:_j]
    _ok = len(_k) > 0
    if _ok:
        for _c in _k:
            if _c != '_' and not ('A' <= _c <= 'Z'):
                _ok = False
                break
    if _ok:
        _PARTS.append((PAGE_TPL[_tpl_last:_i], _k))
        _tpl_last = _j + 1
        _tpl_pos = _j + 1
    else:
        _tpl_pos = _i + 1
_PARTS.append((PAGE_TPL[_tpl_last:], ""))


def skin_list_html():
    """Rows of the "Downloaded skins" list (Advanced): a delete button for
    whichever plugin skins have local files, so a stuck/broken skin can always
    be force-reinstalled by deleting + reselecting it. Also sent back after a
    delete, so the page can refresh the list without reloading."""
    import skinloader
    rows = ""
    for sid, sinfo in skinloader.PLUGIN_SKINS.items():
        if skinloader.is_downloaded(sid):
            rows += (
                '<tr data-sid="' + sid + '"><td><b>' + sinfo["label"] + '</b></td><td style="text-align:right">'
                '<button type="button" class="btn btn-sm" title="Delete" aria-label="Delete ' + sinfo["label"] + '" '
                'style="background:#000;color:#fff;padding:7px 9px;box-shadow:none" '
                'data-sid="' + sid + '" data-label="' + sinfo["label"] + '" onclick="_skinDel(this)">'
                '&#x2715;</button></td></tr>'
            )
    return ('<tr><td colspan="2"><b>Downloaded skins</b></td></tr>' + rows) if rows else ""

def html(nav=None, pre=None):
    # nav: the shared header, built by the caller before this function runs (see mkhtml).
    # pre: the other system parts built there too ("link", "title", "cls").
    import varinit, functions
    from web_interface import navbar, css as system_css, _html_cls, _nav_icon, tab_title
    # The system stylesheet (19 KB; it includes the shared navbar's rules). System 1.081 and later
    # serve it as a file the browser keeps, and the page only links to it: 19 KB less to build in
    # memory and to send. An older system has no such file, so there it is pasted in as before.
    try:
        from web_interface import css_link
        _sys_link = pre["link"] if pre and "link" in pre else css_link(); _sys_css = ""
    except ImportError:
        _sys_link = ""; _sys_css = system_css()
    num = varinit.screen_selector
    s = varinit.settings
    stn = s["stations"][num]
    lg = s["language"]
    T = language[lg]["settings"]
    D = language[lg]["display"]
    connected = functions.wifi.radio.connected
    cur_skin = functions.get_skin()
    co = stn["country"].lower()
    op_code = stn["operator"].upper()
    op = op_code
    for _op_code, _op_label in country_and_operators.get(co, []):
        if _op_code == stn["operator"].lower():
            op = _op_label
            break
    if not op: op = T["operator"]
    ip = str(functions.wifi.radio.ipv4_address) if connected else "OFFLINE"
    if_long = varinit.if_long

    # dns section (hidden unless the on-device /dns route has been hit). Closes
    # the page's main form early and opens its own, isolated one, so this
    # submit only posts ip/netmask/gateway/dns to /setdns, not every other
    # setting on the page too.
    dns_html = ""
    if getattr(varinit, "dns", False):
        dns_html = ''.join([
            '</form>',
            '<div class="section-title" style="margin-top:12px">DNS</div>',
            '<form action="/setdns" method="POST"><table>',
            '<tr><td><label>IP</label></td><td><input type="text" id="ip" class="form-control" name="ip" required></td></tr>',
            '<tr><td><label>Netmask</label></td><td><input type="text" id="netmask" class="form-control" name="netmask" required></td></tr>',
            '<tr><td><label>Gateway</label></td><td><input type="text" id="gateway" class="form-control" name="gateway" required></td></tr>',
            '<tr><td><label>DNS (', T["not_required"], ')</label></td><td><input type="text" id="dns_input" class="form-control" name="dns"></td></tr>',
            '</table>',
            '<div class="action-row" style="margin-top:8px">',
            '<button type="submit" class="btn btn-sm">', T["save"], '</button>',
            '<button type="button" class="btn btn-sm btn-danger" onclick="location.href=\'/setdns?clear=true\'">', T["clear"], '</button>',
            '</div></form>'])

    # country list as text: Sweden first, the rest in alphabetical order
    country_name = (country_names.get(co, co.upper()) + " \u2013 ") if co in country_and_operators else ""
    _p = ["<div class='dd-grid'>"]
    for c in sorted(country_and_operators, key=lambda c: (c != "se", country_names.get(c, c))):
        _p.append("<a href='#' onclick=\"pickC('" + c + "');return false\" data-c='" + c + "'" + (" class='dd-sel'" if c == co else "") + ">" + country_names.get(c, c.upper()) + "</a>")
    _p.append("</div><div class='dd-ops' id='ddops'></div>")
    combined_list = "".join(_p)

    # operator data JSON for client-side
    import json
    # (one country at a time: the whole list in one go needed one block of memory too big for
    # a board once the list passed 200 cities, and the settings page answered "short of memory")
    ops_json = "{" + ",".join(['"' + c + '":' + _ascii_json(json.dumps(country_and_operators[c])) for c in country_and_operators]) + "}"

    # station settings JSON for client-side screen switching
    _stn_data = {}
    _ns = 2 if if_long == 128 else 3
    for _i in range(1, _ns + 1):
        _si = str(_i)
        _st = s["stations"][_si]
        _stn_data[_si] = {"op": _st["operator"], "co": _st["country"],
            "ms": _st["mystation"],
            "M": int(_st["METRO"]), "B": int(_st["BUS"]),
            "T": int(_st["TRAIN"]), "R": int(_st["TRAM"]),
            "S": int(_st["SHIP"]),
            "r": int(_st["red"]), "g": int(_st["green"]), "b": int(_st["blue"]),
            "bo": int(_st["buses_option"]),
            # merged list: one "Hide within" for all stations (station 1's)
            "of": int(s["stations"]["1"]["offset"] if functions.merged_list() else _st["offset"]), "di": int(_st["direction"])}
    stn_json = json.dumps(_stn_data)

    # screen buttons (used both for wide side-by-side lists and XS merged list stop selection)
    screen_btns = ""
    screen_btn_disp = ""
    # (2X: the scroll view can show two stations as well, see functions.scroll_two)
    _scroll2 = if_long == 128 and varinit.display.height == 64 and not varinit.rotated
    _multi_ok = True       # every view: side by side is for the list, "Merged list" works everywhere
    if not int(s["multiple"]):
        screen_btn_disp = "visibility:hidden;"
    ns = 2 if if_long == 128 else 3
    _p = []
    for i in range(1, ns + 1):
        _si = str(i)
        _cls = "scr-btn act" if _si == str(num) else "scr-btn"
        _p.append("<button class='" + _cls + "' type='button' title='Edit station " + _si + "' onclick=\"pickScr(" + _si + ")\">"+_si+"</button>")
    screen_btns = "".join(_p)

    # search disable
    search_dis = "" if connected else "disabled"
    station_ph = T["not_connected"] if not connected else stn["mystation"]

    # results
    result_dis = "disabled"
    result_style = ""
    if varinit.results:
        result_dis = ""
        result_style = "style='border-color:#ff6060;animation:guide-pulse 2.5s ease-in-out infinite'"

    # maxdest options
    _p = []
    for i in range(1, 21):
        _p.append(_opt(i, s["maxdest"], str(i)))
    maxdest_opt = "".join(_p)

    # metro section
    metro_html = _chk("METRO", stn["METRO"], "/?type=metro", T["subway"])


        

    # SL line color filter chips + night-bus toggle, grouped in one show/hide block
    rc = " checked" if int(stn["red"]) else ""
    gc = " checked" if int(stn["green"]) else ""
    bc = " checked" if int(stn["blue"]) else ""
    sl_disp = "" if op_code == "SL" else "display:none;"
    devs_html = (_sw("show_msgs", T["t_info"] + "<br><small>Messages about the chosen station, from the traffic operators that publish them. A station without messages shows none.</small>", nb=True)
                 )
    sl_section = ''.join(['<div id="slsection" style="', sl_disp, '">',
        '<div id="metrofilter" style="', ("" if int(stn["METRO"]) else "display:none"), '">',
        '<div class="sep" style="margin-bottom:10px"></div>',
        '<label class="control-label" style="margin-bottom:6px">Metro line filter</label>',
        '<div style="display:flex;gap:8px;flex-wrap:wrap;justify-content:space-between;margin-bottom:6px">',
        '<input type="checkbox" class="btn-check" id="r" name="red" data-u="/?line=red"', rc, '>',
        '<label class="line-chip" for="r"><span class="dot" style="background:#dc2626"></span>Red</label>',
        '<input type="checkbox" class="btn-check" id="g" name="green" data-u="/?line=green"', gc, '>',
        '<label class="line-chip" for="g"><span class="dot" style="background:#16a34a"></span>Green</label>',
        '<input type="checkbox" class="btn-check" id="b" name="blue" data-u="/?line=blue"', bc, '>',
        '<label class="line-chip" for="b"><span class="dot" style="background:#2563eb"></span>Blue</label>',
        '</div></div></div>',])

    # traffic messages: at the bottom of the card, for every operator
    disruptions = ('<div id="slmsgs">'
                   + devs_html + '</div>')


    # bus section
    bus_html = ""
    if op_code != "SJ":
        bus_html = _chk("BUS", stn["BUS"], "/?type=bus", T["buses"])

    # train
    train_html = _chk("TRAIN", stn["TRAIN"], "/?type=train", T["trains"])

    # tram
    tram_html = ""
    if op_code != "SJ":
        tram_html = _chk("TRAM", stn["TRAM"], "/?type=tram", T["trams"])

    # ship
    ship_html = ""
    if op_code != "SJ":
        ship_html = _chk("SHIP", stn["SHIP"], "/?type=ship", T["ships"])

    # offset options
    _p = []
    for i in range(0, 31):
        _p.append(_opt(i, (s["stations"]["1"]["offset"] if functions.merged_list() else stn["offset"]), str(i) + " min"))
    offset_opt = "".join(_p)

    # direction
    dirs = [D["north_south"], D["north"], D["south"]]
    _p = ['<label class="control-label" for="direction">', T["direction"], '</label><select id="direction" name="direction" class="form-control" data-p="direction" data-e="change">']
    for i in range(3):
        _p.append(_opt(i, stn["direction"], dirs[i]))
    _p.append("</select>")
    dir_html = "".join(_p)

    # scroll speed: the scroll view, and the moving names and messages in the list (Max: the scroll view only)
    _sc = 3 if str(s["scroll"]) == "2" else s["scroll"]      # (2, "Fast" in v1.011, is now Max)
    scroll_html = ''.join(['<div class="col"><label for="scroll">', T["scroll"], '</label><select id="scroll" name="scroll" class="form-control" data-p="scroll" data-e="change">', _opt(1, _sc, T["low"]), _opt(0, _sc, "Normal"), _opt(3, _sc, T.get("max", "Max")), '</select></div>'])

    # Multiple stations: side by side (list view, smallest font) or, with "Merged list", all
    # departures as one list sorted by time, which every view and skin can show. The XS is too
    # narrow for columns, so there the stations are always merged and the switch is left out.
    mult_html = _sw("multiple", T["multiple"], nb=True)
    _small = '<small style="display:block;color:#888;margin-top:2px">'
    if if_long <= 64 or varinit.rotated:
        mult_html += _small + 'The departures of all stations are shown as one list, sorted by time.</small>'
    else:
        mult_html += ('<div id="merged_row" style="' + ("" if int(s["multiple"]) else "display:none;") + '">'
                      + _sw("merged_list", "Merged list")
                      + _small + 'On: one list with the departures of all stations, sorted by time. Works in every mode. '
                      'Off: the stations side by side in the list mode (smallest font)'
                      + ('; in scroll mode station 2 is on rows 3-4.' if _scroll2 else '.') + '</small></div>')

    # station count (XL only: with 3 panels available, side-by-side lists
    # can show either 2 or 3 stations; other devices always fill every
    # panel they have, so there's nothing to pick). Reuses the existing
    # /?width= endpoint, which already maps "x"/"xl" to settings["long"].
    if if_long > 128:
        _cur_width = "xl" if int(s.get("long", 0)) == 1 else "x"
        mult_html += (
            '<div class="toggle-row" id="stationcount" style="' + ("" if int(s["multiple"]) else "display:none;") + '">'
            '<label for="station_count" class="toggle-label">Number of stations</label>'
            '<select id="station_count" class="form-control" style="width:130px;display:inline" data-p="width" data-e="change">'
            + _opt("x", _cur_width, "2 stations")
            + _opt("xl", _cur_width, "3 stations")
            + '</select></div>'
        )
    mult_html = '<div class="col" id="multiple_section" data-scroll="' + ("1" if _scroll2 else "0") + '" style="' + ("" if _multi_ok else "display:none;") + '">' + mult_html + '</div>'

    # skin selector: built-in scroll/list, plus any downloadable skins.
    # A dropdown (rather than segmented buttons) scales to an arbitrary
    # number of plugin skins, and reuses the generic data-p/data-e wiring
    # below so picking one is a plain background fetch, not a page reload.
    skin_col = ""
    skin_note = ""
    _rot = bool(varinit.rotated)
    try: _rot_now = int(varinit.display.rotation) % 360
    except Exception: _rot_now = 0
    if (functions.skins_allowed() and varinit.display.height <= 64) or _rot:
        import skinloader
        skin_opts = [("list", T["list_mode"]), ("scroll", T["scroll_mode"])]
        for _sid, _sinfo in skinloader.PLUGIN_SKINS.items():
            skin_opts.append((_sid, _sinfo["label"]))
        # Rotated 90 or 270 degrees the board always shows the list: the chosen style is shown
        # greyed out, and comes back at 0 and 180 degrees.
        skin_select_opts = "".join(_opt(_sid, (s.get("skin", cur_skin) if _rot else cur_skin), _label) for _sid, _label in skin_opts)
        skin_col = ('<div class="col"><label for="skin_select">' + T["mode_label"].rstrip(":") + '</label>'
                    '<select id="skin_select" class="form-control" data-p="skin" data-e="change"' + (" disabled" if _rot else "") + ' data-dl="' + ",".join(_s for _s in skinloader.PLUGIN_SKINS if skinloader.is_downloaded(_s)) + '">'
                    + skin_select_opts + '</select></div>')
        if _rot:
            skin_note = ('<small style="display:block;color:#888;margin:-4px 0 8px">Rotated 90&deg; or 270&deg;: always the list, '
                          'in the Small or Mini font. The display style comes back at 0&deg; and 180&deg;.</small>')

    # TfL DLR skin's own settings. Always rendered (in their own <tbody>) so
    # switching skins only needs a client-side visibility toggle, not a
    # server re-render + page reload.
    _dlr_active = functions.get_skin() == "tfl_dlr"
    dlr_settings_html = (
        '<tbody id="dlr_settings_rows" style="' + ("" if _dlr_active else "display:none;") + '">'
        '<tr><td><b>DLR message dwell</b></td><td><input type="text" id="dlr_scroll_delay" class="form-control" style="width:80px;display:inline" placeholder="' + str(s.get("dlr_scroll_delay", 15)) + '" data-p="dlr_scroll_delay" data-e="blur">'
        '<br><small>Seconds each departure row shows before disruption/custom messages scroll through.</small></td></tr>'
        '<tr><td><b>Custom message</b></td><td>' + _sw("custom_scroll_show", "Show custom scrolling message") + '</td></tr>'
        '<tr><td><b>Custom message text</b></td><td><input type="text" id="custom_scroll_text" class="form-control" style="width:160px;display:inline" value="' + _attr(s.get("custom_scroll_text", "")) + '" data-p="custom_scroll_text" data-e="blur" data-enc="1"></td></tr>'
        '</tbody>'
    )

    # VBZ skin's own settings (color toggle). Shown right under the Mode
    # selector in the Station & display card (not Advanced) since it only
    # ever applies while that one skin is active - same show/hide-by-id
    # pattern as DLR/DSA's own skin-exclusive settings use elsewhere.
    _vbz_active = functions.get_skin() == "vbz"
    # Segmented toggle like clocktime's Countdown/Clock time: unchecked (0)
    # highlights the left label, checked (1) highlights the right one - so
    # "Classic" (val 0, no badges) goes left and "Color" (val 1, the
    # existing real-per-line-colors mode) goes right.
    vbz_settings_html = (
        '<div id="vbz_settings_rows" style="' + ("" if _vbz_active else "display:none;") + '">'
        + _sw2("vbz_color", "Classic", "Color", "Line colors")
        + '</div>'
    )

    # U-Bahn Berlin skin's own settings (countdown style toggle) - same
    # show/hide-by-id pattern as VBZ's own skin-exclusive setting above.
    _ubahn_active = functions.get_skin() == "ubahn"
    ubahn_settings_html = (
        '<div id="ubahn_settings_rows" style="' + ("" if _ubahn_active else "display:none;") + '">'
        + _sw2("ubahn_countdown_style", "5'", "in 5 min", "Countdown style:")
        + '</div>'
    )

    # SL Scroll's own setting (off as standard, as the SL metro scroller): see functions._live_on.
    _scroll_active = cur_skin == "scroll"
    slscroll_settings_html = (
        '<div id="slscroll_settings_rows" style="' + ("" if _scroll_active else "display:none;") + '">'
        + _sw("live_scroll", "Efficient scroll update")
        + '</div>'
    )

    # DSA skin's own setting (layout). The skin draws the operator chosen above, like every
    # other skin: Bahn.de and VVO Dresden, which it used to fetch itself, are operators under
    # Germany ("DB-trains (Deutsche Bahn)", "VVO (Dresden)").
    _dsa_active = functions.get_skin() == "dsa"
    operator_picker_disp = ""
    _dsa_layout_opts = "".join(_opt(o, _val("dsa_layout"), "Layout " + str(o)) for o in SETTINGS_BY_KEY["dsa_layout"][2][0])
    dsa_provider_html = (
        # flex-basis:100% (not class="col") so this wraps onto its own full-width
        # line in the parent .form-row, instead of squeezing in as one flex:1
        # item alongside operator_picker/screenbtns/newstation and THEN trying
        # to fit two more .col dropdowns inside that already-narrow slice.
        '<div id="dsa_provider_picker" style="flex:1 1 100%;' + ("" if _dsa_active else "display:none;") + '">'
        '<div class="form-row">'
        '<div class="col"><label for="dsa_layout" class="control-label">DSA layout</label>'
        '<select id="dsa_layout" class="form-control" data-p="dsa_layout" data-e="change">'
        + _dsa_layout_opts + '</select></div>'
        '</div>'
        '</div>'
    )

    # Own Rejseplanen API key (Denmark real-time only). Shown only for dk/dk_rt;
    # when empty, departures keep coming through the standard server.
    _dk_key_val = str(s.get("dk_api_key", "")).replace("&", "&amp;").replace('"', "&quot;").replace("<", "&lt;").replace(">", "&gt;")
    _dk_key_disp = "" if (co == "dk" and stn["operator"].lower() == "dk_rt") else "display:none;"
    dk_key_html = (
        '<div id="dk_key_section" style="flex:1 1 100%;margin-top:10px;' + _dk_key_disp + '">'
        '<small style="display:block;margin-bottom:6px">Because of a hard rate limit from Rejseplanen, we are not always able to provide live data. '
        'By registering for your own API key at <a href="' + DK_REGISTER_URL + '" target="_blank" rel="noopener noreferrer">' + DK_REGISTER_URL + '</a> '
        'you can get the data yourself.</small>'
        '<label for="dk_api_key" class="control-label">Own API key (optional)</label>'
        '<input type="text" id="dk_api_key" class="form-control" value="' + _dk_key_val + '" '
        'placeholder="Rejseplanen accessId" data-p="dk_api_key" data-e="blur" data-enc="1">'
        '</div>'
    )

    skin_delete_html = skin_list_html()

    # clocktime
    # On: minutes left ("3 min"); off: the clock time ("14:05"). The setting stores the opposite (clocktime).
    clock_html = _sw("clocktime", "Countdown<br><small>On: minutes left, as \u201c3 min\u201d. Off: the clock time, as \u201c14:05\u201d.</small>", nb=True)

    # vehicle icons in the list (train, metro, tram, bus, ferry); boards wider than 64 px only,
    # the XS has no small list font
    list_icons_html = _sw("list_icons", "Vehicle icons<br><small>Shows a small train, metro, tram, bus or ferry after the line ID. Shown in the list display style.</small>", nb=True)

    # deviations (SL only)
    # (the option itself is built once, with the SL section above)

    # sleep
    sleep_html = _sw("sleep", T["turn_off"] + "<br><small>The display switches on again by itself when there are departures to show. The board checks every 5 minutes.</small>")

    # show station
    _stn_min = max(1, round(varinit.show_station_interval / 60))
    show_stn_html = _sw("show_station", T["show_station"] + "<br><small>Shown for a few seconds about every " + str(_stn_min) + " minutes.</small>", el_id="show_my_station")

    # LED tone swatches (128-wide boards also get a white option)
    _color_cur = s.get("color", 1)
    def _swatch(value, color, title):
        active = " active" if int(_color_cur) == value else ""
        return ('<button type="button" class="color-swatch-btn' + active + '" style="background:' + color
                + '" title="' + title + '" onclick="setColor(' + str(value) + ',this)"></button>')
    tone_html = _swatch(0, "#e09d00", "Orange") + _swatch(1, "#f5d105", "Yellow")
    if if_long == 128:
        tone_html += _swatch(2, "#ffffff", "White")

    # font size segmented control (mini / small / large)
    _fs = "mini" if s["mini"] else ("large" if s.get("large_list", 0) else "small")
    font_size_html = (
        '<span class="seg">'
        '<button type="button" onclick="setFont(\'mini\',this)" class="' + ("on" if _fs == "mini" else "") + '">mini</button>'
        '<button type="button" onclick="setFont(\'small\',this)" class="' + ("on" if _fs == "small" else "") + '">small</button>'
        '<button type="button" onclick="setFont(\'large\',this)" class="' + ("on" if _fs == "large" else "") + '">large</button>'
        '</span>'
    )
    show_line_id_chk = _sw("show_line_id", "Show line ID", nb=True, el_id="SHOW_LINE_ID")
    _cc = _val("clock_row_color")
    if _cc == "yellow": _cc = "orange"      # older saved value
    # under Mode; only the list mode uses it, so it is greyed out for every other mode
    font_col = _selcol(T["font_mini"], "font_size", _opt("mini", _fs, "Mini") + _opt("small", _fs, "Small") + _opt("large", _fs, "Large"),
                            disabled=(not varinit.rotated and (cur_skin != "list" or (int(s.get("multiple", 0)) and not int(s.get("merged_list", 0)))))) if (if_long > 64 or varinit.rotated) else ""
    clock_row_html = (
        # not for the TfL skin (no clock) or the U-Bahn skin (always has one)
        '<div id="clock_rows" style="' + ("display:none" if cur_skin in ("tfl_dlr", "ubahn") else "") + '">'
        + _pair(_swcol("show_clock_row", "Show clock", el_id="SHOW_CLOCK_ROW"), _selc("clock_row_align", "Clock align"))
        + '</div>'
    )
    # dest_scroll
    dest_scroll_html = _sw("dest_scroll", "Scroll long destination names", nb=True, el_id="DEST_SCROLL")
    dest_color_col = _selc("dest_color", "Destination name color")

    # rt_indicator
    rt_indicator_html = _sw("rt_indicator", T["rt_indicator"] + "<br><small>Adds a red dot before the departure time when the time comes from the timetable only, with no live data. Only some traffic operators send this.</small>", el_id="RT_INDICATOR")
    def _color_opts(cur):
        return _choices("dest_color", cur)
    _lc = s.get("line_color") or ("gray" if int(s["listcolor"]) else "orange")
    _tc = s.get("mins_color") or ("gray" if int(s.get("listcolor_time", 0)) else "orange")
    listcolor_col = _selcol("Line color", "line_color", _color_opts(_lc))
    listcolor_time_col = _selcol("Minutes color", "mins_color", _color_opts(_tc))
    line_align_html = _selc("line_align", "Line ID align")
    time_align_html = _selc("time_align", "Time align")
    if list_icons_html:
        # crowding icons: three figures before the time, with their own colour
        list_icons_html += _sw("crowd_icons", "Crowding icons<br><small>Shows how full a departure is before its time: one, two or three figures for few, some or many people. Shows where the traffic operator sends crowding status, in the list display style.</small>", nb=True)
        # platform: a small sign before the time, with its own colour (Small font list only)
        list_icons_html += _sw("platform", "Platform<br><small>Shows the platform or stop position as a small sign before the time. Only for traffic operators that send it (SL, V&auml;sttrafik and, in Germany, VVO, DB trains and gtfs.de). Shown in the list display style with the Small font.</small>", nb=True)

    # Colours: every colour setting is in the Color card, next to the other colour settings
    # (the switches they belong to stay in their sections)
    msgs_col = _selc("msgs_color", "Message color")
    clock_col = _selc("clock_row_color", "Clock color", cur=_cc, hidden=(cur_skin in ("tfl_dlr", "ubahn")))
    icon_col = _selc("icon_color", "Icon color")
    crowd_col = _selc("crowd_color", "Crowding color")
    platform_col = _selc("platform_color", "Platform color")
    color_card = ('<div class="card"><details><summary>' + T["color"] + '</summary>'
                  + _pair(listcolor_col, listcolor_time_col)
                  + _pair(dest_color_col, clock_col)
                  + _pair(icon_col, crowd_col)
                  + _pair(platform_col, msgs_col)
                  + '</details></div>')

    sig_bars = _sig_bars(_rssi(functions))

    # build page using pre-split template (single pass, no scanning)
    _v = {
        # The system stylesheet (linked or pasted in, see above), then this app's own.
        "CSS_LINK": _sys_link, "CSS": _sys_css + css, "TITLE": pre["title"] if pre and "title" in pre else tab_title(),
        "NAVBAR": nav if nav is not None else navbar("Departures", app=True),
        "USER_EMAIL": str(s.get("user", "")).replace("&", "&amp;").replace('"', "&quot;").replace("<", "&lt;").replace(">", "&gt;"),
        "SIG_BARS": sig_bars,
        "IP_DISPLAY": ip,
        "T_ROTATION": T["rotation"] + '<br><small>Now: ' + str(_rot_now) + '&deg;' + (" (normal)" if _rot_now == 0 else (" (upside down)" if _rot_now == 180 else " (upright, list only)")) + '</small>',
        "DNS_SECTION": dns_html,
        "T_STATION_DISPLAY": T["station_display"],
        "T_APPEARANCE": T.get("appearance", "Display &amp; appearance"),
        "CURRENT_SKIN": cur_skin,
        "MULTIPLE_SECTION": mult_html,
        "MINI_LIST": "1" if functions._mini_list() else "0",     # the list in the mini font: romaji for Japan always
        # Japan only: station names and destinations in romaji (the switch shows when Japan is chosen)
        "ROMAJI_SECTION": '<div id="romaji_row" style="' + ("" if str(co).lower() == "jp" else "display:none;") + '">'
            + _sw("romaji", "Japanese names in Latin letters<br><small>Station names and destinations in romaji, as Shibuya instead of 渋谷. Always so in the Mini list font, which has no Japanese letters. Search the station again after changing this, so its name changes too.</small>") + '</div>',
        "COUNTRY_NAME": country_name, "T_COUNTRY": T.get("country", "Country"), "T_SEARCH_STATION": T.get("search_station", "Search station"), "T_SELECT_STATION": T.get("select_station", "Select station"), "T_EDITING_STATION": T.get("editing_station", "Editing station"), "CUR_CO": co, "CUR_OP": stn["operator"].lower(),
        "OPERATOR": op, "COMBINED_LIST": combined_list,
        "SCREEN_BUTTONS": screen_btns, "SCREEN_BTN_DISP": screen_btn_disp,
        "DISRUPTIONS": disruptions,
        "STATION_PH": station_ph, "SEARCH_DIS": search_dis,
        "T_SEARCH": T["_search"],
        "OPBTN_PULSE": 'style="animation:guide-pulse 2.5s ease-in-out infinite"' if (not co or not stn["operator"]) else "",
        "SSTRING_PULSE": 'style="animation:guide-pulse 2.5s ease-in-out infinite"' if (co and stn["operator"] and connected and not stn["mystation"]) else "",
        "RESULTS": varinit.results, "RESULT_DIS": result_dis,
        "RESULT_STYLE": result_style,
        "T_NO_DEPARTURES": T["no_departures"],
        "MAXDEST_OPTIONS": maxdest_opt,
        "METRO_SECTION": metro_html, "SL_SECTION": sl_section,
        "BUS_SECTION": bus_html,
        "TRAIN_CHK": train_html, "TRAM_SECTION": tram_html,
        "SHIP_SECTION": ship_html,
        "T_HIDE_DEPARTURES": T["hide_departures"],
        "OFFSET_OPTIONS": offset_opt,
        "DIRECTION_SECTION": dir_html,
        "SCROLL_SECTION": scroll_html,
        "T_TRAFFIC_TYPES": T["traffic_types"],
        "SKIN_SECTION": _pair(skin_col, font_col) + skin_note, "CLOCKTIME_CHK": clock_html, "LIST_ICONS_CHK": list_icons_html,
        "DLR_SETTINGS_SECTION": dlr_settings_html,
        "VBZ_SETTINGS_SECTION": vbz_settings_html,
        "SLSCROLL_SETTINGS_SECTION": slscroll_settings_html,
        "UBAHN_SETTINGS_SECTION": ubahn_settings_html,
        "OPERATOR_PICKER_DISP": operator_picker_disp,
        "DSA_PROVIDER_SECTION": dsa_provider_html,
        "DK_KEY_SECTION": dk_key_html,
        "SKIN_DELETE_SECTION": skin_delete_html,
        "DEVIATIONS_SECTION": devs_html,
        "SLEEP_CHK": sleep_html, "SHOW_STATION_CHK": show_stn_html,
        "T_ADVANCED": T["advanced"],
        "T_DEVELOPER": T["developer"],
        "T_TONE": T["tone"], "TONE_SWATCHES": tone_html,
        "SHOW_LINE_ID_CHK": show_line_id_chk,
        "ALIGN_ROW": _pair(line_align_html, time_align_html),
        "DEST_SCROLL_CHK": dest_scroll_html,
        "RT_INDICATOR_CHK": rt_indicator_html,
        "COLOR_CARD": color_card,
        "CLOCK_ROW_HTML": clock_row_html,
        "T_LINE_LENGTH": T["line_length"],
        "T_LINE_LENGTH_HELP": "Most line numbers are 1-2 characters, so this often looks the same until a line uses a longer code.",
        "LINE_LENGTH_VAL": str(s["line_length"]),
        "T_SHOW_LINES": T["show_lines"],
        "SHOW_LINES_VAL": _attr(",".join(s["show_lines"]) if isinstance(s["show_lines"], list) else str(s["show_lines"])),
        "DATA_SERVER_VAL": "%s:%d" % functions.data_server(),
        "STRIP_DEST_VAL": _attr(",".join(s.get("strip_dest", [])) if isinstance(s.get("strip_dest"), list) else str(s.get("strip_dest", ""))),
        "DEST_ABBREV_VAL": _attr(",".join([p[0] + "=" + p[1] for p in s.get("dest_abbrev", []) if isinstance(p, list) and len(p) == 2]) if isinstance(s.get("dest_abbrev"), list) else str(s.get("dest_abbrev", ""))),
        "T_MINS": T["mins_label"],
        "HTML_CLASS": pre["cls"] if pre and "cls" in pre else _html_cls(),
        "MINS_VAL": _attr(s["mins"]),
        "NO_DEP_VAL": str(s.get("no_more_departures") or "").replace("&", "&amp;").replace('"', "&quot;").replace("<", "&lt;"),
        "OPS_JSON": ops_json, "STN_JSON": stn_json,
        # Station search runs in the browser, straight against the data server (quicker than
        # through the board). Empty: the board searches, for skins with their own station search.
        "SEARCH_DS": "" if (varinit.active_skin_ns and "search_station" in varinit.active_skin_ns) else "http://%s:%d" % functions.data_server(),
        "T_SEL_STN": varinit.dicts.language[s["language"]]["display"]["select_station"].replace("'", "\\'"),
        
    }
    _out = []
    for _frag, _key in _PARTS:
        _out.append(_frag)
        if _key: _out.append(_v.get(_key, ""))
    # One piece of memory of the page's size, filled part by part. Joined as text the page would need
    # two (the text, and its bytes for sending), and the free memory is seldom in pieces that big.
    _n = 0
    for _p in _out: _n += len(_p.encode("utf-8"))
    _page = bytearray(_n)
    _n = 0
    for _p in _out:
        _p = _p.encode("utf-8")
        _page[_n:_n + len(_p)] = _p
        _n += len(_p)
    return _page
