"""Source comparison is conservative and preserves uncertainty."""

import unittest

from app.comparison import compare_plot


class PlotComparisonTest(unittest.TestCase):
    def test_equal_values_ignore_only_whitespace(self):
        self.assertEqual(compare_plot("  142 / 2 ", "142  /\t2"), "match")

    def test_missing_values_are_unknown(self):
        for deed, record in ((None, "142"), ("142", ""), (" ", "\t"), (None, None)):
            with self.subTest(deed=deed, record=record):
                self.assertEqual(compare_plot(deed, record), "unknown")

    def test_differences_are_not_guessed_away(self):
        for deed, record in (("142", "143"), ("01", "1"), ("१२३", "123"), ("a", "A")):
            with self.subTest(deed=deed, record=record):
                self.assertEqual(compare_plot(deed, record), "different")


if __name__ == "__main__":
    unittest.main()
