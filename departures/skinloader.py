
















from __main__ import requests
import os, json

_REPO_RAW = "https://raw.githubusercontent.com/MatrixBOX-dev/departures_skins/main/"
_SKINS_DIR = "skins"



PLUGIN_SKINS = {
"tfl_dlr": {"label": "TfL DLR (London)"},
"dsa": {"label": "DSA (Westfrankenbahn)"},
"vbz": {"label": "VBZ (Zürich)"},
"ubahn": {"label": "U-Bahn (Berlin)"},

}

_cache = {}

def _dir(skin_id):
 return _SKINS_DIR + "/" + skin_id

def is_downloaded(skin_id):
 try:
  return "renderer.py" in os.listdir(_dir(skin_id))
 except:
  return False

def local_version(skin_id):
 try:
  with open(_dir(skin_id) + "/manifest.json") as f:
   return int(json.loads(f.read()).get("version", 0))
 except:
  return 0

def check_for_update(skin_id):


 try:
  r = requests.get(_REPO_RAW + skin_id + "/manifest.json", timeout=10)
  remote = json.loads(r.text)
  r.close()
 except Exception as e:
  print("skinloader: update check failed:", e)
  return False
 return int(remote.get("version", 0)) > local_version(skin_id)

def delete(skin_id):


 _cache.pop(skin_id, None)
 d = _dir(skin_id)
 try:
  for fname in os.listdir(d):
   os.remove(d + "/" + fname)
  os.rmdir(d)
 except Exception as e:
  print("skinloader: delete failed:", e)

def download(skin_id):

 d = _dir(skin_id)
 try: os.mkdir(_SKINS_DIR)
 except: pass
 try: os.mkdir(d)
 except: pass
 r = requests.get(_REPO_RAW + skin_id + "/manifest.json", timeout=10)
 manifest = json.loads(r.text)
 r.close()
 for fname in manifest.get("files", ["renderer.py"]):
  r = requests.get(_REPO_RAW + skin_id + "/" + fname, timeout=10)
  if r.status_code != 200:
   r.close()
   raise Exception("skin download failed: " + fname + " (" + str(r.status_code) + ")")
  text = r.text
  r.close()
  with open(d + "/" + fname, "w") as f:
   f.write(text)
 with open(d + "/manifest.json", "w") as f:
  f.write(json.dumps(manifest))

def update(skin_id):


 download(skin_id)
 _cache.pop(skin_id, None)

def load(skin_id):

 if skin_id in _cache:
  return _cache[skin_id]
 if not is_downloaded(skin_id):
  download(skin_id)
 path = _dir(skin_id) + "/renderer.py"
 with open(path) as f:
  src = f.read()
 ns = {"__name__": "skin_" + skin_id}
 exec(compile(src, path, "exec"), ns)
 _cache[skin_id] = ns
 return ns



try:
 if "cyrillic" in os.listdir("skins"): delete("cyrillic")
except Exception: pass
