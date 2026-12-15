"""Android App Links: /.well-known/assetlinks.json lets the RackUp app open its m/, go/ and f/ links.
Python 3.8+, no packages: python -m unittest discover -s tools
"""
import codecs
import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build_directory as b  # noqa: E402
from test_build_directory import published_files  # noqa: E402

ASSETLINKS = b.ROOT / ".well-known" / "assetlinks.json"
# Play Console, App integrity, App signing: the app signing key, which signs every install from Play.
# The upload key's fingerprint would verify no phone. A new signing key is added beside this one.
APP_SIGNING_SHA256 = "1C:80:03:87:B6:D9:1C:E6:8A:D6:AD:85:6C:D4:91:46:45:1B:1C:70:CE:03:B7:2E:BC:5D:79:53:65:62:F9:1B"
FINGERPRINT = r"^[0-9A-F]{2}(:[0-9A-F]{2}){31}$"


class AssetLinksTest(unittest.TestCase):

    def test_jekyll_serves_the_well_known_folder(self):
        # Jekyll drops folders that start with a dot unless _config.yml includes them.
        config = (b.ROOT / "_config.yml").read_text(encoding="utf-8")
        self.assertRegex(config, r'(?m)^include:\s*\[\s*"\.well-known"\s*\]\s*$')
        self.assertIn(".well-known/assetlinks.json", {rel for rel, _ in published_files()})

    def test_the_file_is_plain_json_that_jekyll_copies_unchanged(self):
        raw = ASSETLINKS.read_bytes()
        self.assertFalse(raw.startswith(codecs.BOM_UTF8), "no byte order mark")
        self.assertFalse(raw.lstrip().startswith(b"---"), "front matter would make Jekyll render it")
        raw.decode("ascii")
        self.assertIsInstance(json.loads(raw), list)

    def test_it_trusts_only_the_app_that_google_play_signs(self):
        statements = json.loads(ASSETLINKS.read_bytes())
        self.assertEqual(statements, [{
            "relation": ["delegate_permission/common.handle_all_urls"],
            "target": {
                "namespace": "android_app",
                "package_name": "com.rackup.app",
                "sha256_cert_fingerprints": [APP_SIGNING_SHA256],
            },
        }])
        for fingerprint in statements[0]["target"]["sha256_cert_fingerprints"]:
            self.assertRegex(fingerprint, FINGERPRINT, "32 bytes, upper-case hex, colon separated")


if __name__ == "__main__":
    unittest.main()
