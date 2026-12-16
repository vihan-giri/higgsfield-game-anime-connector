"""App UI/server tests (worker D). Stdlib unittest, no network beyond
importing app/server.py validation functions."""
import pathlib
import sys
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "app"))
import server  # noqa: E402


class TestDryRun(unittest.TestCase):
    def test_valid_game_request(self):
        r = server.validate_dry_run({
            "scope": "game", "model_id": "seedance-2.5",
            "prompt": "game cutscene, hero enters harbor",
            "settings": {"duration": 10}, "media_counts": {"start": 1}})
        self.assertTrue(r["ok"], r)
        self.assertTrue(r["dry_run"])
        self.assertFalse(r["would_submit"])

    def test_scope_lock(self):
        r = server.validate_dry_run({
            "scope": "essay", "model_id": "soul-2", "prompt": "x"})
        self.assertFalse(r["ok"])

    def test_unknown_model_and_setting(self):
        r = server.validate_dry_run({
            "scope": "anime", "model_id": "made-up-model", "prompt": "x"})
        self.assertFalse(r["ok"])
        r = server.validate_dry_run({
            "scope": "anime", "model_id": "soul-2", "prompt": "x",
            "settings": {"aspectRatio": "7:3"}})
        self.assertFalse(r["ok"])

    def test_ltx_start_frame_blocked(self):
        r = server.validate_dry_run({
            "scope": "anime", "model_id": "ltx-2.5-fast", "prompt": "x",
            "media_counts": {"start": 1}})
        self.assertFalse(r["ok"])
        self.assertIn("LTX", " ".join(r["errors"]))

    def test_media_cap(self):
        r = server.validate_dry_run({
            "scope": "game", "model_id": "kling-3-std", "prompt": "x",
            "media_counts": {"start": 5}})
        self.assertFalse(r["ok"])


class TestKeyMetadata(unittest.TestCase):
    def test_metadata_only_ok(self):
        ok, errors, rec = server.validate_key_metadata({
            "provider": "higgsfield", "label": "main",
            "env_ref": "HIGGSFIELD_API_KEY", "purpose": "higgsfield"})
        self.assertTrue(ok, errors)
        self.assertFalse(rec["verified"])

    def test_secret_field_rejected(self):
        ok, errors, _ = server.validate_key_metadata({
            "provider": "x", "label": "y", "api_key": "placeholder"})
        self.assertFalse(ok)
        self.assertTrue(errors)


class TestUiFiles(unittest.TestCase):
    def test_files_exist_and_no_secret_storage(self):
        for name in ("index.html", "app.js", "style.css", "server.py"):
            self.assertTrue((ROOT / "app" / name).exists(), name)
        js = (ROOT / "app" / "app.js").read_text()
        self.assertNotIn("localStorage", js)
        self.assertNotIn("sessionStorage", js)
        html = (ROOT / "app" / "index.html").read_text()
        self.assertIn("game", html.lower())
        self.assertIn("Never paste a real API key", html)


if __name__ == "__main__":
    unittest.main()
