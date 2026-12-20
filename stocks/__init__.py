from __main__ import *
init_display(bit_depth=5)


import os, microcontroller
_fast = "N16R8" in os.uname().machine
if _fast:
 try: microcontroller.cpu.frequency = 240000000
 except Exception as e: print("cpu 240 MHz:", e)
ampule.routes.clear()

_sp = []
for i in range(12):
 try: _sp.append(palette[i])
 except: _sp.append(0)

import code

for i in range(12):
 try: palette[i] = _sp[i]
 except: pass
init_display(bit_depth=4)
if _fast:
 try: microcontroller.cpu.frequency = 160000000
 except Exception: pass
