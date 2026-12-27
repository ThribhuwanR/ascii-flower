"""Only needed if you change WORDS in ../history/film/letters.py. Draws every letter into letters.npz.
Needs: pip install pillow fonttools regex numpy   (on Linux or Mac, so that joined scripts are shaped properly)"""
import json, sys
from pathlib import Path
import numpy as np
here = Path(__file__).parent
sys.path.insert(0, str(here.parent / "history" / "film"))
import letters

phrases, (big, _, _) = letters.build()
n, h, w = big.shape
across = 2048 // w
sheet = np.zeros((2048, 2048), np.uint8)
assert -(-n // across) * h <= 2048
for i in range(n):
    y, x = divmod(i, across)
    sheet[y * h:y * h + h, x * w:x * w + w] = big[i] * 255
np.savez_compressed(here / "letters.npz", sheet=sheet, phrases=json.dumps(phrases))
print(n, "letters")
