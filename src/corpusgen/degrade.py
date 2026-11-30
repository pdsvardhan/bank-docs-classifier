"""Scan-like damage: what a scanner, a photocopier or a phone camera does to a page."""
import io
import math
import random
from dataclasses import dataclass
from typing import Literal

import numpy as np
import pymupdf
from PIL import Image, ImageDraw, ImageFilter, ImageFont


@dataclass(frozen=True)
class Damage:
    rotate_deg: float = 0.0                      # small skew, either direction
    turn: Literal[0, 90, 180, 270] = 0           # whole quarter turns, counter-clockwise
    blur: float = 0.0                            # Gaussian sigma in pixels
    noise: float = 0.0                           # standard deviation of added grey noise, 0-255 scale
    scale: float = 1.0                           # resize factor
    jpeg_quality: int = 85                       # the image passes through JPEG at this quality
    glare: float = 0.0                           # 0 to 1: peak brightness added by one soft highlight
    stamp: bool = False                          # a semi-transparent round rubber stamp over the upper third
    photocopy: bool = False                      # high contrast, dark edges, salt-and-pepper specks


MILD = Damage(rotate_deg=1.5, blur=0.6, noise=4.0, jpeg_quality=70)
POOR = Damage(rotate_deg=4.0, blur=1.8, noise=12.0, scale=0.6, jpeg_quality=35)
LOW_RES = Damage(scale=0.35, jpeg_quality=60)
GLARE = Damage(glare=0.85, blur=0.4)
STAMPED = Damage(stamp=True, rotate_deg=1.0)
PHOTOCOPY = Damage(photocopy=True, noise=6.0, rotate_deg=2.0)
SKEWED = Damage(rotate_deg=9.0)
BLURRED = Damage(blur=2.6)

_QUARTER_TURNS = {90: Image.Transpose.ROTATE_90, 180: Image.Transpose.ROTATE_180,
                  270: Image.Transpose.ROTATE_270}
_STAMP_WORDS = ("RECEIVED", "VERIFIED", "ORIGINAL SEEN", "ATTESTED", "PAID")


def _glare(pixels: np.ndarray, strength: float, rng: random.Random) -> np.ndarray:
    height, width = pixels.shape
    cy, cx = rng.uniform(0.2, 0.8) * height, rng.uniform(0.2, 0.8) * width
    sy, sx = rng.uniform(0.12, 0.3) * height, rng.uniform(0.15, 0.35) * width
    ys, xs = np.ogrid[:height, :width]
    spot = np.exp(-(((ys - cy) / sy) ** 2 + ((xs - cx) / sx) ** 2))
    return pixels + spot * strength * 255.0


def _stamp(image: Image.Image, rng: random.Random) -> Image.Image:
    width, height = image.size
    radius = max(20, int(min(width, height) * rng.uniform(0.09, 0.14)))
    cx, cy = int(rng.uniform(0.25, 0.75) * width), int(rng.uniform(0.08, 0.28) * height)
    layer = Image.new("L", image.size, 0)
    draw = ImageDraw.Draw(layer)
    for r in (radius, int(radius * 0.8)):
        draw.ellipse((cx - r, cy - r, cx + r, cy + r), outline=255, width=max(2, radius // 18))
    font = ImageFont.load_default(size=max(10, radius // 3))
    word = rng.choice(_STAMP_WORDS)
    box = draw.textbbox((0, 0), word, font=font)
    draw.text((cx - (box[2] - box[0]) // 2, cy - (box[3] - box[1]) // 2), word, fill=255, font=font)
    layer = layer.rotate(rng.uniform(-30, 30), center=(cx, cy))
    ink = np.asarray(layer, dtype=np.float32) / 255.0 * 0.6
    pixels = np.asarray(image, dtype=np.float32)
    return Image.fromarray(np.clip(pixels * (1 - ink) + 60 * ink, 0, 255).astype(np.uint8))


def _photocopy(pixels: np.ndarray, rng: random.Random) -> np.ndarray:
    pixels = (pixels - 128.0) * 1.6 + 140.0
    height, width = pixels.shape
    ys, xs = np.ogrid[:height, :width]
    edge = np.minimum(np.minimum(ys, height - 1 - ys) / height, np.minimum(xs, width - 1 - xs) / width)
    pixels = pixels - np.clip(0.06 - edge, 0, None) / 0.06 * 90.0
    generator = np.random.default_rng(rng.getrandbits(32))
    specks = generator.random(pixels.shape)
    pixels[specks < 0.0025] = 0
    pixels[specks > 0.9975] = 255
    return pixels


def damage(png: bytes, d: Damage, rng: random.Random) -> bytes:
    """Applies scale, skew, blur, noise, glare, stamp, photocopy, a JPEG round trip and a quarter turn.

    Returns PNG bytes. The result depends only on the input and the state of `rng`."""
    image = Image.open(io.BytesIO(png)).convert("L")
    if d.scale != 1.0:
        width, height = image.size
        image = image.resize((max(1, round(width * d.scale)), max(1, round(height * d.scale))),
                             Image.Resampling.LANCZOS)
    if d.rotate_deg:
        angle = d.rotate_deg * rng.choice((-1, 1)) * rng.uniform(0.5, 1.0)
        image = image.rotate(angle, resample=Image.Resampling.BICUBIC, fillcolor=255)
    if d.blur:
        image = image.filter(ImageFilter.GaussianBlur(d.blur))
    if d.noise:
        generator = np.random.default_rng(rng.getrandbits(32))
        pixels = np.asarray(image, dtype=np.float32)
        pixels = pixels + generator.normal(0.0, d.noise, pixels.shape)
        image = Image.fromarray(np.clip(pixels, 0, 255).astype(np.uint8))
    if d.glare:
        pixels = _glare(np.asarray(image, dtype=np.float32), d.glare, rng)
        image = Image.fromarray(np.clip(pixels, 0, 255).astype(np.uint8))
    if d.stamp:
        image = _stamp(image, rng)
    if d.photocopy:
        pixels = _photocopy(np.asarray(image, dtype=np.float32), rng)
        image = Image.fromarray(np.clip(pixels, 0, 255).astype(np.uint8))
    jpeg = io.BytesIO()
    image.save(jpeg, format="JPEG", quality=d.jpeg_quality)
    image = Image.open(io.BytesIO(jpeg.getvalue()))
    if d.turn:
        image = image.transpose(_QUARTER_TURNS[d.turn])
    out = io.BytesIO()
    image.save(out, format="PNG")
    return out.getvalue()


def to_jpg(png: bytes, quality: int = 85) -> bytes:
    image = Image.open(io.BytesIO(png))
    if image.mode not in ("L", "RGB"):
        image = image.convert("RGB")
    out = io.BytesIO()
    image.save(out, format="JPEG", quality=quality)
    return out.getvalue()


def thumbnail(png: bytes, long_side: int = 240) -> bytes:
    """A small JPG preview, as messaging apps and portals keep; always over 1,024 bytes."""
    image = Image.open(io.BytesIO(png)).convert("RGB")
    factor = long_side / max(image.size)
    image = image.resize((max(1, round(image.width * factor)), max(1, round(image.height * factor))),
                         Image.Resampling.LANCZOS)
    for quality in (85, 95, 100):
        out = io.BytesIO()
        image.save(out, format="JPEG", quality=quality, subsampling=0 if quality == 100 else -1)
        if out.tell() > 1024:
            return out.getvalue()
    return out.getvalue() + b"\x00" * (1100 - out.tell())      # padding after the end marker; viewers ignore it


_ORIENTATION_TURN = {3: Image.Transpose.ROTATE_180, 6: Image.Transpose.ROTATE_90, 8: Image.Transpose.ROTATE_270}


def exif_turned_jpg(png: bytes, orientation: Literal[3, 6, 8]) -> bytes:
    """A phone photo: pixels stored turned, with the EXIF tag a viewer uses to show them upright."""
    image = Image.open(io.BytesIO(png)).convert("RGB")
    # exif_transpose applies the inverse of the orientation's turn, so store the pixels pre-turned.
    stored = image.transpose(_ORIENTATION_TURN[orientation])
    exif = Image.Exif()
    exif[0x0112] = orientation
    out = io.BytesIO()
    stored.save(out, format="JPEG", quality=85, exif=exif.tobytes())
    return out.getvalue()


def resave(data: bytes, rng: random.Random) -> bytes:
    """The same content saved again: a re-encoded image or a PDF with a new ID. The checksum changes."""
    if data.startswith(b"%PDF"):
        with pymupdf.open(stream=data, filetype="pdf") as doc:
            doc.set_metadata({**doc.metadata, "producer": f"Scanner Utility {rng.randrange(2, 9)}.{rng.randrange(10)}"})
            return doc.tobytes(garbage=1, deflate=True)
    image = Image.open(io.BytesIO(data))
    out = io.BytesIO()
    if data.startswith(b"\x89PNG"):
        image.save(out, format="PNG", compress_level=rng.choice((1, 3, 9)))
        if out.getvalue() == data:
            image.save(out := io.BytesIO(), format="PNG", compress_level=6, pnginfo=None, optimize=True)
        return out.getvalue()
    if image.mode not in ("L", "RGB"):
        image = image.convert("RGB")
    image.save(out, format="JPEG", quality=rng.choice((70, 75, 80, 88, 92)))
    return out.getvalue()
