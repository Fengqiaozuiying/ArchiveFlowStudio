import json
from pathlib import Path
import unittest

from src.models.settings import GlobalSettings
from src.web_server.server import WebMonitorServer


class WebServerSecurityTests(unittest.TestCase):

    def test_web_server_is_disabled_and_local_only_by_default(self):
        settings = GlobalSettings.from_dict({})

        self.assertFalse(settings.web_server_enabled)
        self.assertEqual(settings.web_server_host, "127.0.0.1")
        self.assertEqual(WebMonitorServer()._host, "127.0.0.1")

    def test_packaged_settings_do_not_enable_lan_exposure(self):
        settings_path = (Path(__file__).resolve().parents[1] / "src" /
                         "resources" / "configs" / "settings.json")
        settings = json.loads(settings_path.read_text(encoding="utf-8"))

        self.assertFalse(settings["web_server_enabled"])
        self.assertEqual(settings["web_server_host"], "127.0.0.1")

    def test_api_does_not_allow_cross_origin_browser_reads(self):
        server = WebMonitorServer()

        response = server._app.test_client().get(
            "/api/status", headers={"Origin": "https://untrusted.example"})

        self.assertNotIn("Access-Control-Allow-Origin", response.headers)


if __name__ == "__main__":
    unittest.main()
