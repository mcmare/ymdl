import unittest
from unittest.mock import patch

from ymd import cli


class CliQualityTests(unittest.TestCase):
    def selected_quality(self, *args):
        # Exercise only command-line parsing, without accessing any media.
        with patch("ymd.cli.run_download", autospec=True, return_value=0) as run:
            self.assertEqual(cli.main(["--track-id", "123", "--token", "test-token", *args]), 0)
            return run.call_args.args[0].quality

    def test_quality_defaults_to_highest(self):
        self.assertEqual(self.selected_quality(), 2)

    def test_explicit_quality_overrides_default(self):
        for quality in (0, 1, 2):
            with self.subTest(quality=quality):
                self.assertEqual(self.selected_quality("--quality", str(quality)), quality)
