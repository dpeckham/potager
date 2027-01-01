from pathlib import Path
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "potager"))
from core import records


class Releases(unittest.TestCase):
    def test_plain_versions_and_annotated_potager_tags(self):
        tags = """v2.7.0 earlier peeled tag
3.0.4-alpha before  preview
3.0.0+bootstrap before  bootstrap
3.0.6 latest  shipped"""
        with patch.object(records, "mirror", return_value=tags) as mirror:
            self.assertEqual(records.releases(), [("v2.7.0", "peeled", "earlier"), ("3.0.6", "shipped", "latest")])
            self.assertIn("refs/tags/[0-9]*", mirror.call_args.args)
