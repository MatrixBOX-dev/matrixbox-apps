from __main__ import *
import displayio, os, supervisor, sys, time
from check_button import check_if_button_pressed
from load_screen import *

microcontroller.cpu.frequency = 240000000

# The fire is worked out in blocks, since every pixel would take too much time
BLOCK_SIZE = 2
STEP_MILLISECONDS = 50
# The millisecond count wraps at this, and small numbers like it need no memory
TICKS_MASK = (1 << 29) - 1
SHADES = 64

# Where red, green and blue come from in (strong, light, white)
COLOR_ORDERS = ((0, 1, 2), (2, 1, 0), (1, 0, 2))  # fire, gas, toxic


class Fire:
    def __init__(self):
        self.columns = display_width() // BLOCK_SIZE
        self.rows = display_height() // BLOCK_SIZE
        # Taller panels cool more slowly, so flames reach about as far up on all of them
        self.cooling_range = 360 // self.rows + 1
        # One extra row for the fuel below the panel, and one extra column so the
        # right edge always has a neighbour
        self.heat = [bytearray(self.columns + 1) for _ in range(self.rows + 1)]
        self.color_order = 0
        self.palette = displayio.Palette(SHADES)
        self.set_colors()
        self.bitmap = displayio.Bitmap(self.columns, self.rows, SHADES)
        self.layer = displayio.Group(scale=BLOCK_SIZE)
        self.layer.append(displayio.TileGrid(self.bitmap, pixel_shader=self.palette))

    def set_colors(self):
        red, green, blue = COLOR_ORDERS[self.color_order]

        # From black through a strong colour and a lighter one to white
        for shade in range(SHADES):
            level = shade * 255 // (SHADES - 1)
            parts = (
                min(level * 3, 255),
                min(max(level - 85, 0) * 3 // 2, 255),
                max(level - 190, 0) * 3,
            )
            self.palette[shade] = (parts[red], parts[green], parts[blue])

    def next_colors(self):
        self.color_order = (self.color_order + 1) % len(COLOR_ORDERS)
        self.set_colors()

    def feed(self, noise, offset):
        fuel = self.heat[self.rows]

        # Changing only some of the fuel at a time lets a flame live for a few steps
        for x in range(self.columns):
            random = noise[offset + x]

            if random % 4 == 0:
                fuel[x] = 255 if (random >> 2) % 5 < 3 else 40

        fuel[self.columns] = fuel[self.columns - 1]

    # Each block takes the average of the heat below it, a little cooler. Nothing
    # here makes new objects per block, since freeing them pauses the board visibly
    def burn(self):
        # One call for the whole step, the fuel's share at the end
        noise = os.urandom(self.columns * (self.rows + 1))
        self.feed(noise, self.columns * self.rows)
        # Local names are much faster than attributes in the loop below
        bitmap = self.bitmap
        columns = self.columns
        cooling_range = self.cooling_range
        # The bitmap is as wide as a row, so one index walks both it and the noise
        index = 0

        for y in range(self.rows):
            row = self.heat[y]
            below = self.heat[y + 1]
            left = middle = below[0]

            for x in range(columns):
                right = below[x + 1]
                loss = noise[index] % cooling_range
                level = ((left + 2 * middle + right) >> 2) - loss

                if level < 0:
                    level = 0

                row[x] = level
                # A plain index, since an (x, y) pair would be a new object
                bitmap[index] = level >> 2
                index += 1
                left = middle
                middle = right

            row[columns] = row[columns - 1]


fire = Fire()
screen = rf_group
screen.append(fire.layer)
last_step = supervisor.ticks_ms()

try:
    while load_settings.app_running:
        now = supervisor.ticks_ms()

        if (now - last_step) & TICKS_MASK >= STEP_MILLISECONDS:
            # Missed steps are dropped, so a slow board never falls behind
            last_step = now
            fire.burn()
            refresh()

        ampule.listen(socket)
        button = check_if_button_pressed()

        if button == 1:
            fire.next_colors()
        elif button == 2:
            sys.exit()

        # Each loop makes a little garbage in the system, so fewer loops mean rarer pauses
        time.sleep(0.01)
finally:
    # The next effect and the home screen draw below this layer
    screen.pop()
