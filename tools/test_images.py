"""Guards the screenshots and the social card. Python 3.8+, no packages:
python -m unittest discover -s tools
"""
import re
import struct
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build_directory as b  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
IMG = ROOT / "assets" / "img"
WEBPS = [IMG / f"{lang}-{screen}-{width}.webp"
         for lang in ("el", "en") for screen in ("create", "game", "welcome") for width in (360, 720)]
WEBP_MAX = 60 * 1024
OG_MAX = 300 * 1024
# Old cards that link previews cached before the switch still fetch by URL. No page names them
# (tools/test_site.py). Each pair is added in a block of its own, and goes with it about 30 days later.
RETIRED_CARDS = ()

# Until about 30 days after the card with 2.5.2's form is live.
RETIRED_CARDS += ("og-card-2026-11-12.png", "og-card-2026-11-12-en.png")


def webp_size(data):
    """(width, height) from a RIFF/WEBP header with a VP8, VP8L or VP8X first chunk."""
    if data[:4] != b"RIFF" or data[8:12] != b"WEBP":
        raise ValueError("not a WebP file")
    chunk = data[12:16]
    if chunk == b"VP8 ":
        if data[23:26] != b"\x9d\x01\x2a":
            raise ValueError("VP8 frame without its start code")
        w, h = struct.unpack("<HH", data[26:30])
        return w & 0x3FFF, h & 0x3FFF
    if chunk == b"VP8L":
        if data[20] != 0x2F:
            raise ValueError("VP8L without its signature")
        bits = struct.unpack("<I", data[21:25])[0]
        return (bits & 0x3FFF) + 1, ((bits >> 14) & 0x3FFF) + 1
    if chunk == b"VP8X":
        w = int.from_bytes(data[24:27], "little") + 1
        h = int.from_bytes(data[27:30], "little") + 1
        return w, h
    raise ValueError(f"unknown WebP chunk {chunk!r}")


def png_size(data):
    if data[:8] != b"\x89PNG\r\n\x1a\n" or data[12:16] != b"IHDR":
        raise ValueError("not a PNG file")
    return struct.unpack(">II", data[16:24])


class ImagesTest(unittest.TestCase):

    def test_images_are_light_and_sized(self):
        for path in WEBPS:
            with self.subTest(image=path.name):
                self.assertTrue(path.is_file(), f"missing {path.relative_to(ROOT)}")
                data = path.read_bytes()
                self.assertLess(len(data), WEBP_MAX, f"{path.name} is {len(data)} bytes")
                width, _ = webp_size(data)
                self.assertIn(width, (360, 720), path.name)
                self.assertEqual(width, int(path.stem.rsplit("-", 1)[1]), "width disagrees with the name")
        for card in (ROOT / name for name in b.OG_CARD.values()):
            self.assertTrue(card.is_file(), f"missing assets/{card.name}")
            data = card.read_bytes()
            self.assertEqual(png_size(data), (1200, 630), card.name)
            self.assertLess(len(data), OG_MAX, f"{card.name} is {len(data)} bytes")

    def test_only_the_current_and_retired_cards_are_kept(self):
        """Pages name only a current card; a retired one stays a real card for cached previews."""
        self.assertEqual({card.name for card in (ROOT / "assets").glob("og-card*.png")},
                         {Path(name).name for name in b.OG_CARD.values()} | set(RETIRED_CARDS))
        for name in RETIRED_CARDS:
            self.assertEqual(png_size((ROOT / "assets" / name).read_bytes()), (1200, 630), name)

    def test_the_press_page_offers_every_press_picture_at_the_size_it_says(self):
        """To download, the Play listing's frame; to look at, the same at half its size. No picture is left over."""
        press = ROOT / "press"
        page = (press / "index.html").read_text(encoding="utf-8")
        offers = re.findall(r'<a href="(screenshots/(el|en)/[^"]+)\.png" download="rackup-[a-z-]+-(el|en)\.png">'
                            r'<img src="([^"]+)" width="540" height="960"', page)
        self.assertEqual(8, len(offers))
        for shot, lang, saved_as, small in offers:
            with self.subTest(picture=shot):
                self.assertEqual(lang, saved_as, "it would be saved under the other language's name")
                self.assertEqual(small, f"{shot}-540.webp", "the page shows one picture and offers another")
                self.assertEqual(png_size((press / f"{shot}.png").read_bytes()), (1080, 1920))
                data = (press / small).read_bytes()
                self.assertEqual(webp_size(data), (540, 960))
                self.assertLess(len(data), WEBP_MAX, f"{small} is {len(data)} bytes")
        self.assertEqual(2, page.count("PNG, 1080 x 1920 px"), "each language says the size")
        names = re.findall(r'download="([^"]+)"', page)
        self.assertEqual(len(names), len(set(names)), "two downloads would share a name")
        self.assertEqual({path.relative_to(press).as_posix() for path in (press / "screenshots").rglob("*.*")},
                         {shot + end for shot, *_ in offers for end in (".png", "-540.webp")})


if __name__ == "__main__":
    unittest.main()
