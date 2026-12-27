"""Every letter the flower is made of, drawn once and kept at three sizes."""
from pathlib import Path
import numpy as np
import regex
from fontTools.ttLib import TTFont
from PIL import Image, ImageDraw, ImageFont

WORDS = [
    "I love you", "Te amo", "Je t’aime", "Ich liebe dich", "Ti amo", "Eu te amo", "Я тебя люблю", "Σ’ αγαπώ",
    "ನಾನು ನಿನ್ನನ್ನು ಪ್ರೀತಿಸುತ್ತೇನೆ", "నిన్ను ప్రేమిస్తున్నాను", "मुझे तुमसे प्यार है", "நான் உன்னை காதலிக்கிறேன்",
    "ഞാൻ നിന്നെ സ്നേഹിക്കുന്നു", "আমি তোমাকে ভালোবাসি", "愛してる", "我爱你", "사랑해", "أحبك", "Seni seviyorum",
    "Ik hou van jou", "Kocham cię", "Jag älskar dig", "Nakupenda", "Mahal kita", "Szeretlek", "Miluji tě", "Te iubesc",
]
FONTS = Path(__file__).parent / "fonts"
EM, HIGH, WIDE = 64, 96, 224          # letter size and tile size in the largest copy
VIRAMA = "\u0ccd\u0c4d\u094d\u0d4d\u09cd"

_fonts = [(ImageFont.truetype(str(p), EM), set(TTFont(p).getBestCmap())) for p in
          [FONTS / f"{n}.ttf" for n in ("mono-latin", "mono-latin-ext", "mono-greek", "mono-cyrillic", "kannada", "telugu",
           "devanagari", "tamil", "malayalam", "bengali", "japanese", "chinese", "korean", "arabic")]]


def split(phrase):
    """Break a phrase into pieces that can stand alone. Joined scripts keep their joins."""
    if any("\u0600" <= c <= "\u06ff" for c in phrase):
        return phrase.split(" ")
    out = []
    for g in regex.findall(r"\X", phrase):
        if out and out[-1][-1] in VIRAMA and g != " ":
            out[-1] += g
        else:
            out.append(g)
    return out


def font_for(piece):
    for font, has in _fonts:
        if all(ord(c) in has or c in "\u200c\u200d" for c in piece):
            return font
    raise LookupError(f"no font for {piece!r}")


def build():
    pieces = sorted({g for w in WORDS for g in split(w) if g != " "})
    tiles, advance = [], {" ": 0.42}
    for g in pieces:
        im, font = Image.new("L", (WIDE, HIGH)), font_for(g)
        long = font.getlength(g)
        ImageDraw.Draw(im).text((WIDE / 2 - long / 2, 68), g, 255, font=font, anchor="ls")
        tiles.append(np.asarray(im))
        advance[g] = long / EM + (0.0 if len(g) == 1 and ord(g) < 0x500 else 0.06)
    big = np.stack(tiles).astype(np.float32) / 255
    half = lambda a: (a[:, ::2, ::2] + a[:, 1::2, ::2] + a[:, ::2, 1::2] + a[:, 1::2, 1::2]) / 4
    mid = half(big)
    number = {g: i for i, g in enumerate(pieces)}
    phrases = [[(number.get(g, -1), advance[g]) for g in split(w)] for w in WORDS]
    return phrases, (big, mid, half(mid))
