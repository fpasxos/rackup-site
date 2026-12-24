# rackup-site

The public website for RackUp, served by GitHub Pages from `master` at
<https://getrackup.com/>. Plain HTML and CSS, no framework.
Anything merged to `master` goes live, so treat a merge as publishing.
The old `https://fpasxos.github.io/rackup-site/` addresses redirect to the same
path on `getrackup.com`, so links already in the app and on QR codes keep working.

| Path | What it is | Edited by |
|---|---|---|
| `index.html` | Greek home page, served at `/` | hand, except the `data-count` spans, `countriesSupported`, the city grid and the store links |
| `en/index.html` | English home page, served at `/en/` | hand, likewise |
| `404.html` | Bilingual page GitHub Pages serves for any missing path (root-relative links only) | hand, except the store links |
| `support.html`, `privacy.html` | Support and privacy policy (store listings link here, so keep the URLs) | hand, except the store links in `support.html` |
| `press/` | Press page: facts, logo files and app pictures, Greek with English below. Its pictures are the Play listing's own frames, `store-assets/play-screenshots/` in the app repo, each with a copy at half size to look at; its logo files are those of `store-assets/logo/` there, and `store-assets/icon-512.png` | hand, except the `data-count` spans, the store links and the pictures (`tools/make_images.py`) |
| `mpiliardo/` | Greek hall directory: index, one page per city and a hub page per country in `HUBS` (Cyprus: `kypros/`) | generator |
| `en/billiards/` | The same directory in English | generator |
| `galliko-mpiliardo/`, `en/carom-billiards/` | Carom page: every hall known to have carom tables, by city, with the count where known | generator |
| `sitemap.xml` | Every page on the site | generator |
| `m/` | Landing page for match links shared from the app (`noindex`, not in the sitemap). From app 2.4.8 a link also carries the game, its start and its hall, which the page shows as sent | hand, except `m/halls.js`, the halls a link may name (generator), which other pages read too |
| `f/` | Landing page for invites sent from the app, from 2.4.9 (`noindex`, not in the sitemap) | hand |
| `go/` | Where printed QR codes point: sends phones to their app store with tagged links (`noindex`, not in the sitemap) | hand |
| `.well-known/assetlinks.json` | Android App Links: lets an app that Google Play signed open the `m/`, `go/` and `f/` links itself, without the page. It names `com.rackup.app` and the SHA-256 of Play's app signing key (Play Console, App integrity), never the upload key. Android reads it when the app is installed or updated, so it must stay live, unredirected and `application/json`; `_config.yml` must keep `include: [".well-known"]`, or Jekyll drops the folder. `tools/test_assetlinks.py` pins it | hand |
| `media/social/` | JPEGs and MP4s that Instagram fetches by URL for posts the RackUp publisher sends out at their scheduled times (linked from nothing, not in the sitemap; `tools/test_social_media.py` checks their format). Safe to remove once those posts are out | copied from the publisher's media folder |
| `assets/site.css` | The one stylesheet: the app's Felt and Neon tokens and every component | hand |
| `assets/fonts/` | Self-hosted Space Grotesk, Hanken Grotesk (Latin) and Commissioner (Greek), with their OFL licences | `tools/make_fonts.py` |
| `assets/img/`, `assets/og-card-*.png` | App screenshots as WebP, and the 1200x630 social card in Greek and English (`OG_CARD` in the generator names the files) | `tools/make_images.py` |
| `favicon.ico`, `assets/favicon.svg`, `assets/apple-touch-icon.png`, `assets/icon-512.png` | The logo as browsers, phones and the structured data take it. Masters and rules: `store-assets/logo/` in the app repo. The wordmark's mark is `MARK` in the generator, copied into each hand page; `tools/test_logo.py` checks both | hand |
| `CNAME` | The custom domain, `getrackup.com`, that GitHub Pages serves the site on | hand |
| `data/venues.json` | Public copy of the venue directory | generator (`--import`) |
| `data/revisions.json` | The day each directory page's listing last changed: its sitemap `<lastmod>` and its visible "updated" date | generator (`--import`) |
| `0a9442a5613cbbd088b30f789f206e74.txt` | The IndexNow key, which proves to Bing and others that the site is ours | never; see below |
| `tools/build_directory.py` | The generator | hand |
| `tools/indexnow.py` | Tells IndexNow engines the site changed | hand |

The privacy policy's words are frozen in `tools/fixtures/privacy-text.txt`, so no
edit to `privacy.html` can change the policy by accident. After a deliberate policy
change, refresh it in the same commit with `python tools/test_pages_support.py --capture`.

## Regenerating the hall directory

Needs Python 3.8 or newer and nothing else. When venue data changes in the app
repo, run this from the root of this repo:

```bash
python tools/build_directory.py --import ../rackup/data/venues-backup.json
```

That refreshes `data/venues.json`, rewrites every page under `mpiliardo/` and
`en/billiards/` and the two carom pages, rewrites `sitemap.xml`, updates the hall and city counts on the
home pages, fills the city grid on both homes, names every listed country in the
homes' `countriesSupported`, tags the store links on the hand
pages (`HAND_PAGES`), and removes
the folder of any city that no longer has a hall. Review
the diff, commit, and open a pull request. The import reads `countries.json`
beside the backup, the app repo's `data/countries.json`, and nothing is written
until every check passes, so an import that stops leaves the checkout as it was.
With `--check` it writes nothing and names `data/venues.json` with the pages it
would change.

The import also dates every directory page whose listing changed (a city page
its halls, the indexes their cities and counts, the carom pages their halls) in
`data/revisions.json`, by the day the app repo last committed the backup or
`countries.json`. So commit the venue change in the app repo first: the import
stops on an uncommitted backup. No other run moves a date, so a rebuild or a
template edit never makes a page look new. Each date is the page's `<lastmod>`
in `sitemap.xml` and its visible «Τελευταία ενημέρωση» / "Last updated" line.
The hand-written pages carry no `<lastmod>`.

Other modes:

```bash
python tools/build_directory.py           # rebuild from the committed data/venues.json
python tools/build_directory.py --check   # exit 1 if any generated page is out of date
python -m unittest discover -s tools      # generator and site tests, standard library only
```

The full check, run before every commit:

```bash
python tools/build_directory.py --check && python -m unittest discover -s tools && node --test tools/go_page.test.js && node --test tools/match_page.test.js && node --test tools/invite_page.test.js
```

Never edit a generated page by hand; the next run overwrites it. Change the
template in the script instead.

To preview locally, serve the repo root and open `http://localhost:8000/`:

```bash
python -m http.server 8000
```

## Design

The site wears the app's "Felt and Neon" design: the colours in `assets/site.css`
are the tokens from `RackUpColors.kt`, one neon lime accent, dark only. Keep it
that way; `tools/test_site.py` fails on the old green and gold palette.

- **Fonts.** The app's fonts have no Greek, so Commissioner supplies Greek inside
  the same two families through `unicode-range`. Both faces of a family must
  declare the same `font-weight` range, or Chrome never uses the Greek one.
  `python tools/make_fonts.py` rebuilds the subsets (needs `pip install fonttools brotli`).
- **Open buttons.** On `/m/`, `/f/` and `/go/` the last words of every open button's
  label, Greek and English, are joined by no-break spaces (`&nbsp;`), so a narrow phone
  never leaves one word alone on the label's last line. Each page's tests pin where its
  labels can break. Keep a joined run narrow enough for a 320px button: «Άνοιξε την
  πρόσκληση» kept whole is too wide there.
- **Images.** `python tools/make_images.py` rebuilds the WebP screenshots from the
  app repo's unframed iPhone captures, `store-assets/store-shots/raw/ios/` (not
  `1-venues.png`, its hall count goes stale, and no hall's own page, which would name one
  hall over the rest; a screen with no capture keeps its WebP).
  The form's captures name a hall, so `SCREENS` there holds the rows to show of each,
  clear of the name; look at every picture after a run. On the home pages the hero's
  line runs between two rows of the form, by the height of `.stage` in `assets/site.css`:
  when the rows move, so must it. With `--og-card` it optimises the social card rendered
  from `tools/og-card.html` and `og-card-en.html`. A changed card gets a new file name in
  `OG_CARD`, on every page that uses it, because link previews cache an image by its URL.
  The old file stays about 30 days, as `RETIRED_CARDS` in `tools/test_images.py`, for
  previews cached before the switch, then goes.
- **Checking a phone layout.** Headless Edge will not lay out narrower than 484 px,
  so load pages into a same-origin iframe of the width you want and compare
  `scrollWidth` with `clientWidth`.

## Rules the generator enforces

- **Only name, city, country, address, sort order, phone, website and carom leave the
  app repo.** This repo is public, so `--import` drops coordinates, prices, hours,
  amenities and every other field, and the build refuses a `data/venues.json`
  that contains them. Carom leaves only as a fact the site shows: `caromTables`
  of 1 or more, or `hasCarom: true` (known to have carom, count unknown), the
  app's `Venue.offersCarom`. A count of 0 or an unknown stays in the app repo.
- **Only the halls of open countries leave the app repo.** `--import` skips every
  hall whose `country` is not `open: true` in `countries.json` (a hall that names
  no country is in the fallback country, as the app reads it, and is written with
  the fallback's code), so a closed country's halls wait there until it opens.
  Then the country needs a line in `COUNTRIES` and its cities lines in `CITIES`,
  and the build stops on each one that lacks it.
- **Each country is its own space.** Once the directory lists more than one
  country, its index gives each country a heading over its own cities, named
  from `COUNTRIES`, and a city page's "other cities" are its own country's. Every
  hall of a city must name the same country, or the build stops.
- **A country in `HUBS` gets a hub page** under both directory roots (Cyprus:
  `mpiliardo/kypros/`, `en/billiards/kypros/`): its cities with their counts, in
  its own words, naming no other country and no game its halls lack outside the
  shared download card. Its city pages' breadcrumbs pass through it, and both
  homes and the directory index link it under their city lists. A hub slug may
  never be a city's; the build stops if it is.
- **No maps.** No embeds, no Google Maps links and no coordinates in pages or
  structured data. The venue data licence rules in the app repo's `CLAUDE.md`
  are the reason.
- **Nothing that is not in the data.** A phone or website appears only when the
  venue record has one, and copy promises phones only when every hall in the
  city has one. Each hall's structured data is a `SportsActivityLocation` (a
  `LocalBusiness` type) with only name, address, city, the hall's own country,
  and phone or website when present; its `@id` is the hall's anchor on the
  Greek city page, the same in both languages.
- **Carom only where the data says so.** A hall card carries a carom chip, the
  carom page lists it and its city page links the carom page only when the
  hall offers carom; the chip gives the table count only when `caromTables` is
  stored. The carom page links each hall to its anchor on its city page and
  carries no hall anchor of its own. `tools/test_carom.py` checks all of it.
  carom.gr is a lead for research, never a source the site names.
- **Titles at most 60 characters, descriptions at most 155** (`TITLE_LIMIT`,
  `DESCRIPTION_LIMIT`). A one-hall title drops `| RackUp` before it passes 60;
  districts join a description only while it fits. `tools/test_directory_seo.py`
  checks every directory page, and that no two descriptions are the same.
- **Pool is «αμερικάνικο» in Greek, never «πουλ»**; carom is «γαλλικό»
  (τρίσποντο, μονόσποντο). The tests fail on «πουλ» on any Greek directory page.
- **The pool games are «8μπαλο», «9μπαλο» and «10μπαλο» in Greek**, never «8-Ball»
  or «8άρα»; English says 8-Ball. A hall's own name stays as it is. The tests read
  all the Greek a page holds, its alt texts and structured data too, except in the
  privacy policy; `tools/match_page.test.js` covers the shared match page.
- **Heads are frozen** in `tools/fixtures/directory-head.json`. Before
  re-capturing it after a deliberate change, run the tests: a copy change fails
  only `test_directory_pages_keep_their_seo_and_anchors`, while a moved canonical
  URL, hreflang alternate or hall anchor also fails
  `test_copy_changes_never_move_a_url_an_alternate_or_an_anchor` (as a venue
  import that adds or removes halls does, by design). Then
  `python tools/test_directory_design.py --capture` and read the diff.
- **A new city needs a line in `CITIES`** at the top of the script: its URL slug,
  Greek name and the Greek "in the city" phrase (`στη Θεσσαλονίκη`,
  `στον Βόλο`), all three as the city has them in the app's `data/countries.json`
  (`slug`, `names.el`, `phraseIn.el`). A new country needs a line in `COUNTRIES`:
  its Greek and English names and the Greek "in the country" phrase
  (`στην Κύπρο`). The build stops and says so if either is missing.
- **No en or em dashes** in any generated page. The build stops if one appears.

## Store links on the site

Every Google Play link on the two homes, the support page, the 404 page and the
directory carries a Play referrer, so installs from the site show up by page:
`&referrer=utm_source%3Dwebsite%26utm_medium%3Dorganic%26utm_campaign%3D<campaign>`.
The campaign comes from the page path: `home`, `en-home`, `support`, `404`,
`el-directory`, `en-directory`, `el-<city-slug>`, `en-<city-slug>`, and
`el-carom` and `en-carom` for the carom pages, lowercase
letters, digits and single hyphens, at most 26 characters. The generator writes
all of them, including the links on the hand-written pages in `HAND_PAGES` (both
homes, `support.html` and `404.html`); a new hand-written page with store links
goes there too, or the tests fail. Nothing runs on the page: Play reads the referrer.

The App Store links carry Apple's campaign tags the same way. `PROVIDER_TOKEN` in
`tools/build_directory.py` is the `pt` from App Store Connect, `129299799`, the
same value as in `go/go.js` (a test keeps the two equal), and every page's link
carries `ct=web-<campaign>` with the campaign above. The `web-` tells site
installs apart from QR scans and ad links in App Analytics. The share page has no
builder: the static link in `m/index.html` carries `ct=share` under the same `pt`,
and `tools/match_page.test.js` reads the token from `go/go.js`, so a new token
fails that test until the link changes too.

Every App Store URL on a page names the Greek storefront, `https://apps.apple.com/gr/app/...`:
the tagged links, and the plain one in the homes' structured data (`sameAs`).
A link without a storefront falls back to the US store on the web, which answers
404 on a computer (an iPhone opens the App Store app either way). Only `go/go.js`
opens another country's storefront (Store QR codes, below). The tagged form is
`https://apps.apple.com/gr/app/apple-store/id6800614202?pt=<pt>&ct=<campaign>&mt=8`;
Apple redirects it to the listing and keeps `pt` and `ct`. The tests fail on any
published file (page, script, `sitemap.xml`, `robots.txt`) that names the App Store
host in any other way, and on a new file that gains an App Store link without
being listed in `HAND_PAGES` or in the test.

## Match share links

The Android app shares a match as `https://getrackup.com/m/?id=<matchId>` (builds that
still use the old github.io address reach the same page through the redirect).
Chat apps turn that into a tappable link with a preview, which a `rackup://` link never
got. `m/index.html` shows the preview tags and the store links; `m/open.js` checks the id
(letters, digits, `_` and `-`, at most 128) and, on Android only, adds an **Open in
RackUp** button pointing at
`intent://match/<id>#Intent;scheme=rackup;package=com.rackup.app;S.browser_fallback_url=...;end`.

- **The page must be live before any app build that shares these links**, or every
  shared match opens a 404.
- The button relies on the app's `rackup://match/{id}` intent filter. The app repo's
  `LaunchIntentOpensOnceTest` parses the same intent string, so change both together.
- The Google Play links carry `referrer=utm_source=share&utm_medium=match_link` so Play
  attributes installs that came from a shared match. Nothing on the page sets a cookie
  or loads a third party script, and its Content Security Policy allows scripts from this
  site only: `m/halls.js`, then `m/open.js`. The page fetches nothing.
- From app 2.4.8 the link also carries the game, its start and its hall after the id:
  `g` (the game's stored name: `EIGHT_BALL`, `NINE_BALL`, `TEN_BALL`, `THREE_CUSHION`,
  `ONE_CUSHION`), `r` (race or points, 1 to 999, optional), `t` (the start as wall time at
  the hall, `yyyyMMddHHmm`) and `v` (the hall's id). The page shows them under the title,
  marked as sent, only when the game, a real date and a hall in `m/halls.js` are all there,
  and prints only its own words and the directory's name and city for the hall; a link
  from an older app keeps the page as it was. `m/halls.js` is generator output (rerun
  `tools/build_directory.py` after a venue change). The game list is pinned in both repos:
  `GAMES` in `m/open.js` with its test here, and the app's `MatchLinkDetailsTest`. A new
  game type changes both together.

Run the tests with Node 18 or newer, no packages needed:

```bash
node --test tools/match_page.test.js
```

## Invite links

From 2.4.9 a player invites a friend to a hall with
`https://getrackup.com/f/?h=<hall-slug>&c=<code>`. The code is 8 of the 31 symbols
`23456789ABCDEFGHJKMNPQRSTUVWXYZ` (`^[2-9A-HJKMNP-Z]{8}$`), shown as two groups of
four. `f/invite.js` accepts one `h` that `m/halls.js` lists and one `c` of that shape, and
names the hall from the directory. It reads no other parameter and asks no server, so the
page never shows a name. The scripts load in order: `../m/halls.js`, `../go/go.js` (the
store links and the platform test) and `invite.js`.

- **Android** goes at once to
  `intent://invite/<code>?h=<hall-slug>#Intent;scheme=rackup;package=com.rackup.app;S.browser_fallback_url=...;end`,
  whose fallback is Play with
  `referrer=utm_source=friend&utm_medium=invite&utm_campaign=<hall-slug>&rackup_invite=<code>`.
  The app reads that referrer once after an install. The page also shows the same link as
  a button, because Chrome may refuse an app launch without a tap, and Google Play. In an
  app's own browser (`; wv)` in its user agent) the page jumps nowhere and shows only the
  button, the note and Google Play.
- **iPhone** stays on the page: the App Store tagged `ct=f-<hall-slug>`, an
  **Already have it? Open the invite** button to `rackup://invite/<code>?h=<hall-slug>`
  (a scheme only app 2.4.9 and later register, so the button says to update first if it
  does not open) and the code to type in the app.
- **A computer** shows the code and both stores; **a bad link** a short note and both
  stores, with the static links (`utm_campaign=general`, no code; `ct=f-general`).
- **The page must be live before any app build that sends these links**, or every invite
  opens a 404. The link formats and the referrer are pinned as literals in
  `tools/invite_page.test.js`; the app parses the same strings, so change both together.

```bash
node --test tools/invite_page.test.js
```

## Store QR codes

Printed QR codes point at `https://getrackup.com/go/`, or
`go/?h=<hall-slug>` for a hall's own code (codes made before the move use the old
github.io address and arrive through the redirect). `go/go.js` sends iPhones and iPads to
the App Store and Android phones to Google Play, and shows the two store buttons
everywhere else. A hall slug is lowercase letters, digits and single hyphens, at
most 30 characters; anything else counts as the general code.

- The Play links and the tagged App Store links must match what the app repo's
  `store-assets/hall-links/hall_links.py` builds. `tools/go_page.test.js` pins
  them as literals, so change both together.
- `STOREFRONTS` in `go/go.js` lists the countries whose App Store sells RackUp,
  now `cy`; `appStoreOpen` in the app repo's `data/countries.json` says which.
  A slug that starts with a listed code and a hyphen (`cy-nic-room9`) opens that
  storefront, any other the Greek one. List a country only once it is sold there,
  since an unsold storefront says "not available", and take it out again if the
  flag goes back to false.
- `PROVIDER_TOKEN` in `go/go.js` holds the `pt` from App Store Connect,
  `129299799`, so every App Store link built here carries a campaign: the hall
  slug, or `general` for the general code (ad and bio links, below, add a
  source). An empty token would fall back to the plain
  `https://apps.apple.com/gr/app/id6800614202`. A new token goes into
  `tools/build_directory.py` too (then rebuild) and into the static App Store
  `href` in `go/index.html` and `m/index.html`; the tests check all of them.
- Ads and social bios add a source, `go/?s=<source>&h=<campaign>`, so their
  installs are not counted as hall scans. `s=meta` tags Play with
  `utm_source=meta&utm_medium=paid`, `s=fb` with `facebook` and `social`,
  `s=ig` with `instagram` and `social`, `s=tt` with `tiktok` and `social`;
  `h` is the campaign. Any other or repeated
  `s` is ignored. Apple's `ct` becomes `<source>-<campaign>`, or just the
  campaign when that would pass Apple's 30 character limit. These links are
  built only here, not by `hall_links.py`.
- Meta's ads add `p={{site_source_name}}&pl={{placement}}`. For `s=meta` only,
  the two become Play's `utm_content`, with the platform written once:
  `fb_mobile_feed`, `ig_reels`, `ig_stories`, `fb_others`. Each part is
  lowercased and kept only if it is letters, digits and single underscores; the
  tag is at most 40 characters, or there is none. Nothing else in the address is
  read, `fbclid` included. Apple's `ct` stays one per ad: a placement would split
  its counts under Apple's threshold of 5.
- `go/go.js` also lends its store link builders to the invite page as `RACKUP_GO`
  (`taggedAppStoreUrl`, `listedHall`, `isWebView`, `platformOf`); it redirects only a page
  with `#opening`.

```bash
node --test tools/go_page.test.js
```

### Halls and games that open in the Android app (app 2.4.9)

Live with the 2.4.9 rollout on Play. An older app is safe: a link it cannot open falls back
to the same Play link the page used before, once, with no loop.

- The QR code on the Rankings hall card (app 2.4.9) adds `s=card`: Play gets
  `utm_source=card&utm_medium=qr`, Apple `ct=card-<slug>`.
- **A listed hall opens in the Android app.** When `h` is a hall in `m/halls.js` (the go
  page loads it first) and `s` is absent or `card`, Android goes to
  `intent://venue/venue-<slug>#Intent;scheme=rackup;package=com.rackup.app;S.browser_fallback_url=...;end`
  instead of Play: the app opens on the hall, or Chrome opens the same tagged Play link
  when it is not installed, so the referrer is unchanged. Chrome may refuse an app launch
  without a tap, so the page also shows the hall and an **Open the hall in RackUp**
  button with the same link. An app's own browser (its user agent says `; wv)`) may answer
  an app link with an error page, so there the page jumps nowhere and shows the hall, the
  button and Google Play under **Get RackUp**. iPhones keep the instant App Store jump and
  computers the two buttons; ads, bios and unlisted halls keep the Play redirect. Without
  `m/halls.js` every link behaves as before. App versions before 2.4.9 have no `venue`
  link, so Chrome falls back to Play, as the page did before.
- **A shared game opens in the Android app.** `m/open.js` jumps to `rackup://match/<id>`,
  which every Android app since 1.9.0 opens, and keeps its button; an app's own browser
  gets the buttons only. The Play link carries
  `utm_source=share&utm_medium=match_link&rackup_match=<id>`, which app 2.4.9 reads once
  after an install to open that game; older apps ignore it. The page takes exactly one
  `id` of at most 64 characters, never a reserved `__x__`, and still reads nothing from
  the database. iPhones keep the App Store button. The intent literal is pinned in
  `tools/match_page.test.js` and in the app's `LaunchIntentOpensOnceTest`.
- **On an iPhone** (app 2.4.9; merged once iOS 2.4.9 is live) the game page adds
  **Already have it? Open in RackUp** on `rackup://match/<id>` beside the App Store, with
  the note to update first if it does not open: an older app answers with Safari's
  "cannot open". The button replaces the older iPhone line under the App Store, which
  asked the same question; a bad link, with no button, still shows that line. No-break
  spaces keep "Open in RackUp" whole, so a narrow phone breaks the label after its
  question.

## Social profiles

Every footer links RackUp on Facebook, Instagram and TikTok, in that order: the generator
from `FACEBOOK`, `INSTAGRAM` and `TIKTOK` in `tools/build_directory.py`, the hand pages by
hand. Each home's `Organization` lists the three in `sameAs` in the same order, then the two
bare store listings, which the `MobileApplication` names too. Plain links only, never an
embed, a share widget or a pixel.
`tools/test_social_links.py` checks every page and the structured data.

## Telling search engines

- **Google.** Search Console is set up under the rackupbilliard account, and
  `https://getrackup.com/sitemap.xml` was submitted there on 2026-10-02.
  `robots.txt` names the sitemap too.
- **Bing, Yandex and the other IndexNow engines**, no account needed. After a
  deploy, once GitHub Pages has finished publishing:

  ```bash
  python tools/indexnow.py --send
  ```

  That posts every URL in `sitemap.xml` (or only the URLs you pass) and prints the
  HTTP status: 200 or 202 is good, 403 means the key file is not live. Without
  `--send` it only prints the payload. The key file at the repo root must stay
  there byte for byte and out of `_config.yml`'s `exclude`; `tools/test_indexnow.py`
  checks both.
