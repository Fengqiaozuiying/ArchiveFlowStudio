import unittest

from src.models.settings import GlobalSettings
from src.web_server.server import WebMonitorServer


class WebServerSecurityTests(unittest.TestCase):

    def test_defaults_do_not_enable_lan_exposure(self):
        settings = GlobalSettings.from_dict({})

        self.assertFalse(settings.web_server_enabled)
        self.assertEqual(settings.web_server_host, "127.0.0.1")
        self.assertEqual(WebMonitorServer()._host, "127.0.0.1")

    def test_api_does_not_allow_cross_origin_browser_reads(self):
        server = WebMonitorServer()

        response = server._app.test_client().get(
            "/api/status", headers={"Origin": "https://untrusted.example"})

        self.assertNotIn("Access-Control-Allow-Origin", response.headers)


if __name__ == "__main__":
    unittest.main()
