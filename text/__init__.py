from __main__ import *
ampule.routes.clear()

microcontroller.cpu.frequency = 160000000





init_display(bit_depth=5)
try: import code
except Exception:
 print("Could not use bit_depth 5 - using 4")
 init_display(bit_depth=4)
 import code
init_display(bit_depth=4)
