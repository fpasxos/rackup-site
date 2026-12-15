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
GREEK_MONTHS = ("Ιανουαρίου", "Φεβρουαρίου", "Μαρτίου", "Απριλίου", "Μαΐου", "Ιουνίου", "Ιουλίου",
                "Αυγούστου", "Σεπτεμβρίου", "Οκτωβρίου", "Νοεμβρίου", "Δεκεμβρίου")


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
    """Placeholder dates such as "XX January 2027", in English or in the summary in Greek, and the
    placeholder version "X.Y.Z" of an app version not yet fixed."""
    text = visible_text(main_html(page))
    return (re.findall(r"\b(?:[A-Z]{2}|[Α-Ω]{2}) (?:%s) \d{4}" % "|".join(MONTHS + GREEK_MONTHS), text)
            + re.findall(r"\bX\.Y\.Z\b", text))


def paragraphs(page):
    """Every paragraph of the policy, in order, as its visible text."""
    return [visible_text(p) for p in re.findall(r"<p\b[^>]*>(.*?)</p>", main_html(page), re.S)]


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


class PolicyDateTest(unittest.TestCase):

    def test_the_policy_carries_one_real_date(self):
        # Merging publishes: a draft's placeholder date must be set to the merge day first.
        page = current("privacy.html")
        self.assertEqual([], placeholders(page), "set every placeholder date and version")
        dates = policy_dates(page)
        self.assertTrue(all(is_real_date(d) for d in dates), f"set the policy date: {dates}")
        self.assertEqual(len(set(dates)), 1, f"the three dates differ: {dates}")
        older = superseded_date(page)
        if older is not None:
            self.assertTrue(is_real_date(older), f"the superseded date is not a date: {older}")
            self.assertGreater(as_date(dates[0]), as_date(older), "the new version predates the old")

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
        greek = "<main><p>από τις 00:00 UTC της XX Ιανουαρίου 2027, όχι στις 9 Νοεμβρίου 2026</p></main>"
        self.assertEqual(["XX Ιανουαρίου 2027"], placeholders(greek))
        self.assertEqual(["X.Y.Z"], placeholders("<main><p>From version X.Y.Z, not 2.5.2, a row.</p></main>"))
        self.assertEqual([], placeholders("<main><p>From version 2.5.3, a row.</p></main>"))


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
        (chain,) = [p for p in paragraphs(page) if "supersedes the version dated" in p]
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
        for opening in ("What changed on 3 December 2026.", "What changed on 1 December 2026.", "Emails to us.",
                        "If this policy changes,", "Τα email σου προς εμάς."):
            self.assertEqual(1, sum(p.startswith(opening) for p in told), opening)
        self.assertEqual(5, len(told))

    def test_the_transfer_terms_leave_the_emails_out_in_both_languages(self):
        page = current("privacy.html")
        (english,) = [p for p in paragraphs(page) if p.startswith("When these services process your data outside")]
        self.assertIn("The emails you send us are not under these terms: for them Google relies on the same framework "
                      "and clauses under its own privacy policy, as its page on data transfers says.", english)
        (greek,) = [p for p in paragraphs(page) if "Firebase Data Processing and Security Terms και" in p]
        self.assertIn("Τα email που μας στέλνεις δεν υπάγονται σε αυτούς τους όρους: γι' αυτά η Google βασίζεται στο ίδιο "
                      "πλαίσιο και στις ίδιες ρήτρες, σύμφωνα με τη δική της πολιτική απορρήτου, όπως λέει η σελίδα της για τις "
                      "διαβιβάσεις δεδομένων.", greek)


# PR 4's card (rackup#788), from its string resources usage_analytics_card_body in English and Greek.
CARD_TEXT = ("Can this phone send Google Analytics how you use RackUp, like the screens you open and whether your "
             "posts and requests go through? That data carries a random ID, never your name or account. You can "
             "change your answer anytime in Settings.")
CARD_TEXT_EL = ("Να στέλνει αυτό το κινητό στο Google Analytics πώς χρησιμοποιείς το RackUp, όπως ποιες οθόνες "
                "ανοίγεις και αν περνούν οι δημοσιεύσεις και τα αιτήματά σου; Τα δεδομένα αυτά έχουν ένα τυχαίο "
                "αναγνωριστικό, ποτέ το όνομα ή τον λογαριασμό σου. Την απάντησή σου την αλλάζεις όποτε θέλεις "
                "στις Ρυθμίσεις.")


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
        (chain,) = [p for p in paragraphs(page) if "supersedes the version dated" in p]
        self.assertIn("and supersedes the version dated 9 December 2026, which said that we limit how many reports "
                      "and feedback messages an account or a guest can send in 24 hours, and superseded the version "
                      "dated 3 December 2026, which said that we keep the copy", chain)


class UsageAnalyticsConsentTest(unittest.TestCase):
    """2.5.2 (rackup#786 and #788): usage analytics only after a yes, on the card or the switch, kept per
    install; the resets; the identifiers and Google's advertising settings off; older versions as before."""

    def test_the_choice_says_how_it_works(self):
        choice = one_paragraph(current("privacy.html"), "Your choice, from version 2.5.2.")
        for said in ("Until you say yes, Firebase Analytics collects nothing on your phone, and the app gives it no "
                     "events and no user properties.", "a card titled Usage analytics, at the foot of Discover",
                     "whether you have an account or are looking around as a guest", f'"{CARD_TEXT}"',
                     "two buttons, No and Yes", "at most three launches",
                     "In Settings, Privacy policy opens Privacy, with the Usage analytics switch, which is off until "
                     "you say yes.", "kept on that phone, for that installation of the app", "It is never sent to us",
                     "the app clears the data Analytics keeps on the phone, and Analytics gets a new identifier",
                     "does not delete what was already sent", "ad storage, ad user data and ad personalization",
                     "our lawful basis for usage analytics is your consent"):
            self.assertIn(said, choice)
        # Decision 7: no claim about backups or a new phone until the iPhone backup proof.
        for unproven in ("backup", "another phone", "new phone"):
            self.assertNotIn(unproven, choice)

    def test_the_summary_in_greek_agrees(self):
        choice = one_paragraph(current("privacy.html"), "Στατιστικά χρήσης.")
        for said in ("ώσπου να πεις ναι, το Firebase Analytics δεν συλλέγει τίποτα στο τηλέφωνό σου",
                     "κάρτα με τίτλο «Στατιστικά χρήσης»", "«Ανακάλυψη»", f"«{CARD_TEXT_EL}»", "«Όχι» και «Ναι»",
                     "το πολύ σε τρεις εκκινήσεις", "η «Πολιτική απορρήτου» ανοίγει το «Απόρρητο», με τον διακόπτη "
                     "«Στατιστικά χρήσης»", "δεν μας στέλνεται ποτέ", "νέο αναγνωριστικό",
                     "δεν σβήνει ό,τι έχει ήδη σταλεί", "τις τρεις ρυθμίσεις διαφήμισης της Google",
                     "Από αυτή την έκδοση, νομική βάση για τα στατιστικά χρήσης είναι η συγκατάθεσή σου",
                     "Οι εκδόσεις πριν από την 2.5.2 συνεχίζουν",
                     "με νομική βάση το έννομο συμφέρον μας"):
            self.assertIn(said, choice)
        for unproven in ("αντίγραφα ασφαλείας", "αντίγραφο ασφαλείας", "νέο τηλέφωνο", "άλλο τηλέφωνο"):
            self.assertNotIn(unproven, choice)
        # «γι' αυτά» would read as the basis for the identifiers, which are off whatever the answer.
        self.assertNotIn("Νομική βάση γι' αυτά", choice)

    def test_versions_before_2_5_2_keep_their_wording(self):
        page = current("privacy.html")
        self.assertIn("Before version 2.5.2 it is on by default.", one_paragraph(page, "Both apps include Firebase Analytics."))
        self.assertIn("Before version 2.5.2 there is no in-app switch",
                      one_paragraph(page, "Analytics is not linked to your account."))
        self.assertIn("in versions before 2.5.2 the app usage analytics described above",
                      one_item(page, "Legitimate interests (Article 6(1)(f))"))
        consent = one_item(page, "Consent (Article 6(1)(a))")
        for said in ("From version 2.5.2, also the app usage analytics described above, including where installs come "
                     "from.", "you withdraw it with that switch, on each phone", "does not affect what was sent before"):
            self.assertIn(said, consent)
        self.assertIn("the app usage analytics of versions before 2.5.2", one_item(page, "Objection:"))
        self.assertNotIn("objection", consent.lower())

    def test_crash_reports_go_whatever_the_answer_without_events(self):
        page = current("privacy.html")
        self.assertIn("From version 2.5.2, crash reports are sent whatever you answer about usage analytics, and "
                      "without a yes they carry no analytics events.",
                      one_paragraph(page, "Both apps include Firebase Crashlytics."))
        self.assertIn("Από την έκδοση 2.5.2, οι αναφορές σφαλμάτων στέλνονται ό,τι κι αν απαντήσεις στα «Στατιστικά "
                      "χρήσης», και χωρίς «Ναι» δεν περιέχουν συμβάντα χρήσης. Νομική βάση γι' αυτές είναι το έννομο "
                      "συμφέρον μας.", one_paragraph(page, "Αναγνωριστικά συσκευής και αναφορές σφαλμάτων."))

    def test_the_identifiers_and_install_tags_from_2_5_2(self):
        page = current("privacy.html")
        english = one_paragraph(page, "Device identifiers.")
        for said in ("Before version 2.5.2, on iPhone, Firebase Analytics also collects",
                     "From version 2.5.2, the iPhone app turns that collection off.",
                     "From version 2.5.2, the Android app also turns off Analytics' collection of the advertising ID."):
            self.assertIn(said, english)
        greek = one_paragraph(page, "Αναγνωριστικά συσκευής και αναφορές σφαλμάτων.")
        for said in ("Στις εκδόσεις πριν από την 2.5.2, στο iPhone", "Από την έκδοση 2.5.2, η εφαρμογή του iPhone κλείνει "
                     "αυτή τη συλλογή.", "η εφαρμογή του Android κλείνει επίσης τη συλλογή του διαφημιστικού "
                     "αναγνωριστικού από το Analytics"):
            self.assertIn(said, greek)
        self.assertIn("From version 2.5.2, Firebase Analytics sends these tags only from a phone where you said yes.",
                      one_paragraph(page, "Where new players come from."))
        tags = one_paragraph(page, "Στο Android, όταν εγκαθιστάς την εφαρμογή από σύνδεσμό μας")
        self.assertIn("Από την έκδοση 2.5.2, το Firebase Analytics τις στέλνει μόνο από τηλέφωνο όπου είπες ναι.", tags)
        self.assertNotIn("έννομο συμφέρον", tags)
        self.assertIn("the identifier for vendor from iPhones with a version before 2.5.2",
                      one_item(page, "Firebase Analytics: the app usage events described above."))

    def test_guests_retention_and_rights(self):
        page = current("privacy.html")
        self.assertIn("From version 2.5.2, it records them only if you said yes on that phone",
                      one_paragraph(page, "We keep no profile record, no player card"))
        self.assertIn("Από την έκδοση 2.5.2, το καταγράφει μόνο αν έχεις πει ναι στα «Στατιστικά χρήσης»",
                      one_paragraph(page, "Από την έκδοση 2.3.0 της εφαρμογής, μπορείς να ρίξεις μια ματιά"))
        self.assertIn("From version 2.5.2, a no, or turning off Usage analytics, stops new analytics records from that "
                      "phone, but does not delete the ones already sent.", one_item(page, "Crash and analytics records:"))
        self.assertIn("From version 2.5.2, turn off Usage analytics in Settings, on each phone, at any time, without "
                      "affecting what was sent before.", one_item(page, "Withdraw consent:"))
        self.assertIn("για τα στατιστικά χρήσης, με τον διακόπτη «Στατιστικά χρήσης» στις Ρυθμίσεις",
                      one_paragraph(page, "Έχεις δικαίωμα πρόσβασης"))
        counts = one_paragraph(page, "Μετρήσεις από τα στοιχεία μας.")
        self.assertIn("Νομική βάση είναι το έννομο συμφέρον μας, και μπορείς να αντιταχθείς όποτε θέλεις.", counts)

    def test_the_newest_note_and_the_chain_say_it(self):
        page = current("privacy.html")
        newest = next(p for p in paragraphs(page) if p.startswith("What changed on "))
        self.assertFalse(newest.startswith("What changed on 9 December 2026."), "the 2.5.2 note must come first")
        for said in ("from version 2.5.2, the apps send usage analytics only if you say yes.",
                     "the Usage analytics switch in Settings", "our lawful basis for usage analytics is your consent",
                     "identifier for vendor", "advertising ID", "Google's three advertising settings",
                     "Versions before 2.5.2 keep sending usage analytics, as before, until you update the app.",
                     "App usage analytics, Where your data is stored, and who processes it, Our lawful basis",
                     "in the summary in Greek too"):
            self.assertIn(said, newest)
        self.assertNotIn("AI assistant", newest)
        (chain,) = [p for p in paragraphs(page) if "supersedes the version dated" in p]
        self.assertIn("from version 2.5.2 the apps send usage analytics only if you say yes", chain)
        self.assertIn("and supersedes the version dated 9 December 2026, which said that we limit how many", chain)


def cut_offs(page):
    """The first-move stamp's cut-off wherever the page gives it: English, then the summary in Greek."""
    text = visible_text(main_html(page))
    return (re.findall(r"created at or after 00:00 UTC on (.+?),", text),
            re.findall(r"δημιουργήθηκε στις 00:00 UTC της (.+?) ή αργότερα", text))


class FirstMoveAndCountsTest(unittest.TestCase):
    """rackup#775's first-move stamp and #778's counts from our records, in English and in Greek."""

    def test_the_first_move_says_what_is_kept_and_for_how_long(self):
        page = current("privacy.html")
        english = one_paragraph(page, "Your first move.")
        for said in ("our server also keeps two details on it: when the first move it records for you was saved, "
                     "and the kind of that move.", "a match your weekly schedule posts on your behalf",
                     "a game at the table that you log and the other player confirms",
                     "checking in at a hall are not moves", "Our server writes the two details once and never changes them",
                     "We use them only in the counts described above, as totals and never player by player: how many "
                     "new players make a first move, of which kind, and whether they keep playing.",
                     "They are not shown in the apps, and other players cannot see them.",
                     "We keep them for as long as your account exists, and they are deleted with it."):
            self.assertIn(said, english)
        greek = one_paragraph(page, "Η πρώτη σου κίνηση.")
        for said in ("πότε αποθηκεύτηκε η πρώτη κίνηση που καταγράφει για σένα",
                     "ματς που δημοσιεύει για σένα το εβδομαδιαίο πρόγραμμά σου",
                     "Τα χρησιμοποιούμε μόνο στις μετρήσεις που περιγράφουμε παραπάνω",
                     "τι είδους, και αν συνεχίζουν να παίζουν.",
                     "Ο διακομιστής μας γράφει τα δύο στοιχεία μία φορά και δεν τα αλλάζει ποτέ",
                     "Δεν εμφανίζονται στις εφαρμογές και δεν τα βλέπουν άλλοι παίκτες.",
                     "Τα κρατάμε όσο υπάρχει ο λογαριασμός σου και σβήνονται μαζί του.",
                     "Νομική βάση είναι το έννομο συμφέρον μας, και μπορείς να αντιταχθείς όποτε θέλεις."):
            self.assertIn(said, greek)
        # A UTC cut-off and no local zone; the player's own account may write the fields, so no promise it cannot.
        # The time is the move's own save, mostly by the app (rackup functions/firstMove.js:99-100), not our server's.
        for text in (english, greek):
            for wrong in ("Athens", "Αθήν", "Europe/", "cannot be changed", "cannot change", "δεν μπορεί",
                          "σημείωση", "σφαιριστήριο", "when it saved", "πότε αποθήκευσε"):
                self.assertNotIn(wrong, text)

    def test_the_cut_off_is_one_utc_midnight_in_both_languages(self):
        page = current("privacy.html")
        english, greek = cut_offs(page)
        self.assertEqual(2, len(english), "the newest note and Your first move give the cut-off")
        self.assertEqual(1, len(greek))
        self.assertEqual(1, len(set(english)), english)
        en_day, en_month, en_year = english[0].split()
        el_day, el_month, el_year = greek[0].split()
        self.assertEqual((en_day, MONTHS.index(en_month), en_year), (el_day, GREEK_MONTHS.index(el_month), el_year))
        # Set on the server day; until then a placeholder, which PolicyDateTest refuses.
        if not is_real_date(english[0]):
            self.assertIn(english[0], placeholders(page))
            self.assertIn(greek[0], placeholders(page))
        elif is_real_date(policy_dates(page)[0]):
            self.assertGreaterEqual(as_date(english[0]), as_date(policy_dates(page)[0]),
                                    "the stamp starts after the page that describes it")

    def test_return_to_play_and_the_players_seen(self):
        page = current("privacy.html")
        english = one_paragraph(page, "Return to play.")
        for said in ("for each week's new players, how many were active in their second week, and how many in "
                     "their fifth",
                     "Active means one of the moves above, a game played or a check-in at a hall.",
                     "how many players opened the app each week", "over 28 days",
                     "when the app last updated their notification token", "never at a single player",
                     "made one of those moves in those days"):
            self.assertIn(said, english)
        greek = one_paragraph(page, "Μετρήσεις από τα στοιχεία μας.")
        for said in ("τη δεύτερη εβδομάδα αφού γράφτηκαν και πόσοι την πέμπτη",
                     "έπαιξαν ένα ματς ή έκαναν check-in σε αίθουσα", "μέσα σε 28 ημέρες",
                     "δημοσίευσαν, ζήτησαν να μπουν σε ματς, διεκδίκησαν ή δέχτηκαν πρόκληση, ή δήλωσαν ότι ψάχνουν "
                     "παιχνίδι μέσα σε εκείνες τις ημέρες.",
                     "το αναγνωριστικό ειδοποιήσεών του", "ποτέ ανά παίκτη"):
            self.assertIn(said, greek)
        # The 28-day count reads moves only, never the games and check-ins of return to play.
        self.assertNotIn("κάτι από αυτά", greek)

    def test_basis_objection_and_deletion(self):
        page = current("privacy.html")
        legitimate = one_item(page, "Legitimate interests (Article 6(1)(f))")
        for said in ("the weekly sign-up, update, fill and return to play counts and the record of your first move",
                     "whether new players start and keep playing",
                     "looking-for-a-game posts, games, check-ins and activity feed",
                     "and so is the record of your first move",
                     "You can object to this processing at any time, at the address below."):
            self.assertIn(said, legitimate)
        objection = one_item(page, "Objection:")
        self.assertIn("the counts from our records and the record of your first move described above, and the app "
                      "usage analytics of versions before 2.5.2.", objection)
        self.assertEqual(1, objection.count("usage analytics"), "from 2.5.2 analytics is consent, withdrawn by the switch")
        # PR 3 stamps again once both fields are gone (rackup functions/firstMove.js:67), so nothing promises a deletion.
        text = visible_text(main_html(page))
        for promise in ("we delete the two details", "we delete its two details", "σβήνουμε τα δύο στοιχεία"):
            self.assertNotIn(promise, text)
        self.assertIn("the two details of your first move", one_item(page, "your profile record, and with it your name"))
        self.assertIn("τα δύο στοιχεία της πρώτης σου κίνησης", one_paragraph(page, "Διαγραφή λογαριασμού:"))
        # Objecting is by email: no switch stops the counts or the stamp.
        for text in (one_paragraph(page, "Your first move."), one_paragraph(page, "Return to play."),
                     one_paragraph(page, "Η πρώτη σου κίνηση.")):
            self.assertNotIn("switch", text)
            self.assertNotIn("διακόπτη", text)

    def test_the_newest_note_names_the_stamp_and_the_counts(self):
        newest = next(p for p in paragraphs(current("privacy.html")) if p.startswith("What changed on "))
        # Three since the security work's app piece joined this version with Sign out on all devices.
        for said in ("This version describes three changes.",
                     "the first move it records for you: when it was saved, and its kind.",
                     "active in their second week after signing up and in their fifth", "Your account",
                     "What deletion removes"):
            self.assertIn(said, newest)


# Written for rackup#745 and #746 and cut from 2.5.2, which ships only rackup#786, #788, #775 and #778.
# Sign out on all devices came back with the security work's app piece (SignOutOnAllDevicesTest), and
# with it the version placeholder X.Y.Z, which PolicyDateTest refuses until it is set. No app offers a
# copy of your data, and the page never names the record's collection.
NOT_SHIPPED = ("action_result", "launch_ready", "screen_frames", "device_signals", "sensitive_screen_recorded",
               "profile_status", "sessionRevocations", "dataExport", "copy of your data",
               "Αντίγραφο των δεδομένων σου", "App Attest", "Legal obligation")


class NotShippedTest(unittest.TestCase):
    """The old site#100 described more than 2.5.2 ships. None of the rest may reach the page with it."""

    def test_nothing_cut_from_2_5_2_is_on_the_page(self):
        page = current("privacy.html")
        for name in NOT_SHIPPED:
            self.assertNotIn(name, page, name)
        self.assertEqual(1, visible_text(main_html(page)).count("6(1)(c)"), "a new legal obligation basis")
        self.assertNotIn("alert", one_item(page, "Cloud Logging:"))


def security_app_version(page):
    """The app version of the security work's app piece, as Sign out on all devices gives it."""
    found = [m.group(1) for m in (re.match(r"Sign out on all devices\. From version ([^,\s]+), if you have an "
                                           r"account,", p) for p in paragraphs(page)) if m]
    if len(found) != 1:
        raise AssertionError(f"one paragraph should open Sign out on all devices with its version: {found}")
    return found[0]


# Each paragraph, the one it follows, and the facts it keeps; {v} is the app piece's version.
SIGN_OUT_LINES = (
    ("Your first move.", "Sign out on all devices.",
     ("From version {v}, if you have an account, Settings has Sign out on all devices, under Sign out.",
      "signs you out on that phone and on every other phone where you use RackUp", "Guests do not have it.",
      "You can use it at most once a minute.",
      "If the phone cannot reach our server, the app writes nothing and tells you so.",
      "a record under your user id, which only you can read", "every sign-in of your account made until then",
      "so one still in use stops working within the hour", "deletes the notification tokens of all your phones",
      "Each of your other phones with version {v} or later reads that time and signs out if it signed in before it.",
      "The phone you asked from signs out too, even if our server has not answered yet.",
      "If our server cannot act on your ask within 10 minutes, it drops it", "a line to its logs with your user id",
      "how many notification tokens it deleted",
      "These lines never hold your email address, a notification token or an IP address",
      "each line stays in the logs for 30 days",
      "We keep it for as long as your account exists, and it is deleted with your account.")),
    ("Η πρώτη σου κίνηση.", "Αποσύνδεση από όλες τις συσκευές.",
     ("Από την έκδοση {v}, αν έχεις λογαριασμό, στις Ρυθμίσεις, κάτω από την «Αποσύνδεση», βρίσκεις την "
      "«Αποσύνδεση από όλες τις συσκευές».", "Οι επισκέπτες δεν την έχουν.", "το πολύ μία φορά το λεπτό",
      "η εφαρμογή δεν γράφει τίποτα και σου το λέει", "που τη διαβάζεις μόνο εσύ",
      "σταματά να λειτουργεί μέσα σε μία ώρα", "Σβήνει επίσης τα αναγνωριστικά ειδοποιήσεων όλων των τηλεφώνων σου",
      "Κάθε άλλο τηλέφωνό σου με την έκδοση {v} ή νεότερη", "ακόμη κι αν ο διακομιστής μας δεν έχει απαντήσει",
      "μέσα σε 10 λεπτά", "μια γραμμή με το αναγνωριστικό χρήστη σου", "πόσα αναγνωριστικά ειδοποιήσεων έσβησε",
      "δεν έχουν ποτέ το email σου, αναγνωριστικό ειδοποιήσεων ή διεύθυνση IP",
      "κάθε γραμμή μένει στα αρχεία καταγραφής 30 ημέρες",
      "Την κρατάμε όσο υπάρχει ο λογαριασμός σου και σβήνεται μαζί του.",
      "Την αποσύνδεση και την εγγραφή της τις στηρίζουμε στη σύμβασή μας μαζί σου.",
      "νομική βάση είναι το έννομο συμφέρον μας, και μπορείς να αντιταχθείς όποτε θέλεις.")),
)


class SignOutOnAllDevicesTest(unittest.TestCase):
    """The security work's app piece: Sign out on all devices, whose server half runs since 8 December
    2026 (rackup firestore.rules sessionRevocations, functions/sessionRevocation.js), in both languages."""

    def test_each_paragraph_follows_your_first_move_and_keeps_its_facts(self):
        page = current("privacy.html")
        v, said = security_app_version(page), paragraphs(page)
        for before, opening, facts in SIGN_OUT_LINES:
            with self.subTest(paragraph=opening):
                at = [i for i, p in enumerate(said) if p.startswith(before)]
                self.assertEqual(len(at), 1, f"one paragraph should open {before!r}")
                self.assertTrue(said[at[0] + 1].startswith(opening), f"{opening!r} is not right after {before!r}")
                for fact in facts:
                    self.assertIn(fact.format(v=v), said[at[0] + 1])
                # The server half has no data copy in any app, and its alerts are not the page's to promise.
                for unsaid in ("alert", "monitoring", "event", "copy", "App Check", "παρακολούθηση", "συμβάν",
                               "αντίγραφο"):
                    self.assertNotIn(unsaid, said[at[0] + 1])

    def test_notifications_basis_retention_and_deletion_say_it(self):
        page = current("privacy.html")
        v = security_app_version(page)
        self.assertIn("Signing out removes the token for that device, and deleting your account removes all of "
                      f"them, as does, from version {v}, Sign out on all devices, described under Your account.",
                      one_paragraph(page, "We store a Firebase Cloud Messaging token"))
        self.assertIn(f"From version {v}, it also covers Sign out on all devices and the record it keeps.",
                      one_item(page, "Performance of a contract"))
        self.assertIn("crash diagnostics, the log lines of Sign out on all devices, in versions before 2.5.2",
                      one_item(page, "Legitimate interests (Article 6(1)(f))"))
        self.assertEqual("Sign out on all devices: the record of your last ask and of our server's last answer, "
                         "until you delete your account. The lines about it in our server's logs stay for 30 days.",
                         one_item(page, "Sign out on all devices:"))
        self.assertIn("the record of your last Sign out on all devices;", list_items(page))
        self.assertIn("η εγγραφή για την «Αποσύνδεση από όλες τις συσκευές»",
                      one_paragraph(page, "Διαγραφή λογαριασμού:"))

    def test_the_newest_note_and_the_chain_say_it(self):
        page = current("privacy.html")
        v = security_app_version(page)
        newest = next(p for p in paragraphs(page) if p.startswith("What changed on "))
        for said in (f"Third, from version {v}, if you have an account, Sign out on all devices in Settings signs "
                     "you out on every phone where you use RackUp", "deletes the notification tokens of all your "
                     "phones", "keeps a record of your last ask and its answer",
                     "Your account, Looking around as a guest, Notifications, Crash diagnostics"):
            self.assertIn(said, newest)
        (chain,) = [p for p in paragraphs(page) if "supersedes the version dated" in p]
        self.assertIn(f"and that from version {v} Sign out on all devices signs your account out on all your "
                      "phones, and supersedes the version dated 9 December 2026", chain)

    def test_the_version_is_a_placeholder_until_it_is_set(self):
        page = current("privacy.html")
        v = security_app_version(page)
        if v == "X.Y.Z":
            self.assertIn(v, placeholders(page), "PolicyDateTest must refuse the version until it is set")
        else:
            self.assertRegex(v, r"^\d+\.\d+\.\d+$")
            self.assertGreater(tuple(int(n) for n in v.split(".")), (2, 5, 2), "it ships after 2.5.2")


class PasswordBeforeDeletingTest(unittest.TestCase):
    """The security work's app piece asks again before deleting an account signed in more than 4 minutes
    before; the password goes to Firebase Authentication as at sign-in, and the app keeps it nowhere."""

    def test_the_delete_card_and_the_summary_in_greek_say_it(self):
        page = current("privacy.html")
        v = security_app_version(page)
        card = one_paragraph(page, "In the app: Profile → Settings → Delete account")
        for said in (f"From version {v}, if you signed in with an email address and a password more than 4 minutes "
                     "before, the app first asks for your password again.", "The app sends the password to Firebase "
                     "Authentication to check, as when you sign in, and does not keep it.",
                     "With a Google account on Android, it opens Google's sign-in screen instead.",
                     f"In versions before {v}, if it has been a while since you signed in, Firebase will ask you to "
                     "sign out and sign back in first."):
            self.assertIn(said, card)
        greek = one_paragraph(page, "Διαγραφή λογαριασμού:")
        for said in (f"Από την έκδοση {v}, αν συνδέθηκες με email και κωδικό πρόσβασης πριν από περισσότερα από 4 "
                     "λεπτά, η εφαρμογή σού ζητά πρώτα ξανά τον κωδικό πρόσβασής σου.", "Τον στέλνει στο Firebase "
                     "Authentication για έλεγχο, όπως στη σύνδεση, και δεν τον κρατά.",
                     "Με λογαριασμό Google στο Android, ανοίγει αντί γι' αυτό την οθόνη σύνδεσης της Google."):
            self.assertIn(said, greek)

    def test_the_newest_note_says_it(self):
        page = current("privacy.html")
        newest = next(p for p in paragraphs(page) if p.startswith("What changed on "))
        self.assertIn("From the same version, if you signed in more than 4 minutes before, the app asks you to "
                      "confirm it is you before it deletes your account.", newest)
        self.assertIn("How long we keep it, Deleting your account, What deletion removes and Your rights", newest)


if __name__ == "__main__":
    if sys.argv[1:] == ["--capture"]:
        capture()
    else:
        unittest.main()
