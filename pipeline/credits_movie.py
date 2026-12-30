#!/usr/bin/env python3
"""The credits movie (Data/Credits.mve, 640x320, 15 fps) made again at 1920x960, 29.97 fps.

    python3 pipeline/credits_movie.py stills  --game GAME --work W
    python3 pipeline/credits_movie.py upscale --work W            # the card, about a minute; COMFY_SERVER, COMFY_ROOT
    python3 pipeline/credits_movie.py render  --game GAME --work W --ui PACK/ui --fonts FONTS --out CREDITS.mpg
    python3 pipeline/credits_movie.py check   --game GAME --work W --movie CREDITS.mpg --sheet SHEET.jpg

The movie is one painting that never moves, a title and eleven pages of text that
fade over it, so nothing is upscaled frame by frame:

- stills: the painting from a frame without text. The game has it 1.19x larger as the
  chapter picture GUICHP6B; its finer detail is mixed in where that is bright enough
  to be free of the palette's dots. Also the title and the Bink mark, on the painting.
- upscale: these three stills, 4x with SeedVR2 7B (seedvr2/seedvr_client.py).
- render: the text is set anew from credits_layout.json: Arial Bold and Papyrus (the
  latter with a synthetic bold), at the sizes, places and kerning measured in the
  original, with its outline and drop shadow. Fades follow the original's to the
  frame, but smoothly. The "Forgotten Realms" plate comes from the pack's GTRSCRN.
- check: compares every page, shrunk to 640x320, with the original.

Needs numpy, scipy, scikit-image, Pillow, freetype-py and ffmpeg. FONTS is a folder with
PAPYRUS.TTF and arialbd.ttf (they come with Windows and Office; they are not in the pack).
"""
from __future__ import annotations

import argparse
import ctypes
import json
import os
import struct
import subprocess
import sys
import zlib
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage as ndi

_HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(_HERE), str(_HERE / "seedvr2")]

W, H, FPS, FRAMES = 640, 320, 15, 1500        # the original
Z = 3                                         # so 1920x960
RATE = (30000, 1001)
COUNT = FRAMES * RATE[0] // (RATE[1] * FPS)   # 2997: 99.9999 s
LUMA = np.array([0.299, 0.587, 0.114], np.float32)
INK = np.array([208, 188, 150], np.float32)
UPM = 2048                                    # both fonts

# frames of the original that show one thing only
PLATE, TITLE = 160, 120
PAGE_FRAMES = {"production": 200, "art": 330, "programming": 430, "design": 540, "sound1": 650, "sound2": 770,
               "video": 890, "qa": 1010, "marketing": 1130, "localization": 1230, "thanks": 1400}
# when each thing comes and goes, in frames of the original (all fades are straight lines)
PAINTING_IN, BLACK = (7.65, 37.35), (1439.95, 1469.25)
TITLE_IN, NUMERAL_IN, TITLE_OUT = (52.73, 75.11), (75.31, 97.61), (135.0, 149.95)
CUTS = [(165.1, 180), (270, 285), (375, 390), (480, 495), (585, 600), (690, 705), (825, 840), (930, 945),
        (1065, 1080), (1170, 1185), (1275, 1290), (1425.05, 1455)]
# the original has the pages on two tracks in turn: these lie over their neighbours
UPPER = {"programming", "sound1", "video", "marketing", "thanks"}
SPLIT = 117.0                                 # the title ends above this row, the numeral starts below
OUTLINE, OUTLINE_SOFT = 1.05, 0.22            # pixels of the original
SHADOW, SHADOW_SIZE, SHADOW_SOFT, SHADOW_DARK = 2.0, 1.13, 0.16, 0.75

LOGO_X, LOGO_W, PAD = 160, 320, 32            # the title's cut-out, and what is mirrored round a still
BINK = (304, 96, 432, 208)
FUSED = (768, 384)                            # the painting's size before 4x


# ------------------------------------------------------------------ the original

def frames(game: Path) -> np.ndarray:
    """All frames as I420."""
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(game / "Data/Credits.mve"), "-f", "rawvideo", "-pix_fmt",
                          "yuv420p", "-"], check=True, stdout=subprocess.PIPE).stdout
    f = np.frombuffer(raw, np.uint8).reshape(-1, H * 3 // 2, W)
    if len(f) != FRAMES:
        raise SystemExit(f"{len(f)} frames, not {FRAMES}")
    return f


def rgb(f: np.ndarray) -> np.ndarray:
    """An I420 frame as RGB floats, chroma interpolated."""
    y = (f[:H].astype(np.float32) - 16) * 255 / 219
    r, c = np.mgrid[0:H, 0:W].astype(np.float32)
    at = [(r - 0.5) / 2, c / 2]
    u, v = (ndi.map_coordinates(p.reshape(H // 2, W // 2).astype(np.float32) - 128, at, order=1, mode="nearest") * 255 / 224
            for p in (f[H:H * 5 // 4], f[H * 5 // 4:]))
    return np.stack([y + 1.402 * v, y - 0.344136 * u - 0.714136 * v, y + 1.772 * u], -1)


def mos(game: Path, name: str) -> np.ndarray:
    from ie.key import GameData
    d = GameData(str(game)).load(name + ".MOS").data
    if d[:4] == b"MOSC":
        d = zlib.decompress(d[12:])
    w, h, across, down, size, at = struct.unpack_from("<4H2I", d, 8)
    n = across * down
    where = struct.unpack_from(f"<{n}I", d, at + n * 1024)
    out = np.zeros((h, w, 3), np.uint8)
    for i in range(n):
        x, y = i % across * size, i // across * size
        tw, th = min(size, w - x), min(size, h - y)
        colours = np.frombuffer(d, np.uint8, 1024, at + i * 1024).reshape(256, 4)[:, 2::-1]
        out[y:y + th, x:x + tw] = colours[np.frombuffer(d, np.uint8, tw * th, at + n * 1028 + where[i]).reshape(th, tw)]
    return out.astype(np.float32)


def packed_picture(path: Path, w: int, h: int) -> np.ndarray:
    """A NAME.HDM of the pack (pack_ui.py) as one 4x RGB picture."""
    d = path.read_bytes()
    _, n, s, _ = struct.unpack_from("<4sHHI", d)
    out = np.zeros((h * s, w * s, 3), np.float32)
    for i in range(n):
        tw, th, _, at, size = struct.unpack_from("<HHIII", d, 12 + 16 * i)
        raw = np.frombuffer(zlib.decompress(d[at:at + size]), np.uint8)
        t = np.cumsum(raw[1:].reshape(th * s, tw * s, raw[0]), 0, dtype=np.uint8)
        x, y = i % -(-w // 64) * 64 * s, i // -(-w // 64) * 64 * s
        out[y:y + th * s, x:x + tw * s] = t[..., 2::-1]
    return out


def save(a: np.ndarray, path: Path) -> None:
    Image.fromarray(np.clip(np.round(a), 0, 255).astype(np.uint8)).save(path)


def read(path: Path) -> np.ndarray:
    return np.asarray(Image.open(path).convert("RGB")).astype(np.float32)


def sample(a: np.ndarray, y, x, order=3) -> np.ndarray:
    return np.stack([ndi.map_coordinates(a[..., c], [y, x], order=order, mode="nearest") for c in range(3)], -1)


def resized(a: np.ndarray, w: int, h: int) -> np.ndarray:
    return np.stack([np.asarray(Image.fromarray(a[..., c].astype(np.float32)).resize((w, h), Image.LANCZOS)) for c in range(3)], -1)


def shrunk(a: np.ndarray, k: int) -> np.ndarray:
    return a.reshape(a.shape[0] // k, k, a.shape[1] // k, k, *a.shape[2:]).mean((1, 3), dtype=np.float32)


# ------------------------------------------------------------------ stills

def fused(plate: np.ndarray, chapter: np.ndarray) -> np.ndarray:
    """The painting at 768x384: the movie's, with the finer detail of the chapter picture's."""
    from skimage.restoration import denoise_nl_means
    w, h = FUSED
    r, c = np.mgrid[0:h, 0:w].astype(np.float32)
    px, py = (c + 0.5) * W / w - 0.5, (r + 0.5) * H / h - 0.5
    p = sample(plate, py, px)
    mx, my = 1.19363 * px + 18.13, 1.19365 * py + 103.11      # registered: correlation 0.989
    m = sample(chapter, my, mx).clip(0, 255)
    edge = (mx < 22) | (mx > 778) | (my < 107) | (my > 492)    # its frame's shadow
    panel = (mx > 416) & (mx < 765) & (my > 314) & (my < 481)  # the dimmed box for the chapter's text
    good = ~edge & ~panel
    blur = lambda v: ndi.gaussian_filter(v, (5, 5, 0))
    g = good[..., None].astype(np.float32)
    m = m * (blur(p * g) + blur(g)) / (blur(m * g) + blur(g) + 1e-6)   # its light, made the movie's
    dark = np.clip((ndi.gaussian_filter(sample(chapter, my, mx) @ LUMA, 2.5) - 14) / 22, 0, 1)
    soft = np.stack([denoise_nl_means(m[..., i], patch_size=3, patch_distance=5, h=2.0, sigma=1.5) for i in range(3)], -1)
    share = 0.6 * dark * np.minimum(ndi.gaussian_filter(good.astype(np.float32), 1.6) * 2 - 1, good).clip(0)
    return p + (soft - p) * share[..., None]


def stills(game: Path, work: Path) -> None:
    f = frames(game)
    save(np.pad(fused(rgb(f[PLATE]), mos(game, "GUICHP6B")), ((PAD, PAD), (PAD, PAD), (0, 0)), "reflect"), work / "painting_1x.png")
    logo = rgb(f[TITLE])[:, LOGO_X:LOGO_X + LOGO_W]
    save(np.pad(logo, ((PAD, PAD), (0, 0), (0, 0)), "reflect"), work / "title_1x.png")
    x0, y0, x1, y1 = BINK
    save(rgb(f[PAGE_FRAMES["video"]])[y0:y1, x0:x1], work / "bink_1x.png")


def upscale(work: Path) -> None:
    import seedvr_client
    for name in ("painting", "title", "bink"):
        print(name, seedvr_client.run_image(work / f"{name}_1x.png", work / f"{name}_4x.png", tile=384, overlap=96)["elapsed_s"], "s")


# ------------------------------------------------------------------ text

class Type:
    """Text as coverage, unhinted, from the fonts' outlines."""

    def __init__(self, fonts: Path):
        import freetype
        self.ft, self.lib = freetype, freetype.get_handle()
        self.layout = json.loads((_HERE / "credits_layout.json").read_text(encoding="utf-8"))
        self.face = {"papyrus": freetype.Face(str(fonts / "PAPYRUS.TTF")), "names": freetype.Face(str(fonts / "arialbd.ttf"))}
        self.glyphs: dict = {}

    def glyph(self, font, char, bold):
        if (font, char, bold) not in self.glyphs:
            ft, face = self.ft, self.face[font]
            if not face.get_char_index(char):
                raise SystemExit(f"{font} has no {char!r}")
            face.load_char(char, ft.FT_LOAD_NO_SCALE | ft.FT_LOAD_NO_HINTING)
            o = face.glyph.outline
            if bold:
                ft.FT_Outline_Embolden(ctypes.byref(o._FT_Outline), bold)
            self.glyphs[font, char, bold] = ([(x - bold / 2, y - bold / 2) for x, y in o.points], [t & 255 for t in o.tags],
                                             list(o.contours), face.glyph.advance.x)
        return self.glyphs[font, char, bold]

    def pens(self, style, x, text, tighter=0.0):
        """Where each letter starts, in the original's pixels."""
        s, kerning = self.layout["styles"][style], self.layout["kerning"]
        pairs, out = kerning[self.layout["styles"][style]["font"]], []
        for i, c in enumerate(text):
            if i and c != " " and text[i - 2:i + 1] != "A T":
                before = text[i - 1]
                if before == " ":
                    before = ". " if text[i - 2] in ".," else " "
                x += pairs.get(before + c, 0) * s["size"]
            out.append(x)
            x += self.glyph(s["font"], c, s["bold"])[3] * s["size"] / UPM + s["tracking"] - tighter
        return out

    def word(self, s, word, em, scale, baseline, shape):
        """Letters at their pens on an empty strip (a whole line can have too many points for FreeType)."""
        ft, strip = self.ft, np.zeros(shape, np.uint8)
        points, tags, ends = [], [], []
        for c, pen in word:
            p, t, e, _ = self.glyph(s["font"], c, s["bold"])
            ends += [len(points) + v for v in e]
            points += [(round((px * em + pen * scale) * 64), round((py * em + shape[0] - baseline) * 64)) for px, py in p]
            tags += t
        o, b = ft.FT_Outline(), ft.FT_Bitmap()
        pp, tt, ee = (ft.FT_Vector * len(points))(*points), (ctypes.c_ubyte * len(tags))(*tags), (ctypes.c_short * len(ends))(*ends)
        o.n_points, o.n_contours, o.flags = len(points), len(ends), 0
        o.points, o.tags, o.contours = pp, ctypes.cast(tt, type(o.tags)), ctypes.cast(ee, type(o.contours))
        b.rows, b.width, b.pitch, b.num_grays, b.pixel_mode = shape[0], shape[1], shape[1], 256, ft.FT_PIXEL_MODE_GRAY
        b.buffer = strip.ctypes.data_as(type(b.buffer))
        if ft.FT_Outline_Get_Bitmap(self.lib, ctypes.byref(o), ctypes.byref(b)):
            raise SystemExit(f"cannot draw {''.join(c for c, _ in word)!r}")
        return strip

    def page(self, name, scale):
        """The page's text at scale x, 0..1."""
        page = np.zeros((H * scale, W * scale), np.uint8)
        for style, x, y, text, *tighter in self.layout["pages"][name]:
            s = self.layout["styles"][style]
            em = s["size"] * scale / UPM
            top, tall = max(int((y - s["size"] * 1.3) * scale), 0), int(s["size"] * 2 * scale)
            word = []
            for c, pen in list(zip(text, self.pens(style, x, text, *tighter))) + [(" ", 0)]:
                if c != " ":
                    word.append((c, pen))
                    continue
                band = page[top:top + tall]
                np.maximum(band, self.word(s, word, em, scale, y * scale - top, band.shape), out=band)
                word = []
        return page.astype(np.float32) / 255


def under(ink: np.ndarray, scale: float) -> np.ndarray:
    """How much of the painting is left under a shape, its outline and its shadow."""
    away = ndi.distance_transform_edt(ink < 0.5).astype(np.float32)
    ring = lambda size, soft: ndi.gaussian_filter(np.clip(size * scale - away + 0.5, 0, 1), soft * scale)
    shadow = ndi.shift(ring(SHADOW_SIZE, SHADOW_SOFT), SHADOW * scale, order=1) * SHADOW_DARK
    return (1 - ring(OUTLINE, OUTLINE_SOFT)) * (1 - shadow) * (1 - ink)


class Layer:
    """k and f in: result = below * k + f, over a box; at opacity a: below * (1 - a + a k) + a f."""

    def __init__(self, k, f):
        rows, cols = np.where((k < 0.999).any(1))[0], np.where((k < 0.999).any(0))[0]
        self.box = np.s_[rows[0]:rows[-1] + 1, cols[0]:cols[-1] + 1]
        self.k, self.f = k[self.box][..., None].astype(np.float32), f[self.box].astype(np.float32)

    def over(self, below, a):
        if a > 0:
            below[self.box] = below[self.box] * (1 - a + a * self.k) + a * self.f


# ------------------------------------------------------------------ the pictures at 1920x960

def corrected(big: np.ndarray, small: np.ndarray) -> np.ndarray:
    """The original's colours for an upscaled picture (postproc.true_colours, in floats)."""
    k = big.shape[0] // small.shape[0]
    blur = lambda v: ndi.gaussian_filter(v, (2, 2, 0), mode="nearest")
    d = blur(small) - blur(shrunk(big, k))
    h, w = big.shape[:2]
    return big + np.stack([np.asarray(Image.fromarray(d[..., c]).resize((w, h), Image.BILINEAR)) for c in range(3)], -1)


def painting(work: Path, plate: np.ndarray) -> np.ndarray:
    a = read(work / "painting_4x.png")[PAD * 4:-PAD * 4, PAD * 4:-PAD * 4]
    return corrected(resized(a, W * Z, H * Z), plate).clip(0, 255)


def title(work: Path, ui: Path, f: np.ndarray, base: np.ndarray) -> np.ndarray:
    """The painting with the whole title on it."""
    small, plate = rgb(f[TITLE]), rgb(f[PLATE])
    big = resized(read(work / "title_4x.png")[PAD * 4:-PAD * 4], LOGO_W * Z, H * Z)
    # The plate with "Forgotten Realms": its letters are too small in the movie; the loading screen has it larger.
    hd = packed_picture(ui / "GTRSCRN.HDM", 800, 600)
    r, c = np.mgrid[0:H * Z, 0:LOGO_W * Z].astype(np.float32)
    x, y = (c + 0.5) * 4 / Z - 0.5, (r + 0.5) * 4 / Z - 0.5
    sub = np.s_[:42 * Z]
    screen = sample(ndi.gaussian_filter(hd[:700, 700:2100], (0.5, 0.5, 0)), y[sub] * 1.271 + 163.56, x[sub] * 1.2686 + 783.14 - 700)
    ring = [(102, 168), (690, 168), (720, 133), (760, 115), (800, 108), (850, 115), (888, 138), (915, 168), (1503, 168), (1493, 378), (112, 378)]
    s = 1632 / 408 * 4 / Z / 8
    mask = Image.new("L", (LOGO_W * Z * 8, 42 * Z * 8))
    ImageDraw.Draw(mask).polygon([((px / s) + 110 * Z * 8, (py / s) + 8 * Z * 8) for px, py in ring], fill=255)
    inside = shrunk(np.asarray(mask).astype(np.float32) / 255, 8)
    inside = ndi.gaussian_filter(ndi.minimum_filter(inside, 5), 1.0)[..., None]
    big[sub] = big[sub] * (1 - inside) + screen * inside
    big = corrected(big, small[:, LOGO_X:LOGO_X + LOGO_W])
    # only where the original differs from the bare painting, so that the painting itself holds still
    there = np.abs(small - plate).max(-1)[:, LOGO_X:LOGO_X + LOGO_W] > 7
    there = ndi.binary_dilation(ndi.binary_opening(there, iterations=1), iterations=4).astype(np.float32)
    m = np.asarray(Image.fromarray(there).resize((LOGO_W * Z, H * Z), Image.BILINEAR))
    m = ndi.gaussian_filter(m, 1.5 * Z)[..., None].clip(0, 1)
    out = base.copy()
    part = np.s_[:, LOGO_X * Z:(LOGO_X + LOGO_W) * Z]
    out[part] = out[part] * (1 - m) + big * m
    return out.clip(0, 255)


def bink(work: Path, f: np.ndarray, base: np.ndarray):
    """k and f of the Bink mark, 1920x960."""
    x0, y0, x1, y1 = BINK
    a = read(work / "bink_4x.png")
    small = rgb(f[PAGE_FRAMES["video"]])[y0:y1, x0:x1]
    # its shape: cream letters and the cone
    shape = Image.fromarray(((a.min(-1) > 70) * 255).astype(np.uint8))
    letters = np.zeros(a.shape[:2], bool)
    letters[34 * 4:46 * 4, 33 * 4:79 * 4] = letters[69 * 4 + 2:84 * 4, 33 * 4:80 * 4] = True
    shape = np.asarray(shape) * letters
    im = Image.fromarray(shape)
    cone = [(583, 225), (600, 178), (1000, 140), (1070, 125), (1083, 135), (1055, 235), (985, 310), (885, 440), (835, 462),
            (765, 405), (715, 350), (660, 290)]
    ImageDraw.Draw(im).polygon([((x - 564) / 3 + 33 * 4, y / 3 + 34 * 4) for x, y in cone], fill=255)
    big = corrected(resized(a, (x1 - x0) * Z, (y1 - y0) * Z), small)
    ink = np.asarray(im.resize((big.shape[1], big.shape[0]), Image.LANCZOS)).astype(np.float32) / 255
    k = np.ones(base.shape[:2], np.float32)
    part = np.s_[y0 * Z:y1 * Z, x0 * Z:x1 * Z]
    k[part] = under(ink, Z)
    near = np.clip((1 - k) * 12, 0, 1)
    out = np.zeros_like(base)
    out[part] = big
    return k, (out - k[..., None] * base).clip(0) * near[..., None]


# ------------------------------------------------------------------ the movie

def ramp(at: float, span) -> float:
    return min(max((at - span[0]) / (span[1] - span[0]), 0.0), 1.0)


class Movie:
    def __init__(self, game: Path, work: Path, ui: Path, fonts: Path):
        f = frames(game)
        self.base = painting(work, rgb(f[PLATE]))
        self.whole = title(work, ui, f, self.base)
        rows = (np.arange(H * Z, dtype=np.float32) + 0.5) / Z
        self.lower = np.clip((rows - SPLIT) / 2 + 0.5, 0, 1)[:, None, None]
        letters = Type(fonts)
        self.pages = {}
        for name in PAGE_FRAMES:
            big = letters.page(name, Z * 4)
            k, ink = shrunk(under(big, Z * 4), 4), shrunk(big, 4)
            light = ink[..., None] * INK
            if name == "video":
                bk, bf = bink(work, f, self.base)
                k, light = k * bk, light + bf
            self.pages[name] = Layer(k, light)
        self.names = list(PAGE_FRAMES)
        self.noise = np.random.default_rng(1).triangular(-1, 0, 1, (H * Z, W * Z, 1)).astype(np.float32) * 0.6

    def state(self, at: float):
        """What shows at a time in the original's frames: (painting, title, numeral, ((page, opacity), ...))."""
        gone = 1 - ramp(at, TITLE_OUT)
        pages = [(n, round(ramp(at, CUTS[i]) * (1 - ramp(at, CUTS[i + 1])), 5)) for i, n in enumerate(self.names)]
        pages = tuple(sorted((p for p in pages if p[1] > 0), key=lambda p: p[0] in UPPER))
        return (round(ramp(at, PAINTING_IN) * (1 - ramp(at, BLACK)), 5), round(ramp(at, TITLE_IN) * gone, 5),
                round(ramp(at, NUMERAL_IN) * gone, 5), pages)

    def draw(self, state) -> np.ndarray:
        light, t, n, pages = state
        if light == 0:
            return np.zeros((H * Z, W * Z, 3), np.uint8)
        a = self.base.copy()
        if t or n:
            a += (self.whole - self.base) * (t * (1 - self.lower) + n * self.lower)
        for name, opacity in pages:
            self.pages[name].over(a, opacity)
        return np.clip(np.round(a * light + self.noise * min(light * 4, 1)), 0, 255).astype(np.uint8)


def render(game: Path, work: Path, ui: Path, fonts: Path, out: Path) -> None:
    movie = Movie(game, work, ui, fonts)
    pipe = subprocess.Popen(
        ["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W * Z}x{H * Z}", "-framerate", "%d/%d" % RATE,
         "-i", "-", "-i", str(game / "Data/Credits.mve"), "-map", "0:v", "-map", "1:a", "-r", "%d/%d" % RATE,
         "-sws_flags", "lanczos+accurate_rnd+full_chroma_int", "-threads", "4", "-c:v", "mpeg1video", "-b:v", "20M", "-maxrate", "40M", "-bufsize", "16M", "-g", "15", "-bf", "2",
         "-pix_fmt", "yuv420p", "-c:a", "mp2", "-b:a", "256k", "-ar", "44100", "-f", "mpeg", str(out)], stdin=subprocess.PIPE)
    last, picture = None, b""
    for i in range(COUNT):
        s = movie.state(i * RATE[1] / RATE[0] * FPS)
        if s != last:
            last, picture = s, movie.draw(s).tobytes()
        pipe.stdin.write(picture)
        if i % 500 == 0:
            print(i, "of", COUNT, flush=True)
    pipe.stdin.close()
    if pipe.wait():
        raise SystemExit("ffmpeg failed")


# ------------------------------------------------------------------ check

def shot(movie: Path, at: float) -> np.ndarray:
    raw = subprocess.run(["ffmpeg", "-v", "error", "-ss", f"{at:.3f}", "-i", str(movie), "-frames:v", "1", "-f", "rawvideo", "-pix_fmt",
                          "rgb24", "-"], check=True, stdout=subprocess.PIPE).stdout
    return np.frombuffer(raw, np.uint8).reshape(H * Z, W * Z, 3).astype(np.float32)


def check(game: Path, movie: Path, sheet: Path) -> None:
    f = frames(game)
    shots = {"title": TITLE, **PAGE_FRAMES}
    out = Image.new("RGB", (1920, len(shots) * 480))
    for i, (name, at) in enumerate(shots.items()):
        old, new = rgb(f[at]), shot(movie, at / FPS)
        small = shrunk(new, Z)
        d, seen = ((small - old) @ LUMA), np.abs((old - rgb(f[PLATE])) @ LUMA) > 12
        a, b = ndi.gaussian_filter(old @ LUMA, 0.7), ndi.gaussian_filter(small @ LUMA, 0.7)
        gy, gx = np.gradient((a + b) / 2)
        move = np.linalg.lstsq(np.stack([gx[seen], gy[seen]], 1), (a - b)[seen], rcond=None)[0]
        print(f"{name:13} mean difference {np.abs(d).mean():.2f} (painting {np.abs(d[~seen]).mean():.2f}, text {np.abs(d[seen]).mean():.2f}), "
              f"offset {move[0]:+.3f} {move[1]:+.3f} px")
        for j, p in enumerate((old, new)):
            im = Image.fromarray(np.clip(np.round(p), 0, 255).astype(np.uint8)).resize((960, 480), Image.LANCZOS)
            out.paste(im, (960 * j, 480 * i))
    out.save(sheet, quality=92)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("what", choices=("stills", "upscale", "render", "check"))
    for name in ("game", "work", "ui", "fonts", "out", "movie", "sheet"):
        ap.add_argument("--" + name, type=lambda p: Path(os.path.expanduser(p)))
    a = ap.parse_args()
    need = {"stills": ("game", "work"), "upscale": ("work",), "render": ("game", "work", "ui", "fonts", "out"),
            "check": ("game", "movie", "sheet")}[a.what]
    if missing := [n for n in need if getattr(a, n) is None]:
        ap.error("needs --" + " --".join(missing))
    if a.work:
        a.work.mkdir(parents=True, exist_ok=True)
    globals()[a.what](*(getattr(a, n) for n in need))


if __name__ == "__main__":
    main()
