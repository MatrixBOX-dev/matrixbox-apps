import sys, json, time, math
import displayio
import bitmaptools
import gc
import wifi
import storage

import load_screen
from __main__ import *

# `from __main__ import *` above only copies whatever display/palette/etc.
# objects existed in __main__'s namespace at this exact moment -- a one-time
# snapshot, not a live reference. text/__init__.py just rebuilt all of
# these (init_display(bit_depth=5)) before importing this file, so fetching
# them directly from load_screen guarantees this file draws into the
# Bitmap/Palette that are actually on screen right now, not a stale,
# orphaned pre-rebuild one (see the same bug/fix in flights/code.py).
display = load_screen.display
window = load_screen.window
palette = load_screen.palette
matrix = load_screen.matrix
rf_group = load_screen.rf_group
tile_groupgroup = load_screen.tile_groupgroup

microcontroller.cpu.frequency = 240000000
exit = False

# the screen as it is turned (settings width/height are the panels: they don't swap at 90/270)
DISPLAY_WIDTH = load_screen.display.width
DISPLAY_HEIGHT = load_screen.display.height

# Writing to a file that already ships with the app (not a new file created
# at runtime) is deliberate, not cosmetic: on
# this device, creating a brand-new file reliably fails with "stream
# operation not supported" -- confirmed by testing both a direct write to a
# new ".json" file and a new ".tmp" file for an atomic rename,
# both of which hit the exact same error a plain overwrite of this
# pre-existing file does not. So there's no working way to create a new
# file here at all, which also rules out the usual temp-file-then-rename
# safety net below (the temp file would itself be a new file). A write that
# fails or is interrupted partway through can still corrupt this file, same
# as before, but it's the only option that can actually persist anything on
# this particular filesystem.
SETTINGS_FILE = "text.txt"

FONTS = {"mini": font_mini, "small": font_small, "large": font_large}
# Shared fonts (MatrixBOX-dev/matrixbox-fonts), by the name the app uses: read from /fonts when
# another app put them there, else downloaded the first time they are chosen and kept in /fonts.
# Not listed in the version file, so a board only stores the ones someone picks.
SHARED_FONTS = {"compact": "compact", "bold": "bold", "tall": "tall"}
FONT_NAMES = ("mini", "small", "large") + tuple(SHARED_FONTS)
FONTS_URL = "https://raw.githubusercontent.com/MatrixBOX-dev/matrixbox-fonts/main/"
_font_errors = {}   # font name -> why it couldn't be loaded (Large stands in)


def _with_other_case(font):
    """A copy of a font where a letter it lacks takes its other case, when the font has
    that."""
    font = dict(font)
    for code in range(65, 91):
        upper, lower = chr(code), chr(code + 32)
        if upper in font and lower not in font:
            font[lower] = font[upper]
        elif lower in font and upper not in font:
            font[upper] = font[lower]

    return font


def text_font(name):
    """The font for a font setting; Large when a shared font can't be had."""
    if name in FONTS:
        return FONTS[name]

    if name not in SHARED_FONTS:
        return font_large

    module = "font_" + SHARED_FONTS[name]
    try:
        __import__(module)
    except Exception:
        try:
            import os
            response = requests.get(FONTS_URL + module + ".py", timeout=20)
            try:
                if response.status_code != 200:
                    raise OSError("download failed (" + str(response.status_code) + ")")
                source = response.text
            finally:
                response.close()
            try:
                os.stat("/fonts")     # making the folder blanks the display: only when it's missing
            except OSError:
                os.mkdir("/fonts")
            with open("/fonts/" + module + ".py", "w") as f:
                f.write(source)
            del source
            gc.collect()
            __import__(module)
        except Exception as e:
            print("text: font", name, "not loaded:", e)
            _font_errors[name] = str(e)
            return font_large

    _font_errors.pop(name, None)
    FONTS[name] = _with_other_case(getattr(sys.modules[module], module))
    return FONTS[name]
_NO_HYPHEN = set(ord(char) for char in " -/.,:;!?\"'()[]0123456789")   # no hyphen beside these when a word is cut
# static, scroll sideways, scroll up or down, typewriter, slide in and stop, bounce, word by word
MODES = ("s", "h", "v", "type", "slide", "bounce", "word")
EFFECTS = ("none", "blink", "pulse", "rainbow")
SIDES = ("right", "left", "bottom", "top")   # where a sliding text comes in from
MAX_RATE = 10        # effect rate: 1 slow .. 10 fast
FADE_SECONDS = 0.4   # fading out of one message and into the next
ALIGNS = ("left", "center", "right")
VALIGNS = ("top", "middle", "bottom")
MAX_SCALE = 6
MIN_SPEED, MAX_SPEED = 1, 200  # panel pixels, letters (typewriter) or words a minute (word by word) per second
MAX_COLORS = 7    # own colors for parts of the text, each needing a palette slot
MAX_RUNS = 500    # colored stretches kept, so a pasted rainbow can't exhaust memory
MAX_TEXT = 4000   # characters kept; the phone app's limit too
MAX_MESSAGES = 20 # messages shown in turn, each with its own settings
MAX_REPEAT = 20   # times a scrolling message runs through before the next one
MAX_SECONDS = 60  # seconds a static message (or each of its pages) shows
_GAP = [32] * 3   # spaces where line breaks were, when everything scrolls sideways on one line
_PIECE_WIDTH = 48 # text is drawn in runs this wide (font pixels), only those on the screen

# Characters pasted text often has but the fonts lack, with stand-ins in order of
# preference; the last is used when the font has none of them.
_TIDY = {
    "\t": (" ",), "\u00a0": (" ",), "\u2002": (" ",), "\u2003": (" ",), "\u2007": (" ",),
    "\u2009": (" ",), "\u200a": (" ",), "\u202f": (" ",), "\u3000": (" ",),
    "\u200b": ("",), "\u200c": ("",), "\u200d": ("",), "\u2060": ("",), "\ufeff": ("",), "\u00ad": ("",),
    "\u2028": ("\n",), "\u2029": ("\n",),
    "\u2018": ("'",), "\u2019": ("'",), "\u201a": ("'",), "\u201b": ("'",), "\u2032": ("'",),
    "\u00b4": ("'",), "`": ("'",),
    "\u201c": ('"', "'"), "\u201d": ('"', "'"), "\u201e": ('"', "'"), "\u2033": ('"', "'"),
    "\u00ab": ('"', "'"), "\u00bb": ('"', "'"), '"': ("'",),
    "\u2010": ("-",), "\u2011": ("-",), "\u2012": ("\u2013", "-"), "\u2013": ("-",),
    "\u2014": ("\u2013", "-"), "\u2015": ("\u2013", "-"), "\u2212": ("-",),
    "\u2026": ("...",), "\u2022": ("*", "-"), "\u00b7": ("*", "-"),
}
_TIDY_CODES = dict((ord(char), tuple(tuple(ord(part) for part in choice) for choice in choices))
                   for char, choices in _TIDY.items())

# At bit_depth=5 any channel below ~11 rounds down to 0, so a dark but non-black
# pick would vanish. Non-zero channels are raised to this floor instead.
# At bit_depth=4 (a 2X since system 1.049) the floor is 16.
_MIN_CHANNEL = 11

def _min_channel():
    return 16 if getattr(load_screen, "_bit_depth", 5) <= 4 else _MIN_CHANNEL

# Colors saved by older versions of the app were palette names, not hex.
LEGACY_COLORS = {"yellow": "#cccc00", "white": "#cccccc", "brightwhite": "#ffffff", "blue": "#0088ff",
                 "red": "#ff2222", "green": "#00dd00", "orange": "#ff8800", "pink": "#ff66aa",
                 "light_blue": "#66aaff", "grey": "#444444"}
_LEGACY_SHADOW_INDEX = 13  # palette slot older versions kept a custom shadow color in

_FOREGROUND = 1
_SHADOW = 2
_FIRST_CUSTOM = 3
_PALETTE_SIZE = _FIRST_CUSTOM + MAX_COLORS

# The page's own part is read once, as bytes, and sent as it is from /page: the board's free
# memory comes in pieces (about 90 KB at most on a 2X), and joining it to the system's header
# on each visit needed one piece the size of both.
with open("text.html", "rb") as f: html_body = f.read()

# The system's header and footer with a loader that puts the page in and runs its script.
_LOADER = ('<div id="text-app"></div><script>fetch("/page").then(function(r){return r.text()})'
           '.then(function(h){var d=document.getElementById("text-app");d.innerHTML=h;'
           'd.querySelectorAll("script").forEach(function(o){var s=document.createElement("script");'
           's.textContent=o.textContent;o.replaceWith(s)})})</script>')


def parse_hex_color(raw):
    """'#rrggbb' / 'rrggbb' -> '#rrggbb', or None when it isn't a color."""
    raw = raw.replace("%23", "").replace("#", "").lower()
    if len(raw) != 6:
        return None

    try:
        int(raw, 16)
    except ValueError:
        return None

    return "#" + raw


def display_rgb(hex_color):
    """'#rrggbb' -> (r, g, b) with dark channels lifted to the visible floor."""
    channels = (int(hex_color[i:i + 2], 16) for i in (1, 3, 5))

    low = _min_channel()
    return tuple(c if c == 0 else max(c, low) for c in channels)


def dimmed(hex_color, level):
    """A colour for the palette at brightness level (0..1), dark channels kept visible."""
    rgb = display_rgb(hex_color)
    if level >= 1:
        return rgb
    if level <= 0:
        return (0, 0, 0)

    low = _min_channel()
    return tuple(0 if c == 0 else max(low, int(c * level)) for c in rgb)


def rainbow_color(turn):
    """'#rrggbb' of a fully saturated hue, turn 0..1 going once round the colour wheel."""
    h = (turn % 1.0) * 6
    i = int(h)
    f = h - i
    up, down = int(255 * f), int(255 * (1 - f))
    r, g, b = ((255, up, 0), (down, 255, 0), (0, 255, up), (0, down, 255), (up, 0, 255), (255, 0, down))[i % 6]
    return "#%02x%02x%02x" % (r, g, b)


def clamp(value, low, high):
    return max(low, min(high, value))


def color_distance(first, second):
    return sum((a - b) ** 2 for a, b in zip(display_rgb(first), display_rgb(second)))


class TextLayout:
    """Measuring, wrapping and drawing text with the bitmap fonts, for every display mode.
    The web page's preview mirrors these rules line for line, so keep the two in step.

    Text is handled as lists of character codes (ints), not strings: on the board every
    one-character string costs about 0.2 ms to make, which made a long text take seconds."""

    _glyphs = {}    # id(font) -> {character code: glyph}
    _ink = {}       # id(font) -> {character code: ink box of its glyph, or None}
    _images = {}    # (id(font), code, palette index) -> Bitmap of the glyph's cell
    _lower = {}     # character code -> its lowercase code, for the mini font


    @staticmethod
    def codes(text):
        """The character codes of a string, read from its UTF-8 bytes."""
        data = text.encode()
        codes = []
        i, n = 0, len(data)
        while i < n:
            b = data[i]
            if b < 0x80:
                codes.append(b)
                i += 1
            elif b < 0xE0:
                codes.append((b & 0x1F) << 6 | data[i + 1] & 0x3F)
                i += 2
            elif b < 0xF0:
                codes.append((b & 0x0F) << 12 | (data[i + 1] & 0x3F) << 6 | data[i + 2] & 0x3F)
                i += 3
            else:
                codes.append((b & 0x07) << 18 | (data[i + 1] & 0x3F) << 12 | (data[i + 2] & 0x3F) << 6 | data[i + 3] & 0x3F)
                i += 4

        return codes


    @staticmethod
    def glyphs(font):
        """The font's glyphs by character code."""
        table = TextLayout._glyphs.get(id(font))
        if table is None:
            table = {}
            for key, glyph in font.items():
                if len(key) == 1:
                    table[ord(key)] = glyph
            TextLayout._glyphs[id(font)] = table

        return table


    @staticmethod
    def prepare(codes, lowercase):
        # The mini font only has lowercase glyphs. Character by character, so per-character
        # colors still line up when a letter would lowercase into two.
        if not lowercase:
            return codes

        lower = TextLayout._lower
        out = []
        for code in codes:
            if 65 <= code <= 90:
                code += 32
            elif code > 127:
                if code not in lower:
                    low = chr(code).lower()
                    lower[code] = ord(low) if len(low) == 1 else code
                code = lower[code]
            out.append(code)

        return out


    @staticmethod
    def tidy(codes, colors, font):
        """Pasted text often holds characters the fonts don't have (curly quotes, long
        dashes, odd spaces, tabs): each becomes the first stand-in the font has. Colors
        follow the characters."""
        if not any(code in _TIDY_CODES for code in codes):
            return codes, colors

        table = TextLayout.glyphs(font)
        out, out_colors = [], []
        for code, color in zip(codes, colors):
            if code in _TIDY_CODES and code not in table:
                choices = _TIDY_CODES[code]
                parts = choices[-1]
                for choice in choices:
                    if all(part in table for part in choice):
                        parts = choice
                        break

                for part in parts:
                    out.append(part)
                    out_colors.append(color)
            else:
                out.append(code)
                out_colors.append(color)

        return out, out_colors


    @staticmethod
    def one_line(codes, colors, default):
        """Text for scrolling sideways: one line, with a gap where lines or paragraphs broke."""
        out, out_colors = [], []
        gap = False
        for code, color in zip(codes, colors):
            if code == 10:
                gap = bool(out)
                continue

            if gap:
                out.extend(_GAP)
                out_colors.extend([default] * len(_GAP))
                gap = False

            out.append(code)
            out_colors.append(color)

        return out, out_colors


    @staticmethod
    def split_lines(codes):
        """(start, end) of each line between line breaks."""
        lines = []
        start = 0
        for index, code in enumerate(codes):
            if code == 10:
                lines.append((start, index))
                start = index + 1
        lines.append((start, len(codes)))

        return lines


    @staticmethod
    def words(codes):
        """(start, end) of each word, between spaces and line breaks."""
        words = []
        start = None
        for index, code in enumerate(codes):
            if code == 32 or code == 10:
                if start is not None:
                    words.append((start, index))
                    start = None
            elif start is None:
                start = index
        if start is not None:
            words.append((start, len(codes)))

        return words


    @staticmethod
    def glyph_for(table, code):
        glyph = table.get(code)
        if glyph is None:
            glyph = table.get(95)   # "_"

        return glyph


    @staticmethod
    def pixel_set(glyph, row, column):
        data = glyph[row + 1]
        if isinstance(data, int):
            # Columns read bits width..1, the way the system's own text drawing does.
            return (data >> (glyph[0] - column)) & 1

        return column < len(data) and data[column] != "0"


    @staticmethod
    def widths(codes, font):
        """Width of each character."""
        table = TextLayout.glyphs(font)
        fallback = table.get(95)
        fallback = fallback[0] if fallback else 0
        out = []
        for code in codes:
            glyph = table.get(code)
            out.append(glyph[0] if glyph else fallback)

        return out


    @staticmethod
    def glyph_ink(font, code):
        """(left, top, right, bottom) of one glyph's pixels in its cell, or None."""
        cache = TextLayout._ink.get(id(font))
        if cache is None:
            cache = TextLayout._ink[id(font)] = {}
        if code in cache:
            return cache[code]

        glyph = TextLayout.glyph_for(TextLayout.glyphs(font), code)
        box = None
        if glyph:
            left = top = 1 << 30
            right = bottom = -1
            for row in range(min(font["fontheight"], len(glyph) - 1)):
                for column in range(glyph[0]):
                    if TextLayout.pixel_set(glyph, row, column):
                        left = min(left, column)
                        right = max(right, column + 1)
                        top = min(top, row)
                        bottom = max(bottom, row + 1)

            if right >= 0:
                box = (left, top, right, bottom)

        cache[code] = box
        return box


    @staticmethod
    def ink_box(codes, font, shadow):
        """(left, top, right, bottom) of the drawn pixels relative to the text's origin,
        right/bottom exclusive, or None when nothing is drawn."""
        left = top = 1 << 30
        right = bottom = -1
        x = 0
        widths = TextLayout.widths(codes, font)
        cache = TextLayout._ink.get(id(font))
        if cache is None:
            TextLayout.glyph_ink(font, 32)
            cache = TextLayout._ink[id(font)]
        for index, code in enumerate(codes):
            box = cache.get(code, False)
            if box is False:
                box = TextLayout.glyph_ink(font, code)
            if box:
                if box[0] + x < left:
                    left = box[0] + x
                if box[2] + x > right:
                    right = box[2] + x
                if box[1] < top:
                    top = box[1]
                if box[3] > bottom:
                    bottom = box[3]

            x += widths[index]

        if right < 0:
            return None

        if shadow:
            right += 1
            bottom += 1

        return left, top, right, bottom


    @staticmethod
    def glyph_image(font, code, value):
        """The glyph's cell as a small bitmap in one palette index, made once and reused."""
        key = (id(font), code, value)
        image = TextLayout._images.get(key)
        if image is None:
            if len(TextLayout._images) > 400:
                TextLayout._images.clear()

            glyph = TextLayout.glyph_for(TextLayout.glyphs(font), code)
            height = font["fontheight"]
            image = displayio.Bitmap(glyph[0], height, _PALETTE_SIZE)
            for row in range(min(height, len(glyph) - 1)):
                for column in range(glyph[0]):
                    if TextLayout.pixel_set(glyph, row, column):
                        image[column, row] = value

            TextLayout._images[key] = image

        return image


    @staticmethod
    def draw_piece(codes, colors, font, shadow_color, width):
        """A bitmap of whole glyph cells for a short run of text (plus a pixel for the
        shadow), each character in its own palette index; 0 is left transparent."""
        extra = 1 if shadow_color else 0
        bitmap = displayio.Bitmap(max(1, width + extra), font["fontheight"] + extra, _PALETTE_SIZE)
        widths = TextLayout.widths(codes, font)
        passes = ((1, shadow_color), (0, None)) if shadow_color else ((0, None),)
        for shift, shared in passes:
            x = shift
            for index, code in enumerate(codes):
                if widths[index] and TextLayout.glyph_ink(font, code):
                    value = shared if shared is not None else colors[index]
                    bitmaptools.blit(bitmap, TextLayout.glyph_image(font, code, value), x, shift,
                                     skip_source_index=0)

                x += widths[index]

        return bitmap


    @staticmethod
    def wrap(line, font, max_width, shadow):
        """Splits one line (character codes) into (start, end, hyphen) slices no wider than
        max_width, at spaces where it can. Slices, so per-character colors follow along.
        A word too long for a line is cut, with a hyphen (hyphen True) when the cut is
        between two letters."""
        limit = max_width - (1 if shadow else 0)
        hyphen_width = TextLayout.widths([45], font)[0]
        prefix = [0]   # prefix[i] = width of line[:i], so any slice is measured at once
        total = 0
        for width in TextLayout.widths(line, font):
            total += width
            prefix.append(total)

        def fits(start, end, hyphen=False):
            return prefix[end] - prefix[start] + (hyphen_width if hyphen else 0) <= limit

        def last_cut(start, end, hyphen):
            # The longest start..cut (start+1 < cut < end) that fits, else start+1.
            low, high = start + 1, end - 1
            while low < high:
                middle = (low + high + 1) // 2
                if fits(start, middle, hyphen):
                    low = middle
                else:
                    high = middle - 1

            return low

        # Words are what lies between single spaces (two spaces make an empty word).
        bounds = []
        word_start = 0
        for index, code in enumerate(line):
            if code == 32:
                bounds.append((word_start, index))
                word_start = index + 1
        bounds.append((word_start, len(line)))

        slices = []
        start = end = 0
        for word_start, word_end in bounds:
            candidate_start = word_start if start == end else start
            if fits(candidate_start, word_end) or start == end and word_start == word_end:
                start, end = candidate_start, word_end
                continue

            if start != end:
                slices.append((start, end, False))

            start, end = word_start, word_end
            while end - start > 1 and not fits(start, end):
                cut = last_cut(start, end, True)
                hyphen = cut > start + 1 and line[cut - 1] not in _NO_HYPHEN and line[cut] not in _NO_HYPHEN
                if not hyphen:
                    cut = last_cut(start, end, False)

                slices.append((start, cut, hyphen))
                start = cut

        slices.append((start, end, False))

        return slices


    @staticmethod
    def _align_x(box, align):
        left, _, right, _ = box
        if align == "right":
            return -right

        if align == "center":
            return -((left + right) // 2)

        return -left


    @staticmethod
    def place_block(lines, font, shadow, align, pitch):
        """Origins for (codes, colors) lines stacked pitch rows apart and aligned to each
        other by their ink, as (codes, colors, x, y, row, box): row is the line's place in
        lines, box its ink box at its origin."""
        placed = []
        for index, (codes, colors) in enumerate(lines):
            box = TextLayout.ink_box(codes, font, shadow)
            if box:
                placed.append((codes, colors, TextLayout._align_x(box, align), index * pitch, index, box))

        return placed


    @staticmethod
    def bounds(placed):
        """The ink box around every placed line, or None when nothing is drawn."""
        result = None
        for _, _, x, y, _, box in placed:
            box = (box[0] + x, box[1] + y, box[2] + x, box[3] + y)
            if result is None:
                result = box
            else:
                result = (min(result[0], box[0]), min(result[1], box[1]),
                          max(result[2], box[2]), max(result[3], box[3]))

        return result


    @staticmethod
    def pieces(placed, font, box):
        """Cuts the placed lines into short runs, each a (x, y, width, line, start, end,
        first) in the box's pixels, first being where the run starts among all the placed
        characters: only the runs on the screen are drawn, so the length of the text
        doesn't decide how much memory it takes."""
        left, top = box[0], box[1]
        result = []
        chars = 0
        for number, (codes, _, x, y, _, _) in enumerate(placed):
            start = 0
            width = 0
            offset = x - left
            for index, char_width in enumerate(TextLayout.widths(codes, font)):
                if width and width + char_width > _PIECE_WIDTH:
                    result.append((offset, y - top, width, number, start, index, chars + start))
                    offset += width
                    start, width = index, 0

                width += char_width

            if width:
                result.append((offset, y - top, width, number, start, len(codes), chars + start))
            chars += len(codes)

        return result


    @staticmethod
    def aligned_offset(free, align):
        """Where a block starts along one axis given the free space around it."""
        if align in ("right", "bottom"):
            return free

        if align in ("center", "middle"):
            return free // 2

        return 0


    @staticmethod
    def color_slots(runs, length, default_index, first_index, slot_count, distance):
        """Palette index per character from (start, end, color) runs, and the colors for
        the slots from first_index on. Past slot_count colors, a run reuses the closest slot."""
        indexes = [default_index] * length
        slots = []
        for start, end, color in runs:
            if color in slots:
                slot = slots.index(color)
            elif len(slots) < slot_count:
                slots.append(color)
                slot = len(slots) - 1
            else:
                slot = min(range(len(slots)), key=lambda index: distance(slots[index], color))

            for position in range(max(0, start), min(end, length)):
                indexes[position] = first_index + slot

        return indexes, slots


# A message's settings when nothing else is given.
DEFAULTS = {
    "text": "", "mode": "h", "font": "large", "scale": 1,
    "align": "center", "valign": "top", "offset_x": 0, "offset_y": 0,
    "speed": 60, "reverse": 1, "color": "#ffffff", "shadow": "#000000",
    "colors": [],    # [start, end, "#rrggbb"] runs over text, in characters
    "repeat": 1,     # times a scrolling (or bouncing) message runs through, when there are more messages
    "seconds": 4,    # how long a standing message (or each page) shows; pauses of bounce
    "effect": "none",  # blink, pulse or rainbow on top of any mode
    "rate": 5,       # how fast the effect goes, 1 to MAX_RATE
    "fade": 0,       # 1: fades out and in when the next message takes over
    "side": "right", # where a sliding message comes in from
}


def showcase(address):
    """The messages of a fresh install: a quick round of what the app can do, like an
    advertising board, sized for the board it runs on; last the page's address."""
    wide = DISPLAY_WIDTH >= 128
    big = 2 if wide else 1

    def fit(text, name, most=4):
        # The biggest scale (up to most) at which the text's longest word fits the screen
        # without wrapping (with a pixel for a shadow).
        font = FONTS.get(name)
        if font is None:
            try:   # a shared font that came with the app; never downloaded here
                module = "font_" + SHARED_FONTS[name]
                font = getattr(__import__(module), module)
            except Exception:
                font = font_large
        widest = max(sum(TextLayout.widths(TextLayout.codes(word), font)) for word in text.split())
        scale = most
        while scale > 1 and (widest + 1 > DISPLAY_WIDTH // scale or (font["fontheight"] + 1) * scale > DISPLAY_HEIGHT):
            scale -= 1
        return scale

    rainbow = [[0, 1, "#ff2a2a"], [1, 2, "#ff9a00"], [2, 3, "#ffe600"], [3, 4, "#2aff4a"],
               [4, 5, "#00c8ff"], [5, 6, "#4a5cff"], [6, 7, "#c040ff"]]
    shown = [
        {"text": "HELLO!", "mode": "slide", "side": "right", "font": "large", "scale": fit("HELLO!", "large"),
         "color": "#ff7a00", "shadow": "#401000", "speed": 180, "seconds": 1, "valign": "middle"},
        {"text": "Show anything", "mode": "type", "font": "bold", "scale": fit("Show anything", "bold", 2), "color": "#ffffff",
         "speed": 30, "seconds": 1, "valign": "middle"},
        {"text": "News  -  Prices  -  Offers  -  Opening hours", "mode": "h", "font": "small",
         "scale": big, "color": "#00d0ff", "speed": 110, "repeat": 1, "valign": "middle"},
        {"text": "Big. Bold. Bright.", "mode": "word", "font": "large", "scale": fit("Big. Bold. Bright.", "large"),
         "color": "#ffe600", "shadow": "#403000", "speed": 160, "valign": "middle"},
        {"text": "SALE", "mode": "s", "font": "large", "scale": fit("SALE", "large"), "color": "#ff1e1e",
         "shadow": "#400000", "effect": "blink", "rate": 9, "seconds": 2, "valign": "middle"},
        {"text": "Any colour you like", "mode": "bounce", "font": "tall", "scale": big,
         "color": "#ff0000", "effect": "rainbow", "rate": 8, "speed": 140, "seconds": 1,
         "repeat": 1, "valign": "middle"},
        {"text": "Up\nand\naway", "mode": "v", "font": "compact", "scale": big, "color": "#2aff6a",
         "speed": 70, "repeat": 1},
        {"text": "RAINBOW", "mode": "slide", "side": "top", "font": "bold", "scale": fit("RAINBOW", "bold", 3),
         "colors": rainbow, "speed": 120, "seconds": 1, "valign": "middle"},
        {"text": "Your text here", "mode": "s", "font": "large" if wide else "small", "scale": 1,
         "color": "#ffffff", "effect": "pulse", "rate": 7, "seconds": 3, "fade": 1, "valign": "middle"},
        {"text": "Set me up: " + address, "mode": "h", "font": "small", "scale": 1,
         "color": "#ff7a00", "speed": 70, "repeat": 1, "valign": "middle", "fade": 1},
    ]
    messages = []
    for values in shown:
        message = dict(DEFAULTS)
        message.update(values)
        messages.append(message)

    return messages


class TextDisplay:
    """The app's messages and the scene drawn from the one on screen: pieces of the
    text, placed (and moved, when scrolling) in panel pixels. With more than one
    message they take turns: a scrolling message runs through its repeat times, a
    static one shows its seconds (per page, when it is taller than the screen)."""

    def __init__(self):
        self.messages = showcase("http://" + str(wifi.radio.ipv4_address))
        self.index = 0         # the message on screen
        self.passes = 0        # times the message on screen has run through
        self.palette = displayio.Palette(_PALETTE_SIZE)
        self.palette[0] = 0x000000
        self.palette.make_transparent(0)   # pieces overlap by the shadow's pixel
        self.slot_colors = []
        self.motion_group = None
        self.pieces = []       # (x, y, width, line, start, end) runs of text, see TextLayout.pieces
        self.ends = []
        self.placed = []
        self.live = {}         # piece index -> its TileGrid, for the pieces on (or near) the screen
        self.order = []        # the live pieces' indexes in the group's order
        self.base = [0, 0]     # font pixels the live pieces are placed from
        self.font = font_large
        self.shadow_index = 0
        self.box_top = 0
        self.pages = []        # (top, bottom) per page, when static text is taller than the screen
        self.page = 0
        self.page_time = 0.0
        self.show_end = False
        self.limits = {}       # piece index -> characters drawn in it
        self.axis = 1
        self.char_total = 0
        self.phase = ""        # the step of the mode: typing, hold, in, out, start, to_end, end, to_start
        self.phase_time = 0.0
        self.travel = 0.0      # pixels a sliding page has moved in this phase
        self.shift = [0, 0]    # panel pixels a sliding page is away from where it rests
        self.revealed = 0.0    # typewriter: characters typed so far
        self.effect_time = 0.0
        self.fade = 1.0        # brightness of the fade between messages
        self.fading = 0        # 1 fading in, -1 fading out
        self._shown_colors = None
        self.block_width = 1   # scene size in panel pixels
        self.block_height = 1
        self.position = 0.0    # scroll position along the moving axis, in panel pixels

    @property
    def state(self):
        return self.messages[self.index]

    # ---- settings ----

    @staticmethod
    def _message(values):
        """A message from saved or sent settings, every value checked."""
        message = dict(DEFAULTS)
        if isinstance(values, dict):
            for key, value in values.items():
                if key in message:
                    try:
                        TextDisplay._apply_one(message, key, value)
                    except (ValueError, TypeError):
                        pass

        return message

    def _fit_total(self, keep):
        """Keeps all texts together within MAX_TEXT, cutting from the message keep."""
        others = sum(len(m["text"]) for i, m in enumerate(self.messages) if i != keep)
        message = self.messages[keep]
        if others + len(message["text"]) > MAX_TEXT:
            message["text"] = message["text"][:max(0, MAX_TEXT - others)]

    def apply(self, changes, index=0):
        """Validates and applies partial settings to message index (the first when not
        given), and shows that message, redrawing only as much as the changes need.
        {"messages": [..]} replaces the whole list instead."""
        if "messages" in changes:
            sent = changes["messages"]
            if not isinstance(sent, list):
                raise ValueError("messages must be a list")
            messages = [self._message(values) for values in sent[:MAX_MESSAGES]] or [dict(DEFAULTS)]
            self.messages = messages
            for keep in range(len(messages)):
                self._fit_total(keep)
            self.index = clamp(int(index), 0, len(messages) - 1)
            self._show_message()
            return

        index = clamp(int(index), 0, len(self.messages) - 1)
        if index != self.index:
            self.index = index
            self._apply_message(changes)
            self._show_message()
            return

        if self._apply_message(changes):
            self.passes = 0
            self.rebuild()
            return

        self._shown_colors = None
        self._colors()
        if changes.get("reverse") is not None and self.state["reverse"] != self._before_reverse:
            self._reset_motion()

        self._place()

    def _apply_message(self, changes):
        """Applies changes to the message on screen; True when it must be drawn again."""
        state = self.state
        before = dict(state)
        self._before_reverse = state["reverse"]
        if "text" in changes and "colors" not in changes:
            # Colors are positions in the old text; they'd land on the wrong letters.
            changes = dict(changes)
            changes["colors"] = []
        if "text" in changes:
            self.show_end = True   # static text that needs pages starts on the last, just typed

        for key, value in changes.items():
            if key == "index":
                continue
            try:
                self._apply_one(state, key, value)
            except (ValueError, TypeError):
                print("text: ignored", key, "=", value)

        if "text" in changes:
            self._fit_total(self.index)

        redraw_keys = ("text", "colors", "mode", "font", "scale", "align")
        return any(state[key] != before[key] for key in redraw_keys) or self._has_shadow(state) != self._has_shadow(before)

    def _show_message(self):
        self.passes = 0
        self.page = 0
        # A message that fades comes in from dark.
        self.fade, self.fading = (0.0, 1) if self.state["fade"] else (1.0, 0)
        self.rebuild()

    def _has_text(self, message):
        return bool(message["text"].strip())

    def next_message(self):
        """Shows the next message that has text (the same one when it is the only one)."""
        count = len(self.messages)
        for step in range(1, count + 1):
            index = (self.index + step) % count
            if self._has_text(self.messages[index]) or step == count:
                break
        if index == self.index:
            self.passes = 0
            return False

        self.index = index
        self.show_end = False
        self._show_message()
        return True

    def _taking_turns(self):
        return len(self.messages) > 1

    @staticmethod
    def _apply_one(state, key, value):
        if key == "text":
            state["text"] = str(value).replace("\r", "")[:MAX_TEXT]
        elif key == "mode":
            state["mode"] = "s" if value == "t" else value if value in MODES else state["mode"]
        elif key == "font" and value in FONT_NAMES:
            state["font"] = value
        elif key == "scale":
            state["scale"] = clamp(int(value), 1, MAX_SCALE)
        elif key == "align" and value in ALIGNS:
            state["align"] = value
        elif key == "valign" and value in VALIGNS:
            state["valign"] = value
        elif key == "offset_x":
            state["offset_x"] = clamp(int(value), -DISPLAY_WIDTH, DISPLAY_WIDTH)
        elif key == "offset_y":
            state["offset_y"] = clamp(int(value), -DISPLAY_HEIGHT, DISPLAY_HEIGHT)
        elif key == "speed":
            state["speed"] = clamp(int(value), MIN_SPEED, MAX_SPEED)
        elif key == "reverse":
            state["reverse"] = 1 if int(value) else 0
        elif key == "repeat":
            state["repeat"] = clamp(int(value), 1, MAX_REPEAT)
        elif key == "seconds":
            state["seconds"] = clamp(int(value), 1, MAX_SECONDS)
        elif key == "effect" and value in EFFECTS:
            state["effect"] = value
        elif key == "rate":
            state["rate"] = clamp(int(value), 1, MAX_RATE)
        elif key == "fade":
            state["fade"] = 1 if int(value) else 0
        elif key == "side" and value in SIDES:
            state["side"] = value
        elif key in ("color", "shadow"):
            color = parse_hex_color(str(value))
            if color:
                state[key] = color
        elif key == "colors":
            runs = []
            for start, end, color in value[:MAX_RUNS]:
                color = parse_hex_color(str(color))
                if color and 0 <= int(start) < int(end):
                    runs.append([int(start), int(end), color])

            runs.sort(key=lambda run: run[0])
            state["colors"] = runs

    @staticmethod
    def _has_shadow(state):
        # A black shadow is invisible on the LEDs, so it isn't drawn and doesn't count when aligning.
        return state["shadow"] != "#000000"

    def to_json(self):
        # The first message's settings at the top level too, as before there were messages.
        info = dict(self.messages[0])
        info["messages"] = self.messages
        info["index"] = self.index
        info["w"] = DISPLAY_WIDTH
        info["h"] = DISPLAY_HEIGHT
        if _font_errors:
            info["font_errors"] = _font_errors

        return json.dumps(info)

    def save(self):
        """Writes the settings to flash; returns None or the reason it failed."""
        try:
            # json.dump(obj, f) streams the serialization into f via repeated
            # internal .write() calls as it walks the object -- on this device
            # that's exactly what raises "stream operation not supported",
            # regardless of filename. json.dumps(obj) + a single f.write() call
            # is the pattern already proven to work here, so build the full
            # string first and write it once.
            # The first message also at the top level: the phone app reads and writes those
            # keys in this file while the app isn't running (they win when loading).
            saved = dict(self.messages[0])
            saved["version"] = 3
            saved["messages"] = self.messages
            with open(SETTINGS_FILE, "w") as f:
                f.write(json.dumps(saved))
        except Exception as e:
            print("text: save failed:", e)
            try:
                if storage.getmount("/").readonly:
                    return "the storage is read-only (USB connected?)"
            except Exception:
                pass

            return str(e)

        return None

    def load(self):
        try:
            with open(SETTINGS_FILE) as f:
                saved = json.load(f)
        except Exception as e:
            print("text: load failed (using defaults):", e)
            return

        if saved.get("version") == 3:
            messages = saved.get("messages") or [{}]
            if isinstance(messages, list) and messages and isinstance(messages[0], dict):
                first = dict(messages[0])
                first.update((key, saved[key]) for key in DEFAULTS if key in saved)
                messages = [first] + messages[1:]
        elif saved.get("version") == 2:
            messages = [saved]
        else:
            messages = [self._migrate(saved)]

        if isinstance(messages, list):
            self.messages = [self._message(values) for values in messages[:MAX_MESSAGES]] or [dict(DEFAULTS)]
            for keep in range(len(self.messages)):
                self._fit_total(keep)
            self.index = 0

    @staticmethod
    def _migrate(saved):
        """Settings in the format of version 1.0 and older."""
        migrated = {}
        for key in ("mode", "font", "align", "scale", "reverse", "text"):
            if key in saved:
                migrated[key] = saved[key]

        if "offset" in saved:
            migrated["offset_y"] = saved["offset"]

        if saved.get("custom_rgb"):
            migrated["color"] = "#%02x%02x%02x" % tuple(saved["custom_rgb"])
        elif saved.get("color") in LEGACY_COLORS:
            migrated["color"] = LEGACY_COLORS[saved["color"]]

        if saved.get("custom_shadow_rgb") and saved.get("shadow") == _LEGACY_SHADOW_INDEX:
            migrated["shadow"] = "#%02x%02x%02x" % tuple(saved["custom_shadow_rgb"])

        if saved.get("mode") == "t" and saved.get("tw"):
            # Typewriter text was lines of colored segments; "white" meant the text color.
            text = ""
            runs = []
            for line_index, line in enumerate(saved["tw"]):
                if line_index:
                    text += "\n"

                for segment in line:
                    part = segment.get("t", "")
                    name = segment.get("c")
                    color = LEGACY_COLORS.get(name) if name != "white" else None
                    if name and name[0] == "#":
                        color = parse_hex_color(name)

                    if color and part:
                        runs.append([len(text), len(text) + len(part), color])

                    text += part

            migrated["text"] = text
            migrated["colors"] = runs

        return migrated

    # ---- scene ----

    def rebuild(self):
        state = self.state
        font = text_font(state["font"])
        scale = state["scale"]
        shadow = self._has_shadow(state)
        mode = state["mode"]
        text = TextLayout.prepare(TextLayout.codes(state["text"]), state["font"] == "mini")
        colors, self.slot_colors = TextLayout.color_slots(
            state["colors"], len(text), _FOREGROUND, _FIRST_CUSTOM, MAX_COLORS, color_distance,
        )
        text, colors = TextLayout.tidy(text, colors, font)
        line_height = font["fontheight"] + 1
        width = DISPLAY_WIDTH // scale
        groups = None   # page of each line, for word by word

        if mode in ("h", "bounce"):
            # Scrolling sideways and bouncing run everything on one line, however many lines
            # were typed or pasted: line breaks become a gap.
            lines = [TextLayout.one_line(text, colors, _FOREGROUND)]
        elif mode == "word":
            # One word at a time: each word is a page (a word too long for a line wraps).
            lines, groups = [], []
            for number, (start, end) in enumerate(TextLayout.words(text)):
                for part in self._wrapped(text, colors, start, end, font, width, shadow):
                    lines.append(part)
                    groups.append(number)
        else:
            # The wrapped lines follow each other, so a long text scrolls through whole.
            lines = []
            for start, end in TextLayout.split_lines(text):
                lines.extend(self._wrapped(text, colors, start, end, font, width, shadow))

        placed = TextLayout.place_block(lines, font, shadow, state["align"], line_height)
        box = TextLayout.bounds(placed) or (0, 0, 1, 1)

        self.motion_group = None
        self.live = {}
        self.limits = {}
        self.order = []
        display.root_group = displayio.Group()  # let go of the old scene before drawing the new one
        gc.collect()

        self.font = font
        self.shadow_index = _SHADOW if shadow else 0
        self.placed = placed
        self.axis = 0 if mode in ("h", "bounce") else 1   # the axis the pieces are found along
        self.pieces = TextLayout.pieces(placed, font, box)
        # Where each piece ends along that axis, for finding the ones on screen.
        cell = font["fontheight"] + (1 if shadow else 0)
        self.ends = [piece[0] + piece[2] + 1 if self.axis == 0 else piece[1] + cell for piece in self.pieces]
        self.char_total = sum(len(line[0]) for line in placed)
        self.block_width = (box[2] - box[0]) * scale
        self.block_height = (box[3] - box[1]) * scale
        self.box_top = box[1]
        self.base = [0, 0]
        self.pages = self._pages(placed, line_height, groups) if mode in ("s", "type", "slide", "word") else []
        self.page_time = 0.0
        self.effect_time = 0.0
        self.shift = [0, 0]
        self._start_turn(self.show_end)
        self.show_end = False

        # The scaled group sits inside an unscaled root so its x/y stay in panel
        # pixels: scrolling moves one panel pixel at a time at every scale.
        self.motion_group = displayio.Group(scale=scale)
        root = displayio.Group()
        root.append(self.motion_group)
        root.hidden = load_settings.led_off  # a new root would otherwise relight a panel switched off from the menu
        display.root_group = root

        self._colors()
        self._place()

    @staticmethod
    def _wrapped(text, colors, start, end, font, width, shadow):
        """The lines one stretch of text wraps into, as (codes, colors)."""
        lines = []
        for first, last, hyphen in TextLayout.wrap(text[start:end], font, width, shadow):
            part = text[start + first:start + last]
            part_colors = colors[start + first:start + last]
            if hyphen:   # the hyphen takes the color of the letter before it
                part, part_colors = part + [45], part_colors + part_colors[-1:]
            lines.append((part, part_colors))

        return lines

    def _pages(self, placed, line_height, groups):
        """A text taller than the screen (or word by word, each word) is shown a page at a
        time: [top, bottom, first, end] per page, the ink's rows in the box's pixels and
        the page's characters among all placed ones. No pages when it all fits."""
        scale = self.state["scale"]
        if not placed or groups is None and self.block_height <= DISPLAY_HEIGHT:
            return []

        per_page = max(1, (DISPLAY_HEIGHT // scale + 1) // line_height)
        pages = []
        number = -1
        chars = 0
        for codes, _, x, y, row, box in placed:   # placed lines come in row order
            top, bottom = y + box[1] - self.box_top, y + box[3] - self.box_top
            group = groups[row] if groups is not None else row // per_page
            if group != number:
                number = group
                pages.append([top, bottom, chars, chars + len(codes)])
            else:
                pages[-1][1] = max(pages[-1][1], bottom)
                pages[-1][3] = chars + len(codes)
            chars += len(codes)

        return pages

    # ---- motion: where the text is, and the steps of each mode ----

    def _start_turn(self, at_end=False):
        """Starts the message from its beginning, or (just typed) showing its end."""
        mode = self.state["mode"]
        self.passes = 0
        self.phase_time = 0.0
        self.travel = 0.0
        self.shift = [0, 0]
        last = max(0, len(self.pages) - 1)
        self.page = last if at_end else 0
        self.revealed = self._page_chars()[1] if at_end else self._page_chars()[0]
        if mode == "type":
            self.phase = "hold" if at_end else "typing"
        elif mode == "slide":
            self.phase = "hold" if at_end else "in"
        elif mode == "bounce":
            self.phase = "start"
        else:
            self.phase = ""
        self._reset_motion()
        if self.phase == "in":
            axis, direction, near, far = self._slide_distances()
            self.shift[axis] = int(-direction * near)

    def _page_chars(self):
        if self.pages:
            return self.pages[self.page][2], self.pages[self.page][3]

        return 0, self.char_total

    def _horizontal_start(self):
        state = self.state
        free = DISPLAY_WIDTH - self.block_width
        if free < 0:
            return state["offset_x"]

        return TextLayout.aligned_offset(free, state["align"]) + state["offset_x"]

    def _vertical_start(self):
        state = self.state
        if self.pages:
            top, bottom = self.pages[self.page][0], self.pages[self.page][1]
            scale = state["scale"]
            free = DISPLAY_HEIGHT - (bottom - top) * scale
            return TextLayout.aligned_offset(max(0, free), state["valign"]) + state["offset_y"] - top * scale

        free = DISPLAY_HEIGHT - self.block_height
        if free < 0:
            # Taller than the panel: show the end, where newly typed text goes.
            return free + state["offset_y"]

        return TextLayout.aligned_offset(free, state["valign"]) + state["offset_y"]

    def _reset_motion(self):
        # Scrolling text enters from the edge it moves away from; bouncing text starts at its beginning.
        mode, reverse = self.state["mode"], self.state["reverse"]
        if mode == "h":
            self.position = DISPLAY_WIDTH if reverse else -self.block_width
        elif mode == "v":
            self.position = DISPLAY_HEIGHT if reverse else -self.block_height
        elif mode == "bounce":
            self.position = 0 if self.block_width > DISPLAY_WIDTH else self._horizontal_start()

    def _slide_distances(self):
        """(axis, direction, near, far) of a sliding page: it comes in over near pixels and
        leaves over far ones, moving in direction (-1 or 1) along axis."""
        side = self.state["side"]
        if side in ("right", "left"):
            rest, size, screen = self._horizontal_start(), self.block_width, DISPLAY_WIDTH
            axis = 0
        else:
            rest, screen = self._vertical_start(), DISPLAY_HEIGHT
            if self.pages:
                size = (self.pages[self.page][1] - self.pages[self.page][0]) * self.state["scale"]
                rest += self.pages[self.page][0] * self.state["scale"]
            else:
                size = self.block_height
            axis = 1
        before, after = max(0, rest + size), max(0, screen - rest)   # to leave by the start or by the end
        if side in ("right", "bottom"):
            return axis, -1, after, before

        return axis, 1, before, after

    def _place(self):
        if self.motion_group is None:
            return

        mode = self.state["mode"]
        scale = self.state["scale"]
        x = int(self.position) if mode in ("h", "bounce") else self._horizontal_start()
        y = int(self.position) if mode == "v" else self._vertical_start()
        x += self.shift[0]
        y += self.shift[1]

        # Panel positions of a long text pass what displayio can hold (16 bits), so the
        # group sits near the screen and the drawn pieces are placed relative to base.
        axis = self.axis
        origin = x if axis == 0 else y
        if abs(origin + self.base[axis] * scale) > 4000:
            self.base[axis] = -origin // scale
            for index, tile in self.live.items():
                tile.x = self.pieces[index][0] - self.base[0]
                tile.y = self.pieces[index][1] - self.base[1]

        self.motion_group.x = x + self.base[0] * scale
        self.motion_group.y = y + self.base[1] * scale

        screen = DISPLAY_WIDTH if axis == 0 else DISPLAY_HEIGHT
        if self.pages:
            low, high = self.pages[self.page][0], self.pages[self.page][1]
            ahead = 0
        else:
            low, high = -origin // scale, (screen - origin) // scale + 1
            ahead = screen // scale + 1
        self._show(low, high, ahead)

    def _first_piece(self, low):
        """The first piece that ends after low (pieces end in increasing order)."""
        first, last = 0, len(self.ends)
        while first < last:
            middle = (first + last) // 2
            if self.ends[middle] <= low:
                first = middle + 1
            else:
                last = middle

        return first

    def _limit(self, index):
        """How many of a piece's characters show (typewriter: only the typed ones)."""
        piece = self.pieces[index]
        count = piece[5] - piece[4]
        if self.state["mode"] != "type":
            return count

        return max(0, min(count, int(self.revealed) - piece[6]))

    def _show(self, low, high, ahead):
        """Draws the pieces between low and high (and one piece within ahead pixels
        beyond, so scrolling rarely waits) and lets go of the ones far away."""
        pieces = self.pieces
        axis = self.axis
        index = self._first_piece(low - ahead)
        start = index
        drawn_ahead = False
        keep = []
        while index < len(pieces) and pieces[index][axis] < high + ahead:
            limit = self._limit(index)
            if index in self.live and self.limits[index] != limit:
                self._drop(index)   # typed on: drawn again
            if limit and index not in self.live:
                visible = self.ends[index] > low and pieces[index][axis] < high
                if visible or not drawn_ahead:
                    self._draw(index, limit)
                    drawn_ahead = drawn_ahead or not visible
            index += 1

        for gone in [i for i in self.live if i < start or i >= index]:
            self._drop(gone)

    def _drop(self, index):
        tile = self.live.pop(index)
        self.limits.pop(index)
        self.order.remove(index)
        self.motion_group.remove(tile)

    def _draw(self, index, limit):
        x, y, width, line, start, end, _ = self.pieces[index]
        text, colors = self.placed[line][0], self.placed[line][1]
        bitmap = TextLayout.draw_piece(text[start:start + limit], colors[start:start + limit],
                                       self.font, self.shadow_index, width)
        tile = displayio.TileGrid(bitmap, pixel_shader=self.palette, x=x - self.base[0], y=y - self.base[1])
        # Kept in text order, so each piece's letters cover the shadow of the one before.
        at = 0
        while at < len(self.order) and self.order[at] < index:
            at += 1
        self.order.insert(at, index)
        self.motion_group.insert(at, tile)
        self.live[index] = tile
        self.limits[index] = limit

    def step(self, seconds):
        """Moves the text on by the time since the last frame, runs the effect, and hands
        over to the next message when this one's turn is done."""
        self.effect_time += seconds
        if self.fading < 0:
            self.fade -= seconds / FADE_SECONDS
            if self.fade <= 0:
                self.fade = 0.0
                self.fading = 0
                if not self.next_message():
                    self.fading = 1   # no other message to show after all
            self._colors()
            return

        if self.fading > 0:
            self.fade += seconds / FADE_SECONDS
            if self.fade >= 1:
                self.fade = 1.0
                self.fading = 0

        if self._move(seconds):
            self._place()
        self._colors()

    def _end_turn(self):
        """This message has had its turn: on to the next one (fading first when it fades).
        True when another message takes over; False with only one message."""
        if not self._taking_turns():
            return False

        if self.state["fade"]:
            self.fading = -1
            return True

        return self.next_message()

    def _move(self, seconds):
        """One step of the message's mode; True when the text has to be placed again."""
        state = self.state
        mode = state["mode"]
        if mode in ("h", "v"):
            if mode == "h":
                screen, block = DISPLAY_WIDTH, self.block_width
            else:
                screen, block = DISPLAY_HEIGHT, self.block_height

            distance = state["speed"] * seconds
            through = False
            if state["reverse"]:
                self.position -= distance
                if self.position <= -block:
                    self.position += screen + block
                    through = True
            else:
                self.position += distance
                if self.position >= screen:
                    self.position -= screen + block
                    through = True

            if through and self._taking_turns():
                # Run through: off the screen, so the next message can take over.
                self.passes += 1
                if self.passes >= state["repeat"] and self._end_turn():
                    return False
            return True

        if mode in ("s", "word"):
            # A page (or the whole text, when it fits) shows the message's seconds, a word
            # 60 / speed seconds; the next message comes once every page has shown.
            hold = state["seconds"] if mode == "s" else 60 / state["speed"]
            turns = self._taking_turns()
            if len(self.pages) > 1 or turns:
                self.page_time += seconds
                if self.page_time >= hold:
                    self.page_time = 0.0
                    self.passes += 1
                    if turns and self.passes >= max(1, len(self.pages)) and self._end_turn():
                        return False
                    if len(self.pages) > 1:
                        self.page = (self.page + 1) % len(self.pages)
                        return True
            return False

        if mode == "type":
            first, end = self._page_chars()
            if self.phase == "typing":
                self.revealed = min(end, self.revealed + state["speed"] * seconds)
                if self.revealed >= end:
                    self.phase, self.phase_time = "hold", 0.0
                return True
            self.phase_time += seconds
            if self.phase_time < state["seconds"]:
                return False
            return self._next_page()

        if mode == "slide":
            axis, direction, near, far = self._slide_distances()
            if self.phase == "hold":
                self.phase_time += seconds
                if self.phase_time < state["seconds"]:
                    return False
                self.phase, self.travel = "out", 0.0
                return False
            self.travel += state["speed"] * seconds
            if self.phase == "in":
                if self.travel >= near:
                    self.phase, self.phase_time = "hold", 0.0
                    self.shift[axis] = 0
                else:
                    self.shift[axis] = int(-direction * (near - self.travel))
                return True
            if self.travel >= far:
                self.shift[axis] = 0
                return self._next_page()
            self.shift[axis] = int(direction * self.travel)
            return True

        if mode == "bounce":
            if self.block_width <= DISPLAY_WIDTH:
                # It fits: it stands still, and takes turns like a standing message.
                self.phase_time += seconds
                if self._taking_turns() and self.phase_time >= state["seconds"]:
                    self.phase_time = 0.0
                    self._end_turn()
                return False
            end = DISPLAY_WIDTH - self.block_width
            if self.phase in ("start", "end"):
                self.phase_time += seconds
                if self.phase_time < state["seconds"]:
                    return False
                self.phase = "to_end" if self.phase == "start" else "to_start"
                return False
            distance = state["speed"] * seconds
            if self.phase == "to_end":
                self.position = max(end, self.position - distance)
                if self.position <= end:
                    self.phase, self.phase_time = "end", 0.0
            else:
                self.position = min(0, self.position + distance)
                if self.position >= 0:
                    self.phase, self.phase_time = "start", 0.0
                    self.passes += 1
                    if self._taking_turns() and self.passes >= state["repeat"] and self._end_turn():
                        return False
            return True

        return False

    def _next_page(self):
        """Typewriter and slide: on to the next page, or this message's turn is done (with
        only one message it starts again)."""
        if self.page < len(self.pages) - 1:
            self.page += 1
        elif self._end_turn():
            return False
        else:
            self.page = 0
        self.revealed = self._page_chars()[0]
        self.phase = "typing" if self.state["mode"] == "type" else "in"
        self.phase_time = self.travel = 0.0
        self.shift = [0, 0]
        if self.state["mode"] == "slide":
            axis, direction, near, far = self._slide_distances()
            self.shift[axis] = int(-direction * near)
        return True

    # ---- colours and effects ----

    def _effect_level(self):
        """(brightness 0..1, the text colour) for the message's effect at this moment."""
        state = self.state
        effect = state["effect"]
        if effect == "none":
            return 1.0, state["color"]

        period = 4.0 / state["rate"]   # rate 1: 4 s, rate 10: 0.4 s
        t = self.effect_time
        if effect == "blink":
            return (1.0 if t % period < period / 2 else 0.0), state["color"]
        if effect == "pulse":
            return 0.2 + 0.8 * (0.5 + 0.5 * math.cos(2 * math.pi * t / (2 * period))), state["color"]
        return 1.0, rainbow_color(t / (4 * period))

    def _colors(self):
        level, color = self._effect_level()
        level *= self.fade
        key = (level, color)
        if key == self._shown_colors:
            return
        self._shown_colors = key
        self._apply_colors(level, color)

    def _apply_colors(self, level=1.0, color=None):
        self.palette[_FOREGROUND] = dimmed(color or self.state["color"], level)
        self.palette[_SHADOW] = dimmed(self.state["shadow"], level)
        for slot in range(MAX_COLORS):
            hex_color = self.slot_colors[slot] if slot < len(self.slot_colors) else "#000000"
            self.palette[_FIRST_CUSTOM + slot] = dimmed(hex_color, level)

    def next_mode(self):
        """Button 1: the next message, or with only one message, the next mode."""
        if self._taking_turns() and self.next_message():
            return
        self.apply({"mode": MODES[(MODES.index(self.state["mode"]) + 1) % len(MODES)]}, self.index)

text_display = TextDisplay()

# ---------------------------------------------------------
#  WEB ROUTES
# ---------------------------------------------------------

_JSON = {"Content-Type": "application/json"}


@ampule.route("/exit", method="GET")
def web_exit(request):
    global exit
    exit = True
    return (302, {"Location": "/"}, "")


@ampule.route("/state", method="GET")
def web_state(request):
    return (200, _JSON, text_display.to_json())


@ampule.route("/state", method="POST")
def web_update(request):
    try:
        changes = json.loads(request.body or "{}")
        if not isinstance(changes, dict):
            raise ValueError("send a JSON object")
        # "index": which message the changes are for (and to show), the first when left out.
        text_display.apply(changes, changes.get("index", 0))
    except (ValueError, TypeError) as e:
        return (400, _JSON, json.dumps({"error": str(e)}))

    return (200, _JSON, text_display.to_json())


@ampule.route("/save", method="POST")
def web_save(request):
    error = text_display.save()
    if error:
        return (500, _JSON, json.dumps({"error": error}))

    return (200, _JSON, '{"saved":true}')


@ampule.route("/glyphs", method="GET")
def web_glyphs(request):
    # The page's preview draws with the device's own fonts, fetched a few characters at a time.
    font = text_font(request.params.get("font"))
    chars = ampule.url_decoder(request.params.get("c", "")) + "_"
    glyphs = {}
    for char in chars:
        if char in font:
            glyphs[char] = font[char]

    return (200, _JSON, json.dumps({"height": font["fontheight"], "glyphs": glyphs}))


@ampule.route("/", method="GET")
def web_page(request):
    return (200, {}, header("Text", app=True) + _LOADER + footer())


@ampule.route("/page", method="GET")
def web_page_body(request):
    return (200, {}, html_body)


@ampule.route("/", method="POST")
def web_legacy(request):
    # The query-string API of version 1.0, kept for scripts that drive the display.
    params = request.params
    changes = {}
    if "text" in params:
        changes["text"] = ampule.url_decoder(params["text"]).replace("\\n", "\n")
    if "mode" in params:
        changes["mode"] = params["mode"]
    if "scroll" in params:
        changes["mode"] = "h" if text_display.state["mode"] == "s" else "s"
    if "size" in params:
        changes["font"] = params["size"]
    for key in ("align", "scale", "reverse", "speed", "valign", "offset_x", "offset_y"):
        if key in params:
            changes[key] = params[key]
    if "offset" in params:
        changes["offset_y"] = params["offset"]
    if "rgb" in params:
        changes["color"] = params["rgb"]
    if "shadow_rgb" in params:
        changes["shadow"] = params["shadow_rgb"]
    if params.get("color") in LEGACY_COLORS:
        changes["color"] = LEGACY_COLORS[params["color"]]
    if params.get("shadow_color") in LEGACY_COLORS:
        changes["shadow"] = LEGACY_COLORS[params["shadow_color"]]
    if "btc" in params:
        changes["text"] = btc_text()

    text_display.apply(changes)
    text_display.save()

    return (200, {}, "OK")

# ---------------------------------------------------------
#  BTC TEXT
# ---------------------------------------------------------

def btc_text():
    try:
        data = requests.get(
            "https://min-api.cryptocompare.com/data/generateAvg?fsym=BTC&tsym=USD&e=coinbase"
        ).text
        data = json.loads(data)

        return "₿ $" + data["DISPLAY"]["PRICE"].replace("$ ", "").split(".")[0]
    except Exception as e:
        return str(e)

# ---------------------------------------------------------
#  SPLASH
# ---------------------------------------------------------

SPLASH_TEXT = "text"
SPLASH_SCALE = 1
_SPLASH_GREY = 14          # dedicated palette slot for the splash's grey shadow

def splash():
    """Startup splash: SPLASH_TEXT in orange with a grey drop shadow scrolls once,
    right to left, across the screen at SPLASH_SCALE x. Any button press skips it."""
    font = font_large
    text_w = strlen(SPLASH_TEXT, font) + 1  # +1 for the shadow's offset
    palette[_SPLASH_GREY] = (25, 25, 25)

    # Everything below is in pre-scale units: the group's scale multiplies them.
    view_w = DISPLAY_WIDTH // SPLASH_SCALE
    view_h = DISPLAY_HEIGHT // SPLASH_SCALE
    bmp = displayio.Bitmap(text_w, view_h, 16)
    pprint(
        SPLASH_TEXT, line=0, font=font, color="orange", _refresh=False,
        window=bmp, block=True, shadow_color=_SPLASH_GREY,
        top_offset=max(0, (view_h - font["fontheight"]) // 2 - 1),
    )
    tg = displayio.TileGrid(bmp, pixel_shader=palette, x=view_w, y=0)
    group = displayio.Group(scale=SPLASH_SCALE)
    group.append(tg)
    display.root_group = group

    for x in range(view_w, -text_w - 1, -1):
        tg.x = x
        display.refresh()
        if check_if_button_pressed():
            break

# ---------------------------------------------------------
#  INITIALIZE
# ---------------------------------------------------------

clearscreen()
splash()
text_display.load()
text_display.rebuild()

# The MatrixBOX phone app (system 1.032+) reads and changes these settings (see
# settings.json); a change takes the same path as one from the web page.
_PHONE_KEYS = ("text", "mode", "font", "scale", "align", "valign", "offset_x",
               "offset_y", "speed", "reverse", "color", "shadow", "seconds", "repeat",
               "effect", "rate", "fade", "side")

def _phone_values():
    # The phone app shows the first message; more messages are set on the board's page.
    return dict((key, text_display.messages[0][key]) for key in _PHONE_KEYS)

def _phone_set(key, value):
    if key not in _PHONE_KEYS:
        return "Not a setting of this app"
    text_display.apply({key: value})
    return text_display.save()

try:
    import app_settings
    app_settings.hook = {"get": _phone_values, "set": _phone_set}
except ImportError: pass      # a system before 1.031

# ---------------------------------------------------------
#  MAIN LOOP
# ---------------------------------------------------------

last_frame = time.monotonic_ns()
while not exit:
    ampule.listen(socket)

    # Scrolling follows the clock rather than the loop, so the speed setting holds
    # however long a web request took; a long stall is capped to avoid a jump.
    now = time.monotonic_ns()
    text_display.step(min((now - last_frame) / 1e9, 0.1))
    last_frame = now
    refresh()

    button = check_if_button_pressed()
    if button == 1:
        text_display.next_mode()
    if button == 2:
        sys.exit()

clearscreen()
