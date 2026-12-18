"""Pictures to look at: depth in color with distances written on it, labels with their names."""

import numpy as np
from PIL import Image, ImageDraw, ImageFont

SIZE = (504, 336)  # each picture in a panel
FONT = ImageFont.load_default(size=14)
NEAR_TO_FAR = [(253, 231, 37), (94, 201, 98), (33, 145, 140), (59, 82, 139), (68, 1, 84)]
NONE_TO_LARGE = [(255, 255, 255), (255, 150, 120), (200, 0, 0)]


def shade(values: np.ndarray, low: float, high: float, colors: list = NEAR_TO_FAR) -> Image.Image:
    """Color each value by where it lies from low to high. Infinity and NaN come out black."""
    stops = np.array(colors, np.float32)
    known = np.isfinite(values)
    place = np.clip((np.where(known, values, low) - low) / max(high - low, 1e-6), 0, 1) * (len(stops) - 1)
    below = np.minimum(place.astype(int), len(stops) - 2)
    share = (place - below)[..., None]
    out = stops[below] * (1 - share) + stops[below + 1] * share
    out[~known] = 0
    return Image.fromarray(out.astype(np.uint8))


def depth(meters: np.ndarray, low: float, high: float) -> Image.Image:
    """Depth with yellow near and purple far, and the distance written at six points."""
    picture = shade(meters, low, high).resize(SIZE)
    draw = ImageDraw.Draw(picture)
    rows, columns = meters.shape
    for down in (0.25, 0.75):
        for across in (1 / 6, 1 / 2, 5 / 6):
            value = meters[int(down * rows), int(across * columns)]
            if np.isfinite(value):
                x, y = across * SIZE[0], down * SIZE[1]
                draw.ellipse((x - 3, y - 3, x + 3, y + 3), fill="white", outline="black")
                draw.text(
                    (x + 6, y - 9), f"{value:.1f} m", "white", FONT, stroke_width=2, stroke_fill="black"
                )
    return picture


def labels(classes: np.ndarray, described: list[dict]) -> Image.Image:
    """Labels in their class colors, with the names of the five largest classes."""
    colors = np.array([c["color"] for c in described], np.uint8)
    picture = Image.fromarray(colors[classes]).resize(SIZE, Image.NEAREST)
    draw = ImageDraw.Draw(picture)
    largest = np.argsort(np.bincount(classes.ravel(), minlength=len(described)))[::-1][:5]
    for line, index in enumerate(largest):
        y = 6 + 18 * line
        draw.rectangle((6, y, 20, y + 14), fill=tuple(colors[index]), outline="white")
        draw.text((26, y - 1), described[index]["name"], "white", FONT, stroke_width=2, stroke_fill="black")
    return picture


def panel(parts: list[tuple[str, Image.Image]]) -> Image.Image:
    """Pictures side by side, each under its caption."""
    sheet = Image.new("RGB", (SIZE[0] * len(parts), SIZE[1] + 22), "white")
    draw = ImageDraw.Draw(sheet)
    for place, (caption, picture) in enumerate(parts):
        draw.text((SIZE[0] * place + 6, 3), caption, "black", FONT)
        sheet.paste(picture.convert("RGB").resize(SIZE), (SIZE[0] * place, 22))
    return sheet
