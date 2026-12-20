from __main__ import *
init_display(bit_depth=4)
ampule.routes.clear()
# Bit depth 4 like the other apps (it was 5 until 0.999): the grey map needs only a few
# shades, and every extra bit makes the panel sweep its rows about half as often, which a
# camera shows as rolling bands. A 2X (128x64) stays at 5: the system keeps it there.
# This rebuilds the matrix/display, so it has to happen before code.py
# (imported below) touches display/window/palette.

import code
init_display(bit_depth=4)