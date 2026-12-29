"""Support and privacy in the new design: the policy's words and the pages' anchors survive.
Python 3.8+, no packages: python -m unittest discover -s tools
"""
import html
import json
import re
import sys
import textwrap
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build_directory as b  # noqa: E402
from test_build_directory import published  # noqa: E402

# Frozen from 210b04f, the policy Apple and Google accepted, so a shallow clone runs these too.
# After a deliberate policy change, refresh the text: python tools/test_pages_support.py --capture
FIXTURES = Path(__file__).resolve().parent / "fixtures"
POLICY_TEXT = FIXTURES / "privacy-text.txt"
PAGE_IDS = FIXTURES / "support-privacy-ids.json"
GREEK_JUMP = '<p lang="el"><a href="#el">Στα Ελληνικά</a></p>'


def current(name):
    return (b.ROOT / name).read_text(encoding="utf-8")


def main_html(page):
    found = re.search(r"<main\b[^>]*>(.*?)</main>", page, re.S)
    if not found:
        raise AssertionError("page has no <main>")
    return found.group(1)


def visible_text(fragment):
    """Tags out, entities decoded, whitespace collapsed: what a reader of the page sees."""
    return " ".join(html.unescape(re.sub(r"<[^>]+>", "", fragment)).split())


def ids(page):
    return set(re.findall(r'\bid="([^"]+)"', page))


def policy_words(page):
    """The policy's words; the jump link to the Greek summary is navigation, not policy."""
    return visible_text(main_html(page).replace(GREEK_JUMP, "", 1)).split()


def frozen_ids(name):
    return set(json.loads(PAGE_IDS.read_text(encoding="utf-8"))[name])


def capture():
    text = textwrap.fill(" ".join(policy_words(current("privacy.html"))), width=100,
                         break_long_words=False, break_on_hyphens=False)
    with open(POLICY_TEXT, "w", encoding="utf-8", newline="\n") as out:
        out.write(text + "\n")
    print(f"Captured the policy text into {POLICY_TEXT.relative_to(b.ROOT).as_posix()}")


class SupportAndPrivacyTest(unittest.TestCase):

    def test_privacy_text_is_unchanged(self):
        # Every word of the policy must match the frozen text; only navigation may change around it.
        was = POLICY_TEXT.read_text(encoding="utf-8").split()
        now = policy_words(current("privacy.html"))
        self.assertIn("Deleting", was, "baseline did not load")
        if now != was:
            at = next((i for i, (x, y) in enumerate(zip(was, now)) if x != y), min(len(was), len(now)))
            near = slice(max(at - 6, 0), at + 6)
            self.fail(f"policy text differs at word {at}: was {' '.join(was[near])!r}, "
                      f"now {' '.join(now[near])!r}")

    def test_support_keeps_its_ids(self):
        missing = frozen_ids("support.html") - ids(current("support.html"))
        self.assertEqual(missing, set(), "support.html lost anchors other sites may link to")

    def test_privacy_keeps_its_ids(self):
        # support.html links privacy.html#delete, so the policy's anchors are pinned too.
        old = frozen_ids("privacy.html")
        self.assertIn("delete", old)
        self.assertEqual(old - ids(current("privacy.html")), set())

    def test_no_inline_style_blocks(self):
        offenders = [path for path, text in published(".html") if re.search(r"<style\b", text, re.I)]
        self.assertEqual(offenders, [], "site.css is the only stylesheet")


MONTHS = ("January", "February", "March", "April", "May", "June", "July", "August",
          "September", "October", "November", "December")


def as_date(text):
    """The calendar date in "16 October 2026", or None for a placeholder or an impossible day."""
    import datetime
    parts = (text or "").split()
    if len(parts) != 3 or not parts[0].isdigit() or parts[1] not in MONTHS or not parts[2].isdigit():
        return None
    try:
        return datetime.date(int(parts[2]), MONTHS.index(parts[1]) + 1, int(parts[0]))
    except ValueError:
        return None


def is_real_date(text):
    return as_date(text) is not None


def policy_dates(page):
    """The effective date, the newest change note's date and "This version, dated"."""
    text = visible_text(main_html(page))
    effective = re.search(r"Effective date: (.+?) ·", text)
    newest = re.search(r"What changed on (.+?)\.", text)
    this_version = re.search(r"This version, dated (.+?),", text)
    return [m.group(1) if m else None for m in (effective, newest, this_version)]


def superseded_date(page):
    """The date of the version this one supersedes, or None when it replaces one of the same day."""
    found = re.search(r"This version, dated .+?, .*?supersedes the version dated (.+?),",
                      visible_text(main_html(page)))
    return found.group(1) if found else None


def placeholders(page):
    return re.findall(r"\b[A-Z]{2} (?:%s) \d{4}" % "|".join(MONTHS), visible_text(main_html(page)))


def paragraphs(page):
    """Every paragraph of the policy, in order, as its visible text."""
    return [visible_text(p) for p in re.findall(r"<p\b[^>]*>(.*?)</p>", main_html(page), re.S)]


def change_notes(page):
    """The notes at the top, newest first. A second version of one day makes the first "Earlier on"."""
    return [p for p in paragraphs(page) if p.startswith(("What changed on ", "Earlier on "))]


def change_note(page, words):
    """The one note at the top that says these words."""
    found = [p for p in change_notes(page) if words in p]
    if len(found) != 1:
        raise AssertionError(f"one note should say {words!r}, found {len(found)}")
    return found[0]


def note_date(note):
    return re.match(r"(?:What changed|Earlier) on (.+?)[.,]", note).group(1)


def version_chain(page):
    """The one paragraph that says what this version says, and then every version before it."""
    (chain,) = [p for p in paragraphs(page) if "This version, dated " in p]
    return chain


def version_links(page):
    """That paragraph's versions, newest first: how it names each one, and its date."""
    return re.findall(r"(This version, dated|the version dated|the earlier versions? of) (.+?)[,.]",
                      version_chain(page))


# From 2.4.9: each new paragraph, the one it must follow, and facts it must keep, in both languages.
INVITE_LINES = (
    ("Sharing a game.", "Inviting a friend.",
     ("From version 2.4.9", "14 days", "never your name or user id", "reads nothing from our database",
      "Anyone with an account who has the code", "30 days after it expires", "when you delete your account")),
    ("Where new players come from.", "Links from posters, invites and shared games.",
     ("From version 2.4.9", "once, on your phone",
      "Of these tags, only the hall, the invite's code and the game they name can reach us",
      "The app logs that it opened one this way as link_opened",
      "when the game is another player's open match, opening it also logs match_viewed",
      "On iPhone the app reads nothing")),
    ("Κοινοποίηση ματς.", "Πρόσκληση σε φίλο.",
     ("Από την έκδοση 2.4.9", "14 ημέρες", "ποτέ το όνομα ή το αναγνωριστικό χρήστη σου",
      "δεν διαβάζει τίποτα από τη βάση δεδομένων μας", "Όποιος έχει λογαριασμό και τον κωδικό",
      "30 ημέρες αφού λήξει", "όταν διαγράψεις τον λογαριασμό σου")),
    ("Στο Android, όταν εγκαθιστάς την εφαρμογή από σύνδεσμό μας",
     "Σύνδεσμοι από αφίσες, προσκλήσεις και κοινοποιημένα ματς.",
     ("Από την έκδοση 2.4.9", "μία φορά, στο τηλέφωνό σου",
      "μόνο η αίθουσα, ο κωδικός της πρόσκλησης και το ματς που αναφέρουν μπορεί να μας φτάσουν",
      "καταγράφει ότι άνοιξε έτσι ένα από αυτά με το συμβάν link_opened",
      "όταν το ματς είναι ανοιχτό ματς άλλου παίκτη, καταγράφει επίσης το match_viewed",
      "Στο iPhone η εφαρμογή δεν διαβάζει τίποτα")),
)


class InviteLinksPolicyTest(unittest.TestCase):
    """2.4.9 invites and hall links: said beside the paragraphs they extend, in English and Greek."""

    def test_each_paragraph_follows_the_one_it_extends_and_keeps_its_facts(self):
        said = paragraphs(current("privacy.html"))
        for before, opening, facts in INVITE_LINES:
            with self.subTest(paragraph=opening):
                at = [i for i, p in enumerate(said) if p.startswith(before)]
                self.assertEqual(len(at), 1, f"one paragraph should open {before!r}")
                self.assertTrue(said[at[0] + 1].startswith(opening), f"{opening!r} is not right after {before!r}")
                for fact in facts:
                    self.assertIn(fact, said[at[0] + 1])

    def test_the_2_4_9_note_says_what_changed(self):
        newest = next(p for p in paragraphs(current("privacy.html")) if p.startswith("What changed on 18 November 2026."))
        for fact in ("version 2.4.9", "invite a friend", "Google Play", "37 in all", "How long we keep it",
                     "What deletion removes", "of these tags only the hall, the invite's code and the game they name can reach us",
                     "a friend's invite or a shared game's page",
                     "the app logs that it opened one, as link_opened, and a game also as match_viewed when it is another player's open match", "in the summary in Greek too"):
            self.assertIn(fact, newest)
        # link_opened sends Analytics that the app opened a hall or invite from a link or the Play tags.
        self.assertNotIn("Nothing about it is sent to us", visible_text(main_html(current("privacy.html"))))
        self.assertNotIn("nothing about it is sent to us", newest)

    def test_an_invite_gives_its_hall_only_to_a_friend_with_none(self):
        # rackup#723: the star, then the home hall, for any account with none in the hall's country.
        text = visible_text(main_html(current("privacy.html")))
        for said in ("If the hall is in their own country, a friend with no usual hall yet gets it as their usual "
                     "hall and as a starred hall, which brings them its notifications; one who has a usual hall "
                     "keeps it.",
                     "Right after joining, your friend can undo it from the hall's page, which deletes the join and "
                     "takes back the follows, the usual hall and the star the invite made. Later, they can still "
                     "unfollow you, change their usual hall and remove the star.",
                     "home_venue_set, when you pick a home hall, at its end or later, and, from version 2.4.9, "
                     "when a friend's invite gives you one;",
                     "Αν η αίθουσα είναι στη χώρα του, ένας φίλος που δεν έχει ακόμη λέσχη την παίρνει ως λέσχη του "
                     "και στις αγαπημένες του, που του φέρνουν τις ειδοποιήσεις τους, ενώ όποιος έχει ήδη λέσχη "
                     "την κρατά.",
                     "Αμέσως μετά, ο φίλος σου μπορεί να το αναιρέσει από τη σελίδα της αίθουσας, οπότε σβήνουμε την "
                     "καταγραφή και παίρνουμε πίσω ό,τι έκανε η πρόσκληση: το ότι ακολουθείτε ο ένας τον άλλον, τη "
                     "λέσχη και την αγαπημένη αίθουσα. Αργότερα μπορεί ακόμη να σταματήσει να σε ακολουθεί, να αλλάξει "
                     "λέσχη και να βγάλει την αίθουσα από τις αγαπημένες του."):
            self.assertIn(said, text)
        # rackup#723's undo is a card on the hall's page that a restart forgets; the text says so.
        for old in ("A friend who is new to RackUp", "Your friend can undo this.", "Your friend can undo what",
                    "καινούργιος στο RackUp", "Ο φίλος σου μπορεί να το αναιρέσει.",
                    "Ο φίλος σου μπορεί να αναιρέσει ό,τι"):
            self.assertNotIn(old, text)

    def test_invite_shared_never_claims_an_invite_was_sent(self):
        # The app logs it when the share sheet opens or the QR code shows; it cannot see a send.
        main = main_html(current("privacy.html"))
        (item,) = [visible_text(li) for li in re.findall(r"<li>(.*?)</li>", main, re.S) if "<code>invite_shared</code>" in li]
        self.assertIn("when you open your phone's share sheet with an invite to play at a hall, or show its QR code", item)
        self.assertIn("never whether you sent it, or to whom", item)
        text = visible_text(main)
        self.assertIn("όταν ανοίγεις την κοινοποίηση μιας πρόσκλησης για μια αίθουσα ή δείχνεις τον κωδικό QR της", text)
        self.assertIn("όχι όμως αν την έστειλες ή σε ποιον", text)
        for claim in ("when you share an invite", "whether you sent its link", "όταν στέλνεις σε φίλο πρόσκληση",
                      "αν έστειλες τον σύνδεσμο"):
            self.assertNotIn(claim, text)

    def test_invites_are_in_the_notifications_retention_and_deletion_parts(self):
        main = main_html(current("privacy.html"))
        text = visible_text(main)
        lists = {visible_text(li) for li in re.findall(r"<li>(.*?)</li>", main, re.S)}
        self.assertIn("Invites: they work for 14 days and are deleted 30 days after they expire, with their joins.",
                      lists)
        self.assertIn("the invites you made, and your joins through other players' invites;", lists)
        # Each cap as it is: a few a day for the others, per invite for invites.
        self.assertIn('the records that keep the notifications about your new matches, direct challenges and '
                      'invitations to games at the table, and your "No answer yet" notices, to a few a day;', lists)
        self.assertIn("the record that keeps each of your invites to at most 10 friends at a time and 5 pushes;", lists)
        for said in ("each running invite's code, when it ends, the time of each join with it that has not been undone,",
                     "and drops an invite from that record within about a day of its end.",
                     "none goes at night, from 23:00 to 09:00 at the hall's local time, nor later",
                     "One invite acts on at most 10 friends at a time and sends you at most 5 pushes.",
                     "no invite code",
                     "για κάθε πρόσκληση που ισχύει ακόμη, τον κωδικό της, πότε λήγει, "
                     "πότε μπήκε με αυτήν κάθε φίλος που δεν το έχει αναιρέσει",
                     "και τη βγάζει από την εγγραφή μέσα σε περίπου μία ημέρα αφού λήξει.",
                     "Μια πρόσκληση μετρά το πολύ 10 φίλους κάθε φορά και σου στέλνει το πολύ 5 ειδοποιήσεις push.",
                     "οι προσκλήσεις σου σε φίλους και ό,τι καταγράψαμε όταν μπήκες με πρόσκληση άλλου",
                     "μαζί με όσα καταγράψαμε για όσους μπήκαν με αυτήν"):
            self.assertIn(said, text)
        # The server prunes the record in a daily sweep (rackup#714), not the moment an invite ends.
        # An undone join frees its place there, so the cap is 10 at a time and the record keeps each join's time.
        for old in ("drops an invite from that record once it ends", "τη βγάζει από την εγγραφή όταν λήξει",
                    "invitations to games at the table and invites",
                    "10 friends who join", "how many friends joined with it",
                    "10 φίλους και σου", "πόσοι φίλοι μπήκαν με αυτήν"):
            self.assertNotIn(old, text)


class GameLinksPolicyTest(unittest.TestCase):
    """2.4.9: a shared game's page opens the game, and its Play link carries the game's id."""

    def test_link_opened_names_games_beside_halls_and_invites(self):
        text = visible_text(main_html(current("privacy.html")))
        for said in ("when the app opens a hall, an invite or a game, with which of the three",
                     "ανοίγει μια αίθουσα, μια πρόσκληση ή ένα ματς, με το ποιο από τα τρία ήταν",
                     "the tags the Android app reads after an install from a hall's poster, a hall's share card, "
                     "a friend's invite or a shared game's page",
                     # A game comes only from the Play tags: a tapped game link logs match_viewed instead.
                     "and a game only from those tags", "και ένα ματς μόνο από αυτές τις ετικέτες"):
            self.assertIn(said, text)
        # A poster's hall is loaded by its id too, and a game opened also logs match_viewed.
        for old in ("None of these tags is sent to us", "none of these tags is sent to us",
                    "Καμία από αυτές τις ετικέτες δεν μας στέλνεται", "logs only that it opened",
                    "καταγράφει μόνο ότι άνοιξε", "whether it came from a link, from the tags",
                    "και αν ήρθε από σύνδεσμο, από τις ετικέτες"):
            self.assertNotIn(old, text)
        for old in ("when the app opens a hall or an invite, with which of the two",
                    "ανοίγει μια αίθουσα ή μια πρόσκληση, με το ποια από τις δύο ήταν", "a hall's share card or a friend's invite",
                    "Links from posters and invites.", "Σύνδεσμοι από αφίσες και προσκλήσεις."):
            self.assertNotIn(old, text)


def section(page, title):
    """The visible text of an <h3> section, up to the next heading."""
    found = re.search(r"<h3>%s</h3>(.*?)<h[23]\b" % re.escape(title), main_html(page), re.S)
    if not found:
        raise AssertionError(f"privacy.html has no {title} section")
    return visible_text(found.group(1))


class HallLadderPolicyTest(unittest.TestCase):
    """2.5.0 hall ladders (rackup docs/LADDER.md): who sees a board, what stays private, how long it lasts."""

    def test_the_section_follows_rankings_and_says_who_sees_what(self):
        main = main_html(current("privacy.html"))
        self.assertLess(main.index("<h3>Rankings</h3>"), main.index("<h3>Hall ladders</h3>"))
        self.assertLess(main.index("<h3>Hall ladders</h3>"), main.index("<h3>What you post and write</h3>"))
        text = section(current("privacy.html"), "Hall ladders")
        for said in ("their user id, display name, photo link and category, as on their player card",
                     "once one of their games has counted, their place and points",
                     "It never holds a player's wins, how many games they played or their games this week.",
                     "Only players with an account can read it, never guests",
                     "Only you can read your join and those numbers.",
                     "our server takes you off the board within about an hour",
                     "until the following season ends",
                     "Once final, that board also shows who won the season.",
                     "does not take you off that board; deleting your account does",
                     "which their player card shows to every player with an account for 4 weeks",
                     "a badge that has ended stays there until they win another season or delete their account",
                     "Apple's review account and automated test accounts are never on a board"):
            self.assertIn(said, text)

    def test_a_leave_or_a_hide_is_never_promised_at_once(self):
        # Past a player's 6 rebuilds a day, a leave or a hidden card waits for the hourly run.
        page = current("privacy.html")
        self.assertNotIn("at once", section(page, "Hall ladders"))
        (greek,) = [p for p in paragraphs(page) if p.startswith("Σκάλα της αίθουσας.")]
        self.assertNotIn("αμέσως", greek)
        for said in ("μέσα σε περίπου μία ώρα", "Τη βλέπουν μόνο όσοι έχουν λογαριασμό, ποτέ οι επισκέπτες",
                     "Πόσα ματς σου μέτρησαν τη σεζόν και την εβδομάδα τα βλέπεις μόνο εσύ.",
                     "για 4 εβδομάδες", "σε βγάζει μόνο η διαγραφή του λογαριασμού σου",
                     "Η οριστική σκάλα δείχνει επίσης ποιος κέρδισε τη σεζόν."):
            self.assertIn(said, greek)

    def test_ladders_are_in_the_visibility_retention_and_deletion_parts(self):
        main = main_html(current("privacy.html"))
        lists = [visible_text(li) for li in re.findall(r"<li>(.*?)</li>", main, re.S)]
        self.assertTrue(any(item.startswith("Hall ladders: your join, with how many of your games counted, until you "
                                            "leave the ladder or delete your account.") for item in lists))
        self.assertIn("your joins of hall ladders, with how many of your games counted, your place on every hall's "
                      "ladder board, this season's and the last, your ladder badges, and every mention of you in our "
                      "server's record for each ladder;", lists)
        self.assertIn("the records that keep your ladder pushes to a few a week, and the board updates that your "
                      "joins and player card start to 6 a day;", lists)
        text = visible_text(main)
        for said in ("your joins of hall ladders with how many of your games counted there",
                     "for matches, challenges, player cards and hall ladders the rules also check for an account",
                     "share_opened, ladder_joined and ladder_opened. A hall id names a billiard hall",
                     "οι συμμετοχές σου στις σκάλες των αιθουσών"):
            self.assertIn(said, text)


class NewScreensPolicyTest(unittest.TestCase):
    """2.5.2's new screens collect nothing new, but ask and show some things in more places. Each sentence
    names its version, so the page is true for 2.5.1 too and can go live before the release."""

    def test_both_languages_say_where(self):
        english, greek = map(visible_text, main_html(current("privacy.html")).split('<h2 id="el">'))
        for said in ("From version 2.5.2, they can also answer on Discover, with Yes, I'm coming.",
                     "seat_check_answered, when you say on the match page or, from version 2.5.2, on Discover that you "
                     "are coming, or free your seat after saying you can't make it, with which of the two;",
                     "From version 2.5.2, when Discover shows nothing open in your city, you can turn it back on there "
                     "too.",
                     "If you say no, you do not see how far each hall is. Nothing else changes: the lists put the city",
                     "From version 2.5.2, you can share a card about a hall from its own page too.",
                     "on Android, the cards about halls that you shared",
                     "From version 2.4.8, a host with fewer is shown as new to RackUp.",
                     "to show the halls and games near you first, and how far each hall is.",
                     "From version 2.5.2, Discover lists games by day, in this order within each day, and the Venues "
                     "tab can start with halls of your city that have an open match or a player there now."):
            self.assertIn(said, english)
        for said in ("Ο παίκτης απαντά στη σελίδα του ματς και, από την έκδοση 2.5.2, μπορεί και από την "
                     "«Ανακάλυψη» να πει ότι έρχεται.",
                     "Από την έκδοση 2.5.2, όταν η «Ανακάλυψη» δεν δείχνει τίποτα ανοιχτό στην πόλη σου, μπορείς "
                     "να ανοίξεις ξανά αυτή την ειδοποίηση και από εκεί.",
                     "Από την έκδοση 2.5.2, μπορείς να μοιραστείς μια κάρτα για μια αίθουσα και από τη σελίδα της.",
                     "στο Android, τις κάρτες για αίθουσες που μοιράστηκες",
                     "Από την έκδοση 2.4.8, αν έχει λιγότερα, τον δείχνουμε ως νέο μέλος στο RackUp.",
                     "τις αίθουσες και τα ματς της πόλης σου και πόσο απέχει κάθε αίθουσα"):
            self.assertIn(said, greek)

    def test_its_note_and_the_chain_say_it(self):
        page = current("privacy.html")
        notes = change_notes(page)
        at = notes.index(change_note(page, "The apps collect nothing new. From version 2.5.2"))
        self.assertTrue(notes[at + 1].startswith("What changed on 9 December 2026."), "right above 9 December's")
        for said in ("when we ask whether your match is still on, you can also answer on Discover that you are coming",
                     "you can turn the city alert back on there", "share a card about a hall from its own page",
                     "how far each hall is, if you allow location",
                     "that a host with fewer than three confirmed scores is new to RackUp",
                     "Rankings, What you post and write, Notifications, App usage analytics, Location and Where your "
                     "data is stored, and who processes it, and in the summary in Greek too. Under Location we also "
                     "say how version 2.5.2 orders Discover and the Venues tab."):
            self.assertIn(said, notes[at])
        self.assertIn("that from version 2.5.2 you can answer that you are coming to a match, and turn the city alert "
                      "back on, from Discover too, and share a card about a hall from its own page, and that the apps "
                      "show how far each hall is and which hosts are new to RackUp, and superseded the version dated 9 "
                      "December 2026,", version_chain(page))


class PolicyDateTest(unittest.TestCase):

    def test_the_policy_carries_one_real_date(self):
        # Merging publishes: a draft's placeholder date must be set to the merge day first.
        page = current("privacy.html")
        self.assertEqual([], placeholders(page), "set every placeholder date")
        dates = policy_dates(page)
        self.assertTrue(all(is_real_date(d) for d in dates), f"set the policy date: {dates}")
        self.assertEqual(len(set(dates)), 1, f"the three dates differ: {dates}")
        older = superseded_date(page)
        if older is not None:
            self.assertTrue(is_real_date(older), f"the superseded date is not a date: {older}")
            self.assertGreater(as_date(dates[0]), as_date(older), "the new version predates the old")

    def test_the_notes_and_the_chain_name_the_same_versions(self):
        # A version's date stands in its note and in the chain, and a draft sets both by hand. Only from
        # 9 December 2026 on: the oldest notes and links do not pair up one to one.
        page = current("privacy.html")
        noted = [note_date(note) for note in change_notes(page)]
        chained = [date for _, date in version_links(page)]
        since = noted.index("9 December 2026") + 1
        self.assertEqual(noted[:since], chained[:since])
        real = [as_date(date) for date in noted[:since] if is_real_date(date)]
        self.assertEqual(sorted(real, reverse=True), real, "the newest comes first")

    def test_two_versions_of_one_day_are_told_apart(self):
        # The page's custom: the older note says "Earlier on", and the chain "the earlier version of".
        page = current("privacy.html")
        notes, links = change_notes(page), version_links(page)
        for newer, older in zip(notes, notes[1:]):
            same_day = note_date(newer) == note_date(older)
            self.assertTrue(older.startswith("Earlier on " if same_day else "What changed on "), older[:40])
        for (_, day), (named, before) in zip(links, links[1:]):
            self.assertEqual(day == before, "earlier version" in named, f"{named} {before}, after {day}")

    def test_the_date_check_rejects_a_placeholder(self):
        self.assertFalse(is_real_date("XX October 2026"))
        self.assertFalse(is_real_date("31 February 2026"))
        self.assertTrue(is_real_date("16 October 2026"))
        page = ('<main><p>Effective date: 9 May 2027 · x</p><p>What changed on 9 May 2027. y</p>'
                '<p>This version, dated 9 May 2027, adds a, and supersedes the version dated '
                '7 October 2026, which b. Earlier: XX October 2026.</p></main>')
        self.assertEqual(["9 May 2027"] * 3, policy_dates(page))
        self.assertEqual("7 October 2026", superseded_date(page))
        self.assertEqual(["XX October 2026"], placeholders(page))


# The app's AnalyticsEvent names (core/presentation Analytics.kt). The app's AnalyticsTest
# pins the same list, so a new event fails there until this list and the policy name it.
APP_EVENTS = {
    "sign_up", "login", "guest_browse_started", "email_verified", "tutorial_complete",
    "home_venue_set", "notification_permission_result", "match_viewed", "match_posted",
    "join_requested", "request_accepted", "score_reported", "score_confirmed", "score_disputed",
    "opponent_rated", "h2h_opened", "h2h_rematch", "reputation_opened",
    "looking_for_game_posted", "looking_for_game_converted", "venue_checked_in",
    "player_followed", "saved_search_created", "notifications_opened", "notification_row_tapped",
    "match_shared", "seat_check_answered", "rankings_opened", "ranking_hall_opened", "share_opened",
    "table_game_logged", "screen_view", "post_started",
    "link_opened", "invite_shared", "invite_joined", "invite_undone",
    "ladder_joined", "ladder_opened",
}

# The app's UserProperty names (core/presentation Analytics.kt, from 2.4.8).
APP_USER_PROPERTIES = {"home_country", "account", "theme"}


def listed_events(page):
    """The event names in the list under App usage analytics."""
    section = re.search(r"<h3>App usage analytics\b.*?</h3>.*?<ul>(.*?)</ul>", main_html(page), re.S)
    if not section:
        raise AssertionError("privacy.html has no App usage analytics list")
    return set(re.findall(r"<code>([a-z0-9_]+)</code>", section.group(1)))


def named_user_properties(page):
    """The <code> names in the User properties paragraph under App usage analytics."""
    found = re.search(r"<h3>App usage analytics\b.*?</h3>.*?<p><strong>User properties\.</strong>(.*?)</p>",
                      main_html(page), re.S)
    if not found:
        raise AssertionError("privacy.html has no User properties paragraph under App usage analytics")
    return set(re.findall(r"<code>([a-z0-9_]+)</code>", found.group(1)))


class AnalyticsCountTest(unittest.TestCase):

    def test_the_policy_lists_every_event_the_apps_log(self):
        self.assertEqual(APP_EVENTS, listed_events(current("privacy.html")))

    def test_both_languages_give_the_count_of_the_listed_events(self):
        text = visible_text(main_html(current("privacy.html")))
        english = re.search(r"We log (\d+) events about how the app is used", text)
        greek = re.search(r"Firebase Analytics \((\d+) συμβάντα χρήσης", text)
        self.assertTrue(english and greek, "a count sentence moved or changed its words")
        self.assertEqual(len(APP_EVENTS), int(english.group(1)))
        self.assertEqual(len(APP_EVENTS), int(greek.group(1)))

    def test_the_policy_names_every_user_property_the_apps_set(self):
        self.assertEqual(APP_USER_PROPERTIES, named_user_properties(current("privacy.html")))

    def test_the_property_check_reads_only_its_own_paragraph(self):
        page = ('<main><h3>App usage analytics</h3><ul><li><code>theme</code></li></ul>'
                '<p><strong>User properties.</strong> <code>account</code> and <code>home_country</code>.</p>'
                '<p><code>theme</code></p></main>')
        self.assertEqual({"account", "home_country"}, named_user_properties(page))


def one_paragraph(page, opening):
    (found,) = [p for p in paragraphs(page) if p.startswith(opening)]
    return found


class LiveAppCorrectionsTest(unittest.TestCase):
    """What today's apps already do and the page left out, read from the live data on 27 Nov 2026:
    the IDFV and the advertising ID, the BigQuery copy, crash breadcrumbs, the phone, emails."""

    def test_device_identifiers_say_what_analytics_collects_today(self):
        page = current("privacy.html")
        english = one_paragraph(page, "Device identifiers.")
        for said in ("identifier for vendor (IDFV)", "Analytics attaches it to every event from that iPhone",
                     "Google says that an app built for Android 13 or later without that permission receives no "
                     "advertising ID.", "so on every version of Android, Firebase Analytics gets none from it",
                     "We have found none"):
            self.assertIn(said, english)
        # Google zeroes the ID for an app that targets 33+ without AD_ID, whatever the phone runs.
        for gone in ("Android 12", "may read it", "cannot rule it out", "did not mention either before"):
            self.assertNotIn(gone, english)
        greek = one_paragraph(page, "Αναγνωριστικά συσκευής και αναφορές σφαλμάτων.")
        for said in ("αναγνωριστικό προμηθευτή (identifier for vendor, IDFV)", "σε κάθε συμβάν",
                     "χωρίς αυτή την άδεια δεν παίρνει διαφημιστικό αναγνωριστικό", "σε κάθε έκδοση του Android",
                     "τα συμβάντα χρήσης που κατέγραψε η εφαρμογή λίγο πριν από το σφάλμα",
                     "τη στάθμη της μπαταρίας και αν φόρτιζε", "root ή jailbreak"):
            self.assertIn(said, greek)
        for gone in ("Android 12", "δεν μπορούμε να το αποκλείσουμε", "δημιουργού"):
            self.assertNotIn(gone, greek)

    def test_no_line_says_there_is_no_advertising_identifier_at_all(self):
        page = current("privacy.html")
        main = main_html(page)
        self.assertNotIn("<strong>No advertising identifier.</strong>", main)
        self.assertNotIn("ούτε διαφημιστικά αναγνωριστικά", visible_text(main))
        (item,) = [visible_text(li) for li in re.findall(r"<li>(.*?)</li>", main, re.S)
                   if "No advertising identifier of our own." in li]
        self.assertIn("so Firebase Analytics gets none, as described under App usage analytics", item)
        self.assertNotIn("Android 12", visible_text(main))

    def test_the_bigquery_copy_is_placed_described_and_kept(self):
        main = main_html(current("privacy.html"))
        items = [visible_text(li) for li in re.findall(r"<li>(.*?)</li>", main, re.S)]
        (where,) = [i for i in items if i.startswith("Firebase Analytics: the app usage events described above.")]
        for said in ("Since 9 November 2026", "BigQuery", "EU multi-region", "It holds no user id, name or email address."):
            self.assertIn(said, where)
        (kept,) = [i for i in items if i.startswith("The copy of analytics events in BigQuery:")]
        self.assertIn("up to 14 days", kept)  # how long it is kept: RetentionPeriodsTest
        text = visible_text(main)
        for said in ("your profile photo and the copy of the analytics events in BigQuery are in the European Union",
                     "Cloud Logging, App Check and BigQuery", "Αντίγραφο των συμβάντων στο BigQuery.",
                     "και το ημερήσιο αντίγραφο των συμβάντων χρήσης στο BigQuery"):
            self.assertIn(said, text)

    def test_crash_reports_name_their_breadcrumbs(self):
        text = visible_text(main_html(current("privacy.html")))
        self.assertIn("a report containing the crash and details such as your device model", text)
        self.assertIn("how much memory and storage the phone was using, its battery level and whether it was charging, "
                      "the screen's orientation, whether the phone is rooted or jailbroken, and the analytics events, "
                      "described below, that the app logged shortly before it", text)

    def test_the_phone_and_emails_say_what_stays(self):
        page = current("privacy.html")
        phone = one_paragraph(page, "On your phone.")
        for said in ("up to 100 MB", "the last invite you made for each hall", "Signing out deletes",
                     "but it leaves the copy of our records", "keychain can outlast removing the app",
                     "On Android none of this goes into your phone's backups",
                     "the copy of our records and your settings, notes and invites are part of the iPhone's own backups"):
            self.assertIn(said, phone)
        emails = one_paragraph(page, "Emails to us.")
        for said in ("which is a Gmail account", "Deleting your account does not delete them"):
            self.assertIn(said, emails)  # who reads them: EmailReadingTest
        items = {visible_text(li) for li in re.findall(r"<li>(.*?)</li>", main_html(page), re.S)}
        self.assertIn("Emails to us: answering the messages you send us rests on our legitimate interests "
                      "(Article 6(1)(f)), and handling a request about your rights on our legal obligation "
                      "(Article 6(1)(c)).", items)
        self.assertTrue(any(i.startswith("Analytics events, and their copy in BigQuery, stay, because they are not "
                                         "linked to your account") for i in items))
        for opening in ("Στο τηλέφωνό σου.", "Τα email σου προς εμάς."):
            self.assertTrue(one_paragraph(page, opening))
        self.assertIn("κλειδοθήκη (keychain)", one_paragraph(page, "Στο τηλέφωνό σου."))
        greek_emails = one_paragraph(page, "Τα email σου προς εμάς.")
        for said in ("Η διαγραφή του λογαριασμού σου δεν τα σβήνει", "τη διεύθυνση email σου",
                     "η νομική μας υποχρέωση"):
            self.assertIn(said, greek_emails)
        self.assertIn("οι ρυθμίσεις, οι σημειώσεις και οι προσκλήσεις σου", one_paragraph(page, "Στο τηλέφωνό σου."))


class CrashRecordTest(unittest.TestCase):
    """Crash reporting brings a part that sends Google a record at each start of the app, with no crash:
    firebase-sessions on Android, FirebaseSessions on the iPhone. The page said only what a crash sends."""

    def test_both_languages_say_when_it_goes_and_what_it_holds(self):
        page = current("privacy.html")
        english = one_paragraph(page, "Crashlytics also sends Google a small record")
        for said in ("each time the app starts, and again when you come back to it after half an hour or more, even "
                     "when nothing went wrong.",
                     "We read it only as totals, to see how often the app runs without a crash and how many phones "
                     "have each version.",
                     "The record holds the Firebase installation ID, random identifiers made for that start, the time, "
                     "and details such as your device model, your operating system version, the app version and the "
                     "type of internet connection, such as Wi-Fi.",
                     "It carries no user id either, and we do not match it to a person."):
            self.assertIn(said, english)
        greek = one_paragraph(page, "Το Crashlytics στέλνει επίσης στη Google μια μικρή αναφορά")
        for said in ("κάθε φορά που ξεκινά η εφαρμογή, και ξανά όταν γυρίζεις σε αυτήν μετά από τουλάχιστον μισή "
                     "ώρα, ακόμη κι αν όλα πήγαν καλά.",
                     "Τη διαβάζουμε μόνο ως συνολικούς αριθμούς, για να βλέπουμε πόσο συχνά η εφαρμογή δουλεύει χωρίς "
                     "σφάλμα και πόσα τηλέφωνα έχουν την κάθε έκδοση.",
                     "Η αναφορά αυτή έχει το αναγνωριστικό εγκατάστασης του Firebase, τυχαία αναγνωριστικά που "
                     "φτιάχνονται για εκείνη την εκκίνηση, την ώρα και στοιχεία όπως το μοντέλο του τηλεφώνου, την έκδοση του "
                     "λειτουργικού συστήματος, την έκδοση της εφαρμογής και το είδος της σύνδεσης στο διαδίκτυο, όπως "
                     "Wi-Fi.",
                     "Δεν έχει αναγνωριστικό χρήστη, και δεν τη συνδέουμε με κανένα πρόσωπο."):
            self.assertIn(said, greek)

    def test_what_only_android_is_known_to_send_is_said_as_possible(self):
        # Seen in the Android library, which sends crash reports the same way. Not seen for the iPhone: "can".
        page = current("privacy.html")
        self.assertIn("Like a crash report, it can also carry your language and region settings, your time zone and, "
                      "on Android, the code of your SIM card's network.",
                      one_paragraph(page, "Crashlytics also sends Google a small record"))
        self.assertIn("Όπως και μια αναφορά σφάλματος, μπορεί να έχει επίσης τις ρυθμίσεις γλώσσας και περιοχής, τη "
                      "ζώνη ώρας και, στο Android, τον κωδικό του δικτύου της κάρτας SIM σου.",
                      one_paragraph(page, "Το Crashlytics στέλνει επίσης στη Google μια μικρή αναφορά"))

    def test_it_stands_beside_the_crash_reports_and_at_the_installation_id(self):
        page = current("privacy.html")
        said = paragraphs(page)
        for before, opening in (("Both apps include Firebase Crashlytics.", "Crashlytics also sends Google"),
                                ("Αναγνωριστικά συσκευής και αναφορές σφαλμάτων.", "Το Crashlytics στέλνει επίσης")):
            self.assertTrue(said[said.index(one_paragraph(page, before)) + 1].startswith(opening), opening)
        self.assertIn("Crashlytics attaches it to crash reports and to the small record it sends each time the app "
                      "starts, Cloud Messaging uses it", one_item(page, "Firebase Installations:"))

    def test_its_note_and_the_chain_say_it(self):
        page = current("privacy.html")
        notes = change_notes(page)
        note = change_note(page, "this policy left out one thing they already do")
        self.assertIn("The apps collect nothing new. From version 2.5.2", notes[notes.index(note) + 1],
                      "right above the note on the new screens")
        for said in ("The apps did not change and collect nothing new,",
                     "each time the app starts, Crashlytics sends Google a small record, even when nothing went wrong.",
                     "under Crash diagnostics and Where your data is stored, and who processes it, and in the summary "
                     "in Greek too."):
            self.assertIn(said, note)
        self.assertIn("that Crashlytics also sends Google a small record each time the app starts, and superseded the "
                      "earlier version of 24 December 2026, which said", version_chain(page))


class RetentionPeriodsTest(unittest.TestCase):
    """Fanis's periods of 30 Nov 2026, as GDPR Art. 13(2)(a) asks: the BigQuery copy 14 months (each
    export table expires 425 days on) and emails 2 years after the last message, never "until we delete"."""

    def items(self):
        return [visible_text(li) for li in re.findall(r"<li>(.*?)</li>", main_html(current("privacy.html")), re.S)]

    def test_how_long_we_keep_it_gives_both_periods(self):
        items = self.items()
        (bigquery,) = [i for i in items if i.startswith("The copy of analytics events in BigQuery:")]
        self.assertIn("each day's copy is kept for about 14 months, and then BigQuery deletes it automatically", bigquery)
        (emails,) = [i for i in items if i.startswith("Emails to us: for")]
        self.assertEqual("Emails to us: for 2 years after the last message in the conversation, and then we delete "
                         "them.", emails)
        for item in (bigquery, emails):
            self.assertNotIn("until we delete", item)

    def test_the_emails_paragraph_and_what_survives_deletion_agree(self):
        emails = one_paragraph(current("privacy.html"), "Emails to us.")
        self.assertIn("We keep your emails for 2 years after the last message in the conversation, and then delete "
                      "them.", emails)
        (copy,) = [i for i in self.items() if i.startswith("Analytics events, and their copy in BigQuery, stay")]
        self.assertIn("The copy in BigQuery is kept for about 14 months", copy)
        (mail,) = [i for i in self.items() if i.startswith("Emails you sent us stay")]
        self.assertIn("stay in our mailbox for 2 years after the last message in the conversation", mail)
        for said in (emails, copy, mail):
            self.assertNotIn("until we delete", said)
            self.assertNotIn("fixed period", said)

    def test_the_summary_in_greek_gives_both_periods(self):
        page = current("privacy.html")
        bigquery = one_paragraph(page, "Αντίγραφο των συμβάντων στο BigQuery.")
        self.assertIn("Το αντίγραφο κάθε ημέρας το κρατάμε περίπου 14 μήνες και μετά το BigQuery το σβήνει αυτόματα",
                      bigquery)
        emails = one_paragraph(page, "Τα email σου προς εμάς.")
        self.assertIn("Τα email σου τα κρατάμε για 2 χρόνια από το τελευταίο μήνυμα της συνομιλίας και μετά τα "
                      "διαγράφουμε.", emails)
        for old in ("ώσπου να το διαγράψουμε", "ώσπου να τα διαγράψουμε", "χωρίς ορισμένη λήξη",
                    "Δεν έχουμε ορίσει συγκεκριμένο διάστημα"):
            self.assertNotIn(old, bigquery + emails)

    def test_the_3_december_note_says_what_changed(self):
        newest = next(p for p in paragraphs(current("privacy.html")) if p.startswith("What changed on 3 December 2026."))
        for said in ("Until now this policy said that we keep the copy of the analytics events in BigQuery, and the "
                     "emails you send us, until we delete them.", "kept for about 14 months",
                     "2 years after the last message in the conversation", "How long we keep it",
                     "What survives deletion", "in the summary in Greek too"):
            self.assertIn(said, newest)


class EmailReadingTest(unittest.TestCase):
    """Fanis, 2 Dec 2026: an AI assistant no longer reads the support mailbox, Google keeps it under its own terms,
    and the page says what the assistant did without naming it; the 1 December note keeps its words."""

    def test_the_emails_paragraph_says_who_handles_them_now(self):
        emails = one_paragraph(current("privacy.html"), "Emails to us.")
        for said in ("which is a Gmail account. Google processes these emails under its own terms and privacy "
                     "policy, on its servers around the world.",
                     "Until 2 December 2026, an AI assistant made by a US company read emails people sent us there, "
                     "for example for our daily summary, and helped us answer some. We have stopped that. The "
                     "company's group processed what the assistant read under its own terms and privacy policies, "
                     "also outside the European Economic Area."):
            self.assertIn(said, emails)
        for gone in ("service provider", "reads", "opens the whole email"):
            self.assertNotIn(gone, emails)

    def test_the_summary_in_greek_agrees(self):
        emails = one_paragraph(current("privacy.html"), "Τα email σου προς εμάς.")
        for said in ("που είναι λογαριασμός Gmail. Η Google επεξεργάζεται αυτά τα email σύμφωνα με τους δικούς της "
                     "όρους και την πολιτική απορρήτου της, στους διακομιστές της σε όλο τον κόσμο.",
                     "Έως τις 2 Δεκεμβρίου 2026, ένας βοηθός τεχνητής νοημοσύνης μιας αμερικανικής εταιρείας διάβαζε "
                     "email που μας έστελναν εκεί, για παράδειγμα για την ημερήσια σύνοψή μας, και μας βοηθούσε να "
                     "απαντήσουμε σε μερικά. Το έχουμε σταματήσει. Ο όμιλος της εταιρείας, σύμφωνα με τους δικούς "
                     "του όρους και τις πολιτικές απορρήτου του, επεξεργάστηκε ό,τι διάβασε ο βοηθός, και εκτός ΕΟΧ."):
            self.assertIn(said, emails)
        for gone in ("πάροχος υπηρεσιών", "διαβάζει", "ανοίγει ολόκληρο"):
            self.assertNotIn(gone, emails)

    def test_the_3_december_note_and_the_chain_say_it(self):
        page = current("privacy.html")
        newest = next(p for p in paragraphs(page) if p.startswith("What changed on 3 December 2026."))
        for said in ("This version does not change what the apps collect",
                     "and we no longer have an AI assistant read the emails you send us: we stopped that on 2 December "
                     "2026.",
                     "We also correct three things this policy said on 1 December: that the assistant read only the "
                     "new emails, that it never replied, and that its maker and Google process your emails for us as "
                     "service providers.",
                     "The assistant also read older ones and sent some replies that we had approved. Google processes your "
                     "emails under its own terms and privacy policy, and while the assistant read them, its maker's "
                     "group did so under its own."):
            self.assertIn(said, newest)
        chain = version_chain(page)
        self.assertIn("for 2 years after the last message, and that we no longer have an AI assistant read those emails, "
                      "and superseded the version dated 1 December 2026", chain)

    def test_only_the_note_for_1_december_names_the_assistant_and_its_maker(self):
        page = current("privacy.html")
        items = [visible_text(li) for li in re.findall(r"<li>(.*?)</li>", main_html(page), re.S)]
        (named,) = [p for p in paragraphs(page) + items if "Claude" in p or "Anthropic" in p]
        self.assertTrue(named.startswith("What changed on 1 December 2026."), named[:60])
        before, rest = page.split("What changed on 1 December 2026.", 1)
        for name in ("claude", "anthropic"):  # links, titles and the head included
            self.assertNotIn(name, (before + rest.split("</p>", 1)[1]).lower())
        # An assistant is named as a kind, and only where the reading is described.
        told = [p for p in paragraphs(page) + items if "AI assistant" in p or "βοηθός τεχνητής νοημοσύνης" in p]
        for opening in ("What changed on 30 December 2026.", "What changed on 3 December 2026.",
                        "What changed on 1 December 2026.", "Who reads your feedback.",
                        "Visible to us and to an AI assistant", "Emails to us.", "Feedback from the app",
                        "When these services process your data outside",
                        "Legitimate interests (Article 6(1)(f))", "What the AI assistant has already read",
                        "If this policy changes,", "Τα email σου προς εμάς.", "Πού βρίσκονται τα δεδομένα σου.",
                        "Ποιος διαβάζει τα σχόλιά σου."):
            self.assertEqual(1, sum(p.startswith(opening) for p in told), opening)
        self.assertEqual(14, len(told))

    def test_the_transfer_terms_leave_the_emails_out_in_both_languages(self):
        page = current("privacy.html")
        (english,) = [p for p in paragraphs(page) if p.startswith("When these services process your data outside")]
        self.assertIn("The emails you send us are not under these terms: for them Google relies on the same framework "
                      "and clauses under its own privacy policy, as its page on data transfers says.", english)
        (greek,) = [p for p in paragraphs(page) if "Firebase Data Processing and Security Terms και" in p]
        self.assertIn("Τα email που μας στέλνεις δεν υπάγονται σε αυτούς τους όρους: γι' αυτά η Google βασίζεται στο ίδιο "
                      "πλαίσιο και στις ίδιες ρήτρες, σύμφωνα με τη δική της πολιτική απορρήτου, όπως λέει η σελίδα της για τις "
                      "διαβιβάσεις δεδομένων.", greek)


def list_items(page):
    return [visible_text(li) for li in re.findall(r"<li>(.*?)</li>", main_html(page), re.S)]


def one_item(page, opening):
    (found,) = [i for i in list_items(page) if i.startswith(opening)]
    return found


class DailyLimitsTest(unittest.TestCase):
    """The daily limits on reports and feedback (rackup functions/writeCaps.js, capHolds() in
    firestore.rules): the limits, the sender's record and the lines in the logs, in both languages."""

    def test_the_limits_and_the_record(self):
        page = current("privacy.html")
        reports = one_paragraph(page, "Daily limits.")
        for said in ("our security rules refuse more reports from an account, or a guest, that sent 20 within 24 hours",
                     "until 24 hours have passed since the first of those 20",
                     "our server keeps a record under your user id, or your guest identifier.",
                     "the id and time of each report you sent in the last 24 hours, at most 20",
                     "once you reach the limit, when it ends",
                     "No app can read that record, and it is deleted with your account or your guest identifier."):
            self.assertIn(said, reports)
        feedback = one_paragraph(page, "The feedback form in Settings sends us")
        for said in ("refuse more feedback from an account, or a guest, that sent 10 messages within 24 hours",
                     "each Suggest a correction for a hall counting as one",
                     "until 24 hours have passed since the first of those 10", "with at most 10 entries"):
            self.assertIn(said, feedback)

    def test_the_lines_in_the_logs(self):
        page = current("privacy.html")
        reports = one_paragraph(page, "Daily limits.")
        for said in ("a line to its logs with your user id and how many reports you sent in those 24 hours.",
                     "When three different players or guests report the same player within 24 hours",
                     "how many different players or guests reported them in those 24 hours", "that player's user id",
                     "never who sent them",
                     "When such lines appear, our monitoring alerts us, so that we can look into it sooner, and each "
                     "line stays in the logs for 30 days.",
                     "A line changes nothing for a player by itself."):
            self.assertIn(said, reports)
        self.assertIn("with your user id and how many messages you sent in those 24 hours, like the lines about "
                      "reports.", one_paragraph(page, "The feedback form in Settings sends us"))

    def test_no_line_promises_its_own_alert(self):
        # The alert sums the lines over 23 hours and emails only when an incident opens (rackup
        # monitoring/policies/abuse-signals.json), so a line inside an open incident alerts nobody.
        text = visible_text(main_html(current("privacy.html")))
        for promise in ("Each of these lines alerts us", "which alerts us too", "Κάθε τέτοια γραμμή μάς ειδοποιεί"):
            self.assertNotIn(promise, text)

    def test_the_lawful_basis(self):
        page = current("privacy.html")
        self.assertIn("the profanity filter, the daily limits on reports and feedback with their records and log "
                      "lines, crash diagnostics", one_item(page, "Legitimate interests (Article 6(1)(f))"))
        self.assertTrue(one_paragraph(page, "Όρια σε αναφορές και σχόλια.").endswith(
            "Νομική βάση είναι το έννομο συμφέρον μας, και μπορείς να αντιταχθείς όποτε θέλεις."))

    def test_retention_and_deletion(self):
        page = current("privacy.html")
        kept = one_item(page, "Daily limits on reports and feedback")
        for said in ("the records that count the reports and feedback messages you sent",
                     "until your account or your guest identifier is deleted",
                     "keeping only those of the last 24 hours, at most 20 reports or 10 messages"):
            self.assertIn(said, kept)
        one_item(page, "the records that keep your reports and feedback to their daily limits;")

    def test_the_summary_in_greek_agrees(self):
        greek = one_paragraph(current("privacy.html"), "Όρια σε αναφορές και σχόλια.")
        for said in ("λογαριασμό ή επισκέπτη που έστειλε 20 μέσα σε 24 ώρες", "από όποιον έστειλε 10",
                     "κάθε «Πρότεινε διόρθωση» για μια αίθουσα μετράει ως ένα",
                     "ώσπου να περάσουν 24 ώρες από το πρώτο από αυτά",
                     "μια εγγραφή για τις αναφορές και μια για τα σχόλια", "γράφει στην αντίστοιχη εγγραφή",
                     "το πολύ 20 αναφορών ή 10 σχολίων",
                     "Καμία εφαρμογή δεν διαβάζει αυτές τις εγγραφές",
                     "σβήνονται μαζί με τον λογαριασμό ή το αναγνωριστικό επισκέπτη σου",
                     "με το αναγνωριστικό χρήστη σου και πόσα έστειλες σε εκείνες τις 24 ώρες.",
                     "τρεις διαφορετικοί παίκτες ή επισκέπτες κάνουν αναφορά για τον ίδιο παίκτη μέσα σε 24 ώρες",
                     "πόσοι διαφορετικοί παίκτες ή επισκέπτες έκαναν αναφορά για αυτόν σε εκείνες τις 24 ώρες",
                     "ποτέ ποιοι τις έκαναν",
                     "Όταν εμφανίζονται τέτοιες γραμμές, ειδοποιούμαστε αυτόματα, για να το εξετάσουμε νωρίτερα, και "
                     "κάθε γραμμή μένει στα αρχεία καταγραφής 30 ημέρες.",
                     "Από μόνη της, μια γραμμή δεν αλλάζει τίποτα για κανέναν παίκτη."):
            self.assertIn(said, greek)
        for wrong in ("σημείωση", "σφαιριστήριο"):
            self.assertNotIn(wrong, greek)

    def test_its_note_and_the_chain_say_it(self):
        page = current("privacy.html")
        notes = [p for p in paragraphs(page) if p.startswith("What changed on ")]
        note = next(p for p in notes if p.startswith("What changed on 9 December 2026."))
        self.assertTrue(notes[notes.index(note) + 1].startswith("What changed on 3 December 2026."),
                        "the 9 December note sits right above the 3 December one")
        for said in ("We now describe the daily limits on reports and feedback.",
                     "refuse more reports from an account or a guest that sent 20 within 24 hours, and more feedback "
                     "from one that sent 10",
                     "the records our server keeps under your user id or guest identifier",
                     "when someone reaches a limit or when three different players or guests report the same player "
                     "within 24 hours",
                     "Safety: reports and blocks, Feedback, Our lawful basis, How long we keep it and What deletion "
                     "removes",
                     "in the summary in Greek too"):
            self.assertIn(said, note)
        chain = version_chain(page)
        self.assertIn("and superseded the version dated 9 December 2026, which said that we limit how many reports "
                      "and feedback messages an account or a guest can send in 24 hours, and superseded the version "
                      "dated 3 December 2026, which said that we keep the copy", chain)


class FeedbackReadingTest(unittest.TestCase):
    """An AI assistant reads the feedback and hall corrections sent from the app, and the page said that only we
    do. Both languages say who reads them, what for, how we give them, where they are processed, what stays when
    an account is deleted, and on which basis."""

    def test_the_feedback_section_says_who_reads_it(self):
        english = one_paragraph(current("privacy.html"), "Who reads your feedback.")
        for said in ("We read the feedback and hall corrections you send us from the app, and so does an AI assistant "
                     "made by a US company.",
                     "it puts them in our daily summary, and it helps us correct a hall's details when you tell us "
                     "they are wrong.",
                     "We give it the messages without your user id, name or email address, unless you write them in "
                     "the message.",
                     "The company's group processes what the assistant reads, in the United States or in other "
                     "countries outside the European Economic Area, under its own terms and privacy policies.",
                     "Deleting your account does not delete what the assistant has already read. The assistant does "
                     "not read abuse reports or the emails you send us."):
            self.assertIn(said, english)

    def test_the_summary_in_greek_agrees(self):
        greek = one_paragraph(current("privacy.html"), "Ποιος διαβάζει τα σχόλιά σου.")
        for said in ("Τα σχόλια και τις διορθώσεις για αίθουσες που μας στέλνεις από την εφαρμογή τα διαβάζουμε εμείς "
                     "και ένας βοηθός τεχνητής νοημοσύνης μιας αμερικανικής εταιρείας.",
                     "τα βάζει στην ημερήσια σύνοψή μας και μας βοηθά να διορθώνουμε τα στοιχεία μιας αίθουσας όταν "
                     "μας λες ότι είναι λάθος.",
                     "Του τα δίνουμε χωρίς το αναγνωριστικό χρήστη, το όνομα ή το email σου, εκτός αν τα γράψεις εσύ "
                     "στο μήνυμα.",
                     "Όσα διαβάζει ο βοηθός, ο όμιλος της εταιρείας τα επεξεργάζεται στις Ηνωμένες Πολιτείες ή σε "
                     "άλλες χώρες εκτός ΕΟΧ, σύμφωνα με τους δικούς του όρους και τις πολιτικές απορρήτου του.",
                     "Η διαγραφή του λογαριασμού σου δεν σβήνει όσα έχει ήδη διαβάσει ο βοηθός. Ο βοηθός δεν "
                     "διαβάζει τις αναφορές για παίκτες ούτε τα email που μας στέλνεις."):
            self.assertIn(said, greek)

    def test_each_paragraph_follows_the_one_on_the_same_messages(self):
        said = paragraphs(current("privacy.html"))
        for before, opening in (("The feedback form in Settings sends us", "Who reads your feedback."),
                                ("Emails to us.", "Feedback from the app"),
                                ("Όρια σε αναφορές και σχόλια.", "Ποιος διαβάζει τα σχόλιά σου.")):
            (at,) = [i for i, p in enumerate(said) if p.startswith(before)]
            self.assertTrue(said[at + 1].startswith(opening), opening)

    def test_only_abuse_reports_are_visible_only_to_us(self):
        page = current("privacy.html")
        self.assertEqual("Visible only to us: abuse reports.", one_item(page, "Visible only to us"))
        self.assertEqual("Visible to us and to an AI assistant: the feedback and hall corrections you send us from "
                         "the app, as described under Feedback.",
                         one_item(page, "Visible to us and to an AI assistant"))

    def test_the_company_is_among_those_who_process_your_data(self):
        self.assertEqual("Feedback from the app is also processed by the company behind the AI assistant, as described "
                         "under Feedback.", one_paragraph(current("privacy.html"), "Feedback from the app"))

    def test_the_transfer_terms_leave_out_what_it_reads_in_both_languages(self):
        page = current("privacy.html")
        english = one_paragraph(page, "When these services process your data outside")
        self.assertTrue(english.endswith("as its page on data transfers says. What the AI assistant reads of your "
                                         "feedback is not under these terms either: the company behind the assistant "
                                         "processes it under its own."), english)
        greek = one_paragraph(page, "Πού βρίσκονται τα δεδομένα σου.")
        self.assertTrue(greek.endswith("όπως λέει η σελίδα της για τις διαβιβάσεις δεδομένων. Ούτε όσα διαβάζει από "
                                       "τα σχόλιά σου ο βοηθός τεχνητής νοημοσύνης, που περιγράφουμε παρακάτω, "
                                       "υπάγονται σε αυτούς τους όρους: η εταιρεία του τα επεξεργάζεται με τους "
                                       "δικούς της."), greek)

    def test_both_languages_give_the_same_basis_and_the_right_to_object(self):
        page = current("privacy.html")
        english = one_item(page, "Legitimate interests (Article 6(1)(f))")
        self.assertIn("This covers abuse reports, the feedback you send us and the AI assistant's reading of it, "
                      "blocking, no show and dispute records", english)
        self.assertIn("You can object to this processing at any time", english)
        self.assertTrue(one_paragraph(page, "Ποιος διαβάζει τα σχόλιά σου.").endswith(
            "Νομική βάση είναι το έννομο συμφέρον μας, και μπορείς να αντιταχθείς όποτε θέλεις."))

    def test_what_survives_deletion_lists_what_it_has_read(self):
        survives = main_html(current("privacy.html")).split("What survives deletion, and why</h3>")[1]
        listed = [visible_text(li) for li in re.findall(r"<li>(.*?)</li>", survives.split("</ul>")[0], re.S)]
        self.assertIn("What the AI assistant has already read of your feedback stays, as described under Feedback.",
                      listed)

    def test_its_note_and_the_chain_say_it(self):
        page = current("privacy.html")
        notes = change_notes(page)
        note = change_note(page, "this policy said that your feedback messages are visible only to us. That was wrong:")
        self.assertIn("this policy left out one thing they already do", notes[notes.index(note) + 1],
                      "right above the note on the crash record")
        for said in ("The apps did not change and collect nothing new,",
                     "an AI assistant made by a US company already reads the feedback and hall corrections you send us "
                     "from the app.",
                     "under Feedback, Who can see what, Where your data is stored, and who processes it, Our lawful "
                     "basis and What survives deletion, and in the summary in Greek too.",
                     "The assistant still does not read the emails you send us."):
            self.assertIn(said, note)
        # "supersedes" turns into "superseded" once a newer version leads the chain.
        self.assertIn("that an AI assistant also reads the feedback and hall corrections you send us from the app, and "
                      "supersede", version_chain(page))


if __name__ == "__main__":
    if sys.argv[1:] == ["--capture"]:
        capture()
    else:
        unittest.main()
