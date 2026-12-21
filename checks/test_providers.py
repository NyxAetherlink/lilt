import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "app"))
import engine
import models


class ProviderTests(unittest.TestCase):
    def test_reject_unsafe_urls(self):
        for host in ("http://example.org", "https://user@example.org", "http://localhost.example.org"):
            with self.assertRaises(engine.Problem):
                engine.endpoint(host + "/audio/transcriptions")

    @patch("requests.Session.post")
    def test_custom(self, post):
        cfg = dict(endpoint="https://example.org/v1/audio/transcriptions", custom_model="test")
        post.return_value.status_code = 200
        post.return_value.json.return_value = {"text": " hello "}
        self.assertEqual(engine.cloud(b"00", "custom", "", "", "en", cfg), "hello")
        self.assertEqual(post.call_args.args[0], cfg["endpoint"])
        self.assertFalse(post.call_args.kwargs["allow_redirects"])
        self.assertEqual(post.call_args.kwargs["headers"], {})
        self.assertEqual(post.call_args.kwargs["data"]["model"], "test")

    @patch("models.runtime_ready", return_value=True)
    @patch("models.requests.get")
    def test_bad_digest(self, get, runtime):
        get.return_value.__enter__.return_value.iter_content.return_value = [b"bad"]
        with tempfile.TemporaryDirectory() as root, patch.object(models, "BASE", Path(root)), patch.dict(
            models.CATALOG, {"test": ("Test", "test", 3, "0" * 64)}
        ):
            with self.assertRaisesRegex(ValueError, "verification"):
                models.install("test", lambda message: None)
            self.assertEqual(list((Path(root) / "models").iterdir()), [])
