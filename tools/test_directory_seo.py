"""Search copy on the directory pages: titles, descriptions, leads, the download card, JSON-LD.
Python 3.8+, no packages: python -m unittest discover -s tools
"""
import html
import json
import re
import sys
import unittest
from pathlib import Path
from urllib.parse import urljoin

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build_directory as b  # noqa: E402

TITLE_LIMIT = 60
TAIL_EL = "Βρες αντίπαλο με το δωρεάν RackUp."
TAIL_EN = "Find an opponent with the free RackUp app."


def hall(vid, address, phone=None, city="Larissa", name=None):
    v = {"id": vid, "name": name or vid.title(), "city": city, "country": "GR", "address": address, "sortOrder": 1}
    if phone:
        v["phone"] = phone
    return v


def directory_pages():
    """Repo path -> text for every generated page under the two directory roots."""
    roots = (f"{b.EL_ROOT}/", f"{b.EN_ROOT}/")
    pages = {}
    for path, text in b.render().items():
        rel = path.relative_to(b.ROOT).as_posix()
        if path.suffix == ".html" and rel.startswith(roots):
            pages[rel] = text
    return dict(sorted(pages.items()))


def city_pages():
    """(city, halls, lang, text) for every generated city page."""
    cities = b.group_by_city(b.load_venues())
    for city, halls in sorted(cities.items()):
        for lang in ("el", "en"):
            yield city, halls, lang, b.city_page(city, halls, cities, lang)


def strip_tags(fragment):
    return " ".join(html.unescape(re.sub(r"<[^>]+>", " ", fragment)).split())


def visible_text(text):
    """What a reader sees: the body, without scripts or tags."""
    body = re.search(r"<body>(.*)</body>", text, re.S).group(1)
    return strip_tags(re.sub(r"<script\b.*?</script>", " ", body, flags=re.S))


def card_text(text):
    return strip_tags(re.search(r'<section class="cta-card" id="download">(.*?)</section>', text, re.S).group(1))


def is_greek(rel):
    return rel.startswith(f"{b.EL_ROOT}/")


def title(text):
    return html.unescape(re.search(r"<title>(.*?)</title>", text).group(1))


def description(text):
    return html.unescape(re.search(r'<meta name="description" content="([^"]*)">', text).group(1))


class TitleAndDescriptionTest(unittest.TestCase):

    def test_titles_name_the_hall_count_and_fit_sixty_characters(self):
        for city, halls, lang, text in city_pages():
            n, (_, _, in_el) = len(halls), b.CITIES[city]
            if n == 1:
                continue
            expected = (f"Μπιλιάρδο {in_el}: {n} αίθουσες μπιλιάρδου | RackUp" if lang == "el"
                        else f"Pool and billiards in {city}: {n} halls | RackUp")
            self.assertEqual(title(text), expected, f"{city} {lang}")
        for rel, text in directory_pages().items():
            self.assertLessEqual(len(title(text)), TITLE_LIMIT, f"{rel}: {title(text)}")

    def test_one_hall_titles_name_the_hall_and_drop_the_brand_only_to_fit(self):
        naxos = b.city_page("Naxos", [hall("venue-n", "Odos 1", city="Naxos", name="Galaxias Billiards")],
                            {}, "el")
        self.assertEqual(title(naxos), "Μπιλιάρδο στη Νάξο: Galaxias Billiards | RackUp")
        long_name = "Rolling Billiards & Coffee Bar"
        sparti = b.city_page("Sparti", [hall("venue-s", "Odos 1", city="Sparti", name=long_name)], {}, "el")
        self.assertEqual(title(sparti), f"Μπιλιάρδο στη Σπάρτη: {long_name}")

    def test_descriptions_fit_are_unique_and_name_the_city(self):
        self.assertEqual(b.DESCRIPTION_LIMIT, 155)
        seen = {}
        for rel, text in directory_pages().items():
            found = description(text)
            self.assertLessEqual(len(found), b.DESCRIPTION_LIMIT, f"{rel}: {found}")
            self.assertNotIn(found, seen, f"{rel} repeats the description of {seen.get(found)}")
            seen[found] = rel
        for city, _, lang, text in city_pages():
            self.assertIn(b.CITIES[city][2] if lang == "el" else city, description(text), f"{city} {lang}")

    def test_descriptions_say_what_each_hall_comes_with(self):
        phones = [hall("a", "Odos 1, Kalamaria", "+30 1"), hall("b", "Odos 2, Pylaia", "+30 2")]
        mixed = [hall("a", "Odos 1"), hall("b", "Odos 2", "+30 2")]
        carom = [dict(hall("a", "Odos 1"), caromTables=2), hall("b", "Odos 2", "+30 2")]
        # Districts make it «Μπιλιάρδα», the plural people search for; English lists none, as most are Greek.
        self.assertEqual(description(b.city_page("Larissa", phones, {}, "el")),
                         f"Μπιλιάρδα στη Λάρισα: 2 αίθουσες με διευθύνσεις και τηλέφωνα. "
                         f"Περιοχές: Kalamaria, Pylaia. {TAIL_EL}")
        self.assertEqual(description(b.city_page("Larissa", mixed, {}, "el")),
                         "Μπιλιάρδο στη Λάρισα: 2 αίθουσες με διευθύνσεις. "
                         "Βρες αντίπαλο για αμερικάνικο μπιλιάρδο με το δωρεάν RackUp.")
        self.assertEqual(description(b.city_page("Larissa", carom, {}, "el")),
                         "Μπιλιάρδο στη Λάρισα: 2 αίθουσες με διευθύνσεις. "
                         "Βρες αντίπαλο για αμερικάνικο ή γαλλικό μπιλιάρδο με το δωρεάν RackUp.")
        self.assertEqual(description(b.city_page("Larissa", phones, {}, "en")),
                         "Pool and billiards in Larissa: 2 halls with addresses and phone numbers. "
                         "Find an opponent for pool with the free RackUp app.")
        self.assertEqual(description(b.city_page("Larissa", mixed, {}, "en")),
                         "Pool and billiards in Larissa: 2 halls with addresses. "
                         "Find an opponent for pool with the free RackUp app.")
        self.assertEqual(description(b.city_page("Larissa", carom, {}, "en")),
                         "Pool and billiards in Larissa: 2 halls with addresses. "
                         "Find an opponent for pool or carom with the free RackUp app.")

    def test_one_hall_descriptions_name_neither_its_address_nor_its_phone(self):
        with_phone = [hall("a", "Odos 1, Chora", "+30 698", city="Naxos", name="Galaxias")]
        without = [hall("a", "Odos 1, Chora", city="Naxos", name="Galaxias")]
        carom = [dict(hall("a", "Odos 1, Chora", "+30 698", city="Naxos", name="Galaxias"), hasCarom=True)]
        cases = {
            ("el", 0): "Μπιλιάρδο στη Νάξο: μία αίθουσα στον κατάλογο, με διεύθυνση και τηλέφωνο. "
                       "Βρες αντίπαλο για αμερικάνικο με το δωρεάν RackUp.",
            ("el", 1): "Μπιλιάρδο στη Νάξο: μία αίθουσα στον κατάλογο, με διεύθυνση. "
                       "Βρες αντίπαλο για αμερικάνικο με το δωρεάν RackUp.",
            ("el", 2): "Μπιλιάρδο στη Νάξο: μία αίθουσα στον κατάλογο, με διεύθυνση και τηλέφωνο. "
                       "Βρες αντίπαλο για αμερικάνικο ή γαλλικό με το δωρεάν RackUp.",
            ("en", 0): "Pool and billiards in Naxos: one hall in the directory, with its address and phone. "
                       "Find an opponent for pool with the free RackUp app.",
            ("en", 1): "Pool and billiards in Naxos: one hall in the directory, with its address. "
                       "Find an opponent for pool with the free RackUp app.",
            ("en", 2): "Pool and billiards in Naxos: one hall in the directory, with its address and phone. "
                       "Find an opponent for pool or carom with the free RackUp app.",
        }
        for (lang, i), expected in cases.items():
            halls = (with_phone, without, carom)[i]
            self.assertEqual(description(b.city_page("Naxos", halls, {}, lang)), expected, (lang, i))

    def test_the_first_description_within_the_floor_and_the_limit_wins(self):
        short, mid, long = "a" * 100, "b" * 120, "c" * 200
        self.assertEqual(b.fitted(short, mid, floor=110), mid, "too short gives way to one that fits both")
        self.assertEqual(b.fitted(short, long, floor=110), short, "too short beats too long")
        self.assertEqual(b.fitted(None, long, mid), mid, "no districts fitted, and too long is skipped")
        self.assertEqual(b.fitted(long, "d" * 160), "d" * 160, "nothing fits: the last, as before")

    def test_every_city_description_keeps_the_audits_rules(self):
        """No Greek letters in English, Greek at least GREEK_FLOOR long, no one-hall address or phone,
        carom only where a hall has carom tables, and «Μπιλιάρδα» wherever districts are listed."""
        greek, listed = re.compile("[Ͱ-Ͽἀ-῿]"), 0
        for city, halls, lang, text in city_pages():
            found, carom = description(text), any(b.offers_carom(v) for v in halls)
            with self.subTest(city=city, lang=lang):
                if lang == "en":
                    self.assertNotRegex(found, greek)
                else:
                    self.assertGreaterEqual(len(found), b.GREEK_FLOOR)
                if len(halls) == 1:
                    v = halls[0]
                    if v.get("phone"):
                        self.assertNotIn(v["phone"], found)
                    if v["address"] not in (city, b.CITIES[city][1]):
                        self.assertNotIn(v["address"], found)
                if not carom:
                    self.assertNotRegex(found, r"γαλλικ|carom")
                if "Περιοχές:" in found:
                    self.assertTrue(found.startswith(f"Μπιλιάρδα {b.CITIES[city][2]}: "), found)
                    listed += 1
        self.assertGreater(listed, 0, "no description lists districts")


class LeadTest(unittest.TestCase):
    WRITE_EL = f'<a href="mailto:{b.EMAIL}">Γράψε μας</a>'
    WRITE_EN = f'<a href="mailto:{b.EMAIL}">Email us</a>'

    def lead(self, city, halls, lang):
        return re.search(r'<p class="lead">(.*?)</p>', b.city_page(city, halls, {}, lang), re.S).group(1)

    def test_one_hall_lead_names_the_hall_and_its_district(self):
        naxos = [hall("venue-n", "Εξαρχοπούλου, Χώρα", "+30 698", city="Naxos", name="Galaxias Billiards")]
        self.assertEqual(self.lead("Naxos", naxos, "el"),
                         "Νάξος: ο κατάλογος του RackUp έχει μία αίθουσα μπιλιάρδου, το Galaxias Billiards (Χώρα). "
                         f"Ξέρεις κι άλλα μπιλιάρδα στη Νάξο; {self.WRITE_EL}.")
        self.assertEqual(self.lead("Naxos", naxos, "en"),
                         'Naxos (<span lang="el">Νάξος</span>): RackUp\'s directory lists one billiard hall, '
                         'Galaxias Billiards (<span lang="el">Χώρα</span>). '
                         f"Know another billiard hall in Naxos? {self.WRITE_EN}.")
        patras = [hall("venue-p", "Αγίου Ανδρέου 74", city="Patras", name="Πικέ Hall")]
        self.assertEqual(self.lead("Patras", patras, "el"),
                         "Πάτρα: ο κατάλογος του RackUp έχει μία αίθουσα μπιλιάρδου, το Πικέ Hall. "
                         f"Ξέρεις κι άλλα μπιλιάρδα στην Πάτρα; {self.WRITE_EL}.")
        self.assertEqual(self.lead("Patras", patras, "en"),
                         'Patras (<span lang="el">Πάτρα</span>): RackUp\'s directory lists one billiard hall, '
                         f'<span lang="el">Πικέ Hall</span>. Know another billiard hall in Patras? {self.WRITE_EN}.')

    def test_lead_lists_up_to_four_districts_and_says_when_halls_lie_elsewhere(self):
        covered = [hall("a", "Odos 1, Kalamaria", "+30 1"), hall("b", "Odos 2, Pylaia", "+30 2")]
        # A label, never «σε Αγ. Παντελεήμονας»: «σε» wants each district in the accusative.
        self.assertEqual(self.lead("Larissa", covered, "el"),
                         "Λάρισα: 2 αίθουσες μπιλιάρδου στον κατάλογο του RackUp. Περιοχές: Kalamaria και Pylaia. "
                         "Παρακάτω θα βρεις τα μπιλιάρδα με τις διευθύνσεις και τα τηλέφωνά τους.")
        # Districts in Latin letters, as many Cypriot halls write them, stay in the page's language.
        self.assertEqual(self.lead("Larissa", covered, "en"),
                         'Larissa (<span lang="el">Λάρισα</span>): RackUp\'s directory lists 2 billiard halls, in '
                         "Kalamaria and Pylaia. Below, each hall comes with its address and phone number.")
        unplaced = covered + [hall("c", "Odos 3")]
        self.assertIn("Περιοχές: Kalamaria, Pylaia και άλλες.", self.lead("Larissa", unplaced, "el"))
        self.assertIn("Kalamaria, Pylaia and elsewhere.", self.lead("Larissa", unplaced, "en"))
        greek = [hall("a", "Odos 1, Καλαμαριά"), hall("b", "Odos 2, Pylaia")]
        self.assertIn('in <span lang="el">Καλαμαριά</span> and Pylaia.', self.lead("Larissa", greek, "en"))
        many = [hall(f"h{i}", f"Odos {i}, {area}") for i, area in enumerate(("Ano", "Kato", "Mesa", "Exo", "Pano"))]
        self.assertIn("Περιοχές: Ano, Kato, Mesa, Exo και άλλες. Παρακάτω θα βρεις τα μπιλιάρδα με τις "
                      "διευθύνσεις τους.", self.lead("Larissa", many, "el"))
        self.assertIn("Below, each hall comes with its address.", self.lead("Larissa", many, "en"))

    def test_no_greek_lead_puts_a_district_after_se(self):
        for city, halls, lang, text in city_pages():
            if lang != "el":
                continue
            lead = re.search(r'<p class="lead">(.*?)</p>', text, re.S).group(1)
            self.assertNotIn(", σε ", lead, city)
            self.assertEqual("Περιοχές: " in lead, len(b.areas_of(halls)) >= 2, city)

    def test_every_city_page_opens_with_the_city_and_says_mpiliarda_once(self):
        for city, _, lang, text in city_pages():
            name_el = b.CITIES[city][1]
            lead = re.search(r'<p class="lead">(.*?)</p>', text, re.S).group(1)
            if lang == "el":
                self.assertTrue(lead.startswith(f"{name_el}: "), lead)
                self.assertEqual(len(re.findall(r"\bμπιλιάρδα\b", visible_text(text))), 1, city)
            else:
                self.assertTrue(lead.startswith(f'{city} (<span lang="el">{name_el}</span>): '), lead)


def structured(text):
    return json.loads(re.search(r'<script type="application/ld\+json">(.*?)</script>', text, re.S).group(1))


def node(data, kind):
    found = [n for n in data["@graph"] if n["@type"] == kind]
    if len(found) != 1:
        raise AssertionError(f"expected one {kind}, found {len(found)}")
    return found[0]


def visible_crumbs(text):
    """(name, URL) for each crumb as shown, resolved against the canonical URL; the last is the page."""
    canonical = re.search(r'<link rel="canonical" href="([^"]*)">', text).group(1)
    crumbs = []
    for part in re.search(r'<p class="crumbs">(.*?)</p>', text, re.S).group(1).split(" › "):
        link = re.fullmatch(r'<a href="([^"]*)">(.*)</a>', part)
        crumbs.append((strip_tags(link.group(2)), urljoin(canonical, link.group(1))) if link
                      else (strip_tags(part), canonical))
    return crumbs


class StructuredDataTest(unittest.TestCase):

    def test_breadcrumbs_in_json_ld_match_the_visible_ones(self):
        cities = b.group_by_city(b.load_venues())
        # A hub country's city pages pass through its hub: RackUp › halls › country › city.
        under_hub = {b.CITIES[c][0]: b.HUBS[b.country_of(h)] for c, h in cities.items() if b.country_of(h) in b.HUBS}
        for rel, text in directory_pages().items():
            with self.subTest(page=rel):
                trail = node(structured(text), "BreadcrumbList")["itemListElement"]
                self.assertEqual([(c["name"], c["item"]) for c in trail], visible_crumbs(text))
                self.assertEqual([c["position"] for c in trail], list(range(1, len(trail) + 1)))
                home = f"{b.BASE_URL}/" if is_greek(rel) else f"{b.BASE_URL}/en/"
                self.assertEqual(trail[0]["item"], home)
                index = rel in (f"{b.EL_ROOT}/index.html", f"{b.EN_ROOT}/index.html")
                slug = rel.split("/")[-2]
                self.assertEqual(len(trail), 2 if index else 4 if slug in under_hub else 3)
                if slug in under_hub:
                    root = b.EL_ROOT if is_greek(rel) else b.EN_ROOT
                    self.assertEqual(trail[2]["item"], b.url(f"{root}/{under_hub[slug]}/"))

    def test_index_pages_keep_their_city_list(self):
        cities = b.group_by_city(b.load_venues())
        for rel in (f"{b.EL_ROOT}/index.html", f"{b.EN_ROOT}/index.html"):
            listing = node(structured(directory_pages()[rel]), "ItemList")
            self.assertEqual(listing["numberOfItems"], len(cities), rel)
            self.assertEqual(len(listing["itemListElement"]), len(cities), rel)

    def test_halls_are_sports_venues_with_one_id_in_both_languages(self):
        cities = b.group_by_city(b.load_venues())
        for city, halls in cities.items():
            slug = b.CITIES[city][0]
            greek = b.city_page(city, halls, cities, "el")
            ids = {}
            for lang in ("el", "en"):
                items = [li["item"] for li in node(structured(b.city_page(city, halls, cities, lang)),
                                                   "ItemList")["itemListElement"]]
                ids[lang] = [item["@id"] for item in items]
                for v, item in zip(halls, items):
                    self.assertEqual(item["@type"], "SportsActivityLocation")
                    self.assertEqual(item["@id"], f"{b.BASE_URL}/{b.EL_ROOT}/{slug}/#{v['id']}")
                    self.assertLessEqual(set(item), {"@type", "@id", "name", "address", "telephone", "url"})
                    self.assertEqual("telephone" in item, bool(v.get("phone")), v["id"])
                    self.assertEqual("url" in item, bool(v.get("website")), v["id"])
                    self.assertIn(f'id="{v["id"]}"', greek, "the @id must point at an anchor on the Greek page")
            self.assertEqual(ids["el"], ids["en"], city)


class DownloadCardTest(unittest.TestCase):

    def test_card_names_pool_and_carom_and_how_the_app_finds_a_game(self):
        greek = ("αμερικάνικο (8-Ball, 9-Ball, 10-Ball)", "γαλλικό (τρίσποντο, μονόσποντο)",
                 "στις αίθουσες με τραπέζια γαλλικού", "ζήτα να μπεις σε τραπέζι που άνοιξε κάποιος άλλος",
                 "Στη ροή φιλτράρεις ανά πόλη",
                 "η Κατάταξη δείχνει τις πιο ζωντανές αίθουσες και τους πιο δραστήριους παίκτες")
        english = ("pool (8-Ball, 9-Ball, 10-Ball)", "carom (3-cushion, 1-cushion)", "at halls with carom tables",
                   "ask to join a table someone else opened", "The feed filters by city",
                   "Rankings shows the liveliest halls and the most active players")
        for rel, text in directory_pages().items():
            card = card_text(text)
            for phrase in greek if is_greek(rel) else english:
                self.assertIn(phrase, card, rel)
            self.assertNotIn("8άρα", card, rel)

    def test_greek_pages_say_amerikaniko_and_never_poul(self):
        poul = re.compile(r"\bπουλ\b", re.I)
        for rel, text in directory_pages().items():
            seen = visible_text(text)
            if is_greek(rel):
                self.assertIn("αμερικάνικο", seen, rel)
                self.assertIn("γαλλικό", seen, rel)
                self.assertNotRegex(seen, poul, rel)
            else:
                self.assertIn("carom", seen, rel)


if __name__ == "__main__":
    unittest.main()
