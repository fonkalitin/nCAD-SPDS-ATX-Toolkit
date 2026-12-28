import unittest
from highlight_policy import highlight_enabled


class HighlightPolicyTests(unittest.TestCase):
    def test_revision_aware_backend_is_untouched(self):
        for name in ("cad__nanocad.get_document", "cad__nanocad.modify_entities",
                     "cad__nanocad.query_objects"):
            self.assertFalse(highlight_enabled(name))

    def test_other_backends_keep_highlighting(self):
        for name in ("spds__object", "host__object", "cad2__line"):
            self.assertTrue(highlight_enabled(name))


if __name__ == "__main__":
    unittest.main()
