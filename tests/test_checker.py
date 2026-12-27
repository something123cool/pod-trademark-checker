import unittest

from pod_trademark_checker import __version__
from pod_trademark_checker.checker import assess, lexicon_hits, load_brands, normalize


class TestOfflineScreening(unittest.TestCase):
    """Offline tests only (built-in brand list); no network in CI."""

    def check(self, phrase, classes=(25,)):
        return assess(phrase, list(classes), online=False)

    def test_version_is_semver_like(self):
        self.assertRegex(__version__, r"^\d+\.\d+\.\d+$")

    def test_famous_brand_is_high_risk(self):
        r = self.check("Just Do It Like Nike")
        self.assertEqual(r["risk_level"], "High")
        marks = {h["mark"] for h in r["lexicon_hits"]}
        self.assertIn("Nike", marks)

    def test_character_brand_is_high_risk(self):
        r = self.check("Disney Princess Birthday Girl")
        self.assertEqual(r["risk_level"], "High")

    def test_lookalike_spelling_is_flagged(self):
        r = self.check("Nikee Fan Club")
        self.assertIn(r["risk_level"], ("Medium", "High"))

    def test_generic_phrase_has_no_obvious_hit(self):
        r = self.check("Coffee And Plants Make Me Happy")
        self.assertEqual(r["risk_level"], "No obvious hit")
        self.assertEqual(r["lexicon_hits"], [])

    def test_result_shape_and_disclaimer(self):
        r = self.check("Vintage Sunset Vibes")
        for key in ("input", "risk_level", "reasons", "advice", "disclaimer"):
            self.assertIn(key, r)
        self.assertIn("Not legal advice", r["disclaimer"])

    def test_brand_list_loads(self):
        brands = load_brands()
        self.assertGreaterEqual(len(brands), 50)
        for b in brands:
            self.assertIn("mark", b)
            self.assertIn("owner", b)

    def test_normalize_strips_punctuation_and_case(self):
        self.assertEqual(normalize("  Just-Do   It! "), "just do it")

    def test_lexicon_contained_match(self):
        hits = lexicon_hits("justdoitfan", load_brands())
        self.assertTrue(any(h["match"] == "contained" for h in hits))


if __name__ == "__main__":
    unittest.main()
