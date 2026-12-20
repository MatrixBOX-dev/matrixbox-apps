from __main__ import *
import displayio, json, os, supervisor, sys, time
from check_button import check_if_button_pressed
from load_screen import *

microcontroller.cpu.frequency = 240000000

# The fire is worked out in blocks, since every pixel would take too much time
BLOCK_SIZE = 2
STEP_MILLISECONDS = 50
# The millisecond count wraps at this, and small numbers like it need no memory
TICKS_MASK = (1 << 29) - 1
SHADES = 64

SETTINGS_FILE = "fire/firesettings.txt"
# Each color's name, and where red, green and blue come from in (strong, light, white)
COLORS = (("red", (0, 1, 2)), ("blue", (2, 1, 0)), ("green", (1, 0, 2)))
COLOR_NAMES = [name for name, _ in COLORS]

# Composed into the screensaver's one settings page
SETTINGS_FRAGMENT = """<div class="card">
<div class="section-title">Fire</div>
<label>Color</label>
<div class="field-help">You can also change the color with a short press on the button on the device</div>
<div class="seg" id="fireColor">
<button data-v="red" onclick="fireSet(this.dataset.v)">Red</button>
<button data-v="blue" onclick="fireSet(this.dataset.v)">Blue</button>
<button data-v="green" onclick="fireSet(this.dataset.v)">Green</button>
</div>
</div>
<script>
function fireShow(v){document.querySelectorAll("#fireColor button").forEach(function(b){b.classList.toggle("on",b.dataset.v===v)})}
function fireSet(v){var old=document.querySelector("#fireColor button.on");fireShow(v);
fetch("/fire?color="+v,{method:"POST"}).then(function(r){if(!r.ok)throw 0}).catch(function(){
fireShow(old?old.dataset.v:"");if(window._toast)_toast("The color could not be changed","error")})}
fetch("/fire").then(function(r){return r.json()}).then(function(d){fireShow(d.fire_color)});
</script>"""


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

        try:
            with open(SETTINGS_FILE) as file:
                self.color_order = COLOR_NAMES.index(
                    json.loads(file.read())["fire_color"]
                )
        except (OSError, ValueError, KeyError):
            pass  # Nothing saved yet, or from an unknown color: start red

        self.palette = displayio.Palette(SHADES)
        self.set_colors()
        self.bitmap = displayio.Bitmap(self.columns, self.rows, SHADES)
        self.layer = displayio.Group(scale=BLOCK_SIZE)
        self.layer.append(displayio.TileGrid(self.bitmap, pixel_shader=self.palette))

    def settings(self):
        return {"fire_color": COLOR_NAMES[self.color_order]}

    def set_colors(self):
        red, green, blue = COLORS[self.color_order][1]

        # From black through a strong color and a lighter one to white
        for shade in range(SHADES):
            level = shade * 255 // (SHADES - 1)
            parts = (
                min(level * 3, 255),
                min(max(level - 85, 0) * 3 // 2, 255),
                max(level - 190, 0) * 3,
            )
            self.palette[shade] = (parts[red], parts[green], parts[blue])

    def choose_color(self, name):
        """Returns False for an unknown color name."""
        if name not in COLOR_NAMES:
            return False

        color_order = COLOR_NAMES.index(name)

        # Saving makes the display stand still for a moment, so only a real change is written
        if color_order != self.color_order:
            self.color_order = color_order
            self.set_colors()
            self.save()

        return True

    def next_color(self):
        self.choose_color(COLOR_NAMES[(self.color_order + 1) % len(COLORS)])

    def save(self):
        try:
            with open(SETTINGS_FILE, "w") as file:
                file.write(json.dumps(self.settings()))
        except OSError:
            pass  # A read-only filesystem: the color still changes until the app closes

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


@ampule.route("/fire", method="GET")
def fire_values(request):
    return (200, {}, json.dumps(fire.settings()))


@ampule.route("/fire", method="POST")
def fire_set(request):
    color = request.params.get("color", "") if request.params else ""

    if not fire.choose_color(color):
        return (400, {}, json.dumps({"error": "Unknown color"}))

    return (200, {}, json.dumps(fire.settings()))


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
            fire.next_color()
        elif button == 2:
            sys.exit()

        # Each loop makes a little garbage in the system, so fewer loops mean rarer pauses
        time.sleep(0.01)
finally:
    # The next effect and the home screen draw below this layer
    screen.pop()
