from __main__ import *
# High bit_depth crashes some devices (i.e. without the custom USB cable).
# One solution would be to add an option to enable the higher bit_depth in the app. //Alex
#init_display(bit_depth=5)
ampule.routes.clear()

_sp = []
for i in range(16):
    try: _sp.append(palette[i])
    except: _sp.append(0)

import code

for i in range(16):
    try: palette[i] = _sp[i]
    except: pass
#init_display(bit_depth=4)
