import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from boardcast import apis


class ResortIndexCacheTests(unittest.TestCase):
    def test_resort_index_reuses_fresh_cache(self):
        payload = {"resorts": [{"id": 1, "name": "Test"}]}
        with tempfile.TemporaryDirectory() as tmp:
            cache_dir = Path(tmp)
            with patch.object(apis, "CACHE_DIR", cache_dir):
                with patch.object(apis, "get_json", return_value=payload) as fetch:
                    first = apis.resort_index()
                    second = apis.resort_index()

        self.assertEqual(first, payload)
        self.assertEqual(second, payload)
        fetch.assert_called_once()

    def test_stale_cache_is_ignored(self):
        with tempfile.TemporaryDirectory() as tmp:
            cache_dir = Path(tmp)
            path = cache_dir / "resort-index.json"
            path.write_text(json.dumps({"resorts": []}))
            with patch.object(apis, "CACHE_DIR", cache_dir):
                with patch.object(apis, "INDEX_TTL_SECONDS", -1):
                    self.assertIsNone(apis._read_cache("resort-index.json"))


if __name__ == "__main__":
    unittest.main()
