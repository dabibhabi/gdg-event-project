"""Blur private details in console screenshots before they go into the deck.

Reads deck/raw/*.jpg, writes deck/project/shots/*.jpg. Uses tesseract word boxes to find
project number, project ID suffix, personal email and name; always blurs the avatar corner.
Run: REDACT="..." python3 scripts/redact_shots.py
"""
import csv
import io
import os
import pathlib
import re
import subprocess

from PIL import Image, ImageFilter

ROOT = pathlib.Path(__file__).resolve().parent.parent
RAW, OUT = ROOT / "deck/raw", ROOT / "deck/project/shots"
# Words to blur, e.g. REDACT="123456|my-project-id|myname" (kept out of the repo on purpose).
PRIVATE = re.compile(os.environ["REDACT"], re.I)
AVATAR = (1380, 0, 1440, 48)  # account avatar, top right of every console page


def private_boxes(path):
    tsv = subprocess.run(["tesseract", str(path), "-", "tsv"], capture_output=True, text=True, check=True).stdout
    for row in csv.DictReader(io.StringIO(tsv), delimiter="\t", quoting=csv.QUOTE_NONE):
        if row.get("text") and PRIVATE.search(row["text"]):
            x, y, w, h = (int(row[k]) for k in ("left", "top", "width", "height"))
            yield (x - 4, y - 4, x + w + 4, y + h + 4)


def blur(img, box):
    region = img.crop(box).filter(ImageFilter.GaussianBlur(10))
    img.paste(region, box[:2])


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    for src in sorted(RAW.glob("*.jpg")):
        img = Image.open(src).convert("RGB")
        boxes = [AVATAR, *private_boxes(src)]
        for b in boxes:
            blur(img, b)
        img.save(OUT / src.name, quality=90)
        print(f"{src.name}: {len(boxes) - 1} private words blurred")


if __name__ == "__main__":
    main()
