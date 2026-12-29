"""RackUp's Facebook, Instagram and TikTok: linked from every page's footer, named in both homes' structured data.
Python 3.8+, no packages: python -m unittest discover -s tools
"""
import json
import re
import sys
import unittest
from pathlib import Path
from urllib.parse import urlsplit

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build_directory as b  # noqa: E402
from test_build_directory import published, rendered_pages  # noqa: E402

# Literals, so a typo in the generator's constants fails here too. In the order every page shows them.
PROFILES = {"Facebook": "https://www.facebook.com/rackupbilliard",
            "Instagram": "https://www.instagram.com/rackupbilliard/",
            "TikTok": "https://www.tiktok.com/@rackupbilliard"}
# The bare store listings, also literals: the Organization names the ones its app does.
STORES = ["https://apps.apple.com/gr/app/id6800614202", "https://play.google.com/store/apps/details?id=com.rackup.app"]
HOMES = {"index.html": "https://getrackup.com/", "en/index.html": "https://getrackup.com/en/"}
LABEL = {"el": "RackUp στο {}", "en": "RackUp on {}"}
HAND = {"index.html", "en/index.html", "404.html", "support.html", "privacy.html", "m/index.html", "go/index.html",
        "f/index.html"}


def footer(rel, text):
    found = re.findall(r'<footer class="site-footer">(.*?)</footer>', text, re.S)
    if len(found) != 1:
        raise AssertionError(f"{rel}: expected one site footer, found {len(found)}")
    return found[0]


class SocialLinksTest(unittest.TestCase):

    def test_generator_links_the_real_profiles(self):
        self.assertEqual(b.FACEBOOK, PROFILES["Facebook"])
        self.assertEqual(b.INSTAGRAM, PROFILES["Instagram"])
        self.assertEqual(b.TIKTOK, PROFILES["TikTok"])

    def test_every_page_links_every_profile_from_its_footer_in_one_order(self):
        checked = set()
        for rel, text in published(".html"):
            lang = re.search(r'<html lang="(el|en)">', text).group(1)
            foot = footer(rel, text)
            for name, link in PROFILES.items():
                with self.subTest(page=rel, profile=name):
                    tags = re.findall(rf'<a href="{re.escape(link)}"[^>]*>{name}</a>', foot)
                    self.assertEqual(len(tags), 1, f"{rel}: the footer should link {link} once")
                    self.assertIn('rel="noopener"', tags[0])
                    self.assertIn(f'aria-label="{LABEL[lang].format(name)}"', tags[0], "label in the page's language")
            with self.subTest(page=rel):
                shown = re.findall(r'aria-label="RackUp [^"]*">([^<]*)</a>', foot)
                self.assertEqual(shown, list(PROFILES), f"{rel}: the profiles, in their one order and no other")
            checked.add(rel)
        missing = (HAND | rendered_pages()) - checked
        self.assertEqual(missing, set(), "pages the walk never reached")

    def test_each_home_organization_names_every_profile_and_both_stores(self):
        described = {}
        for rel, home in HOMES.items():
            text = (b.ROOT / rel).read_text(encoding="utf-8")
            blocks = re.findall(r'<script type="application/ld\+json">(.*?)</script>', text, re.S)
            self.assertEqual(len(blocks), 1, f"{rel}: one JSON-LD block on the home")
            nodes = json.loads(blocks[0])["@graph"]
            (org,) = [n for n in nodes if n["@type"] == "Organization"]
            self.assertEqual((org["name"], org["url"]), ("RackUp", "https://getrackup.com/"), rel)
            self.assertEqual(org["sameAs"], [*PROFILES.values(), *STORES], f"{rel}: the profiles, then the stores")
            self.assertNotIn("facebook.com/profile.php", text, "the numeric Facebook URL is replaced by the name")
            logo = urlsplit(org["logo"]["url"]).path.lstrip("/")
            self.assertTrue((b.ROOT / logo).is_file(), f"logo {logo} is not on the site")
            (app,) = [n for n in nodes if n["@type"] == "MobileApplication"]
            self.assertEqual(app["publisher"], {"@id": org["@id"]}, rel)
            self.assertEqual(app["sameAs"], STORES, f"{rel}: the app lists the store listings")
            self.assertEqual(app["url"], home, f"{rel}: the app points at the home of its language")
            described[rel] = {n["@type"]: n for n in nodes}
        for kind in ("Organization", "WebSite"):
            self.assertEqual(described["index.html"][kind], described["en/index.html"][kind],
                             f"the {kind} is one entity, so both homes describe it the same")


if __name__ == "__main__":
    unittest.main()
