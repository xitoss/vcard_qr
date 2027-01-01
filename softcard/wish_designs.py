"""Wish card designs (plan X.11, motion posters): a still picture where only 2 or 3 parts move.

A design is one entry in DESIGNS, drawn by js/wish-poster.js on a 1080 x 1350 canvas:

- "bg": layers drawn once (the background), "fx": drawn every frame, in order: the 2 or 3 moving parts, and
  pictures that stay still but must sit in front of them (a "sprites" layer without "bob", "twinkle", "sway" or "rock"; still pictures behind everything go in a "bg" "art"
  layer), "text": where
  the words go (their fonts, sizes and boxes; the words never move and long text shrinks to fit its box).
- "themes": 4 of them. A theme changes only colours (background, text and accent), never the layout. In a layer a
  value "@key" is the theme's colour of that name, so one layer list serves every theme.
- "art": the pictures it uses, made by tools/wish-art (sprites.html) into assets/images/wish-art/<name>.webp.
  A theme may swap a picture: "@gift" in a layer is the theme's "gift".
- "calm": slow, with no confetti, fireworks or balloons, so it suits serious wishes (get well, sympathy).
- "special": the design belongs to one wish (or a few of the same tradition); shared designs suit many wishes.

A new design is a new entry and its art. A new kind of moving part is one function in js/wish-poster.js (FX).
Saved wish cards keep their design's key: never rename one. An unknown key falls back to the wish's first design.
"""

from typing import Any, Dict, List

# Text fonts, as js/wish-poster.js names them (css/wish-fonts.css loads them; Bangla falls back to Galada or
# Noto Serif Bengali, Malay is covered by the Latin letters).
FONTS = ("vibes", "pacifico", "marcellus", "parisienne", "cormorant", "nunito")

# Every theme has these colours. bg: the background from top to bottom; deep: its darkest colour (fades, the page
# around the card); glow: a soft light; title, ink (the message), accent ("Dear ..." and "From"); frame: lines.
# shine: optional gold gradient on the greeting.
THEME_KEYS = ("name", "bg", "deep", "glow", "title", "ink", "accent", "frame")

_CONFETTI = ["#ffc22e", "#22b8b0", "#fff1e0", "#ff8a5c"]
_GOLD_SHINE = ["#f3cf8a", "#fff3d6", "#e8b765", "#fff1cf", "#dca653"]

DESIGNS: Dict[str, Dict[str, Any]] = {
    # ------------------------------------------------------------------ special: birthday
    "cake": {
        "name": "Birthday cake", "special": True, "calm": False,
        "art": ["cake", "b1", "b2", "b3", "b4", "b5"],
        "themes": [
            {"name": "Cherry", "bg": ["#8f1136", "#c9244f", "#e0476a", "#b81c46"], "deep": "#6d0c29", "glow": "#ffd9a0",
             "title": "#fff6e6", "ink": "#fff6ea", "accent": "#ffe08a", "frame": "#ffffff"},
            {"name": "Royal blue", "bg": ["#15307f", "#2450bd", "#3f76dc", "#1b3c9a"], "deep": "#0f2260", "glow": "#ffd9a0",
             "title": "#fff6e6", "ink": "#f4f7ff", "accent": "#ffe08a", "frame": "#ffffff"},
            {"name": "Teal", "bg": ["#07504d", "#0d7a74", "#27a097", "#0a625d"], "deep": "#053a38", "glow": "#ffe3b0",
             "title": "#fffaf0", "ink": "#f2fffc", "accent": "#ffe08a", "frame": "#ffffff"},
            {"name": "Lilac", "bg": ["#4a1f78", "#6f3aa8", "#8d5cc9", "#5b2a8f"], "deep": "#35145a", "glow": "#ffd9c0",
             "title": "#fff6fb", "ink": "#fbf4ff", "accent": "#ffd98a", "frame": "#ffffff"},
        ],
        "bg": [
            {"t": "grad"},
            {"t": "rays", "x": 540, "y": 1120, "n": 28, "c": "#ffffff0b"},
            {"t": "glow", "x": 540, "y": 1020, "r": 520, "c": "@glow", "a": .45},
            {"t": "bunting", "y": 0, "dip": 86, "n": 11, "c": _CONFETTI, "line": "#ffffff88"},
            {"t": "shadow", "x": 540, "y": 1288, "rx": 400, "ry": 36, "c": "#00000033"},
        ],
        "fx": [
            {"t": "confetti", "n": 44, "c": _CONFETTI, "y0": 150, "y1": 1330, "v": 46},
            {"t": "sprites", "bob": [20, .8], "sway": 7, "string": {"dy": .58, "len": 190, "c": "#ffffff99"},
             "items": [["b4", 118, 330, 178], ["b1", 52, 590, 210], ["b2", 156, 846, 196],
                       ["b2", 962, 318, 182], ["b5", 1036, 574, 208], ["b3", 930, 846, 190]]},
            {"t": "sprites", "items": [["cake", 540, 1040, 690]]},
            {"t": "flames", "at": [[418.5, 818], [493.8, 812], [540, 818], [586.2, 812], [661.5, 818]], "c": "#ffb347"},
        ],
        "text": {"title": {"f": "pacifico", "s": 102, "y": 400, "w": 620, "shadow": True},
                 "body": {"f": "nunito", "s": 36, "w": 640, "h": 180, "y": 480}, "from": {"y": 716}},
    },
    # ------------------------------------------------------------------ special: New Year
    "new_year": {
        "name": "Golden night", "special": True, "calm": False,
        "art": ["d0", "d1", "d2", "d3", "d4", "d5", "d6", "d7", "d8", "d9"],
        "themes": [
            {"name": "Plum", "bg": ["#12071f", "#3a1244", "#6b2448", "#2c0f30", "#14071d"], "deep": "#14071d",
             "glow": "#ff9d6b", "title": "#ffe2a6", "shine": _GOLD_SHINE, "ink": "#fff0dc", "accent": "#f6d08c", "frame": "#e9c27a"},
            {"name": "Midnight blue", "bg": ["#04101f", "#0d2a4d", "#1f4a73", "#0c2440", "#050f1e"], "deep": "#050f1e",
             "glow": "#ffb27a", "title": "#ffe2a6", "shine": _GOLD_SHINE, "ink": "#f1f5ff", "accent": "#f6d08c", "frame": "#e9c27a"},
            {"name": "Crimson", "bg": ["#1c0508", "#4a0d18", "#86232a", "#3a0b14", "#170407"], "deep": "#170407",
             "glow": "#ff9d6b", "title": "#ffe2a6", "shine": _GOLD_SHINE, "ink": "#fff0e6", "accent": "#f6d08c", "frame": "#e9c27a"},
            {"name": "Emerald", "bg": ["#03140f", "#0a3a2c", "#136149", "#0a2e23", "#03120d"], "deep": "#03120d",
             "glow": "#ffc27a", "title": "#ffe2a6", "shine": _GOLD_SHINE, "ink": "#effff8", "accent": "#f6d08c", "frame": "#e9c27a"},
        ],
        "bg": [
            {"t": "grad"},
            {"t": "glow", "x": 540, "y": 560, "r": 620, "c": "@glow", "a": .3},
            {"t": "dots", "n": 150, "y1": 740, "c": "#ffffff", "a": .7},
            {"t": "city", "base": 770},
            {"t": "fade", "y0": 770, "y1": 1000},
            {"t": "bokeh", "c": ["#ffc56e", "#ff7f9f", "#ffe3ae"], "y0": 900, "n": 30},
            {"t": "frame", "c": "@frame"},
        ],
        "fx": [
            {"t": "fireworks", "p": 7.2, "b": [[236, 250, 205, "#ff5f8f", "#ffe0ea", 40, 0], [838, 216, 235, "#ffb347", "#fff4d8", 46, 3.6],
                                              [528, 150, 130, "#a98bff", "#efe5ff", 30, 1.2], [96, 560, 120, "#ffb347", "#fff0cf", 26, 4.8],
                                              [990, 540, 125, "#ff6f91", "#ffe2e9", 26, 2.4], [420, 330, 190, "#ffd27a", "#fff6df", 38, 6]]},
            {"t": "digits", "field": "number", "y": 445, "w": 326, "gap": 244, "string": {"dy": .68, "len": 118, "c": "#eec27c"}},
            {"t": "confetti", "n": 26, "c": ["#f6c765", "#ffdf9e", "#ff7f78", "#fff1e4"], "y0": 60, "y1": 830, "v": 34},
        ],
        "text": {"title": {"f": "vibes", "s": 138, "y": 946, "shadow": True, "shine": True},
                 "body": {"f": "cormorant", "s": 42, "w": 760, "h": 112, "y": 1040}, "from": {"y": 1246}},
    },
    # ------------------------------------------------------------------ special: Chinese New Year (and Lunar New Year)
    "cny": {
        "name": "Lanterns and oranges", "special": True, "calm": False,
        "art": ["cnlantern", "mandarin"],
        "themes": [
            {"name": "Crimson", "bg": ["#7a0c12", "#b3121c", "#8e0e16"], "deep": "#4e070b", "glow": "#ffcf6b",
             "title": "#ffe2a6", "shine": _GOLD_SHINE, "ink": "#fff3e0", "accent": "#f6d08c", "frame": "#e9c27a",
             "branch": "#3a1a10", "bloom": ["#ffc2d1", "#ff9bb5", "#fff0f4"]},
            {"name": "Imperial", "bg": ["#2e0406", "#5e0a10", "#3d0609"], "deep": "#1e0204", "glow": "#ffb85c",
             "title": "#ffe2a6", "shine": _GOLD_SHINE, "ink": "#fff0e4", "accent": "#f6d08c", "frame": "#e9c27a",
             "branch": "#1a0a06", "bloom": ["#ffb3c6", "#ff8fab", "#ffe6ee"]},
            {"name": "Gold", "bg": ["#fffaf0", "#fbe9c4", "#f4d792"], "deep": "#d9a94e", "glow": "#ffffff",
             "title": "#a3121c", "ink": "#4a1a0a", "accent": "#b3121c", "frame": "#c9962f",
             "branch": "#5a3424", "bloom": ["#ff8fab", "#ffc2d1", "#e34b6f"]},
            {"name": "Jade", "bg": ["#032a22", "#0a5645", "#063b30"], "deep": "#021a15", "glow": "#ffd27a",
             "title": "#ffe2a6", "shine": _GOLD_SHINE, "ink": "#effff8", "accent": "#f6d08c", "frame": "#e9c27a",
             "branch": "#2a1a10", "bloom": ["#ffc2d1", "#ff9bb5", "#fff0f4"]},
        ],
        "bg": [
            {"t": "grad"},
            {"t": "glow", "x": 540, "y": 650, "r": 600, "c": "@glow", "a": .28},
            {"t": "bokeh", "c": ["@accent", "#ffffff"], "y0": 0, "n": 26, "k": 1},
            {"t": "blossom", "from": "tr", "y": 40, "len": 240, "c": "@branch", "f": "@bloom"},
            {"t": "shadow", "x": 540, "y": 1300, "rx": 300, "ry": 26, "c": "#00000030"},
            {"t": "art", "items": [["mandarin", 450, 1190, 190, -.2], ["mandarin", 640, 1195, 190, .25], ["mandarin", 380, 1250, 210, -.1],
                                   ["mandarin", 540, 1255, 230, 0], ["mandarin", 705, 1250, 210, .15]]},
        ],
        "fx": [
            {"t": "sprites", "hang": .05, "pin": "x", "cord": "@frame",
             "items": [["cnlantern", 170, 360, 230, .4], ["cnlantern", 340, 230, 170, .4], ["cnlantern", 920, 420, 210, .4]]},
            {"t": "petals", "n": 14, "c": "@bloom", "v": 28},
            {"t": "sparkles", "n": 16, "box": [120, 80, 960, 1150], "c": "@accent"},
        ],
        "text": {"title": {"f": "marcellus", "s": 108, "y": 640, "w": 760, "shine": True},
                 "body": {"f": "cormorant", "s": 44, "w": 660, "h": 250, "y": 730}, "from": {"y": 1060}},
    },
    # ------------------------------------------------------------------ special: Valentine's Day (and our anniversary)
    "valentine": {
        "name": "Hearts and roses", "special": True, "calm": False,
        "art": ["heart", "heart2", "f1", "f3", "leaf"],
        "themes": [
            {"name": "Rose", "bg": ["#fff3f5", "#ffdbe2", "#ffc5d0"], "deep": "#f09aac", "glow": "#ffffff",
             "title": "#b0102e", "ink": "#4a1020", "accent": "#c8234a", "frame": "#e58aa0", "petal": ["#e0223c", "#ff7aa2", "#ffd0da"]},
            {"name": "Blush", "bg": ["#fffafa", "#fde8ec", "#f8d3da"], "deep": "#e7b0bc", "glow": "#ffffff",
             "title": "#9d2748", "ink": "#4a2230", "accent": "#b0405f", "frame": "#d98a9b", "petal": ["#ff7aa2", "#ffb3c6", "#fff1f4"]},
            {"name": "Wine", "bg": ["#2e0410", "#5e0b22", "#420717"], "deep": "#1e020a", "glow": "#ff9db0",
             "title": "#ffd6dc", "ink": "#fff0f3", "accent": "#ffb3c1", "frame": "#ff9db0", "petal": ["#e0223c", "#ff7aa2", "#ffd0da"]},
            {"name": "Pearl", "bg": ["#fffdf9", "#f8f0e6", "#efe2d2"], "deep": "#d8c2a8", "glow": "#ffffff",
             "title": "#a3122f", "ink": "#3d2420", "accent": "#b3304f", "frame": "#c9a27a", "petal": ["#e0223c", "#ffb3c6", "#fff4e6"]},
        ],
        "bg": [
            {"t": "grad"},
            {"t": "glow", "x": 540, "y": 360, "r": 520, "c": "@glow", "a": .6},
            {"t": "art", "pin": "xy", "items": [["leaf", 90, 1180, 210, -2.3], ["leaf", 990, 1180, 210, 2.3], ["leaf", 260, 1300, 170, -1.7],
                                                ["leaf", 820, 1300, 170, 1.7], ["f3", 130, 1250, 280, .2], ["f1", 330, 1320, 210, -.3],
                                                ["f3", 950, 1250, 280, -.4], ["f1", 750, 1320, 210, .3]]},
        ],
        "fx": [
            {"t": "float", "items": ["heart", "heart2"], "n": 12, "size": [42, 86], "v": 42},
            {"t": "sprites", "bob": [12, .9], "items": [["heart", 540, 330, 360]]},
            {"t": "petals", "n": 12, "c": "@petal", "v": 30},
        ],
        "text": {"title": {"f": "vibes", "s": 128, "y": 660, "w": 780},
                 "body": {"f": "cormorant", "s": 44, "w": 680, "h": 250, "y": 750}, "from": {"y": 1070}},
    },
    # ------------------------------------------------------------------ special: Hari Raya (Aidilfitri and Aidiladha)
    "raya": {
        "name": "Pelita and ketupat", "special": True, "calm": False,
        "art": ["moon", "star", "lantern", "ketupat"],
        "themes": [
            {"name": "Emerald", "bg": ["#021a14", "#064535", "#0a6650", "#05392b"], "deep": "#02140f", "glow": "#ffe0a0",
             "title": "#ffe2a6", "shine": _GOLD_SHINE, "ink": "#effff8", "accent": "#f6d08c", "frame": "#e2b866"},
            {"name": "Midnight", "bg": ["#050b20", "#0f1d48", "#1a2d66", "#0c173a"], "deep": "#040816", "glow": "#ffe0a0",
             "title": "#ffe2a6", "shine": _GOLD_SHINE, "ink": "#f1f5ff", "accent": "#f6d08c", "frame": "#e2b866"},
            {"name": "Royal", "bg": ["#140822", "#2f1350", "#4a1f73", "#24103e"], "deep": "#0d0518", "glow": "#ffd9a0",
             "title": "#ffe2a6", "shine": _GOLD_SHINE, "ink": "#fbf4ff", "accent": "#f6d08c", "frame": "#e2b866"},
            {"name": "Ivory", "bg": ["#fffdf6", "#f6efdc", "#ece0c0"], "deep": "#d4bf8a", "glow": "#ffffff",
             "title": "#0a5a45", "ink": "#1f3a30", "accent": "#8a6a1c", "frame": "#b8913a"},
        ],
        "bg": [
            {"t": "grad"},
            {"t": "lattice", "c": "@frame", "a": .07, "size": 130},
            {"t": "glow", "x": 820, "y": 250, "r": 380, "c": "@glow", "a": .25},
            {"t": "dots", "n": 80, "y1": 900, "c": "#ffffff", "a": .45},
            {"t": "art", "pin": "xy", "items": [["moon", 830, 240, 280, .35], ["star", 690, 170, 64, .2]]},
        ],
        "fx": [
            {"t": "sprites", "hang": .045, "pin": "x", "cord": "@frame",
             "items": [["lantern", 150, 430, 170, .43], ["ketupat", 300, 330, 120, .35], ["ketupat", 410, 250, 96, .35], ["lantern", 960, 560, 150, .43]]},
            {"t": "twinkle", "n": 60, "y1": 950, "c": "#fff6dc"},
            {"t": "sparkles", "n": 14, "box": [100, 100, 980, 1250], "c": "@accent"},
        ],
        "text": {"title": {"f": "vibes", "s": 124, "y": 720, "w": 800, "shadow": True, "shine": True},
                 "body": {"f": "cormorant", "s": 44, "w": 680, "h": 250, "y": 810}, "from": {"y": 1130}},
    },
    # ------------------------------------------------------------------ special: Ramadan, Maal Hijrah, Jumma (no ketupat)
    "mosque": {
        "name": "Mosque and lanterns", "special": True, "calm": True,
        "art": ["moon", "star", "lantern"],
        "themes": [
            {"name": "Teal", "bg": ["#021a20", "#06393f", "#0f6660", "#0a4247"], "deep": "#011216", "glow": "#ffd991",
             "title": "#ffe2a6", "shine": _GOLD_SHINE, "ink": "#fdf3df", "accent": "#f6d08c", "frame": "#e9c27a",
             "mosque": "#021a20", "light": "#ffad3d"},
            {"name": "Indigo", "bg": ["#0b0a2a", "#1d1a52", "#45358a", "#1a1747"], "deep": "#07061c", "glow": "#ffd991",
             "title": "#ffe2a6", "shine": _GOLD_SHINE, "ink": "#f6f2ff", "accent": "#f6d08c", "frame": "#e9c27a",
             "mosque": "#0b0a2a", "light": "#ffad3d"},
            {"name": "Amber", "bg": ["#160b06", "#3c1c0d", "#7c3f1b", "#2c1409"], "deep": "#0e0603", "glow": "#ffd991",
             "title": "#ffe2a6", "shine": _GOLD_SHINE, "ink": "#fff3e2", "accent": "#f6d08c", "frame": "#e9c27a",
             "mosque": "#160b06", "light": "#ffad3d"},
            {"name": "Ivory", "bg": ["#fffdf6", "#f6efdc", "#ece0c0"], "deep": "#d4bf8a", "glow": "#ffffff",
             "title": "#0a5a45", "ink": "#1f3a30", "accent": "#8a6a1c", "frame": "#b8913a",
             "mosque": "#0d5a48", "light": "#ffb347"},
        ],
        "bg": [
            {"t": "grad"},
            {"t": "lattice", "c": "@frame", "a": .07, "size": 135},
            {"t": "glow", "x": 540, "y": 360, "r": 560, "c": "@glow", "a": .26},
            {"t": "mosque", "c": "@mosque", "lit": "#ffc86a"},
            {"t": "frame", "c": "@frame"},
        ],
        "fx": [
            {"t": "twinkle", "n": 70, "y1": 1000, "c": "#fff3d0"},
            {"t": "sprites", "bob": [10, .7], "items": [["moon", 528, 330, 390, .32], ["star", 620, 300, 102, 0]]},
            {"t": "sprites", "hang": .045, "cord": "@frame", "light": "@light",
             "items": [["lantern", 118, 451, 178, .45], ["lantern", 286, 220, 128, .45], ["lantern", 806, 240, 132, .45], ["lantern", 962, 486, 184, .45]]},
        ],
        "text": {"title": {"f": "marcellus", "s": 122, "y": 706, "w": 860, "shadow": True, "shine": True},
                 "body": {"f": "cormorant", "s": 42, "w": 700, "h": 200, "y": 750}, "from": {"y": 985}},
    },
    "crescent": {
        "name": "Crescent and lanterns", "special": True, "calm": True,
        "art": ["moon", "star", "lantern"],
        "themes": [
            {"name": "Emerald", "bg": ["#021a14", "#064535", "#0a6650", "#05392b"], "deep": "#02140f", "glow": "#ffe0a0",
             "title": "#ffe2a6", "shine": _GOLD_SHINE, "ink": "#effff8", "accent": "#f6d08c", "frame": "#e2b866"},
            {"name": "Midnight", "bg": ["#050b20", "#0f1d48", "#1a2d66", "#0c173a"], "deep": "#040816", "glow": "#ffe0a0",
             "title": "#ffe2a6", "shine": _GOLD_SHINE, "ink": "#f1f5ff", "accent": "#f6d08c", "frame": "#e2b866"},
            {"name": "Royal", "bg": ["#140822", "#2f1350", "#4a1f73", "#24103e"], "deep": "#0d0518", "glow": "#ffd9a0",
             "title": "#ffe2a6", "shine": _GOLD_SHINE, "ink": "#fbf4ff", "accent": "#f6d08c", "frame": "#e2b866"},
            {"name": "Ivory", "bg": ["#fffdf6", "#f6efdc", "#ece0c0"], "deep": "#d4bf8a", "glow": "#ffffff",
             "title": "#0a5a45", "ink": "#1f3a30", "accent": "#8a6a1c", "frame": "#b8913a"},
        ],
        "bg": [
            {"t": "grad"},
            {"t": "lattice", "c": "@frame", "a": .07, "size": 130},
            {"t": "glow", "x": 540, "y": 280, "r": 420, "c": "@glow", "a": .25},
            {"t": "dots", "n": 80, "y1": 900, "c": "#ffffff", "a": .45},
            {"t": "art", "items": [["moon", 540, 270, 300, .35], ["star", 640, 210, 70, .2]]},
        ],
        "fx": [
            {"t": "sprites", "hang": .035, "pin": "x", "cord": "@frame",
             "items": [["lantern", 160, 470, 170, .43], ["lantern", 300, 330, 120, .43], ["lantern", 920, 470, 170, .43], ["lantern", 780, 330, 120, .43]]},
            {"t": "twinkle", "n": 60, "y1": 950, "c": "#fff6dc"},
        ],
        "text": {"title": {"f": "vibes", "s": 124, "y": 700, "w": 800, "shadow": True, "shine": True},
                 "body": {"f": "cormorant", "s": 44, "w": 680, "h": 260, "y": 790}, "from": {"y": 1120}},
    },
    # ------------------------------------------------------------------ special: graduation
    "graduation": {
        "name": "Cap and diploma", "special": True, "calm": False,
        "art": ["gradcap", "scroll"],
        "themes": [
            {"name": "Navy", "bg": ["#081231", "#13245a", "#0c1a44"], "deep": "#050b20", "glow": "#ffd99a",
             "title": "#ffe2a6", "shine": _GOLD_SHINE, "ink": "#f1f5ff", "accent": "#f6d08c", "frame": "#e2b866"},
            {"name": "Maroon", "bg": ["#2a050d", "#5a0d1d", "#3d0814"], "deep": "#1c0308", "glow": "#ffd99a",
             "title": "#ffe2a6", "shine": _GOLD_SHINE, "ink": "#fff1f2", "accent": "#f6d08c", "frame": "#e2b866"},
            {"name": "Forest", "bg": ["#04201a", "#0b3f31", "#072c23"], "deep": "#021510", "glow": "#ffd99a",
             "title": "#ffe2a6", "shine": _GOLD_SHINE, "ink": "#effff8", "accent": "#f6d08c", "frame": "#e2b866"},
            {"name": "Ivory", "bg": ["#fffdf7", "#f7f0e1", "#efe4cc"], "deep": "#dcc9a0", "glow": "#ffffff",
             "title": "#13245a", "ink": "#2a2a3a", "accent": "#9a6a1c", "frame": "#b98a3a"},
        ],
        "bg": [
            {"t": "grad"},
            {"t": "rays", "x": 540, "y": 1180, "n": 32, "c": "#ffffff08"},
            {"t": "glow", "x": 540, "y": 700, "r": 600, "c": "@glow", "a": .2},
            {"t": "bokeh", "c": ["@accent", "#ffffff"], "y0": 0, "n": 24, "k": .9},
            {"t": "frame", "c": "@frame"},
        ],
        "fx": [
            {"t": "confetti", "n": 34, "c": ["@accent", "#ffffff", "@frame", "#c9d4ff"], "y0": 60, "y1": 1300, "v": 38},
            {"t": "sprites", "bob": [22, .8],
             "items": [["gradcap", 230, 260, 330, -.35], ["gradcap", 545, 160, 260, .08], ["gradcap", 850, 240, 360, .3]]},
            {"t": "sprites", "items": [["scroll", 540, 1165, 600, -.05]]},
        ],
        "text": {"title": {"f": "marcellus", "s": 96, "y": 560, "w": 820, "shine": True},
                 "body": {"f": "cormorant", "s": 44, "w": 700, "h": 270, "y": 650}, "from": {"y": 1010}},
    },
    # ------------------------------------------------------------------ special: wedding, engagement, anniversary
    "wedding": {
        "name": "Rings and flowers", "special": True, "calm": True,
        "art": ["rings", "f1", "f2", "f3", "leaf"],
        "themes": [
            {"name": "Ivory", "bg": ["#fffdf8", "#f8f1e4", "#f0e4cf"], "deep": "#d8c3a0", "glow": "#ffffff",
             "title": "#8a5a12", "ink": "#3d2a1e", "accent": "#a26a14", "frame": "#c9a27a", "petal": ["#f7c6c4", "#fff4e6", "#ec969f"]},
            {"name": "Blush", "bg": ["#fff6f4", "#fde7e6", "#f9d4d6"], "deep": "#e9aeb4", "glow": "#ffffff",
             "title": "#9d2748", "ink": "#4a2230", "accent": "#b0405f", "frame": "#d98a9b", "petal": ["#f7c6c4", "#ec969f", "#fff1ea"]},
            {"name": "Sage", "bg": ["#f6f8f1", "#e6eddc", "#d3e0c6"], "deep": "#a9bf96", "glow": "#ffffff",
             "title": "#3f5f3a", "ink": "#27361f", "accent": "#7a6a2a", "frame": "#8fae7e", "petal": ["#f7c6c4", "#fff4e6", "#ec969f"]},
            {"name": "Midnight", "bg": ["#0b1024", "#18204a", "#0d1330"], "deep": "#070a18", "glow": "#ffd99a",
             "title": "#ffe2a6", "shine": _GOLD_SHINE, "ink": "#f3f1ff", "accent": "#f0c97a", "frame": "#e2b866", "petal": ["#f7c6c4", "#fff4e6", "#ec969f"]},
        ],
        "bg": [
            {"t": "grad"},
            {"t": "glow", "x": 540, "y": 700, "r": 560, "c": "@glow", "a": .55},
            {"t": "shadow", "x": 540, "y": 1250, "rx": 190, "ry": 18, "c": "#00000022"},
        ],
        "fx": [
            {"t": "sprites", "rock": .05, "items": [["f1", 115, 366, 205, -0.48], ["f2", 174, 236, 170, -0.36], ["f3", 272, 131, 205, -0.24], ["f2", 399, 63, 170, -0.12], ["f1", 540, 40, 205, 0.0], ["f3", 681, 63, 170, 0.12], ["f2", 808, 131, 205, 0.24], ["f1", 906, 236, 170, 0.36], ["f3", 965, 366, 205, 0.48]]},
            {"t": "petals", "n": 14, "c": "@petal", "v": 26},
            {"t": "sparkles", "n": 10, "box": [360, 1020, 720, 1240], "c": "@accent"},
            {"t": "sprites", "items": [["rings", 540, 1135, 430]]},
        ],
        "text": {"title": {"f": "vibes", "s": 124, "y": 590, "w": 720},
                 "body": {"f": "cormorant", "s": 44, "w": 640, "h": 250, "y": 680}, "from": {"y": 990}},
    },
    # ------------------------------------------------------------------ special: Deepavali
    "deepavali": {
        "name": "Diyas and rangoli", "special": True, "calm": False,
        "art": ["diya", "marigold"],
        "themes": [
            {"name": "Indigo night", "bg": ["#120a2e", "#2a1660", "#3d1f7a", "#1c0f45"], "deep": "#0c0620", "glow": "#ffb347",
             "title": "#ffe2a6", "shine": _GOLD_SHINE, "ink": "#fff3e0", "accent": "#f6d08c", "frame": "#e9c27a",
             "rangoli": ["#ff6f3c", "#ffd23f", "#e83f8f", "#3bc1a8", "#ffffff"]},
            {"name": "Maroon", "bg": ["#2a0508", "#5c0c16", "#7a1620", "#3d070d"], "deep": "#1c0305", "glow": "#ffb347",
             "title": "#ffe2a6", "shine": _GOLD_SHINE, "ink": "#fff1e6", "accent": "#f6d08c", "frame": "#e9c27a",
             "rangoli": ["#ffb300", "#ff5e3a", "#ffe082", "#2bb3a3", "#ffffff"]},
            {"name": "Peacock", "bg": ["#031f26", "#07404d", "#0b5a66", "#052c36"], "deep": "#02161b", "glow": "#ffb347",
             "title": "#ffe2a6", "shine": _GOLD_SHINE, "ink": "#effcff", "accent": "#f6d08c", "frame": "#e9c27a",
             "rangoli": ["#ff6f3c", "#ffd23f", "#8e44ad", "#e83f8f", "#ffffff"]},
            {"name": "Marigold", "bg": ["#fff8ea", "#ffe9c2", "#ffd98f"], "deep": "#e8a94a", "glow": "#ffffff",
             "title": "#a3261c", "ink": "#4a2210", "accent": "#b5451c", "frame": "#d08a2a",
             "rangoli": ["#e83f3f", "#ff9f1c", "#8e44ad", "#1f9e89", "#ffffff"]},
        ],
        "bg": [
            {"t": "grad"},
            {"t": "glow", "x": 540, "y": 1160, "r": 560, "c": "@glow", "a": .35},
            {"t": "bokeh", "c": ["#ffc56e", "#ff8f6b", "#ffe3ae"], "y0": 0, "n": 24, "k": .9},
            {"t": "rangoli", "x": 540, "y": 1215, "r": 330, "rings": 4, "squash": .36, "c": "@rangoli"},
        ],
        "fx": [
            {"t": "sprites", "hang": .04, "pin": "x", "cord": "@frame", "items": [["marigold", 70, 300, 135, .5], ["marigold", 185, 230, 120, .5], ["marigold", 300, 180, 111, .5], ["marigold", 420, 140, 105, .5], ["marigold", 660, 140, 105, .5], ["marigold", 780, 180, 111, .5], ["marigold", 895, 230, 120, .5], ["marigold", 1010, 300, 135, .5]]},
            {"t": "sprites", "items": [["diya", 280, 1170, 270], ["diya", 410, 1225, 285], ["diya", 540, 1250, 300], ["diya", 670, 1225, 285], ["diya", 800, 1170, 270]]},
            {"t": "flames", "at": [[280, 1155], [410, 1209], [540, 1234], [670, 1209], [800, 1155]], "c": "#ffb347"},
            {"t": "sparkles", "n": 14, "box": [100, 300, 980, 1100], "c": "@accent"},
        ],
        "text": {"title": {"f": "vibes", "s": 128, "y": 600, "w": 800, "shadow": True, "shine": True},
                 "body": {"f": "cormorant", "s": 44, "w": 680, "h": 250, "y": 690}, "from": {"y": 1010}},
    },
    # ------------------------------------------------------------------ special: Christmas
    "christmas": {
        "name": "Tree and snow", "special": True, "calm": False,
        "art": ["tree", "bauble", "bauble2", "gift", "gift2"],
        "themes": [
            {"name": "Winter night", "bg": ["#061226", "#0f2548", "#1b3a66", "#0c1d3a"], "deep": "#050e1e", "glow": "#ffe8b0",
             "title": "#ffffff", "ink": "#eef4ff", "accent": "#ffd27e", "frame": "#ffd27e", "snow": "#ffffff", "ground": "#e9f1fb"},
            {"name": "Holly red", "bg": ["#5a0a12", "#8e1420", "#a81c28", "#6e0d18"], "deep": "#3d060c", "glow": "#ffe8b0",
             "title": "#ffffff", "ink": "#fff4f0", "accent": "#ffd27e", "frame": "#ffd27e", "snow": "#ffffff", "ground": "#f7f2ea"},
            {"name": "Pine", "bg": ["#04231a", "#0a3d2e", "#125242", "#072e22"], "deep": "#021a13", "glow": "#ffe8b0",
             "title": "#ffffff", "ink": "#effff8", "accent": "#ffd27e", "frame": "#ffd27e", "snow": "#ffffff", "ground": "#eef6f2"},
            {"name": "Snow", "bg": ["#f4f8fc", "#e3edf7", "#cfdff0"], "deep": "#cfdff0", "glow": "#ffffff",
             "title": "#a3122f", "ink": "#1f2a3d", "accent": "#1f6b3a", "frame": "#c9a24a", "snow": "#9fb8d6", "ground": "#ffffff"},
        ],
        "bg": [
            {"t": "grad"},
            {"t": "glow", "x": 540, "y": 1000, "r": 520, "c": "@glow", "a": .25},
            {"t": "dots", "n": 90, "y1": 900, "c": "#ffffff", "a": .5},
            {"t": "hills", "c": "@ground"},
            {"t": "art", "items": [["tree", 540, 1045, 430], ["gift", 330, 1250, 210, -.08], ["gift2", 760, 1255, 190, .06]]},
        ],
        "fx": [
            {"t": "sprites", "hang": .05, "pin": "x", "cord": "@frame",
             "items": [["bauble", 150, 300, 120, .4], ["bauble2", 300, 190, 88, .4], ["bauble2", 790, 200, 92, .4], ["bauble", 940, 320, 125, .4]]},
            {"t": "snow", "n": 70, "c": "@snow", "v": 46},
            {"t": "sparkles", "n": 12, "box": [400, 800, 680, 1250], "c": "@accent"},
        ],
        "text": {"title": {"f": "vibes", "s": 124, "y": 450, "w": 800, "shadow": True},
                 "body": {"f": "cormorant", "s": 42, "w": 680, "h": 160, "y": 530}, "from": {"y": 725}},
    },
    # ------------------------------------------------------------------ special: new baby, baby shower
    "baby": {
        "name": "Teddy and clouds", "special": True, "calm": True,
        "art": ["teddy", "star", "heart2"],
        "themes": [
            {"name": "Sky", "bg": ["#f1f8ff", "#dcebff", "#c4ddfb"], "deep": "#9ec3ee", "glow": "#ffffff",
             "title": "#2f5fa8", "ink": "#1f3350", "accent": "#4a7bc0", "frame": "#9ec3ee", "bubble": "#7fb0f0"},
            {"name": "Blush", "bg": ["#fff5f8", "#ffe3ec", "#ffd0de"], "deep": "#f4a8c0", "glow": "#ffffff",
             "title": "#c0406a", "ink": "#4a2030", "accent": "#d0507a", "frame": "#f4a8c0", "bubble": "#ff9ab8"},
            {"name": "Mint", "bg": ["#f2fbf7", "#dcf4ea", "#c2ead9"], "deep": "#8fd2b8", "glow": "#ffffff",
             "title": "#1f7a5c", "ink": "#183d30", "accent": "#2a8f6c", "frame": "#8fd2b8", "bubble": "#6fcfa8"},
            {"name": "Lemon", "bg": ["#fffdf0", "#fff5cc", "#ffeaa3"], "deep": "#f0cf6a", "glow": "#ffffff",
             "title": "#b06a00", "ink": "#4a3410", "accent": "#c07a10", "frame": "#f0cf6a", "bubble": "#f0c040"},
        ],
        "bg": [
            {"t": "grad"},
            {"t": "glow", "x": 540, "y": 700, "r": 560, "c": "@glow", "a": .7},
            {"t": "clouds", "y": 1120, "c": "#ffffff", "a": .85},
            {"t": "art", "items": [["teddy", 540, 1105, 450]]},
        ],
        "fx": [
            {"t": "sprites", "hang": .06, "pin": "x", "cord": "@frame",
             "items": [["star", 150, 330, 120, .3], ["heart2", 290, 235, 105, .3], ["star", 420, 165, 95, .3],
                       ["star", 660, 165, 95, .3], ["heart2", 790, 235, 105, .3], ["star", 930, 330, 120, .3]]},
            {"t": "bubbles", "n": 12, "c": "@bubble", "v": 30},
        ],
        "text": {"title": {"f": "pacifico", "s": 92, "y": 530, "w": 820},
                 "body": {"f": "nunito", "s": 38, "w": 640, "h": 210, "y": 620}, "from": {"y": 865}},
    },
    # ------------------------------------------------------------------ special: Mother's Day, Grandparents' Day, Women's Day
    "bouquet": {
        "name": "Bouquet", "special": True, "calm": True,
        "art": ["wrap", "f1", "f2", "f3", "leaf", "heart2"],
        "themes": [
            {"name": "Blush", "bg": ["#fff6f4", "#fde7e6", "#f9d4d6"], "deep": "#e9aeb4", "glow": "#ffffff",
             "title": "#9d2748", "ink": "#4a2230", "accent": "#b0405f", "frame": "#d98a9b", "petal": ["#f7c6c4", "#ec969f", "#fff1ea"]},
            {"name": "Lilac", "bg": ["#f8f4fd", "#ece3f8", "#dccdf1"], "deep": "#b7a0d8", "glow": "#ffffff",
             "title": "#5b3a8c", "ink": "#2f2145", "accent": "#7650a8", "frame": "#a98bd0", "petal": ["#f3b0b2", "#fff4e6", "#d9c4f0"]},
            {"name": "Peach", "bg": ["#fff8f2", "#ffe8d8", "#ffd6bd"], "deep": "#f0b48c", "glow": "#ffffff",
             "title": "#b04a2a", "ink": "#4a2818", "accent": "#c05a34", "frame": "#e8a27a", "petal": ["#f7c6c4", "#ffd6bd", "#fff4e6"]},
            {"name": "Cream", "bg": ["#fffdf8", "#f8f1e4", "#f0e4cf"], "deep": "#d8c3a0", "glow": "#ffffff",
             "title": "#8a3a2c", "ink": "#3d2a1e", "accent": "#a2573f", "frame": "#c9a27a", "petal": ["#f7c6c4", "#b3304f", "#fff4e6"]},
        ],
        "bg": [
            {"t": "grad"},
            {"t": "glow", "x": 540, "y": 650, "r": 560, "c": "@glow", "a": .7},
            {"t": "art", "pin": "xy", "items": [["leaf", 60, 130, 170, -1.2, .8], ["leaf", 1020, 130, 170, 1.2, .8], ["f2", 40, 40, 170, 0, .9],
                                                ["f1", 150, 20, 130, .3, .9], ["f2", 1040, 40, 170, 0, .9], ["f1", 930, 20, 130, -.3, .9]]},
        ],
        "fx": [
            {"t": "float", "items": ["heart2"], "n": 8, "size": [34, 64], "v": 34},
            {"t": "sprites", "rock": .05,
             "items": [["leaf", 390, 1000, 170, -.7], ["leaf", 690, 1000, 170, .7], ["leaf", 540, 930, 150, 0],
                       ["f1", 450, 1010, 200, -.2], ["f3", 630, 1005, 190, .3], ["f2", 540, 950, 190, 0], ["f2", 380, 1070, 150, -.4],
                       ["f1", 700, 1075, 160, .4], ["f3", 540, 1060, 170, .1]]},
            {"t": "sprites", "items": [["wrap", 540, 1230, 340]]},
            {"t": "petals", "n": 10, "c": "@petal", "v": 24},
        ],
        "text": {"title": {"f": "vibes", "s": 124, "y": 440, "w": 800},
                 "body": {"f": "cormorant", "s": 44, "w": 680, "h": 220, "y": 530}, "from": {"y": 790}},
    },
    # ------------------------------------------------------------------ special: Father's Day, Men's Day, Boss's Day
    "tie": {
        "name": "Tie and trophy", "special": True, "calm": False,
        "art": ["tie", "trophy"],
        "themes": [
            {"name": "Navy", "bg": ["#081231", "#13245a", "#0c1a44"], "deep": "#050b20", "glow": "#ffd99a",
             "title": "#ffe2a6", "shine": _GOLD_SHINE, "ink": "#f1f5ff", "accent": "#f6d08c", "frame": "#e2b866"},
            {"name": "Charcoal", "bg": ["#15171c", "#262a33", "#1c1f26"], "deep": "#0c0d10", "glow": "#ffd99a",
             "title": "#ffe2a6", "shine": _GOLD_SHINE, "ink": "#f1f2f5", "accent": "#f6d08c", "frame": "#e2b866"},
            {"name": "Forest", "bg": ["#04201a", "#0b3f31", "#072c23"], "deep": "#021510", "glow": "#ffd99a",
             "title": "#ffe2a6", "shine": _GOLD_SHINE, "ink": "#effff8", "accent": "#f6d08c", "frame": "#e2b866"},
            {"name": "Sand", "bg": ["#fbf8f2", "#f0e7d6", "#e4d6bb"], "deep": "#c9b48e", "glow": "#ffffff",
             "title": "#1f3a7a", "ink": "#2a2a33", "accent": "#8a6a1c", "frame": "#b3965e"},
        ],
        "bg": [
            {"t": "grad"},
            {"t": "rays", "x": 540, "y": 1150, "n": 30, "c": "#ffffff07"},
            {"t": "glow", "x": 540, "y": 1100, "r": 520, "c": "@glow", "a": .25},
            {"t": "frame", "c": "@frame"},
            {"t": "shadow", "x": 540, "y": 1290, "rx": 200, "ry": 20, "c": "#00000033"},
        ],
        "fx": [
            {"t": "sprites", "hang": .06, "pin": "x", "cord": "@frame", "items": [["tie", 150, 330, 130, .45], ["tie", 930, 290, 110, .45]]},
            {"t": "sparkles", "n": 14, "box": [300, 880, 780, 1300], "c": "@accent"},
            {"t": "sprites", "items": [["trophy", 540, 1120, 400]]},
        ],
        "text": {"title": {"f": "marcellus", "s": 100, "y": 560, "w": 700, "shine": True},
                 "body": {"f": "cormorant", "s": 44, "w": 620, "h": 230, "y": 650}, "from": {"y": 920}},
    },
    # ------------------------------------------------------------------ special: get well, thinking of you (calm)
    "tea": {
        "name": "Tea and tulips", "special": True, "calm": True,
        "art": ["cup", "vase"],
        "themes": [
            {"name": "Cream", "bg": ["#fffaf0", "#fbf1de", "#f6e8cc"], "deep": "#e2cfa6", "glow": "#fff6dc",
             "title": "#7a4a1e", "ink": "#3b2a18", "accent": "#9a6a3a", "frame": "#c8a676", "w1": "#f3c98b", "w2": "#c9d8a8", "steam": "#9a8a78"},
            {"name": "Mint", "bg": ["#f4fbf8", "#e2f3ec", "#cfeadf"], "deep": "#9fcfbb", "glow": "#ffffff",
             "title": "#2a6a52", "ink": "#1f3a30", "accent": "#3a7a62", "frame": "#8fc2ac", "w1": "#b8e0cf", "w2": "#e9d9a8", "steam": "#7a9a8c"},
            {"name": "Rose", "bg": ["#fff7f6", "#fbe9e7", "#f6d9d6"], "deep": "#e3b6b2", "glow": "#fff0ee",
             "title": "#8e3448", "ink": "#43222a", "accent": "#a64c5f", "frame": "#d49aa4", "w1": "#f2b5b9", "w2": "#e9c9a8", "steam": "#a08a8e"},
            {"name": "Mist", "bg": ["#f7fafc", "#e8f0f5", "#d8e5ee"], "deep": "#a9bfce", "glow": "#ffffff",
             "title": "#2f4f6a", "ink": "#1f2f3d", "accent": "#4a6d8a", "frame": "#8fabc0", "w1": "#b6cfe2", "w2": "#c7dccd", "steam": "#8a9aa8"},
        ],
        "bg": [
            {"t": "grad"},
            {"t": "wash", "pin": "xy", "at": [[180, 220, 340, "@w1", .45], [930, 260, 300, "@w2", .4], [540, 675, 420, "@glow", .6]]},
            {"t": "grain", "n": 2200, "c": "@deep", "a": .2},
            {"t": "shadow", "x": 410, "y": 1288, "rx": 280, "ry": 22, "c": "#00000018"},
            {"t": "art", "items": [["vase", 810, 1050, 380], ["cup", 400, 1160, 520]]},
        ],
        "fx": [
            {"t": "steam", "at": [[395, 1090]], "c": "@steam", "a": .38, "w": 12},
            {"t": "light", "n": 3, "c": "@glow", "a": .3},
            {"t": "specks", "n": 20, "c": "@frame", "v": 12},
        ],
        "text": {"title": {"f": "parisienne", "s": 112, "y": 400, "w": 800},
                 "body": {"f": "cormorant", "s": 44, "w": 680, "h": 220, "y": 490}, "from": {"y": 745}},
    },
    # ------------------------------------------------------------------ special: Pongal
    "pongal": {
        "name": "Pongal pot", "special": True, "calm": False,
        "art": ["pongalpot", "sugarcane", "marigold"],
        "themes": [
            {"name": "Sunrise", "bg": ["#fff3d6", "#ffd98a", "#ffb255", "#f08a3a"], "deep": "#b8532a", "glow": "#fff6cf",
             "title": "#8a1f0c", "ink": "#3d1a0a", "accent": "#a8360f", "frame": "#c06a1e", "chalk": "#ffffff"},
            {"name": "Turmeric", "bg": ["#fffbe6", "#ffeeaa", "#ffdd66"], "deep": "#d9a520", "glow": "#ffffff",
             "title": "#8a3a00", "ink": "#3d2a05", "accent": "#a0500a", "frame": "#c08a1e", "chalk": "#ffffff"},
            {"name": "Banana leaf", "bg": ["#0a3a1c", "#14592c", "#1d7038", "#0f4422"], "deep": "#062612", "glow": "#ffd27a",
             "title": "#ffe2a6", "shine": _GOLD_SHINE, "ink": "#f4fff0", "accent": "#f6d08c", "frame": "#e9c27a", "chalk": "#ffffff"},
            {"name": "Maroon", "bg": ["#2a0508", "#5c0c16", "#7a1620", "#3d070d"], "deep": "#1c0305", "glow": "#ffb347",
             "title": "#ffe2a6", "shine": _GOLD_SHINE, "ink": "#fff1e6", "accent": "#f6d08c", "frame": "#e9c27a", "chalk": "#fff3e0"},
        ],
        "bg": [
            {"t": "grad"},
            {"t": "rays", "x": 540, "y": 900, "n": 36, "c": "#ffffff14"},
            {"t": "glow", "x": 540, "y": 900, "r": 520, "c": "@glow", "a": .55},
            {"t": "kolam", "x": 540, "y": 1270, "g": 52, "n": 5, "squash": .32, "c": "@chalk", "a": .85},
            {"t": "art", "items": [["sugarcane", 250, 1050, 190, -.22], ["sugarcane", 830, 1050, 190, .22], ["pongalpot", 540, 1135, 430]]},
        ],
        "fx": [
            {"t": "sprites", "hang": .04, "pin": "x", "cord": "@frame", "items": [["marigold", 70, 300, 130, .5], ["marigold", 185, 230, 120, .5], ["marigold", 300, 180, 110, .5], ["marigold", 780, 180, 110, .5], ["marigold", 895, 230, 120, .5], ["marigold", 1010, 300, 130, .5]]},
            {"t": "steam", "at": [[540, 955]], "c": "#ffffff", "a": .5, "w": 12},
            {"t": "sparkles", "n": 12, "box": [100, 300, 980, 900], "c": "@accent"},
        ],
        "text": {"title": {"f": "vibes", "s": 128, "y": 470, "w": 800, "shine": True},
                 "body": {"f": "cormorant", "s": 44, "w": 660, "h": 220, "y": 560}, "from": {"y": 810}},
    },
    # ------------------------------------------------------------------ special: Merdeka Day, Malaysia Day
    "merdeka": {
        "name": "Jalur Gemilang", "special": True, "calm": False,
        "art": ["flagmy"],
        "themes": [
            {"name": "Night", "bg": ["#040a24", "#0b1a4a", "#15296a", "#0a1640"], "deep": "#030718", "glow": "#ffcc66",
             "title": "#ffe2a6", "shine": _GOLD_SHINE, "ink": "#f1f5ff", "accent": "#ffcc00", "frame": "#ffcc00"},
            {"name": "Sky", "bg": ["#e8f3ff", "#cfe4ff", "#a9cdf7"], "deep": "#6f9fd8", "glow": "#ffffff",
             "title": "#010066", "ink": "#0f1f45", "accent": "#cc0001", "frame": "#010066"},
            {"name": "Crimson", "bg": ["#3a0206", "#6e0510", "#8c0a16", "#50030b"], "deep": "#240104", "glow": "#ffcc66",
             "title": "#ffe2a6", "shine": _GOLD_SHINE, "ink": "#fff1f0", "accent": "#ffcc00", "frame": "#ffcc00"},
            {"name": "Gold", "bg": ["#fffbea", "#fff0b8", "#ffe07a"], "deep": "#d9a520", "glow": "#ffffff",
             "title": "#010066", "ink": "#1f1f33", "accent": "#cc0001", "frame": "#010066"},
        ],
        "bg": [
            {"t": "grad"},
            {"t": "glow", "x": 540, "y": 560, "r": 600, "c": "@glow", "a": .2},
            {"t": "dots", "n": 80, "y1": 800, "c": "#ffffff", "a": .45},
            {"t": "city", "base": 1180},
            {"t": "bunting", "y": 0, "dip": 70, "n": 11, "c": ["#cc0001", "#ffffff", "#010066", "#ffcc00"], "line": "@frame"},
        ],
        "fx": [
            {"t": "fireworks", "p": 7.2, "b": [[220, 300, 170, "#ff4d4d", "#ffe0e0", 36, 0], [860, 260, 190, "#ffcc00", "#fff6d0", 40, 3.6],
                                              [540, 200, 120, "#ffffff", "#ffffff", 28, 1.2], [120, 620, 110, "#5a7dff", "#e0e8ff", 24, 4.8],
                                              [960, 600, 115, "#ff4d4d", "#ffe0e0", 24, 2.4]]},
            {"t": "sprites", "rock": .05, "pin": "x", "items": [["flagmy", 200, 1060, 400, -.06], ["flagmy", 880, 1080, 360, .05]]},
            {"t": "confetti", "n": 26, "c": ["#cc0001", "#ffffff", "#ffcc00", "#3a5bd9"], "y0": 90, "y1": 1300, "v": 36},
        ],
        "text": {"title": {"f": "marcellus", "s": 96, "y": 600, "w": 820, "shine": True},
                 "body": {"f": "cormorant", "s": 44, "w": 660, "h": 240, "y": 690}, "from": {"y": 980}},
    },
    # ------------------------------------------------------------------ special: Mid-Autumn Festival
    "midautumn": {
        "name": "Lanterns and mooncakes", "special": True, "calm": False,
        "art": ["fullmoon", "cnlantern", "lantern2", "mooncake"],
        "themes": [
            {"name": "Indigo", "bg": ["#070b24", "#121a4a", "#243070", "#1a2358"], "deep": "#060a1e", "glow": "#ffe9b0",
             "title": "#ffe2a6", "shine": _GOLD_SHINE, "ink": "#eef1ff", "accent": "#f6d08c", "frame": "#f6d08c", "cloud": "#7f8fd6"},
            {"name": "Plum", "bg": ["#12071f", "#2d1140", "#4d1d5e", "#3a1550"], "deep": "#0e0518", "glow": "#ffe0c0",
             "title": "#ffe2a6", "shine": _GOLD_SHINE, "ink": "#fbefff", "accent": "#f6c88c", "frame": "#f6c88c", "cloud": "#a675c2"},
            {"name": "Teal", "bg": ["#021417", "#07323a", "#0e5059", "#0a3a42"], "deep": "#021012", "glow": "#fff0c0",
             "title": "#ffe2a6", "shine": _GOLD_SHINE, "ink": "#e9fbf8", "accent": "#f6d08c", "frame": "#f6d08c", "cloud": "#5fb5b0"},
            {"name": "Dusk", "bg": ["#1a0b2e", "#3d1a5b", "#7a3a78", "#b45c7a"], "deep": "#140822", "glow": "#ffd9b0",
             "title": "#fff0e0", "ink": "#fff4f6", "accent": "#ffd3a0", "frame": "#ffd3a0", "cloud": "#d98aa0"},
        ],
        "bg": [
            {"t": "grad"},
            {"t": "glow", "x": 540, "y": 330, "r": 480, "c": "@glow", "a": .4},
            {"t": "dots", "n": 90, "y1": 1000, "c": "#ffffff", "a": .5},
            {"t": "clouds", "y": 470, "c": "@cloud", "a": .2},
            {"t": "art", "items": [["fullmoon", 540, 330, 400]]},
            {"t": "shadow", "x": 540, "y": 1290, "rx": 260, "ry": 22, "c": "#00000040"},
            {"t": "art", "items": [["mooncake", 420, 1240, 280, -.05], ["mooncake", 660, 1240, 280, .05], ["mooncake", 540, 1195, 280]]},
        ],
        "fx": [
            {"t": "sprites", "hang": .05, "pin": "x", "cord": "@frame",
             "items": [["cnlantern", 140, 400, 190, .4], ["lantern2", 285, 530, 135, .42], ["lantern2", 795, 530, 135, .42], ["cnlantern", 940, 400, 190, .4]]},
            {"t": "twinkle", "n": 70, "y1": 1000, "c": "#fff6dc"},
        ],
        "text": {"title": {"f": "vibes", "s": 118, "y": 760, "w": 760, "shadow": True, "shine": True},
                 "body": {"f": "cormorant", "s": 42, "w": 620, "h": 200, "y": 840}, "from": {"y": 1080}},
    },
    # ------------------------------------------------------------------ special: condolences, remembering (calm)
    "candles": {
        "name": "Candles and lilies", "special": True, "calm": True,
        "art": ["candle", "lily", "leaf"],
        "themes": [
            {"name": "Dusk", "bg": ["#141a2a", "#232b42", "#1a2134"], "deep": "#0c101a", "glow": "#ffd9a0",
             "title": "#f3ecdf", "ink": "#e8e6ef", "accent": "#d9c8a8", "frame": "#8a93ad"},
            {"name": "Slate", "bg": ["#1e2326", "#30373b", "#252b2e"], "deep": "#121517", "glow": "#ffd9a0",
             "title": "#f1efe9", "ink": "#e6e8e9", "accent": "#d2c6ae", "frame": "#8c979c"},
            {"name": "Ivory", "bg": ["#fbf9f4", "#f1ece2", "#e6dfd0"], "deep": "#c9bea8", "glow": "#fff3dc",
             "title": "#4a4238", "ink": "#3a352e", "accent": "#7a6a52", "frame": "#b0a48c"},
            {"name": "Sage", "bg": ["#f4f6f1", "#e3e9dc", "#d2dbc8"], "deep": "#a3b196", "glow": "#fff8e6",
             "title": "#3f4f3a", "ink": "#2c3628", "accent": "#5f6f52", "frame": "#93a386"},
        ],
        "bg": [
            {"t": "grad"},
            {"t": "glow", "x": 540, "y": 1000, "r": 520, "c": "@glow", "a": .32},
            {"t": "art", "pin": "xy", "items": [["leaf", 110, 1200, 200, -2.2, .85], ["leaf", 970, 1200, 200, 2.2, .85],
                                                ["lily", 150, 1250, 300, .3], ["lily", 930, 1250, 300, -.4], ["lily", 300, 1330, 220, -.2], ["lily", 780, 1330, 220, .2]]},
        ],
        "fx": [
            {"t": "sprites", "items": [["candle", 420, 1170, 150], ["candle", 540, 1140, 180], ["candle", 660, 1170, 150]]},
            {"t": "flames", "at": [[420, 1087], [540, 1041], [660, 1087]], "c": "#ffb347"},
            {"t": "light", "n": 2, "c": "@glow", "a": .2},
            {"t": "specks", "n": 16, "c": "@accent", "v": 10},
        ],
        "text": {"title": {"f": "parisienne", "s": 108, "y": 500, "w": 800},
                 "body": {"f": "cormorant", "s": 44, "w": 660, "h": 250, "y": 590}, "from": {"y": 880}},
    },
    # ------------------------------------------------------------------ special: congratulations, well done, exam results, promotion
    "rosette": {
        "name": "Gold rosette", "special": True, "calm": False,
        "art": ["rosette"],
        "themes": [
            {"name": "Royal blue", "bg": ["#0a1a4a", "#14307a", "#0e2260"], "deep": "#061030", "glow": "#ffd99a",
             "title": "#ffe2a6", "shine": _GOLD_SHINE, "ink": "#f1f5ff", "accent": "#f6d08c", "frame": "#e2b866"},
            {"name": "Emerald", "bg": ["#04211a", "#0b3d30", "#062a21"], "deep": "#021510", "glow": "#ffd99a",
             "title": "#ffe2a6", "shine": _GOLD_SHINE, "ink": "#effff8", "accent": "#f6d08c", "frame": "#e2b866"},
            {"name": "Burgundy", "bg": ["#2a0710", "#4d0f1f", "#350a16"], "deep": "#1c040a", "glow": "#ffd99a",
             "title": "#ffe2a6", "shine": _GOLD_SHINE, "ink": "#fff1f2", "accent": "#f0c97a", "frame": "#e2b866"},
            {"name": "Ivory", "bg": ["#fffdf7", "#f7f0e1", "#efe4cc"], "deep": "#dcc9a0", "glow": "#ffffff",
             "title": "#8a5a12", "shine": ["#9a6a1c", "#c99a45", "#7a4e0e", "#b8862f", "#8a5a12"], "ink": "#3a2c18", "accent": "#9a6a1c", "frame": "#b98a3a"},
        ],
        "bg": [
            {"t": "grad"},
            {"t": "rays", "x": 540, "y": 330, "n": 40, "c": "#ffffff0a"},
            {"t": "glow", "x": 540, "y": 330, "r": 460, "c": "@glow", "a": .35},
            {"t": "frame", "c": "@frame"},
        ],
        "fx": [
            {"t": "confetti", "n": 40, "c": ["@accent", "#ffffff", "@frame", "#ff8a8a"], "y0": 60, "y1": 1300, "v": 40},
            {"t": "sprites", "bob": [12, .9], "items": [["rosette", 540, 340, 360]]},
            {"t": "sparkles", "n": 16, "box": [160, 120, 920, 620], "c": "@accent"},
        ],
        "text": {"title": {"f": "marcellus", "s": 100, "y": 720, "w": 820, "shine": True},
                 "body": {"f": "cormorant", "s": 44, "w": 700, "h": 250, "y": 810}, "from": {"y": 1120}},
    },
    # ------------------------------------------------------------------ special: Wesak
    "vesak": {
        "name": "Lotus and lanterns", "special": True, "calm": False,
        "art": ["lotus", "waterlantern", "fullmoon"],
        "themes": [
            {"name": "Moonlit", "bg": ["#070d26", "#142052", "#24357a"], "deep": "#050a1c", "glow": "#ffe6b0",
             "title": "#ffe2a6", "shine": _GOLD_SHINE, "ink": "#eef2ff", "accent": "#f6d08c", "frame": "#f6d08c",
             "water": "#1b2a66", "water2": "#0a1238"},
            {"name": "Dawn", "bg": ["#fbe3ec", "#f6c7d8", "#e9a9c4", "#c98bb6"], "deep": "#8a5a8e", "glow": "#fff3dc",
             "title": "#6a2250", "ink": "#3d1a33", "accent": "#a0346e", "frame": "#a0346e",
             "water": "#b98ab8", "water2": "#6e4f86"},
            {"name": "Saffron", "bg": ["#fff1d6", "#ffd99a", "#ffbf5c"], "deep": "#c77a1a", "glow": "#ffffff",
             "title": "#7a2e05", "ink": "#3d1f05", "accent": "#a0460a", "frame": "#a0460a",
             "water": "#d9974a", "water2": "#8a5020"},
            {"name": "Teal", "bg": ["#03171a", "#07343b", "#0e5059"], "deep": "#021012", "glow": "#fff0c0",
             "title": "#ffe2a6", "shine": _GOLD_SHINE, "ink": "#e9fbf8", "accent": "#f6d08c", "frame": "#f6d08c",
             "water": "#0d4a52", "water2": "#041d22"},
        ],
        "bg": [
            {"t": "grad"},
            {"t": "glow", "x": 540, "y": 250, "r": 420, "c": "@glow", "a": .35},
            {"t": "dots", "n": 70, "y1": 900, "c": "#ffffff", "a": .45},
            {"t": "art", "items": [["fullmoon", 540, 250, 280, 0, .95]]},
            {"t": "water", "y": 1000, "c": "@water", "c2": "@water2", "line": "@glow", "a": .3},
            {"t": "glow", "x": 540, "y": 1020, "r": 300, "c": "@glow", "a": .18},
            {"t": "glow", "x": 290, "y": 1060, "r": 200, "c": "#ffb347", "a": .3},
            {"t": "glow", "x": 790, "y": 1050, "r": 190, "c": "#ffb347", "a": .3},
            {"t": "glow", "x": 540, "y": 1140, "r": 220, "c": "#ffb347", "a": .3},
            {"t": "art", "pin": "x", "items": [["lotus", 150, 1250, 440], ["lotus", 940, 1260, 400], ["lotus", 560, 1330, 320]]},
        ],
        "fx": [
            {"t": "sprites", "bob": [8, .6], "items": [["waterlantern", 290, 1050, 240], ["waterlantern", 790, 1040, 220], ["waterlantern", 540, 1125, 260]]},
            {"t": "twinkle", "n": 60, "y1": 900, "c": "#fff6dc"},
            {"t": "specks", "n": 14, "c": "@glow", "v": 14},
        ],
        "text": {"title": {"f": "vibes", "s": 120, "y": 560, "w": 800, "shine": True},
                 "body": {"f": "cormorant", "s": 44, "w": 660, "h": 220, "y": 650}, "from": {"y": 900}},
    },
    # ------------------------------------------------------------------ special: Holi
    "holi": {
        "name": "Colours", "special": True, "calm": False,
        "art": ["gulal"],
        "themes": [
            {"name": "White", "bg": ["#ffffff", "#fff8f2", "#fdeee6"], "deep": "#e6cfc2", "glow": "#ffffff",
             "title": "#c2185b", "ink": "#3a2030", "accent": "#7b2cbf", "frame": "#e6267a"},
            {"name": "Sunny", "bg": ["#fffbe0", "#fff0a8", "#ffe070"], "deep": "#e0b020", "glow": "#ffffff",
             "title": "#b3123f", "ink": "#3a2a05", "accent": "#1a6fd0", "frame": "#e6267a"},
            {"name": "Violet", "bg": ["#1a0833", "#35105e", "#4b1a7a"], "deep": "#12052a", "glow": "#ffd6f0",
             "title": "#ffe1f0", "ink": "#fbefff", "accent": "#ffd23f", "frame": "#ff5fa2"},
            {"name": "Teal", "bg": ["#03242a", "#07414a", "#0c5c66"], "deep": "#021a1e", "glow": "#fff0c0",
             "title": "#fff2a8", "ink": "#eafffb", "accent": "#ff7ab8", "frame": "#ffd23f"},
        ],
        "bg": [
            {"t": "grad"},
            {"t": "glow", "x": 540, "y": 640, "r": 560, "c": "@glow", "a": .4},
            {"t": "shadow", "x": 540, "y": 1290, "rx": 360, "ry": 26, "c": "#00000030"},
            {"t": "art", "items": [["gulal", 540, 1190, 800]]},
        ],
        "fx": [
            {"t": "powder", "n": 8, "p": 6.5, "r": 260, "a": .7, "c": ["#e6267a", "#ffc21a", "#2a9df4", "#34c759", "#9b5de5", "#ff7a1a"]},
            {"t": "confetti", "n": 30, "c": ["#e6267a", "#ffc21a", "#2a9df4", "#34c759", "#9b5de5"], "y0": 60, "y1": 1300, "v": 36},
        ],
        "text": {"title": {"f": "vibes", "s": 140, "y": 520, "w": 800},
                 "body": {"f": "cormorant", "s": 46, "w": 660, "h": 240, "y": 620}, "from": {"y": 900}},
    },
    # ------------------------------------------------------------------ special: Teachers' Day
    "teacher": {
        "name": "Books and apple", "special": True, "calm": False,
        "art": ["books", "apple", "pencil"],
        "themes": [
            {"name": "Chalkboard", "bg": ["#15302a", "#1f4238", "#183a31"], "deep": "#0d201b", "glow": "#fff6dc",
             "title": "#fff6dc", "ink": "#f1f7f2", "accent": "#ffd66b", "frame": "#a8743a"},
            {"name": "Paper", "bg": ["#fffdf6", "#f8f1e0", "#efe4c8"], "deep": "#d8c7a0", "glow": "#ffffff",
             "title": "#1f3a8a", "ink": "#2a2a33", "accent": "#d7262e", "frame": "#1f3a8a"},
            {"name": "Navy", "bg": ["#0b1733", "#142a5c", "#0f2149"], "deep": "#070f22", "glow": "#ffe0a0",
             "title": "#ffe2a6", "shine": _GOLD_SHINE, "ink": "#eef2ff", "accent": "#ffd66b", "frame": "#e2b866"},
            {"name": "Blush", "bg": ["#fff3f3", "#ffe0e0", "#fcc9cc"], "deep": "#e2a0a6", "glow": "#ffffff",
             "title": "#8a1c2b", "ink": "#3a1f24", "accent": "#2f6fd6", "frame": "#c84a5a"},
        ],
        "bg": [
            {"t": "grad"},
            {"t": "frame", "c": "@frame"},
            {"t": "glow", "x": 540, "y": 1120, "r": 460, "c": "@glow", "a": .3},
            {"t": "shadow", "x": 540, "y": 1270, "rx": 420, "ry": 24, "c": "#00000030"},
            {"t": "art", "items": [["pencil", 880, 1150, 380, .15], ["books", 360, 1150, 560]]},
        ],
        "fx": [
            {"t": "sprites", "bob": [8, .7], "items": [["apple", 690, 1090, 280]]},
            {"t": "sparkles", "n": 14, "box": [120, 160, 960, 560], "c": "@accent"},
            {"t": "specks", "n": 14, "c": "@accent", "v": 12},
        ],
        "text": {"title": {"f": "marcellus", "s": 96, "y": 460, "w": 820, "shine": True},
                 "body": {"f": "cormorant", "s": 46, "w": 680, "h": 260, "y": 560}, "from": {"y": 870}},
    },
    # ------------------------------------------------------------------ special: new home
    "newhome": {
        "name": "House and keys", "special": True, "calm": False,
        "art": ["house", "key", "heart"],
        "themes": [
            {"name": "Sky", "bg": ["#e8f4ff", "#cfe6ff", "#b0d4f5"], "deep": "#6f9fd8", "glow": "#ffffff",
             "title": "#1c3f7a", "ink": "#1f2a3d", "accent": "#d0453a", "frame": "#c08a2a", "cloud": "#ffffff", "hill": "#7cc27a"},
            {"name": "Sage", "bg": ["#f3f7ef", "#e0ead6", "#cddcc0"], "deep": "#93a386", "glow": "#ffffff",
             "title": "#2f4a2a", "ink": "#25301f", "accent": "#c0553a", "frame": "#a07a2a", "cloud": "#ffffff", "hill": "#8fb27a"},
            {"name": "Sunset", "bg": ["#ffe8d6", "#ffc9a8", "#f5a08a", "#d9788a"], "deep": "#a0506a", "glow": "#fff3dc",
             "title": "#6a1f2e", "ink": "#3a1a20", "accent": "#8a2a40", "frame": "#8a5a1c", "cloud": "#fff3ea", "hill": "#c07a6a"},
            {"name": "Night", "bg": ["#0a1230", "#16245a", "#1f3272"], "deep": "#060b1e", "glow": "#ffe0a0",
             "title": "#ffe2a6", "shine": _GOLD_SHINE, "ink": "#eef2ff", "accent": "#ffb3c1", "frame": "#e2b866", "cloud": "#5a6fb0", "hill": "#1b3a4a"},
        ],
        "bg": [
            {"t": "grad"},
            {"t": "glow", "x": 540, "y": 1050, "r": 480, "c": "@glow", "a": .4},
            {"t": "clouds", "y": 760, "c": "@cloud", "a": .5},
            {"t": "hills", "c": "@hill"},
            {"t": "art", "items": [["house", 540, 1080, 620]]},
        ],
        "fx": [
            {"t": "sprites", "hang": .06, "pin": "x", "cord": "@frame", "items": [["key", 150, 190, 150, .15], ["key", 930, 160, 135, .15]]},
            {"t": "float", "items": ["heart", "heart2"], "n": 8, "size": [40, 70], "v": 34},
            {"t": "sparkles", "n": 10, "box": [160, 780, 920, 1100], "c": "@accent"},
        ],
        "text": {"title": {"f": "vibes", "s": 124, "y": 440, "w": 760, "shine": True},
                 "body": {"f": "cormorant", "s": 44, "w": 620, "h": 220, "y": 530}, "from": {"y": 780}},
    },
    # ------------------------------------------------------------------ special: good luck, new job, farewell, welcome back
    "planes": {
        "name": "Paper planes", "special": True, "calm": False,
        "art": ["plane", "star"],
        "themes": [
            {"name": "Sky", "bg": ["#dff0ff", "#bfe0ff", "#9ccaf5"], "deep": "#5f95d0", "glow": "#ffffff",
             "title": "#123a78", "ink": "#1a2740", "accent": "#f0a020", "frame": "#123a78", "cloud": "#ffffff", "trail": "#4f7fc0"},
            {"name": "Sunset", "bg": ["#ffe3c4", "#ffbf94", "#f58f7a", "#c96a8a"], "deep": "#8a4a6a", "glow": "#fff3dc",
             "title": "#5a1a30", "ink": "#3a1a22", "accent": "#fff3dc", "frame": "#5a1a30", "cloud": "#fff1e6", "trail": "#ffffff"},
            {"name": "Navy", "bg": ["#081433", "#13275e", "#1c3678"], "deep": "#050c22", "glow": "#ffe0a0",
             "title": "#ffe2a6", "shine": _GOLD_SHINE, "ink": "#eef2ff", "accent": "#ffd66b", "frame": "#e2b866", "cloud": "#5a6fb0", "trail": "#ffe2a6"},
            {"name": "Mint", "bg": ["#ecfbf4", "#cff2e2", "#aee6cf"], "deep": "#6fbf9f", "glow": "#ffffff",
             "title": "#0f4a3a", "ink": "#1a2f28", "accent": "#f06a4a", "frame": "#0f4a3a", "cloud": "#ffffff", "trail": "#2f8a6a"},
        ],
        "bg": [
            {"t": "grad"},
            {"t": "glow", "x": 540, "y": 700, "r": 600, "c": "@glow", "a": .35},
            {"t": "clouds", "y": 320, "c": "@cloud", "a": .45},
            {"t": "clouds", "y": 1180, "c": "@cloud", "a": .6},
        ],
        "fx": [
            {"t": "fly", "c": "@trail", "a": .55, "items": [["plane", 300, 300, 80, 40], ["plane", 1060, 250, 60, 50], ["plane", 1220, 200, 95, 30]]},
            {"t": "twinkle", "n": 40, "y1": 1300, "c": "@accent"},
        ],
        "text": {"title": {"f": "marcellus", "s": 100, "y": 560, "w": 820, "shine": True},
                 "body": {"f": "cormorant", "s": 46, "w": 680, "h": 240, "y": 650}, "from": {"y": 930}},
    },
    # ------------------------------------------------------------------ special: first birthday
    "first_bday": {
        "name": "Big number one", "special": True, "calm": False,
        "art": ["foil1", "star", "b1", "b3", "b5"],
        "themes": [
            {"name": "Baby blue", "bg": ["#eef7ff", "#d6ebff", "#b9dbfb"], "deep": "#7aa9d8", "glow": "#ffffff",
             "title": "#1f4f8a", "ink": "#1f2a3d", "accent": "#f0a020", "frame": "#8ab4de"},
            {"name": "Blush", "bg": ["#fff3f6", "#ffe0ea", "#fcc7d8"], "deep": "#e59ab4", "glow": "#ffffff",
             "title": "#a0245a", "ink": "#3a1f2a", "accent": "#d99a1a", "frame": "#eaa6bf"},
            {"name": "Mint", "bg": ["#f0fbf5", "#d6f3e4", "#b6e8cf"], "deep": "#72c2a0", "glow": "#ffffff",
             "title": "#15604a", "ink": "#1a2f28", "accent": "#e08a1a", "frame": "#86cfae"},
            {"name": "Cream", "bg": ["#fffbf0", "#fbf0d8", "#f3e2bc"], "deep": "#d8bf8a", "glow": "#ffffff",
             "title": "#7a4f12", "ink": "#3a2c18", "accent": "#c0392b", "frame": "#d9b979"},
        ],
        "bg": [
            {"t": "grad"},
            {"t": "glow", "x": 540, "y": 420, "r": 460, "c": "@glow", "a": .6},
            {"t": "dots", "n": 50, "y1": 1300, "c": "@frame", "a": .6},
        ],
        "fx": [
            {"t": "sprites", "bob": [16, .8], "sway": 6, "string": {"dy": .7, "len": 150, "c": "@frame"},
             "items": [["foil1", 540, 380, 300], ["b1", 250, 470, 150], ["b3", 840, 450, 150], ["b5", 160, 250, 110], ["b3", 930, 220, 110]]},
            {"t": "confetti", "n": 30, "c": ["@accent", "@frame", "#ffffff", "@title"], "y0": 60, "y1": 1300, "v": 34},
            {"t": "twinkle", "n": 30, "y1": 1300, "c": "@accent"},
        ],
        "text": {"title": {"f": "vibes", "s": 120, "y": 820, "w": 800},
                 "body": {"f": "cormorant", "s": 44, "w": 660, "h": 220, "y": 910}, "from": {"y": 1160}},
    },
    # ------------------------------------------------------------------ special: belated birthday
    "belated": {
        "name": "Clock and cupcake", "special": True, "calm": False,
        "art": ["clock", "cupcake"],
        "themes": [
            {"name": "Lemon", "bg": ["#fffbe6", "#fff1b8", "#ffe38a"], "deep": "#d9b02a", "glow": "#ffffff",
             "title": "#b0242a", "ink": "#3a2a10", "accent": "#2a7fd0", "frame": "#e2a32a"},
            {"name": "Sky", "bg": ["#eef6ff", "#d3e7ff", "#b3d3f7"], "deep": "#6f9fd8", "glow": "#ffffff",
             "title": "#1c3f7a", "ink": "#1f2a3d", "accent": "#e2453c", "frame": "#7aa6d8"},
            {"name": "Plum", "bg": ["#1c0c2e", "#34184f", "#4a2268"], "deep": "#120820", "glow": "#ffd6e6",
             "title": "#ffe2a6", "shine": _GOLD_SHINE, "ink": "#fbefff", "accent": "#ffb3c8", "frame": "#e2b866"},
            {"name": "Peach", "bg": ["#fff2ea", "#ffdcc8", "#ffc3a6"], "deep": "#e08f6a", "glow": "#ffffff",
             "title": "#8a2a1c", "ink": "#3a1f18", "accent": "#2a8a7a", "frame": "#e59a7a"},
        ],
        "bg": [
            {"t": "grad"},
            {"t": "dots", "n": 40, "y1": 1300, "c": "@frame", "a": .5},
            {"t": "glow", "x": 540, "y": 1130, "r": 460, "c": "@glow", "a": .5},
            {"t": "shadow", "x": 540, "y": 1290, "rx": 380, "ry": 24, "c": "#00000028"},
            {"t": "art", "items": [["cupcake", 700, 1130, 340]]},
        ],
        "fx": [
            {"t": "sprites", "rock": .12, "items": [["clock", 340, 1110, 340, -.08]]},
            {"t": "sparkles", "n": 12, "box": [140, 880, 940, 1280], "c": "@accent"},
            {"t": "confetti", "n": 20, "c": ["@accent", "@frame", "@title", "#ffffff"], "y0": 60, "y1": 860, "v": 30},
        ],
        "text": {"title": {"f": "vibes", "s": 116, "y": 440, "w": 800},
                 "body": {"f": "cormorant", "s": 46, "w": 680, "h": 260, "y": 540}, "from": {"y": 840}},
    },
    # ------------------------------------------------------------------ special: retirement
    "retire": {
        "name": "Deck chair and sun", "special": True, "calm": False,
        "art": ["deckchair", "palm"],
        "themes": [
            {"name": "Beach", "bg": ["#cfeaff", "#a8d8f5", "#8ccbee"], "deep": "#4f9ac8", "glow": "#fff3c0",
             "title": "#0f3a66", "ink": "#16263a", "accent": "#e07a1a", "frame": "#e07a1a", "sun": "#ffd45a", "sand": "#f3dcae"},
            {"name": "Sunset", "bg": ["#ffe0b8", "#ffb98a", "#f08a7a", "#b5608a"], "deep": "#7a3a6a", "glow": "#fff0c8",
             "title": "#5a1830", "ink": "#3a1620", "accent": "#fff3dc", "frame": "#fff3dc", "sun": "#fff0b0", "sand": "#e8b98a"},
            {"name": "Sage", "bg": ["#f1f6ec", "#dde9d2", "#c8dbb8"], "deep": "#8ea880", "glow": "#fffbe6",
             "title": "#2f4a2a", "ink": "#25301f", "accent": "#b07a2a", "frame": "#b07a2a", "sun": "#ffe08a", "sand": "#e9dcb8"},
            {"name": "Navy", "bg": ["#0c1a3a", "#1a2f66", "#27408a"], "deep": "#071026", "glow": "#ffe0a0",
             "title": "#ffe2a6", "shine": _GOLD_SHINE, "ink": "#eef2ff", "accent": "#ffd66b", "frame": "#e2b866", "sun": "#ffe6a0", "sand": "#3a4a70"},
        ],
        "bg": [
            {"t": "grad"},
            {"t": "glow", "x": 760, "y": 300, "r": 380, "c": "@glow", "a": .55},
            {"t": "glow", "x": 760, "y": 300, "r": 120, "c": "@sun", "a": .95},
            {"t": "hills", "c": "@sand"},
            {"t": "shadow", "x": 560, "y": 1245, "rx": 260, "ry": 20, "c": "#00000022"},
            {"t": "art", "items": [["deckchair", 560, 1110, 460]]},
        ],
        "fx": [
            {"t": "sprites", "rock": .06, "pin": "xy", "items": [["palm", 120, 130, 520, 2.5], ["palm", 980, 1000, 420, -.9]]},
            {"t": "light", "n": 2, "c": "@glow", "a": .25},
            {"t": "specks", "n": 14, "c": "@accent", "v": 12},
        ],
        "text": {"title": {"f": "vibes", "s": 120, "y": 530, "w": 780, "shine": True},
                 "body": {"f": "cormorant", "s": 44, "w": 640, "h": 220, "y": 620}, "from": {"y": 870}},
    },
    # ------------------------------------------------------------------ special: Children's Day
    "kites": {
        "name": "Kites and windmills", "special": True, "calm": False,
        "art": ["kite", "pinwheel"],
        "themes": [
            {"name": "Sky", "bg": ["#dff0ff", "#bfe0ff", "#9ccaf5"], "deep": "#5f95d0", "glow": "#ffffff",
             "title": "#123a78", "ink": "#1a2740", "accent": "#f0a020", "frame": "#123a78", "cloud": "#ffffff", "hill": "#7cc27a"},
            {"name": "Sunny", "bg": ["#fffbe0", "#fff0a8", "#ffe070"], "deep": "#e0b020", "glow": "#ffffff",
             "title": "#b3123f", "ink": "#3a2a05", "accent": "#1a6fd0", "frame": "#b3123f", "cloud": "#ffffff", "hill": "#9ccf5a"},
            {"name": "Mint", "bg": ["#ecfbf4", "#cff2e2", "#aee6cf"], "deep": "#6fbf9f", "glow": "#ffffff",
             "title": "#0f4a3a", "ink": "#1a2f28", "accent": "#f06a4a", "frame": "#0f4a3a", "cloud": "#ffffff", "hill": "#5fb07a"},
            {"name": "Lilac", "bg": ["#f6f0ff", "#e6d8ff", "#d2bef7"], "deep": "#9a80d0", "glow": "#ffffff",
             "title": "#4a2a8a", "ink": "#2a1f3d", "accent": "#e0508a", "frame": "#4a2a8a", "cloud": "#ffffff", "hill": "#9ac27a"},
        ],
        "bg": [
            {"t": "grad"},
            {"t": "clouds", "y": 700, "c": "@cloud", "a": .6},
            {"t": "hills", "c": "@hill"},
            {"t": "art", "pin": "x", "items": [["pinwheel", 150, 1130, 200, -.1], ["pinwheel", 930, 1150, 180, .1], ["pinwheel", 800, 1210, 150, -.05]]},
        ],
        "fx": [
            {"t": "sprites", "bob": [18, .6], "sway": 14, "pin": "x",
             "items": [["kite", 200, 310, 230, -.15], ["kite", 870, 250, 260, .12], ["kite", 540, 160, 160, .05]]},
            {"t": "sparkles", "n": 10, "box": [120, 40, 960, 600], "c": "@accent"},
        ],
        "text": {"title": {"f": "vibes", "s": 120, "y": 640, "w": 800},
                 "body": {"f": "cormorant", "s": 44, "w": 660, "h": 220, "y": 730}, "from": {"y": 980}},
    },
    # ------------------------------------------------------------------ special: good night, miss you (calm)
    "goodnight": {
        "name": "Moon and stars", "special": True, "calm": True,
        "art": ["moon", "star"],
        "themes": [
            {"name": "Midnight", "bg": ["#050a22", "#0d1a45", "#1a2a66"], "deep": "#03061a", "glow": "#fff0c0",
             "title": "#ffe2a6", "shine": _GOLD_SHINE, "ink": "#eef2ff", "accent": "#f6d08c", "frame": "#f6d08c", "cloud": "#4a5a9a"},
            {"name": "Lavender", "bg": ["#1a1238", "#2e2260", "#483a8a"], "deep": "#100a26", "glow": "#fff0dc",
             "title": "#f3e6ff", "ink": "#f6f0ff", "accent": "#ffd9a0", "frame": "#ffd9a0", "cloud": "#7a6ab8"},
            {"name": "Deep teal", "bg": ["#021518", "#063038", "#0c4a54"], "deep": "#010c0e", "glow": "#fff0c0",
             "title": "#ffe2a6", "shine": _GOLD_SHINE, "ink": "#e9fbf8", "accent": "#f6d08c", "frame": "#f6d08c", "cloud": "#2f6a72"},
            {"name": "Dusk", "bg": ["#1a0b2e", "#3d1a5b", "#7a3a78", "#b45c7a"], "deep": "#140822", "glow": "#ffd9b0",
             "title": "#fff0e0", "ink": "#fff4f6", "accent": "#ffd3a0", "frame": "#ffd3a0", "cloud": "#a06a98"},
        ],
        "bg": [
            {"t": "grad"},
            {"t": "dots", "n": 110, "y1": 1350, "c": "#ffffff", "a": .5},
            {"t": "glow", "x": 540, "y": 330, "r": 420, "c": "@glow", "a": .28},
            {"t": "art", "items": [["moon", 560, 330, 330, .3]]},
            {"t": "clouds", "y": 470, "c": "@cloud", "a": .35},
            {"t": "clouds", "y": 1200, "c": "@cloud", "a": .45},
        ],
        "fx": [
            {"t": "sprites", "hang": .05, "pin": "x", "cord": "@frame",
             "items": [["star", 130, 300, 90, .5], ["star", 250, 180, 70, .5], ["star", 830, 200, 76, .5], ["star", 950, 330, 92, .5]]},
            {"t": "twinkle", "n": 60, "y1": 1350, "c": "#fff6dc"},
        ],
        "text": {"title": {"f": "parisienne", "s": 116, "y": 680, "w": 800, "shine": True},
                 "body": {"f": "cormorant", "s": 44, "w": 640, "h": 240, "y": 770}, "from": {"y": 1040}},
    },
    # ------------------------------------------------------------------ special: Pohela Boishakh
    "boishakh": {
        "name": "Alpona and marigolds", "special": True, "calm": False,
        "art": ["marigold"],
        "themes": [
            {"name": "Red and white", "bg": ["#fffaf3", "#fdf0e2", "#f7e2cc"], "deep": "#d9b08a", "glow": "#ffffff",
             "title": "#b3121f", "ink": "#3a1a12", "accent": "#b3121f", "frame": "#b3121f", "chalk": "#c8202c", "petal": ["#ff9f1a", "#ffb300", "#e0501a"]},
            {"name": "Crimson", "bg": ["#8a0a14", "#b0121e", "#c8202c", "#9a0e18"], "deep": "#5a050c", "glow": "#ffd27a",
             "title": "#fff6e6", "ink": "#fff4ec", "accent": "#ffd27a", "frame": "#ffffff", "chalk": "#ffffff", "petal": ["#ffb300", "#ffd23f", "#ff7a1a"]},
            {"name": "Mustard", "bg": ["#fff6d6", "#ffe69a", "#ffd45c"], "deep": "#d9a520", "glow": "#ffffff",
             "title": "#8a0f1a", "ink": "#3a2205", "accent": "#a0121e", "frame": "#a0121e", "chalk": "#b3121f", "petal": ["#e05a1a", "#ff9f1a", "#c8202c"]},
            {"name": "Leaf green", "bg": ["#0d3a1c", "#14552a", "#1d6a35"], "deep": "#072612", "glow": "#ffd27a",
             "title": "#fff2d6", "ink": "#f4fff0", "accent": "#ffd27a", "frame": "#ffffff", "chalk": "#ffffff", "petal": ["#ffb300", "#ffd23f", "#ff7a1a"]},
        ],
        "bg": [
            {"t": "grad"},
            {"t": "glow", "x": 540, "y": 640, "r": 560, "c": "@glow", "a": .35},
            {"t": "alpona", "x": 540, "y": 1200, "r": 420, "squash": .38, "c": "@chalk", "a": .85, "lw": 5},
            {"t": "frame", "c": "@frame"},
        ],
        "fx": [
            {"t": "sprites", "hang": .04, "pin": "x", "cord": "@frame", "items": [["marigold", 70, 280, 120, .5], ["marigold", 180, 210, 110, .5], ["marigold", 290, 160, 100, .5], ["marigold", 790, 160, 100, .5], ["marigold", 900, 210, 110, .5], ["marigold", 1010, 280, 120, .5]]},
            {"t": "petals", "n": 12, "c": "@petal", "v": 26},
        ],
        "text": {"title": {"f": "vibes", "s": 120, "y": 560, "w": 820},
                 "body": {"f": "cormorant", "s": 46, "w": 680, "h": 240, "y": 660}, "from": {"y": 940}},
    },
    # ------------------------------------------------------------------ special: grand opening
    "opening": {
        "name": "Ribbon and scissors", "special": True, "calm": False,
        "art": ["bow", "scissors", "b1", "b2", "b4"],
        "themes": [
            {"name": "Gold", "bg": ["#fffaf0", "#fbefd6", "#f3dfb4"], "deep": "#d8b77a", "glow": "#ffffff",
             "title": "#8a1020", "shine": ["#a01828", "#d0453a", "#8a1020", "#c03030", "#a01828"], "ink": "#3a2418", "accent": "#c0902a", "frame": "#c0902a", "band": "#d0102a"},
            {"name": "Navy", "bg": ["#0a1733", "#142a5c", "#1c3878"], "deep": "#060e22", "glow": "#ffe0a0",
             "title": "#ffe2a6", "shine": _GOLD_SHINE, "ink": "#eef2ff", "accent": "#ffd66b", "frame": "#e2b866", "band": "#d0102a"},
            {"name": "White", "bg": ["#ffffff", "#f6f7fa", "#e9ecf2"], "deep": "#c0c6d2", "glow": "#ffffff",
             "title": "#1c2a4a", "ink": "#2a3040", "accent": "#d0102a", "frame": "#b0b8c8", "band": "#d0102a"},
            {"name": "Emerald", "bg": ["#04211a", "#0b3d30", "#0f4f3e"], "deep": "#021510", "glow": "#ffd99a",
             "title": "#ffe2a6", "shine": _GOLD_SHINE, "ink": "#effff8", "accent": "#f6d08c", "frame": "#e2b866", "band": "#d0102a"},
        ],
        "bg": [
            {"t": "grad"},
            {"t": "rays", "x": 540, "y": 330, "n": 36, "c": "#ffffff10"},
            {"t": "glow", "x": 540, "y": 330, "r": 480, "c": "@glow", "a": .45},
            {"t": "art", "items": [["bow", 540, 330, 460]]},
        ],
        "fx": [
            {"t": "sprites", "bob": [18, .8], "sway": 6, "pin": "x", "string": {"dy": .58, "len": 200, "c": "@frame"},
             "items": [["b1", 105, 1010, 140], ["b2", 200, 1140, 120], ["b4", 975, 1020, 140], ["b1", 880, 1150, 120]]},
            {"t": "sprites", "rock": .1, "items": [["scissors", 820, 520, 240, -.2]]},
            {"t": "confetti", "n": 34, "c": ["@accent", "@band", "#ffffff", "@frame"], "y0": 60, "y1": 1300, "v": 38},
        ],
        "text": {"title": {"f": "marcellus", "s": 84, "y": 700, "w": 820, "shine": True},
                 "body": {"f": "cormorant", "s": 46, "w": 640, "h": 260, "y": 800}, "from": {"y": 1110}},
    },
    # ------------------------------------------------------------------ special: customer thanks, company anniversary
    "seal": {
        "name": "Gold seal", "special": True, "calm": False,
        "art": ["seal"],
        "themes": [
            {"name": "Navy", "bg": ["#0a1733", "#142a5c", "#0f2149"], "deep": "#070f22", "glow": "#ffe0a0",
             "title": "#ffe2a6", "shine": _GOLD_SHINE, "ink": "#eef2ff", "accent": "#f6d08c", "frame": "#e2b866"},
            {"name": "Emerald", "bg": ["#04211a", "#0b3d30", "#062a21"], "deep": "#021510", "glow": "#ffd99a",
             "title": "#ffe2a6", "shine": _GOLD_SHINE, "ink": "#effff8", "accent": "#f6d08c", "frame": "#e2b866"},
            {"name": "Ivory", "bg": ["#fffdf7", "#f7f0e1", "#efe4cc"], "deep": "#dcc9a0", "glow": "#ffffff",
             "title": "#7a4e0e", "shine": ["#9a6a1c", "#c99a45", "#7a4e0e", "#b8862f", "#8a5a12"], "ink": "#3a2c18", "accent": "#9a6a1c", "frame": "#b98a3a"},
            {"name": "Charcoal", "bg": ["#15171c", "#23262e", "#1b1e24"], "deep": "#0c0d10", "glow": "#ffe0a0",
             "title": "#ffe2a6", "shine": _GOLD_SHINE, "ink": "#f1f1f4", "accent": "#e6c27a", "frame": "#c9a45a"},
        ],
        "bg": [
            {"t": "grad"},
            {"t": "frame", "c": "@frame"},
            {"t": "glow", "x": 540, "y": 380, "r": 460, "c": "@glow", "a": .35},
        ],
        "fx": [
            {"t": "sprites", "bob": [10, .6], "items": [["seal", 540, 380, 420]]},
            {"t": "sparkles", "n": 14, "box": [180, 120, 900, 640], "c": "@accent"},
            {"t": "light", "n": 2, "c": "@glow", "a": .16},
        ],
        "text": {"title": {"f": "marcellus", "s": 100, "y": 760, "w": 820, "shine": True},
                 "body": {"f": "cormorant", "s": 46, "w": 680, "h": 240, "y": 850}, "from": {"y": 1140}},
    },
    # ------------------------------------------------------------------ special: Doctors' Day, Nurses' Day
    "care": {
        "name": "Heart and stethoscope", "special": True, "calm": False,
        "art": ["stetho", "heart", "heart2"],
        "themes": [
            {"name": "Mint", "bg": ["#f0fbf7", "#d8f3ea", "#bfe9db"], "deep": "#7cc6ad", "glow": "#ffffff",
             "title": "#0f5a4a", "ink": "#1a2f2a", "accent": "#e2263a", "frame": "#7cc6ad"},
            {"name": "Sky", "bg": ["#f0f7ff", "#d8e9ff", "#bcd8f7"], "deep": "#7aa6d8", "glow": "#ffffff",
             "title": "#1c3f7a", "ink": "#1f2a3d", "accent": "#e2263a", "frame": "#7aa6d8"},
            {"name": "White", "bg": ["#ffffff", "#f7f9fb", "#eef2f5"], "deep": "#c8d0d8", "glow": "#ffffff",
             "title": "#2f5f9a", "ink": "#25303a", "accent": "#e2263a", "frame": "#b8c4d0"},
            {"name": "Teal", "bg": ["#04262a", "#08414a", "#0d5660"], "deep": "#021a1e", "glow": "#e0fff8",
             "title": "#e9fffa", "ink": "#eafffb", "accent": "#ff8a9a", "frame": "#7fd6c8"},
        ],
        "bg": [
            {"t": "grad"},
            {"t": "glow", "x": 540, "y": 1050, "r": 480, "c": "@glow", "a": .5},
            {"t": "dots", "n": 40, "y1": 1300, "c": "@frame", "a": .5},
            {"t": "art", "items": [["stetho", 560, 1110, 440]]},
        ],
        "fx": [
            {"t": "float", "items": ["heart", "heart2"], "n": 9, "size": [40, 80], "v": 36},
            {"t": "sparkles", "n": 12, "box": [160, 820, 920, 1280], "c": "@accent"},
        ],
        "text": {"title": {"f": "vibes", "s": 120, "y": 450, "w": 800},
                 "body": {"f": "cormorant", "s": 46, "w": 680, "h": 240, "y": 550}, "from": {"y": 820}},
    },
    # ------------------------------------------------------------------ special: sorry (calm)
    "sorry": {
        "name": "Little flower", "special": True, "calm": True,
        "art": ["flowerpot"],
        "themes": [
            {"name": "Blush", "bg": ["#fff6f7", "#fbe6ea", "#f5d3da"], "deep": "#dca8b4", "glow": "#ffffff",
             "title": "#8a3a52", "ink": "#3a2a2e", "accent": "#c06a84", "frame": "#dca8b4"},
            {"name": "Sage", "bg": ["#f4f7f1", "#e3eadc", "#d2dcc8"], "deep": "#a3b196", "glow": "#fffbe6",
             "title": "#3f5a3a", "ink": "#2c3628", "accent": "#6f8a5f", "frame": "#a3b196"},
            {"name": "Cream", "bg": ["#fffcf4", "#f8f0de", "#efe3c8"], "deep": "#d2bf96", "glow": "#ffffff",
             "title": "#6a4a2a", "ink": "#3a2e20", "accent": "#a0764a", "frame": "#d2bf96"},
            {"name": "Dusk", "bg": ["#1e1a2e", "#2e2845", "#3e3558"], "deep": "#141020", "glow": "#ffe6d0",
             "title": "#f6e6ee", "ink": "#f1ecf4", "accent": "#e6b8c8", "frame": "#8a7aa8"},
        ],
        "bg": [
            {"t": "grad"},
            {"t": "glow", "x": 540, "y": 1050, "r": 460, "c": "@glow", "a": .5},
            {"t": "shadow", "x": 540, "y": 1290, "rx": 170, "ry": 18, "c": "#00000022"},
        ],
        "fx": [
            {"t": "sprites", "rock": .03, "items": [["flowerpot", 540, 1110, 300]]},
            {"t": "light", "n": 2, "c": "@glow", "a": .22},
            {"t": "specks", "n": 14, "c": "@accent", "v": 10},
        ],
        "text": {"title": {"f": "parisienne", "s": 116, "y": 450, "w": 800},
                 "body": {"f": "cormorant", "s": 46, "w": 660, "h": 240, "y": 550}, "from": {"y": 820}},
    },
    # ------------------------------------------------------------------ special: Gawai, Kaamatan
    "harvest": {
        "name": "Rice and basket", "special": True, "calm": False,
        "art": ["rice", "basket"],
        "themes": [
            {"name": "Golden field", "bg": ["#fff8e0", "#ffe9a8", "#ffd870"], "deep": "#d9a520", "glow": "#ffffff",
             "title": "#7a3a05", "ink": "#3a2605", "accent": "#a0500a", "frame": "#a0500a", "field": "#e0b23a", "grain": ["#e8b838", "#f6d36a", "#c9902a"]},
            {"name": "Sunset", "bg": ["#ffe0b8", "#ffb98a", "#f08a5a", "#c0603a"], "deep": "#7a3a1a", "glow": "#fff0c8",
             "title": "#5a1a08", "ink": "#3a1a0a", "accent": "#fff3dc", "frame": "#fff3dc", "field": "#c98a2a", "grain": ["#ffd36a", "#fff0b0", "#e8a838"]},
            {"name": "Forest", "bg": ["#0e3320", "#17502f", "#20663c"], "deep": "#072014", "glow": "#ffe0a0",
             "title": "#ffe2a6", "shine": _GOLD_SHINE, "ink": "#f1fff4", "accent": "#ffd27a", "frame": "#e2b866", "field": "#2f7a3a", "grain": ["#e8b838", "#ffd36a", "#fff0b0"]},
            {"name": "Earth", "bg": ["#3a2214", "#5a341c", "#6e4222"], "deep": "#24140a", "glow": "#ffe0a0",
             "title": "#ffe2a6", "shine": _GOLD_SHINE, "ink": "#fff4e6", "accent": "#ffd27a", "frame": "#e2b866", "field": "#7a5a2a", "grain": ["#e8b838", "#ffd36a", "#fff0b0"]},
        ],
        "bg": [
            {"t": "grad"},
            {"t": "rays", "x": 540, "y": 1000, "n": 36, "c": "#ffffff12"},
            {"t": "glow", "x": 540, "y": 1000, "r": 540, "c": "@glow", "a": .45},
            {"t": "hills", "c": "@field"},
            {"t": "shadow", "x": 540, "y": 1270, "rx": 260, "ry": 22, "c": "#00000030"},
            {"t": "art", "items": [["basket", 540, 1170, 460]]},
        ],
        "fx": [
            {"t": "sprites", "rock": .06, "pin": "x", "items": [["rice", 165, 1040, 430, -.12], ["rice", 915, 1040, 430, .12]]},
            {"t": "petals", "n": 12, "c": "@grain", "v": 24},
            {"t": "sparkles", "n": 10, "box": [160, 160, 920, 640], "c": "@accent"},
        ],
        "text": {"title": {"f": "vibes", "s": 116, "y": 480, "w": 820},
                 "body": {"f": "cormorant", "s": 46, "w": 660, "h": 240, "y": 580}, "from": {"y": 860}},
    },
    # ------------------------------------------------------------------ special: Durga Puja
    "durga": {
        "name": "Shiuli and dhak", "special": True, "calm": False,
        "art": ["shiuli", "kash", "dhak"],
        "themes": [
            {"name": "Red and white", "bg": ["#fffaf3", "#fdf0e2", "#f7e2cc"], "deep": "#d9b08a", "glow": "#ffffff",
             "title": "#b3121f", "ink": "#3a1a12", "accent": "#d0102a", "frame": "#b3121f", "cloud": "#ffffff"},
            {"name": "Autumn sky", "bg": ["#e6f3ff", "#c6e2fb", "#a6d0f3"], "deep": "#5f95d0", "glow": "#ffffff",
             "title": "#8a0f1a", "ink": "#1a2740", "accent": "#ff7a12", "frame": "#8a0f1a", "cloud": "#ffffff"},
            {"name": "Vermilion", "bg": ["#8a0a14", "#b0121e", "#c8202c", "#9a0e18"], "deep": "#5a050c", "glow": "#ffd27a",
             "title": "#fff6e6", "ink": "#fff4ec", "accent": "#ffd27a", "frame": "#ffd27a", "cloud": "#ffb0a0"},
            {"name": "Night", "bg": ["#0b0a26", "#1d1a4a", "#2c2868"], "deep": "#06051a", "glow": "#ffe0a0",
             "title": "#ffe2a6", "shine": _GOLD_SHINE, "ink": "#eef0ff", "accent": "#ff9a3a", "frame": "#e2b866", "cloud": "#5a5a9a"},
        ],
        "bg": [
            {"t": "grad"},
            {"t": "clouds", "y": 420, "c": "@cloud", "a": .5},
            {"t": "glow", "x": 540, "y": 1100, "r": 480, "c": "@glow", "a": .45},
            {"t": "shadow", "x": 540, "y": 1280, "rx": 240, "ry": 20, "c": "#00000030"},
            {"t": "art", "items": [["dhak", 540, 1140, 480]]},
        ],
        "fx": [
            {"t": "sprites", "rock": .06, "pin": "x", "items": [["kash", 120, 1090, 340, -.1], ["kash", 960, 1090, 340, .1]]},
            {"t": "float", "fall": True, "items": ["shiuli"], "n": 10, "size": [50, 80], "v": 30},
            {"t": "sparkles", "n": 10, "box": [160, 880, 920, 1260], "c": "@accent"},
        ],
        "text": {"title": {"f": "vibes", "s": 116, "y": 500, "w": 820},
                 "body": {"f": "cormorant", "s": 46, "w": 660, "h": 240, "y": 600}, "from": {"y": 880}},
    },
    # ------------------------------------------------------------------ special: Songkran
    "songkran": {
        "name": "Water and jasmine", "special": True, "calm": False,
        "art": ["bowl", "jasmine"],
        "themes": [
            {"name": "Sky", "bg": ["#e6f6ff", "#c4e8fb", "#9fd6f3"], "deep": "#4f9ac8", "glow": "#ffffff",
             "title": "#0f4a7a", "ink": "#16283a", "accent": "#f0a020", "frame": "#4f9ac8", "drop": "#5ab8f0"},
            {"name": "Aqua", "bg": ["#e8fffa", "#c2f4ea", "#98e6d8"], "deep": "#3fb5a0", "glow": "#ffffff",
             "title": "#0a5a50", "ink": "#123a34", "accent": "#ff7a5a", "frame": "#3fb5a0", "drop": "#3fc0d8"},
            {"name": "Sunny", "bg": ["#fffbe0", "#fff0a8", "#ffe070"], "deep": "#e0b020", "glow": "#ffffff",
             "title": "#b3123f", "ink": "#3a2a05", "accent": "#1a6fd0", "frame": "#e0a020", "drop": "#3aa0e8"},
            {"name": "Lilac", "bg": ["#f6f0ff", "#e6d8ff", "#d2bef7"], "deep": "#9a80d0", "glow": "#ffffff",
             "title": "#4a2a8a", "ink": "#2a1f3d", "accent": "#e0508a", "frame": "#9a80d0", "drop": "#6aa8f0"},
        ],
        "bg": [
            {"t": "grad"},
            {"t": "glow", "x": 540, "y": 1100, "r": 520, "c": "@glow", "a": .55},
            {"t": "shadow", "x": 540, "y": 1290, "rx": 280, "ry": 22, "c": "#00000025"},
            {"t": "art", "items": [["bowl", 540, 1205, 560]]},
        ],
        "fx": [
            {"t": "splash", "at": [[420, 1160, -1], [660, 1160, 1], [540, 1150, .3]], "n": 18, "v": 420, "c": "@drop", "p": 2.6, "a": .85},
            {"t": "sprites", "hang": .03, "pin": "x", "cord": "@frame", "items": [["jasmine", 90, 300, 70, .02], ["jasmine", 200, 230, 64, .02], ["jasmine", 310, 180, 58, .02], ["jasmine", 770, 180, 58, .02], ["jasmine", 880, 230, 64, .02], ["jasmine", 990, 300, 70, .02]]},
        ],
        "text": {"title": {"f": "vibes", "s": 124, "y": 540, "w": 820},
                 "body": {"f": "cormorant", "s": 46, "w": 660, "h": 240, "y": 640}, "from": {"y": 900}},
    },
    # ------------------------------------------------------------------ special: Easter
    "easter": {
        "name": "Eggs and lilies", "special": True, "calm": False,
        "art": ["egg1", "egg2", "egg3", "lily", "leaf"],
        "themes": [
            {"name": "Spring", "bg": ["#f2fbf4", "#dcf3e2", "#c4ead0"], "deep": "#7cc69a", "glow": "#ffffff",
             "title": "#2a6a3a", "ink": "#1f3326", "accent": "#e07aa0", "frame": "#7cc69a", "grass": "#8fd07a", "petal": ["#f7a1c4", "#ffe066", "#a7d8f0", "#ffffff"]},
            {"name": "Lavender", "bg": ["#f7f2ff", "#e8dcff", "#d8c6fa"], "deep": "#a08ad6", "glow": "#ffffff",
             "title": "#5a3a9a", "ink": "#2a2040", "accent": "#e0a020", "frame": "#a08ad6", "grass": "#9cd080", "petal": ["#f7a1c4", "#ffe066", "#ffffff", "#c8b0f0"]},
            {"name": "Butter", "bg": ["#fffcea", "#fff4c2", "#ffe894"], "deep": "#e0c050", "glow": "#ffffff",
             "title": "#8a5a0a", "ink": "#3a2e10", "accent": "#e0508a", "frame": "#e0c050", "grass": "#9ccf5a", "petal": ["#f7a1c4", "#a7d8f0", "#ffffff", "#a7e07a"]},
            {"name": "Sky", "bg": ["#eef7ff", "#d6ebff", "#b9dbfb"], "deep": "#7aa9d8", "glow": "#ffffff",
             "title": "#1f4f8a", "ink": "#1f2a3d", "accent": "#e07aa0", "frame": "#7aa9d8", "grass": "#86c86e", "petal": ["#f7a1c4", "#ffe066", "#ffffff", "#a7e07a"]},
        ],
        "bg": [
            {"t": "grad"},
            {"t": "glow", "x": 540, "y": 1100, "r": 520, "c": "@glow", "a": .5},
            {"t": "hills", "c": "@grass"},
            {"t": "art", "pin": "x", "items": [["leaf", 110, 1150, 200, -2.0, .9], ["leaf", 970, 1150, 200, 2.0, .9], ["lily", 140, 1120, 300, .3], ["lily", 940, 1120, 300, -.3]]},
        ],
        "fx": [
            {"t": "sprites", "rock": .06, "items": [["egg1", 390, 1170, 190, -.15], ["egg3", 690, 1175, 190, .15], ["egg2", 540, 1190, 220, 0]]},
            {"t": "petals", "n": 14, "c": "@petal", "v": 26},
            {"t": "sparkles", "n": 10, "box": [160, 160, 920, 640], "c": "@accent"},
        ],
        "text": {"title": {"f": "vibes", "s": 128, "y": 500, "w": 800},
                 "body": {"f": "cormorant", "s": 46, "w": 660, "h": 240, "y": 600}, "from": {"y": 880}},
    },
    # ------------------------------------------------------------------ special: Friendship Day
    "friends": {
        "name": "Bracelets and hearts", "special": True, "calm": False,
        "art": ["bracelet", "heart", "heart2"],
        "themes": [
            {"name": "Sunny", "bg": ["#fffbe6", "#fff1b8", "#ffe38a"], "deep": "#d9b02a", "glow": "#ffffff",
             "title": "#c0245a", "ink": "#3a2a10", "accent": "#2a7fd0", "frame": "#e2a32a"},
            {"name": "Peach", "bg": ["#fff2ea", "#ffdcc8", "#ffc3a6"], "deep": "#e08f6a", "glow": "#ffffff",
             "title": "#a0243a", "ink": "#3a1f18", "accent": "#2a8a7a", "frame": "#e59a7a"},
            {"name": "Teal", "bg": ["#03242a", "#07414a", "#0c5c66"], "deep": "#021a1e", "glow": "#fff0c0",
             "title": "#fff2a8", "ink": "#eafffb", "accent": "#ff7ab8", "frame": "#ffd23f"},
            {"name": "Violet", "bg": ["#1a0833", "#35105e", "#4b1a7a"], "deep": "#12052a", "glow": "#ffd6f0",
             "title": "#ffe1f0", "ink": "#fbefff", "accent": "#ffd23f", "frame": "#ff5fa2"},
        ],
        "bg": [
            {"t": "grad"},
            {"t": "dots", "n": 40, "y1": 1300, "c": "@frame", "a": .5},
            {"t": "glow", "x": 540, "y": 1120, "r": 460, "c": "@glow", "a": .45},
            {"t": "art", "items": [["bracelet", 440, 1130, 440, -.2], ["bracelet", 660, 1160, 420, .25]]},
        ],
        "fx": [
            {"t": "float", "items": ["heart", "heart2"], "n": 10, "size": [40, 80], "v": 36},
            {"t": "confetti", "n": 26, "c": ["#ff5e8a", "#ffc21a", "#2a9df4", "#34c759"], "y0": 60, "y1": 900, "v": 32},
        ],
        "text": {"title": {"f": "vibes", "s": 116, "y": 480, "w": 820},
                 "body": {"f": "cormorant", "s": 46, "w": 660, "h": 260, "y": 580}, "from": {"y": 880}},
    },
    # ------------------------------------------------------------------ special: season's greetings, happy holidays
    "holidays": {
        "name": "Wreath and snow", "special": True, "calm": False,
        "art": ["wreath"],
        "themes": [
            {"name": "Pine", "bg": ["#0b2a1a", "#134028", "#1b5233"], "deep": "#061a10", "glow": "#fff0c8",
             "title": "#ffe2a6", "shine": _GOLD_SHINE, "ink": "#f1fff4", "accent": "#f6d08c", "frame": "#e2b866", "snow": "#ffffff"},
            {"name": "Snow", "bg": ["#f7fbff", "#e6f0fa", "#d2e2f2"], "deep": "#9ab4cf", "glow": "#ffffff",
             "title": "#8a1020", "ink": "#1f2a3a", "accent": "#2f6b3a", "frame": "#b0c4d8", "snow": "#9ab8d8"},
            {"name": "Navy", "bg": ["#081433", "#13275e", "#1c3678"], "deep": "#050c22", "glow": "#ffe0a0",
             "title": "#ffe2a6", "shine": _GOLD_SHINE, "ink": "#eef2ff", "accent": "#ffd66b", "frame": "#e2b866", "snow": "#ffffff"},
            {"name": "Burgundy", "bg": ["#2a0710", "#4d0f1f", "#61152a"], "deep": "#1c040a", "glow": "#ffd99a",
             "title": "#ffe2a6", "shine": _GOLD_SHINE, "ink": "#fff1f2", "accent": "#f0c97a", "frame": "#e2b866", "snow": "#ffffff"},
        ],
        "bg": [
            {"t": "grad"},
            {"t": "glow", "x": 540, "y": 390, "r": 460, "c": "@glow", "a": .35},
            {"t": "dots", "n": 60, "y1": 1350, "c": "#ffffff", "a": .35},
            {"t": "art", "items": [["wreath", 540, 400, 470]]},
        ],
        "fx": [
            {"t": "snow", "n": 70, "c": "@snow", "v": 40},
            {"t": "sparkles", "n": 12, "box": [200, 120, 880, 680], "c": "@accent"},
        ],
        "text": {"title": {"f": "vibes", "s": 116, "y": 820, "w": 820, "shine": True},
                 "body": {"f": "cormorant", "s": 46, "w": 680, "h": 240, "y": 910}, "from": {"y": 1180}},
    },
    # ------------------------------------------------------------------ special: a wish
    "dandelion": {
        "name": "Dandelion wish", "special": True, "calm": False,
        "art": ["dandelion", "seed"],
        "themes": [
            {"name": "Dusk", "bg": ["#1a0b2e", "#3d1a5b", "#7a3a78", "#b45c7a"], "deep": "#140822", "glow": "#ffd9b0",
             "title": "#fff0e0", "ink": "#fff4f6", "accent": "#ffd3a0", "frame": "#ffd3a0"},
            {"name": "Night", "bg": ["#050a22", "#0d1a45", "#1a2a66"], "deep": "#03061a", "glow": "#fff0c0",
             "title": "#ffe2a6", "shine": _GOLD_SHINE, "ink": "#eef2ff", "accent": "#f6d08c", "frame": "#f6d08c"},
            {"name": "Sky", "bg": ["#cfe6ff", "#a9d0f5", "#86b8ea"], "deep": "#4f86c0", "glow": "#ffffff",
             "title": "#0f3a6a", "ink": "#16263a", "accent": "#ffffff", "frame": "#ffffff"},
            {"name": "Peach", "bg": ["#ffe8d6", "#ffc9a8", "#f5a08a"], "deep": "#c0706a", "glow": "#fff3dc",
             "title": "#6a1f2e", "ink": "#3a1a20", "accent": "#ffffff", "frame": "#ffffff"},
        ],
        "bg": [
            {"t": "grad"},
            {"t": "dots", "n": 80, "y1": 1000, "c": "#ffffff", "a": .45},
            {"t": "glow", "x": 280, "y": 1000, "r": 420, "c": "@glow", "a": .3},
            {"t": "art", "pin": "x", "items": [["dandelion", 230, 1100, 430, -.15]]},
        ],
        "fx": [
            {"t": "float", "items": ["seed"], "n": 14, "size": [80, 130], "v": 30},
            {"t": "twinkle", "n": 50, "y1": 1000, "c": "#fff6dc"},
        ],
        "text": {"title": {"f": "vibes", "s": 124, "y": 520, "w": 820, "shine": True},
                 "body": {"f": "cormorant", "s": 46, "w": 660, "h": 240, "y": 620}, "from": {"y": 900}},
    },
    # ------------------------------------------------------------------ special: welcome to the team
    "welcome": {
        "name": "Bunting and plant", "special": True, "calm": False,
        "art": ["plant"],
        "themes": [
            {"name": "Fresh", "bg": ["#ffffff", "#f1faf5", "#e0f3e8"], "deep": "#9ccdb0", "glow": "#ffffff",
             "title": "#1f5a3a", "ink": "#1f2e26", "accent": "#f0a020", "frame": "#9ccdb0", "flags": ["#2f9a5a", "#f0a020", "#2a7fd0", "#e2453c"]},
            {"name": "Sunny", "bg": ["#fffbe6", "#fff1b8", "#ffe38a"], "deep": "#d9b02a", "glow": "#ffffff",
             "title": "#1c3f7a", "ink": "#3a2a10", "accent": "#e2453c", "frame": "#e2a32a", "flags": ["#2a7fd0", "#e2453c", "#ffffff", "#2f9a5a"]},
            {"name": "Navy", "bg": ["#0b1733", "#142a5c", "#1c3878"], "deep": "#070f22", "glow": "#ffe0a0",
             "title": "#ffe2a6", "shine": _GOLD_SHINE, "ink": "#eef2ff", "accent": "#ffd66b", "frame": "#e2b866", "flags": ["#ffd66b", "#ffffff", "#5ab8f0", "#ff7a8a"]},
            {"name": "Coral", "bg": ["#fff2ee", "#ffd9ce", "#ffbfae"], "deep": "#e08a7a", "glow": "#ffffff",
             "title": "#8a2a1c", "ink": "#3a1f18", "accent": "#2a8a7a", "frame": "#e59a7a", "flags": ["#2a8a7a", "#ffffff", "#f0a020", "#8a2a1c"]},
        ],
        "bg": [
            {"t": "grad"},
            {"t": "bunting", "y": 0, "dip": 80, "n": 11, "c": "@flags", "line": "@frame"},
            {"t": "glow", "x": 540, "y": 1100, "r": 460, "c": "@glow", "a": .4},
            {"t": "shadow", "x": 540, "y": 1290, "rx": 170, "ry": 18, "c": "#00000025"},
        ],
        "fx": [
            {"t": "sprites", "rock": .04, "items": [["plant", 540, 1090, 400]]},
            {"t": "confetti", "n": 30, "c": "@flags", "y0": 120, "y1": 1300, "v": 34},
            {"t": "sparkles", "n": 10, "box": [160, 160, 920, 700], "c": "@accent"},
        ],
        "text": {"title": {"f": "marcellus", "s": 92, "y": 460, "w": 820, "shine": True},
                 "body": {"f": "cormorant", "s": 46, "w": 680, "h": 240, "y": 560}, "from": {"y": 830}},
    },
    # ------------------------------------------------------------------ special: Thanksgiving
    "autumn": {
        "name": "Pumpkins and leaves", "special": True, "calm": False,
        "art": ["pumpkin", "rice", "maple", "maple2"],
        "themes": [
            {"name": "Harvest", "bg": ["#fff8ec", "#fbe9cc", "#f3d6a6"], "deep": "#d8a86a", "glow": "#ffffff",
             "title": "#8a3a0a", "ink": "#3a2410", "accent": "#c0601a", "frame": "#c0801a"},
            {"name": "Rust", "bg": ["#5a1f0a", "#7a2e12", "#8f3a18"], "deep": "#3a1205", "glow": "#ffd99a",
             "title": "#ffe2a6", "shine": _GOLD_SHINE, "ink": "#fff1e6", "accent": "#ffc07a", "frame": "#e2b866"},
            {"name": "Forest", "bg": ["#1a2e1a", "#263f24", "#30502c"], "deep": "#0e1a0e", "glow": "#ffd99a",
             "title": "#ffe2a6", "shine": _GOLD_SHINE, "ink": "#f4f8ec", "accent": "#ffb347", "frame": "#e2b866"},
            {"name": "Night", "bg": ["#140f1f", "#241a33", "#33243f"], "deep": "#0a0712", "glow": "#ffcf8a",
             "title": "#ffe2a6", "shine": _GOLD_SHINE, "ink": "#f6f0f8", "accent": "#ffb347", "frame": "#e2b866"},
        ],
        "bg": [
            {"t": "grad"},
            {"t": "glow", "x": 540, "y": 1100, "r": 520, "c": "@glow", "a": .45},
            {"t": "shadow", "x": 540, "y": 1280, "rx": 340, "ry": 24, "c": "#00000030"},
            {"t": "art", "pin": "x", "items": [["rice", 170, 1080, 380, -.15], ["rice", 910, 1080, 380, .15]]},
            {"t": "art", "items": [["pumpkin", 410, 1190, 340], ["pumpkin", 690, 1205, 300]]},
        ],
        "fx": [
            {"t": "float", "fall": True, "items": ["maple", "maple2"], "n": 12, "size": [50, 90], "v": 34},
            {"t": "sparkles", "n": 10, "box": [160, 160, 920, 700], "c": "@accent"},
        ],
        "text": {"title": {"f": "vibes", "s": 116, "y": 500, "w": 820, "shine": True},
                 "body": {"f": "cormorant", "s": 46, "w": 660, "h": 240, "y": 600}, "from": {"y": 880}},
    },
    # ------------------------------------------------------------------ special: Onam
    "onam": {
        "name": "Pookalam", "special": True, "calm": False,
        "art": ["marigold"],
        "themes": [
            {"name": "Kasavu", "bg": ["#fffbf0", "#fbf1da", "#f3e3bc"], "deep": "#d8bf8a", "glow": "#ffffff",
             "title": "#7a4a05", "ink": "#3a2c10", "accent": "#c0902a", "frame": "#c8a040",
             "rangoli": ["#ff8a1a", "#ffd23f", "#e2263a", "#ffffff", "#9b4dca"], "petal": ["#ff8a1a", "#ffd23f", "#e2263a"]},
            {"name": "Green", "bg": ["#0e3320", "#17502f", "#20663c"], "deep": "#072014", "glow": "#ffe0a0",
             "title": "#ffe2a6", "shine": _GOLD_SHINE, "ink": "#f1fff4", "accent": "#ffd27a", "frame": "#e2b866",
             "rangoli": ["#ff8a1a", "#ffd23f", "#e2263a", "#ffffff", "#9b4dca"], "petal": ["#ff8a1a", "#ffd23f", "#ffffff"]},
            {"name": "Maroon", "bg": ["#2a0508", "#5c0c16", "#7a1620"], "deep": "#1c0305", "glow": "#ffb347",
             "title": "#ffe2a6", "shine": _GOLD_SHINE, "ink": "#fff1e6", "accent": "#f6d08c", "frame": "#e9c27a",
             "rangoli": ["#ff8a1a", "#ffd23f", "#ffffff", "#f48aa0", "#9b4dca"], "petal": ["#ff8a1a", "#ffd23f", "#ffffff"]},
            {"name": "Saffron", "bg": ["#fff1d6", "#ffd99a", "#ffbf5c"], "deep": "#c77a1a", "glow": "#ffffff",
             "title": "#7a2e05", "ink": "#3d1f05", "accent": "#a0460a", "frame": "#a0460a",
             "rangoli": ["#e2263a", "#ffffff", "#9b4dca", "#2f9a5a", "#ffd23f"], "petal": ["#e2263a", "#ffffff", "#9b4dca"]},
        ],
        "bg": [
            {"t": "grad"},
            {"t": "glow", "x": 540, "y": 640, "r": 560, "c": "@glow", "a": .35},
            {"t": "rangoli", "x": 540, "y": 1195, "r": 400, "rings": 5, "squash": .4, "c": "@rangoli"},
            {"t": "frame", "c": "@frame"},
        ],
        "fx": [
            {"t": "sprites", "hang": .04, "pin": "x", "cord": "@frame", "items": [["marigold", 70, 280, 120, .5], ["marigold", 180, 210, 110, .5], ["marigold", 290, 160, 100, .5], ["marigold", 790, 160, 100, .5], ["marigold", 900, 210, 110, .5], ["marigold", 1010, 280, 120, .5]]},
            {"t": "petals", "n": 12, "c": "@petal", "v": 26},
        ],
        "text": {"title": {"f": "vibes", "s": 128, "y": 560, "w": 820, "shine": True},
                 "body": {"f": "cormorant", "s": 46, "w": 680, "h": 240, "y": 660}, "from": {"y": 940}},
    },
    # ------------------------------------------------------------------ special: Navratri
    "navratri": {
        "name": "Dandiya and garba", "special": True, "calm": False,
        "art": ["dandiya", "garbi"],
        "themes": [
            {"name": "Rani pink", "bg": ["#4a0630", "#7a0c4e", "#a01868"], "deep": "#2a0320", "glow": "#ffd27a",
             "title": "#ffe2a6", "shine": _GOLD_SHINE, "ink": "#fff0f8", "accent": "#ffd27a", "frame": "#e2b866"},
            {"name": "Peacock", "bg": ["#032a3a", "#064a5e", "#0a6478"], "deep": "#011a24", "glow": "#ffd27a",
             "title": "#ffe2a6", "shine": _GOLD_SHINE, "ink": "#e9fbff", "accent": "#7fe0a0", "frame": "#e2b866"},
            {"name": "Saffron", "bg": ["#fff1d6", "#ffd99a", "#ffbf5c"], "deep": "#c77a1a", "glow": "#ffffff",
             "title": "#8a0f4a", "ink": "#3d1f05", "accent": "#c0245a", "frame": "#a0460a"},
            {"name": "Night", "bg": ["#0b0a26", "#1d1a4a", "#2c2868"], "deep": "#06051a", "glow": "#ffb347",
             "title": "#ffe2a6", "shine": _GOLD_SHINE, "ink": "#eef0ff", "accent": "#ff7ab8", "frame": "#e2b866"},
        ],
        "bg": [
            {"t": "grad"},
            {"t": "dots", "n": 60, "y1": 1350, "c": "@accent", "a": .4},
            {"t": "glow", "x": 540, "y": 1100, "r": 480, "c": "@glow", "a": .45},
            {"t": "art", "items": [["garbi", 540, 1120, 400]]},
        ],
        "fx": [
            {"t": "sprites", "rock": .14, "pin": "x", "items": [["dandiya", 180, 1100, 360, -.1], ["dandiya", 900, 1100, 360, .1]]},
            {"t": "sparkles", "n": 14, "box": [200, 900, 880, 1300], "c": "@glow"},
            {"t": "confetti", "n": 28, "c": ["#e2263a", "#ffd23f", "#2f9a5a", "#2a7fd0", "#ff8a1a", "#e0508a"], "y0": 60, "y1": 880, "v": 32},
        ],
        "text": {"title": {"f": "vibes", "s": 124, "y": 480, "w": 820, "shine": True},
                 "body": {"f": "cormorant", "s": 46, "w": 680, "h": 240, "y": 580}, "from": {"y": 860}},
    },
    # ------------------------------------------------------------------ special: Raksha Bandhan
    "rakhi": {
        "name": "Rakhi", "special": True, "calm": False,
        "art": ["rakhi"],
        "themes": [
            {"name": "Saffron", "bg": ["#fff4e0", "#ffe0b0", "#ffc980"], "deep": "#d98a2a", "glow": "#ffffff",
             "title": "#8a1f0c", "ink": "#3d1a0a", "accent": "#c0301a", "frame": "#c0801a", "petal": ["#ff8a1a", "#ffd23f", "#e2263a"]},
            {"name": "Rose", "bg": ["#fff0f4", "#ffd6e2", "#f8b8cc"], "deep": "#d88aa4", "glow": "#ffffff",
             "title": "#8a1a40", "ink": "#3a1a26", "accent": "#c0245a", "frame": "#d08aa0", "petal": ["#ff8a1a", "#ffd23f", "#e2263a"]},
            {"name": "Royal", "bg": ["#1a0a3a", "#2e1466", "#3f1e80"], "deep": "#10052a", "glow": "#ffd27a",
             "title": "#ffe2a6", "shine": _GOLD_SHINE, "ink": "#f6f0ff", "accent": "#ffd27a", "frame": "#e2b866", "petal": ["#ff8a1a", "#ffd23f", "#ffffff"]},
            {"name": "Cream", "bg": ["#fffcf2", "#f8f0dc", "#efe2c0"], "deep": "#d2bf90", "glow": "#ffffff",
             "title": "#7a3a0a", "ink": "#3a2c18", "accent": "#b0301a", "frame": "#c8a050", "petal": ["#ff8a1a", "#ffd23f", "#e2263a"]},
        ],
        "bg": [
            {"t": "grad"},
            {"t": "frame", "c": "@frame"},
            {"t": "glow", "x": 540, "y": 380, "r": 480, "c": "@glow", "a": .45},
        ],
        "fx": [
            {"t": "sprites", "bob": [12, .7], "items": [["rakhi", 540, 390, 860]]},
            {"t": "petals", "n": 12, "c": "@petal", "v": 26},
            {"t": "sparkles", "n": 12, "box": [160, 200, 920, 600], "c": "@accent"},
        ],
        "text": {"title": {"f": "vibes", "s": 116, "y": 720, "w": 820},
                 "body": {"f": "cormorant", "s": 46, "w": 680, "h": 260, "y": 820}, "from": {"y": 1120}},
    },
    # ------------------------------------------------------------------ special: Lohri
    "lohri": {
        "name": "Bonfire", "special": True, "calm": False,
        "art": ["logs"],
        "themes": [
            {"name": "Night", "bg": ["#050a22", "#0d1a45", "#1a2a66"], "deep": "#03061a", "glow": "#ffb347",
             "title": "#ffe2a6", "shine": _GOLD_SHINE, "ink": "#eef2ff", "accent": "#ffb347", "frame": "#e2b866"},
            {"name": "Dusk", "bg": ["#1a0b2e", "#3d1a5b", "#7a3a78", "#b45c7a"], "deep": "#140822", "glow": "#ffb347",
             "title": "#fff0e0", "ink": "#fff4f6", "accent": "#ffd3a0", "frame": "#ffd3a0"},
            {"name": "Maroon", "bg": ["#1c0305", "#3a0810", "#5c0c16"], "deep": "#100203", "glow": "#ffb347",
             "title": "#ffe2a6", "shine": _GOLD_SHINE, "ink": "#fff1e6", "accent": "#ffc07a", "frame": "#e9c27a"},
            {"name": "Smoky", "bg": ["#15171c", "#23262e", "#30333c"], "deep": "#0c0d10", "glow": "#ffb347",
             "title": "#ffe2a6", "shine": _GOLD_SHINE, "ink": "#f1f1f4", "accent": "#ffb347", "frame": "#c9a45a"},
        ],
        "bg": [
            {"t": "grad"},
            {"t": "dots", "n": 90, "y1": 800, "c": "#ffffff", "a": .45},
            {"t": "glow", "x": 540, "y": 1100, "r": 560, "c": "@glow", "a": .3},
            {"t": "art", "items": [["logs", 540, 1200, 440]]},
        ],
        "fx": [
            {"t": "bonfire", "x": 540, "y": 1195, "w": 270, "h": 280, "n": 28},
            {"t": "twinkle", "n": 50, "y1": 800, "c": "#fff6dc"},
        ],
        "text": {"title": {"f": "vibes", "s": 124, "y": 420, "w": 820, "shine": True},
                 "body": {"f": "cormorant", "s": 46, "w": 680, "h": 220, "y": 515}, "from": {"y": 750}},
    },
    # ------------------------------------------------------------------ special: Vaisakhi
    "vaisakhi": {
        "name": "Wheat and dhol", "special": True, "calm": False,
        "art": ["wheat", "dhol"],
        "themes": [
            {"name": "Golden", "bg": ["#fff8e0", "#ffe9a8", "#ffd870"], "deep": "#d9a520", "glow": "#ffffff",
             "title": "#7a3a05", "ink": "#3a2605", "accent": "#a0500a", "frame": "#a0500a", "field": "#e0b23a", "grain": ["#e8b838", "#f6d36a", "#c9902a"]},
            {"name": "Kesri", "bg": ["#ffe9cc", "#ffc888", "#ffa94a"], "deep": "#d9701a", "glow": "#fff3dc",
             "title": "#0b2a6a", "ink": "#2a1a05", "accent": "#0b2a6a", "frame": "#0b2a6a", "field": "#e09a3a", "grain": ["#ffd36a", "#fff0b0", "#e8a838"]},
            {"name": "Sky", "bg": ["#e6f3ff", "#c6e2fb", "#a6d0f3"], "deep": "#5f95d0", "glow": "#ffffff",
             "title": "#7a3a05", "ink": "#1a2740", "accent": "#e0a020", "frame": "#a0500a", "field": "#e0b23a", "grain": ["#e8b838", "#f6d36a", "#c9902a"]},
            {"name": "Green", "bg": ["#0e3320", "#17502f", "#20663c"], "deep": "#072014", "glow": "#ffe0a0",
             "title": "#ffe2a6", "shine": _GOLD_SHINE, "ink": "#f1fff4", "accent": "#ffd27a", "frame": "#e2b866", "field": "#c9a03a", "grain": ["#e8b838", "#ffd36a", "#fff0b0"]},
        ],
        "bg": [
            {"t": "grad"},
            {"t": "rays", "x": 540, "y": 980, "n": 36, "c": "#ffffff12"},
            {"t": "glow", "x": 540, "y": 1000, "r": 540, "c": "@glow", "a": .45},
            {"t": "hills", "c": "@field"},
            {"t": "shadow", "x": 540, "y": 1270, "rx": 260, "ry": 22, "c": "#00000030"},
            {"t": "art", "items": [["dhol", 540, 1160, 520]]},
        ],
        "fx": [
            {"t": "sprites", "rock": .06, "pin": "x", "items": [["wheat", 160, 1040, 360, -.12], ["wheat", 920, 1040, 360, .12]]},
            {"t": "petals", "n": 12, "c": "@grain", "v": 24},
            {"t": "sparkles", "n": 10, "box": [160, 160, 920, 640], "c": "@accent"},
        ],
        "text": {"title": {"f": "vibes", "s": 124, "y": 480, "w": 820},
                 "body": {"f": "cormorant", "s": 46, "w": 660, "h": 240, "y": 580}, "from": {"y": 860}},
    },
    # ------------------------------------------------------------------ special: Nowruz
    "nowruz": {
        "name": "Haft-sin", "special": True, "calm": False,
        "art": ["sabzeh", "fishbowl", "egg2"],
        "themes": [
            {"name": "Spring", "bg": ["#f2fbf4", "#dcf3e2", "#c4ead0"], "deep": "#7cc69a", "glow": "#ffffff",
             "title": "#1f6a3a", "ink": "#1f3326", "accent": "#e07aa0", "frame": "#7cc69a", "petal": ["#f7c6d8", "#ffffff", "#f4a6c0"]},
            {"name": "Turquoise", "bg": ["#04323a", "#07505c", "#0a6a78"], "deep": "#022024", "glow": "#fff0c0",
             "title": "#ffe2a6", "shine": _GOLD_SHINE, "ink": "#e9fbff", "accent": "#ffd27a", "frame": "#e2b866", "petal": ["#f7c6d8", "#ffffff", "#f4a6c0"]},
            {"name": "Rose", "bg": ["#fff0f4", "#ffd6e2", "#f8b8cc"], "deep": "#d88aa4", "glow": "#ffffff",
             "title": "#7a1a40", "ink": "#3a1a26", "accent": "#2f9a5a", "frame": "#d08aa0", "petal": ["#ffffff", "#f7c6d8", "#ffe9f0"]},
            {"name": "Ivory", "bg": ["#fffdf7", "#f7f0e1", "#efe4cc"], "deep": "#dcc9a0", "glow": "#ffffff",
             "title": "#0a5060", "ink": "#2a2c28", "accent": "#c0406a", "frame": "#b98a3a", "petal": ["#f7c6d8", "#ffffff", "#f4a6c0"]},
        ],
        "bg": [
            {"t": "grad"},
            {"t": "glow", "x": 540, "y": 1100, "r": 520, "c": "@glow", "a": .5},
            {"t": "shadow", "x": 540, "y": 1285, "rx": 380, "ry": 24, "c": "#00000025"},
            {"t": "art", "items": [["sabzeh", 350, 1150, 360], ["fishbowl", 730, 1140, 330], ["egg2", 545, 1235, 130, -.15]]},
        ],
        "fx": [
            {"t": "petals", "n": 14, "c": "@petal", "v": 24},
            {"t": "sparkles", "n": 10, "box": [160, 160, 920, 640], "c": "@accent"},
            {"t": "light", "n": 2, "c": "@glow", "a": .2},
        ],
        "text": {"title": {"f": "vibes", "s": 124, "y": 480, "w": 820, "shine": True},
                 "body": {"f": "cormorant", "s": 46, "w": 680, "h": 240, "y": 580}, "from": {"y": 860}},
    },
    # ------------------------------------------------------------------ special: Labour Day
    "labour": {
        "name": "Gear and laurel", "special": True, "calm": False,
        "art": ["gear"],
        "themes": [
            {"name": "Navy", "bg": ["#0a1733", "#142a5c", "#1c3878"], "deep": "#060e22", "glow": "#ffe0a0",
             "title": "#ffe2a6", "shine": _GOLD_SHINE, "ink": "#eef2ff", "accent": "#ffd66b", "frame": "#e2b866"},
            {"name": "Red", "bg": ["#5a0a10", "#8a1018", "#a0161e"], "deep": "#3a0508", "glow": "#ffd27a",
             "title": "#ffe2a6", "shine": _GOLD_SHINE, "ink": "#fff1ee", "accent": "#ffd27a", "frame": "#e9c27a"},
            {"name": "Steel", "bg": ["#eef1f5", "#dde2ea", "#c8d0dc"], "deep": "#9aa6b8", "glow": "#ffffff",
             "title": "#1c2a4a", "ink": "#25303a", "accent": "#c0301a", "frame": "#8a96a8"},
            {"name": "Olive", "bg": ["#1f2614", "#2f3a1e", "#3e4a28"], "deep": "#12160b", "glow": "#ffe0a0",
             "title": "#ffe2a6", "shine": _GOLD_SHINE, "ink": "#f4f6ec", "accent": "#ffd27a", "frame": "#c9a45a"},
        ],
        "bg": [
            {"t": "grad"},
            {"t": "rays", "x": 540, "y": 380, "n": 36, "c": "#ffffff0c"},
            {"t": "glow", "x": 540, "y": 380, "r": 460, "c": "@glow", "a": .35},
            {"t": "frame", "c": "@frame"},
        ],
        "fx": [
            {"t": "sprites", "rock": .2, "items": [["gear", 540, 380, 420]]},
            {"t": "sparkles", "n": 14, "box": [180, 120, 900, 640], "c": "@accent"},
            {"t": "light", "n": 2, "c": "@glow", "a": .14},
        ],
        "text": {"title": {"f": "marcellus", "s": 100, "y": 760, "w": 820, "shine": True},
                 "body": {"f": "cormorant", "s": 46, "w": 680, "h": 240, "y": 850}, "from": {"y": 1140}},
    },
    # ------------------------------------------------------------------ special: Thaipusam
    "thaipusam": {
        "name": "Peacock feather and vel", "special": True, "calm": False,
        "art": ["feather", "vel"],
        "themes": [
            {"name": "Saffron", "bg": ["#fff1d6", "#ffd99a", "#ffbf5c"], "deep": "#c77a1a", "glow": "#ffffff",
             "title": "#7a2e05", "ink": "#3d1f05", "accent": "#a0460a", "frame": "#a0460a", "petal": ["#ff8a1a", "#ffd23f", "#e2431a"]},
            {"name": "Peacock", "bg": ["#032a3a", "#064a5e", "#0a6478"], "deep": "#011a24", "glow": "#ffd27a",
             "title": "#ffe2a6", "shine": _GOLD_SHINE, "ink": "#e9fbff", "accent": "#ffd27a", "frame": "#e2b866", "petal": ["#ff8a1a", "#ffd23f", "#ffffff"]},
            {"name": "Maroon", "bg": ["#2a0508", "#5c0c16", "#7a1620"], "deep": "#1c0305", "glow": "#ffb347",
             "title": "#ffe2a6", "shine": _GOLD_SHINE, "ink": "#fff1e6", "accent": "#f6d08c", "frame": "#e9c27a", "petal": ["#ff8a1a", "#ffd23f", "#ffffff"]},
            {"name": "Cream", "bg": ["#fffbf0", "#fbf1da", "#f3e3bc"], "deep": "#d8bf8a", "glow": "#ffffff",
             "title": "#7a3a05", "ink": "#3a2c10", "accent": "#c0601a", "frame": "#c8a040", "petal": ["#ff8a1a", "#ffd23f", "#e2431a"]},
        ],
        "bg": [
            {"t": "grad"},
            {"t": "rays", "x": 540, "y": 1050, "n": 36, "c": "#ffffff10"},
            {"t": "glow", "x": 540, "y": 1050, "r": 500, "c": "@glow", "a": .45},
            {"t": "art", "items": [["vel", 540, 1080, 190]]},
        ],
        "fx": [
            {"t": "sprites", "rock": .07, "pin": "x", "items": [["feather", 190, 1060, 240, -.35], ["feather", 300, 1110, 210, -.15], ["feather", 890, 1060, 240, .35], ["feather", 780, 1110, 210, .15]]},
            {"t": "petals", "n": 12, "c": "@petal", "v": 24},
            {"t": "sparkles", "n": 10, "box": [160, 160, 920, 640], "c": "@accent"},
        ],
        "text": {"title": {"f": "vibes", "s": 120, "y": 440, "w": 820},
                 "body": {"f": "cormorant", "s": 46, "w": 660, "h": 220, "y": 540}, "from": {"y": 780}},
    },
    # ------------------------------------------------------------------ special: Ugadi
    "ugadi": {
        "name": "Mango leaves and neem", "special": True, "calm": False,
        "art": ["mangoleaf", "neem", "brassbowl"],
        "themes": [
            {"name": "Leaf green", "bg": ["#0e3320", "#17502f", "#20663c"], "deep": "#072014", "glow": "#ffe0a0",
             "title": "#ffe2a6", "shine": _GOLD_SHINE, "ink": "#f1fff4", "accent": "#ffd27a", "frame": "#e2b866"},
            {"name": "Turmeric", "bg": ["#fffbe6", "#ffeeaa", "#ffdd66"], "deep": "#d9a520", "glow": "#ffffff",
             "title": "#1f5a2a", "ink": "#3d2a05", "accent": "#a0500a", "frame": "#a0500a"},
            {"name": "Cream", "bg": ["#fffbf0", "#fbf1da", "#f3e3bc"], "deep": "#d8bf8a", "glow": "#ffffff",
             "title": "#7a3a05", "ink": "#3a2c10", "accent": "#2f7a2a", "frame": "#c8a040"},
            {"name": "Maroon", "bg": ["#2a0508", "#5c0c16", "#7a1620"], "deep": "#1c0305", "glow": "#ffb347",
             "title": "#ffe2a6", "shine": _GOLD_SHINE, "ink": "#fff1e6", "accent": "#f6d08c", "frame": "#e9c27a"},
        ],
        "bg": [
            {"t": "grad"},
            {"t": "glow", "x": 540, "y": 1100, "r": 500, "c": "@glow", "a": .45},
            {"t": "shadow", "x": 540, "y": 1270, "rx": 260, "ry": 22, "c": "#00000030"},
            {"t": "art", "items": [["brassbowl", 540, 1190, 500]]},
        ],
        "fx": [
            {"t": "sprites", "hang": .02, "pin": "x", "cord": "@frame", "items": [["mangoleaf", 60, 147, 70, .05], ["mangoleaf", 140, 138, 70, .05], ["mangoleaf", 220, 128, 70, .05], ["mangoleaf", 300, 118, 70, .05], ["mangoleaf", 380, 109, 70, .05], ["mangoleaf", 460, 99, 70, .05], ["mangoleaf", 540, 90, 70, .05], ["mangoleaf", 620, 99, 70, .05], ["mangoleaf", 700, 109, 70, .05], ["mangoleaf", 780, 118, 70, .05], ["mangoleaf", 860, 128, 70, .05], ["mangoleaf", 940, 138, 70, .05], ["mangoleaf", 1020, 147, 70, .05]]},
            {"t": "float", "fall": True, "items": ["neem"], "n": 10, "size": [60, 90], "v": 28},
            {"t": "sparkles", "n": 10, "box": [160, 900, 920, 1280], "c": "@accent"},
        ],
        "text": {"title": {"f": "vibes", "s": 124, "y": 500, "w": 820, "shine": True},
                 "body": {"f": "cormorant", "s": 46, "w": 680, "h": 240, "y": 600}, "from": {"y": 880}},
    },
    # ------------------------------------------------------------------ special: Puthandu
    "puthandu": {
        "name": "Fruit tray and kolam", "special": True, "calm": False,
        "art": ["fruittray", "marigold"],
        "themes": [
            {"name": "Sunrise", "bg": ["#fff3d6", "#ffd98a", "#ffb255", "#f08a3a"], "deep": "#b8532a", "glow": "#fff6cf",
             "title": "#8a1f0c", "ink": "#3d1a0a", "accent": "#a8360f", "frame": "#c06a1e", "chalk": "#ffffff"},
            {"name": "Turmeric", "bg": ["#fffbe6", "#ffeeaa", "#ffdd66"], "deep": "#d9a520", "glow": "#ffffff",
             "title": "#8a3a00", "ink": "#3d2a05", "accent": "#a0500a", "frame": "#c08a1e", "chalk": "#ffffff"},
            {"name": "Banana leaf", "bg": ["#0a3a1c", "#14592c", "#1d7038", "#0f4422"], "deep": "#062612", "glow": "#ffd27a",
             "title": "#ffe2a6", "shine": _GOLD_SHINE, "ink": "#f4fff0", "accent": "#f6d08c", "frame": "#e9c27a", "chalk": "#ffffff"},
            {"name": "Maroon", "bg": ["#2a0508", "#5c0c16", "#7a1620", "#3d070d"], "deep": "#1c0305", "glow": "#ffb347",
             "title": "#ffe2a6", "shine": _GOLD_SHINE, "ink": "#fff1e6", "accent": "#f6d08c", "frame": "#e9c27a", "chalk": "#fff3e0"},
        ],
        "bg": [
            {"t": "grad"},
            {"t": "glow", "x": 540, "y": 1080, "r": 520, "c": "@glow", "a": .5},
            {"t": "kolam", "x": 540, "y": 1250, "g": 56, "n": 5, "squash": .32, "c": "@chalk", "a": .8},
            {"t": "art", "items": [["fruittray", 540, 1140, 560]]},
        ],
        "fx": [
            {"t": "sprites", "hang": .04, "pin": "x", "cord": "@frame", "items": [["marigold", 70, 280, 120, .5], ["marigold", 180, 210, 110, .5], ["marigold", 290, 160, 100, .5], ["marigold", 790, 160, 100, .5], ["marigold", 900, 210, 110, .5], ["marigold", 1010, 280, 120, .5]]},
            {"t": "sparkles", "n": 12, "box": [160, 880, 920, 1280], "c": "@accent"},
            {"t": "light", "n": 2, "c": "@glow", "a": .2},
        ],
        "text": {"title": {"f": "vibes", "s": 112, "y": 490, "w": 840, "shine": True},
                 "body": {"f": "cormorant", "s": 46, "w": 680, "h": 240, "y": 590}, "from": {"y": 860}},
    },
    # ------------------------------------------------------------------ special: Hanukkah
    "hanukkah": {
        "name": "Menorah", "special": True, "calm": False,
        "art": ["menorah", "dreidel"],
        "themes": [
            {"name": "Midnight", "bg": ["#050a22", "#0d1a45", "#1a2a66"], "deep": "#03061a", "glow": "#ffe0a0",
             "title": "#ffe2a6", "shine": _GOLD_SHINE, "ink": "#eef2ff", "accent": "#f6d08c", "frame": "#f6d08c"},
            {"name": "Silver", "bg": ["#f6f8fc", "#e6ecf6", "#d2dcec"], "deep": "#9aaac4", "glow": "#fff6e0",
             "title": "#1c3a78", "ink": "#1f2a3d", "accent": "#2a6fd0", "frame": "#9aaac4"},
            {"name": "Royal", "bg": ["#0b1a4a", "#15307a", "#1f4096"], "deep": "#071030", "glow": "#ffe0a0",
             "title": "#ffffff", "ink": "#eef2ff", "accent": "#ffd66b", "frame": "#c8d4ee"},
            {"name": "Teal", "bg": ["#03171a", "#07343b", "#0e5059"], "deep": "#021012", "glow": "#fff0c0",
             "title": "#ffe2a6", "shine": _GOLD_SHINE, "ink": "#e9fbf8", "accent": "#f6d08c", "frame": "#f6d08c"},
        ],
        "bg": [
            {"t": "grad"},
            {"t": "dots", "n": 80, "y1": 1350, "c": "#ffffff", "a": .4},
            {"t": "glow", "x": 540, "y": 1000, "r": 460, "c": "@glow", "a": .3},
            {"t": "art", "items": [["menorah", 540, 1090, 520]]},
        ],
        "fx": [
            {"t": "flames", "at": [[499, 1002], [581, 1002], [458, 1002], [622, 1002], [417, 1002], [663, 1002], [377, 1002], [703, 1002], [540, 967]], "c": "#ffb347"},
            {"t": "sprites", "rock": .15, "items": [["dreidel", 870, 1240, 130, .1]]},
            {"t": "twinkle", "n": 50, "y1": 900, "c": "#fff6dc"},
        ],
        "text": {"title": {"f": "vibes", "s": 124, "y": 460, "w": 820, "shine": True},
                 "body": {"f": "cormorant", "s": 46, "w": 680, "h": 220, "y": 560}, "from": {"y": 800}},
    },
    # ------------------------------------------------------------------ special: Rosh Hashanah
    "roshhashanah": {
        "name": "Apples and honey", "special": True, "calm": False,
        "art": ["honey", "apple", "pomegranate"],
        "themes": [
            {"name": "Honey", "bg": ["#fffaea", "#fff0c2", "#ffe08a"], "deep": "#e0b040", "glow": "#ffffff",
             "title": "#7a3a05", "ink": "#3a2c10", "accent": "#c0301a", "frame": "#c8902a"},
            {"name": "Pomegranate", "bg": ["#3a0610", "#5c0c1c", "#7a1428"], "deep": "#24030a", "glow": "#ffd27a",
             "title": "#ffe2a6", "shine": _GOLD_SHINE, "ink": "#fff1f2", "accent": "#ffd27a", "frame": "#e9c27a"},
            {"name": "Ivory", "bg": ["#fffdf7", "#f7f0e1", "#efe4cc"], "deep": "#dcc9a0", "glow": "#ffffff",
             "title": "#1c3a78", "ink": "#2a2c28", "accent": "#b5122a", "frame": "#b98a3a"},
            {"name": "Navy", "bg": ["#081433", "#13275e", "#1c3678"], "deep": "#050c22", "glow": "#ffe0a0",
             "title": "#ffe2a6", "shine": _GOLD_SHINE, "ink": "#eef2ff", "accent": "#ffd66b", "frame": "#e2b866"},
        ],
        "bg": [
            {"t": "grad"},
            {"t": "frame", "c": "@frame"},
            {"t": "glow", "x": 540, "y": 1100, "r": 500, "c": "@glow", "a": .5},
            {"t": "shadow", "x": 540, "y": 1275, "rx": 360, "ry": 24, "c": "#00000028"},
            {"t": "art", "items": [["honey", 540, 1110, 330], ["apple", 320, 1190, 230], ["pomegranate", 770, 1190, 240]]},
        ],
        "fx": [
            {"t": "sparkles", "n": 12, "box": [160, 160, 920, 640], "c": "@accent"},
            {"t": "light", "n": 2, "c": "@glow", "a": .2},
            {"t": "specks", "n": 14, "c": "@accent", "v": 12},
        ],
        "text": {"title": {"f": "vibes", "s": 128, "y": 480, "w": 820, "shine": True},
                 "body": {"f": "cormorant", "s": 46, "w": 680, "h": 240, "y": 580}, "from": {"y": 850}},
    },
    # ------------------------------------------------------------------ special: Independence Day (any country)
    "independence": {
        "name": "Fireworks and stars", "special": True, "calm": False,
        "art": ["star"],
        "themes": [
            {"name": "Night", "bg": ["#040a24", "#0b1a4a", "#15296a"], "deep": "#030718", "glow": "#ffcc66",
             "title": "#ffe2a6", "shine": _GOLD_SHINE, "ink": "#f1f5ff", "accent": "#ffcc00", "frame": "#ffcc00"},
            {"name": "Navy", "bg": ["#0a1733", "#142a5c", "#1c3878"], "deep": "#060e22", "glow": "#ffe0a0",
             "title": "#ffffff", "ink": "#eef2ff", "accent": "#ff5a5a", "frame": "#ffffff"},
            {"name": "Crimson", "bg": ["#3a0206", "#6e0510", "#8c0a16"], "deep": "#240104", "glow": "#ffcc66",
             "title": "#ffe2a6", "shine": _GOLD_SHINE, "ink": "#fff1f0", "accent": "#ffcc00", "frame": "#ffcc00"},
            {"name": "Emerald", "bg": ["#04211a", "#0b3d30", "#0f4f3e"], "deep": "#021510", "glow": "#ffd99a",
             "title": "#ffe2a6", "shine": _GOLD_SHINE, "ink": "#effff8", "accent": "#ffffff", "frame": "#e2b866"},
        ],
        "bg": [
            {"t": "grad"},
            {"t": "glow", "x": 540, "y": 600, "r": 600, "c": "@glow", "a": .2},
            {"t": "dots", "n": 80, "y1": 900, "c": "#ffffff", "a": .45},
            {"t": "city", "base": 1200},
        ],
        "fx": [
            {"t": "fireworks", "p": 7.2, "b": [[230, 290, 180, "#ffcc33", "#fff6d0", 38, 0], [850, 250, 200, "#ffffff", "#ffffff", 40, 3.6],
                                              [540, 190, 130, "#ff5a5a", "#ffe0e0", 30, 1.2], [140, 470, 100, "#5a9dff", "#e0ecff", 24, 4.8],
                                              [950, 450, 105, "#ffcc33", "#fff6d0", 24, 2.4]]},
            {"t": "sprites", "twinkle": True, "items": [["star", 170, 900, 60], ["star", 910, 880, 70], ["star", 820, 1010, 46], ["star", 260, 1020, 50]]},
            {"t": "confetti", "n": 30, "c": ["@accent", "#ffffff", "@frame", "#5a9dff"], "y0": 90, "y1": 1300, "v": 36},
        ],
        "text": {"title": {"f": "marcellus", "s": 88, "y": 620, "w": 840, "shine": True},
                 "body": {"f": "cormorant", "s": 46, "w": 660, "h": 240, "y": 710}, "from": {"y": 990}},
    },
    # ------------------------------------------------------------------ shared: balloons
    "balloons": {
        "name": "Balloons", "special": False, "calm": False,
        "art": ["b1", "b2", "b3", "b4", "b5"],
        "themes": [
            {"name": "Sunshine", "bg": ["#fff8e1", "#ffefc2", "#ffe19a"], "deep": "#f4c96a", "glow": "#ffffff",
             "title": "#c2410c", "ink": "#4a2a10", "accent": "#b4540f", "frame": "#e0a23a"},
            {"name": "Sky", "bg": ["#eef6ff", "#d9ebff", "#bcd9fb"], "deep": "#8fb8ea", "glow": "#ffffff",
             "title": "#1d4ed8", "ink": "#172b4d", "accent": "#2563eb", "frame": "#7aa6e0"},
            {"name": "Blush", "bg": ["#fff1f5", "#ffdbe6", "#fbc3d4"], "deep": "#e9a0b6", "glow": "#ffffff",
             "title": "#be185d", "ink": "#4b1730", "accent": "#c02668", "frame": "#e58aa8"},
            {"name": "Cherry", "bg": ["#8f1136", "#c9244f", "#e0476a"], "deep": "#6d0c29", "glow": "#ffd9a0",
             "title": "#fff6e6", "ink": "#fff6ea", "accent": "#ffe08a", "frame": "#ffffff"},
        ],
        "bg": [
            {"t": "grad"},
            {"t": "glow", "x": 540, "y": 700, "r": 560, "c": "@glow", "a": .55},
            {"t": "bunting", "y": 0, "dip": 70, "n": 9, "c": ["#ff8a5c", "#ffc22e", "#22b8b0", "#7a4fd0"], "line": "@frame"},
        ],
        "fx": [
            {"t": "sprites", "bob": [24, .7], "sway": 9, "pin": "x", "string": {"dy": .58, "len": 260, "c": "@frame"},
             "items": [["b5", 120, 470, 200], ["b2", 66, 760, 220], ["b4", 190, 1010, 200], ["b1", 90, 1230, 180],
                       ["b3", 958, 470, 200], ["b1", 1014, 760, 220], ["b2", 890, 1010, 200], ["b4", 990, 1230, 180]]},
            {"t": "confetti", "n": 40, "c": ["#ff8a5c", "#ffc22e", "#22b8b0", "#7a4fd0"], "y0": 90, "y1": 1330, "v": 40},
        ],
        "text": {"title": {"f": "pacifico", "s": 96, "y": 470, "w": 600},
                 "body": {"f": "nunito", "s": 38, "w": 540, "h": 300, "y": 570}, "from": {"y": 980}},
    },
    # ------------------------------------------------------------------ shared: ribbon and gift
    "gift": {
        "name": "Ribbon and gift", "special": False, "calm": False,
        "art": ["gift", "gift2"],
        "themes": [
            {"name": "Ruby", "bg": ["#5e0b1c", "#8a1a2f", "#6e1224"], "deep": "#44070f", "glow": "#ffcf8a",
             "title": "#ffe2a6", "shine": _GOLD_SHINE, "ink": "#fff1e8", "accent": "#f6d08c", "frame": "#e9c27a", "gift": "gift2"},
            {"name": "Gold", "bg": ["#fffaf0", "#f8ecd2", "#efdcb4"], "deep": "#d9bd86", "glow": "#ffffff",
             "title": "#8a5a12", "ink": "#3e2c12", "accent": "#a26a14", "frame": "#c99a45", "gift": "gift"},
            {"name": "Mint", "bg": ["#f0fbf7", "#d8f3ea", "#bde8da"], "deep": "#8fd2bd", "glow": "#ffffff",
             "title": "#0f766e", "ink": "#123c33", "accent": "#0d8a7f", "frame": "#5fb9a5", "gift": "gift"},
            {"name": "Navy", "bg": ["#0b1733", "#16285a", "#0e1d42"], "deep": "#070f24", "glow": "#9ab8ff",
             "title": "#ffe2a6", "shine": _GOLD_SHINE, "ink": "#f1f5ff", "accent": "#f6d08c", "frame": "#e9c27a", "gift": "gift"},
        ],
        "bg": [
            {"t": "grad"},
            {"t": "glow", "x": 540, "y": 1050, "r": 560, "c": "@glow", "a": .4},
            {"t": "bokeh", "c": ["@accent", "#ffffff"], "y0": 0, "n": 30, "k": 1.2},
            {"t": "shadow", "x": 540, "y": 1268, "rx": 300, "ry": 30, "c": "#00000030"},
        ],
        "fx": [
            {"t": "ribbons", "c": "@frame"},
            {"t": "sprites", "items": [["@gift", 540, 1060, 560]]},
            {"t": "sparkles", "n": 22, "box": [120, 60, 960, 1300], "c": "@accent"},
        ],
        "text": {"title": {"f": "parisienne", "s": 122, "y": 380, "w": 720, "shine": True},
                 "body": {"f": "cormorant", "s": 44, "w": 700, "h": 250, "y": 480}, "from": {"y": 800}},
    },
    # ------------------------------------------------------------------ shared: night sky
    "night_sky": {
        "name": "Night sky", "special": False, "calm": True,
        "art": ["fullmoon"],
        "themes": [
            {"name": "Indigo", "bg": ["#070b24", "#121a4a", "#243070", "#1a2358"], "deep": "#060a1e", "glow": "#c9d4ff",
             "title": "#fff4d6", "ink": "#eef1ff", "accent": "#f6d08c", "frame": "#c9d4ff", "cloud": "#7f8fd6"},
            {"name": "Dusk", "bg": ["#1a0b2e", "#3d1a5b", "#7a3a78", "#b45c7a"], "deep": "#140822", "glow": "#ffc9b0",
             "title": "#fff0e0", "ink": "#fff4f6", "accent": "#ffd3a0", "frame": "#ffc9b0", "cloud": "#d98aa0"},
            {"name": "Deep teal", "bg": ["#021417", "#07323a", "#0e5059", "#0a3a42"], "deep": "#021012", "glow": "#bff3ee",
             "title": "#f2fff9", "ink": "#e9fbf8", "accent": "#f6d08c", "frame": "#bff3ee", "cloud": "#5fb5b0"},
            {"name": "Plum", "bg": ["#12071f", "#2d1140", "#4d1d5e", "#3a1550"], "deep": "#0e0518", "glow": "#f0c8ff",
             "title": "#fff0fb", "ink": "#fbefff", "accent": "#f6c88c", "frame": "#f0c8ff", "cloud": "#a675c2"},
        ],
        "bg": [
            {"t": "grad"},
            {"t": "glow", "x": 800, "y": 270, "r": 420, "c": "@glow", "a": .35},
            {"t": "dots", "n": 90, "y1": 1000, "c": "#ffffff", "a": .5},
            {"t": "clouds", "y": 1110, "c": "@cloud", "a": .22},
            {"t": "hills", "c": "@deep"},
        ],
        "fx": [
            {"t": "twinkle", "n": 90, "y1": 1050, "c": "#fff6dc"},
            {"t": "shooting", "p": 7, "c": "#ffffff"},
            {"t": "sprites", "items": [["fullmoon", 800, 270, 300]]},
        ],
        "text": {"title": {"f": "vibes", "s": 132, "y": 640, "shadow": True},
                 "body": {"f": "cormorant", "s": 44, "w": 720, "h": 260, "y": 740}, "from": {"y": 1080}},
    },
    # ------------------------------------------------------------------ shared: golden frame
    "golden_frame": {
        "name": "Golden frame", "special": False, "calm": True,
        "art": ["star"],
        "themes": [
            {"name": "Midnight", "bg": ["#0b1024", "#18204a", "#0d1330"], "deep": "#070a18", "glow": "#ffd99a",
             "title": "#ffe2a6", "shine": _GOLD_SHINE, "ink": "#f3f1ff", "accent": "#f0c97a", "frame": "#e2b866"},
            {"name": "Emerald", "bg": ["#04211a", "#0b3d30", "#062a21"], "deep": "#021510", "glow": "#ffd99a",
             "title": "#ffe2a6", "shine": _GOLD_SHINE, "ink": "#effff8", "accent": "#f0c97a", "frame": "#e2b866"},
            {"name": "Burgundy", "bg": ["#2a0710", "#4d0f1f", "#350a16"], "deep": "#1c040a", "glow": "#ffd99a",
             "title": "#ffe2a6", "shine": _GOLD_SHINE, "ink": "#fff1f2", "accent": "#f0c97a", "frame": "#e2b866"},
            {"name": "Ivory", "bg": ["#fffdf7", "#f7f0e1", "#efe4cc"], "deep": "#dcc9a0", "glow": "#ffffff",
             "title": "#8a5a12", "shine": ["#9a6a1c", "#c99a45", "#7a4e0e", "#b8862f", "#8a5a12"], "ink": "#3a2c18",
             "accent": "#9a6a1c", "frame": "#b98a3a"},
        ],
        "bg": [
            {"t": "grad"},
            {"t": "glow", "x": 540, "y": 675, "r": 600, "c": "@glow", "a": .18},
            {"t": "ornate", "c": "@frame"},
        ],
        "fx": [
            {"t": "sprites", "bob": [5, .9], "twinkle": True, "pin": "xy",
             "items": [["star", 130, 130, 92], ["star", 950, 130, 92], ["star", 130, 1220, 92], ["star", 950, 1220, 92]]},
            {"t": "sparkles", "n": 14, "box": [150, 150, 930, 1200], "c": "@frame"},
        ],
        "text": {"title": {"f": "marcellus", "s": 104, "y": 560, "shine": True},
                 "body": {"f": "cormorant", "s": 44, "w": 700, "h": 300, "y": 660}, "from": {"y": 1060}},
    },
    # ------------------------------------------------------------------ shared: flower garden
    "flowers": {
        "name": "Flower garden", "special": False, "calm": True,
        "art": ["f1", "f2", "f3", "leaf"],
        "themes": [
            {"name": "Blush", "bg": ["#fff6f4", "#fde7e6", "#f9d4d6"], "deep": "#e9aeb4", "glow": "#ffffff",
             "title": "#9d2748", "ink": "#4a2230", "accent": "#b0405f", "frame": "#d98a9b", "petal": ["#f7c6c4", "#ec969f", "#fff1ea"]},
            {"name": "Sage", "bg": ["#f6f8f1", "#e6eddc", "#d3e0c6"], "deep": "#a9bf96", "glow": "#ffffff",
             "title": "#3f5f3a", "ink": "#27361f", "accent": "#5b7d4e", "frame": "#8fae7e", "petal": ["#f7c6c4", "#fff4e6", "#ec969f"]},
            {"name": "Lilac", "bg": ["#f8f4fd", "#ece3f8", "#dccdf1"], "deep": "#b7a0d8", "glow": "#ffffff",
             "title": "#5b3a8c", "ink": "#2f2145", "accent": "#7650a8", "frame": "#a98bd0", "petal": ["#f3b0b2", "#fff4e6", "#d9c4f0"]},
            {"name": "Ivory", "bg": ["#fffdf8", "#f8f1e4", "#f0e4cf"], "deep": "#d8c3a0", "glow": "#ffffff",
             "title": "#8a3a2c", "ink": "#3d2a1e", "accent": "#a2573f", "frame": "#c9a27a", "petal": ["#f7c6c4", "#b3304f", "#fff4e6"]},
        ],
        "bg": [
            {"t": "grad"},
            {"t": "glow", "x": 540, "y": 700, "r": 560, "c": "@glow", "a": .7},
            {"t": "art", "pin": "xy", "items": [["leaf", 70, 230, 190, -.9], ["leaf", 250, 70, 170, -2.2], ["leaf", 1010, 230, 190, .9],
                                   ["leaf", 830, 70, 170, 2.2], ["leaf", 90, 1150, 200, -2.4], ["leaf", 990, 1150, 200, 2.4],
                                   ["leaf", 330, 1290, 160, -1.6], ["leaf", 750, 1290, 160, 1.6]]},
        ],
        "fx": [
            {"t": "sprites", "rock": .06, "pin": "xy",
             "items": [["f1", 120, 110, 300], ["f3", 330, 40, 190], ["f2", 40, 360, 210],
                       ["f1", 960, 110, 300, .5], ["f2", 750, 40, 190], ["f3", 1040, 360, 210],
                       ["f3", 150, 1250, 280], ["f2", 360, 1330, 200], ["f1", 930, 1250, 280, .4], ["f2", 720, 1330, 200],
                       ["f1", 540, 1350, 230, .2]]},
            {"t": "petals", "n": 16, "c": "@petal", "v": 30},
        ],
        "text": {"title": {"f": "vibes", "s": 132, "y": 500, "w": 760},
                 "body": {"f": "cormorant", "s": 44, "w": 700, "h": 320, "y": 600}, "from": {"y": 1040}},
    },
    # ------------------------------------------------------------------ shared: soft paper
    "soft_paper": {
        "name": "Soft paper", "special": False, "calm": True,
        "art": ["leaf", "f2"],
        "themes": [
            {"name": "Cream", "bg": ["#fffaf0", "#fbf1de", "#f6e8cc"], "deep": "#e2cfa6", "glow": "#fff6dc",
             "title": "#7a4a1e", "ink": "#3b2a18", "accent": "#9a6a3a", "frame": "#c8a676", "w1": "#f3c98b", "w2": "#c9d8a8"},
            {"name": "Rose", "bg": ["#fff7f6", "#fbe9e7", "#f6d9d6"], "deep": "#e3b6b2", "glow": "#fff0ee",
             "title": "#8e3448", "ink": "#43222a", "accent": "#a64c5f", "frame": "#d49aa4", "w1": "#f2b5b9", "w2": "#e9c9a8"},
            {"name": "Mist", "bg": ["#f7fafc", "#e8f0f5", "#d8e5ee"], "deep": "#a9bfce", "glow": "#ffffff",
             "title": "#2f4f6a", "ink": "#1f2f3d", "accent": "#4a6d8a", "frame": "#8fabc0", "w1": "#b6cfe2", "w2": "#c7dccd"},
            {"name": "Sand", "bg": ["#fbf8f3", "#f1e9dd", "#e6d9c5"], "deep": "#c9b597", "glow": "#fffaf0",
             "title": "#5e4a32", "ink": "#33291d", "accent": "#7a6246", "frame": "#b39d7c", "w1": "#dcc29a", "w2": "#b9c4a5"},
        ],
        "bg": [
            {"t": "grad"},
            {"t": "wash", "pin": "xy", "at": [[180, 200, 340, "@w1", .5], [930, 260, 300, "@w2", .45], [160, 1170, 320, "@w2", .45],
                                              [920, 1160, 360, "@w1", .5], [540, 675, 420, "@glow", .6]]},
            {"t": "grain", "n": 2600, "c": "@deep", "a": .22},
            {"t": "art", "pin": "xy", "items": [["leaf", 150, 190, 230, -.7, .5], ["leaf", 930, 1170, 240, 2.5, .5],
                                   ["f2", 900, 200, 180, .3, .45], ["f2", 170, 1170, 170, -.3, .45]]},
            {"t": "frame", "c": "@frame"},
        ],
        "fx": [
            {"t": "light", "n": 3, "c": "@glow", "a": .35},
            {"t": "specks", "n": 26, "c": "@frame", "v": 14},
        ],
        "text": {"title": {"f": "parisienne", "s": 118, "y": 540, "w": 780},
                 "body": {"f": "cormorant", "s": 44, "w": 700, "h": 300, "y": 640}, "from": {"y": 1060}},
    },
}

# The moving parts js/wish-poster.js can draw, and the ones a calm design may not use.
FX_KINDS = ("sprites", "confetti", "flames", "fireworks", "digits", "twinkle", "shooting", "ribbons", "sparkles", "petals",
            "light", "specks", "float", "snow", "steam",
            "bubbles", "powder", "fly", "splash", "bonfire")
BG_KINDS = ("grad", "glow", "dots", "city", "fade", "bokeh", "frame", "rays", "bunting", "shadow", "clouds", "hills", "ornate",
            "wash", "grain", "art", "lattice", "blossom", "rangoli", "kolam", "water", "alpona", "mosque")
NOT_CALM = ("confetti", "fireworks")
BALLOONS = ("b1", "b2", "b3", "b4", "b5")


def art_for(key: str, values: Dict[str, Any]) -> List[str]:
    """The pictures a card needs (as js/wish-poster.js loads them): big numbers only for the digits it shows."""
    d = DESIGNS[key]
    digits = "".join(str(values.get(L["field"]) or "") for L in d["fx"] if L["t"] == "digits")
    return [n for n in d["art"] if not (len(n) == 2 and n[0] == "d" and n[1].isdigit()) or n[1] in digits]


def swatch(key: str, theme: int = 0) -> Dict[str, str]:
    """A theme's colours for the small pictures and pages around the poster (js/wish-symbols.js, css/wish.css)."""
    ts = DESIGNS[key]["themes"]
    th = ts[theme] if 0 <= theme < len(ts) else ts[0]
    return {"bg": th["bg"][len(th["bg"]) // 2], "bg2": th["deep"], "ink": th["title"], "a1": th["accent"], "a2": th["frame"],
            "a3": th["ink"], "paper": "#ffffff"}


def for_page(key: str) -> Dict[str, Any]:
    """The design as js/wish-poster.js needs it (everything but the name)."""
    d = DESIGNS[key]
    return {"key": key, "bg": d["bg"], "fx": d["fx"], "text": d["text"], "themes": d["themes"], "art": d["art"], "calm": d["calm"]}


def problems() -> List[str]:
    """Everything wrong with DESIGNS (the tests call this)."""
    out = []
    for k, d in DESIGNS.items():
        if len(d["themes"]) < 4:
            out.append("%s has %d themes" % (k, len(d["themes"])))
        for th in d["themes"]:
            out += ["%s theme %s has no %s" % (k, th.get("name"), c) for c in THEME_KEYS if c not in th]
        out += ["%s: unknown layer %s" % (k, L["t"]) for L in d["fx"] if L["t"] not in FX_KINDS]
        moving = [L["t"] for L in d["fx"] if L["t"] != "sprites" or L.get("bob") or L.get("twinkle") or L.get("sway") or L.get("rock") or L.get("hang")]
        if not 2 <= len(moving) <= 3:
            out.append("%s moves %d parts" % (k, len(moving)))
        out += ["%s: unknown background %s" % (k, L["t"]) for L in d["bg"] if L["t"] not in BG_KINDS]
        if d["calm"]:
            used = set(moving) & set(NOT_CALM)
            balloons = [i[0] for L in d["fx"] if L["t"] == "sprites" for i in L["items"] if i[0] in BALLOONS]
            if used or balloons:
                out.append("%s is calm but has %s" % (k, ", ".join(sorted(used) + balloons)))
        for f in (d["text"]["title"]["f"], d["text"]["body"]["f"]):
            if f not in FONTS:
                out.append("%s uses an unknown font %s" % (k, f))
    return out
