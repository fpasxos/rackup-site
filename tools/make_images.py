"""Rebuilds assets/img from the iPhone captures in the sibling rackup repo. Dev only:
pip install Pillow && python tools/make_images.py [path/to/store-shots/raw/ios]
After rendering tools/og-card.html and og-card-en.html to the files OG_CARD names in
build_directory.py: python tools/make_images.py --og-card
The press page's pictures come along: the Play listing's own frames, from play-screenshots beside store-shots.
1-venues.png is left out: its hall count is a snapshot that goes stale as halls are added.
A hall's own page has no picture here: it would name one hall of the directory over the rest.
A screen with no capture there keeps the webp it has.
Look at every picture after a run: none may show a hall's name.
"""
import math
import shutil
import sys
from pathlib import Path

from PIL import Image

from build_directory import OG_CARD

ROOT = Path(__file__).resolve().parent.parent
# The unframed captures; from 2.3.3 the listing set itself carries captions.
SOURCE = ROOT.parent / "rackup" / "store-assets" / "store-shots" / "raw" / "ios"
OUT = ROOT / "assets" / "img"
LANGS = {"el": "el", "en": "en-GB"}
# A picture's capture, and the rows of it that are shown; None is the whole screen. The form names the
# hall it is for under "When" and again over its button. So `create` ends above the first, and `game` is
# the strip between the two, which starts higher in English, where the hall's address takes one line less.
SCREENS = {
    "create": ("2-create.png", {"el": (0, 2014), "en": (0, 2014)}),
    "game": ("6-carom.png", {"el": (1447, 2425), "en": (1402, 2380)}),
    "welcome": ("5-welcome.png", None),
}
WIDTHS = (360, 720)


def part(shot, rows, name):
    """Those rows of a capture. Both cuts must run through empty screen; in one whose rows moved they rarely do."""
    top, bottom = rows
    for row in (top, bottom - 1):
        if any(low != high for low, high in shot.crop((0, row, shot.width, row + 1)).getextrema()):
            sys.exit(f"{name}: row {row} cuts through something. Read this capture's rows into SCREENS.")
    return shot.crop((0, top, shot.width, bottom))


def build(source):
    OUT.mkdir(parents=True, exist_ok=True)
    for lang, folder in LANGS.items():
        for screen, (name, rows) in SCREENS.items():
            if not (source / folder / name).is_file():
                print(f"kept assets/img/{lang}-{screen}-*.webp: no {folder}/{name} in {source}")
                continue
            with Image.open(source / folder / name) as shot:
                shot = shot.convert("RGB")
                if rows:
                    shot = part(shot, rows[lang], f"{folder}/{name}")
                # 1x height rounded up so 2x is exactly double; srcset pairs stay true density pairs.
                one_x = math.ceil(WIDTHS[0] * shot.height / shot.width)
                for width in WIDTHS:
                    height = one_x * width // WIDTHS[0]
                    out = OUT / f"{lang}-{screen}-{width}.webp"
                    shot.resize((width, height), Image.LANCZOS).save(out, "WEBP", quality=80, method=6)
                    print(f"{out.relative_to(ROOT)}  {width}x{height}  {out.stat().st_size:,} bytes")


def optimise_og_card():
    # Lossless only: a 256-colour palette bands the glow and the 9 and 10 balls.
    for path in (ROOT / name for name in OG_CARD.values()):
        with Image.open(path) as card:
            card = card.convert("RGB")
        card.save(path, "PNG", optimize=True)
        print(f"{path.relative_to(ROOT)}  {card.width}x{card.height}  {path.stat().st_size:,} bytes")


PRESS = ROOT / "press" / "screenshots"
PRESS_LANGS = {"el": "el-GR", "en": "en-GB"}
FRAMES = ("1-post", "2-halls", "3-look", "4-game")


def press(source):
    """Each frame of the listing as it is, to download, and at half its size, to look at on the page."""
    for lang, folder in PRESS_LANGS.items():
        for name in FRAMES:
            frame, out = source / folder / f"{name}.png", PRESS / lang / f"{name}.png"
            if not frame.is_file():
                print(f"kept press/screenshots/{lang}/{name}*: no {folder}/{name}.png in {source}")
                continue
            shutil.copyfile(frame, out)
            with Image.open(out) as shot:
                half = shot.convert("RGB").resize((shot.width // 2, shot.height // 2), Image.LANCZOS)
            small = out.with_name(f"{name}-{half.width}.webp")
            half.save(small, "WEBP", quality=80, method=6)
            for path in (out, small):
                print(f"{path.relative_to(ROOT)}  {path.stat().st_size:,} bytes")


if __name__ == "__main__":
    if sys.argv[1:] == ["--og-card"]:
        optimise_og_card()
    else:
        captures = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else SOURCE
        build(captures)
        press(captures.parents[2] / "play-screenshots")
