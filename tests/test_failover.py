import os
import unittest
from unittest.mock import patch
import requests
import text_failover as router
import webhook_xeno as bot


def failure(code, delay=None):
    response = requests.Response()
    response.status_code = code
    if delay:
        response.headers["Retry-After"] = delay
    return requests.HTTPError(response=response)


class FailoverTest(unittest.TestCase):
    def setUp(self):
        self._start(patch.dict(os.environ, {
            "XENO_AI_PROVIDER": "gemini", "XENO_AI_API_KEY": "primary",
            "XENO_FALLBACK_ENABLED": "true", "XENO_GROQ_API_KEY": "secondary",
            "XENO_GROQ_MODEL": "backup", "XENO_OPENAI_BASE_URL": "http://localhost",
        }))
        self._start(patch.object(router, "_resume_at", 0))
        self.sleep = self._start(patch.object(router.time, "sleep"))
        self.primary = self._start(patch.object(bot, "_call_gemini", return_value="A"))
        self.secondary = self._start(patch.object(bot, "_call_openai_compat", return_value="B"))
        self.messages = [{"role": "user", "content": "test"}]

    def _start(self, item):
        self.addCleanup(item.stop)
        return item.start()

    def ask(self, **kw):
        return bot.generate_ai_reply(self.messages, **kw)

    def test_success_and_retry(self):
        self.assertEqual(self.ask(), "A")
        self.primary.side_effect = [failure(503), "OK"]
        self.assertEqual(self.ask(), "OK")
        self.sleep.assert_called_once_with(1)
        self.secondary.assert_not_called()

    def test_503_then_failback(self):
        self.primary.side_effect = [failure(503), failure(503), "recovered"]
        self.assertEqual(self.ask(), "B")
        self.secondary.assert_called_once_with(self.messages, "backup", endpoint=router.GROQ_URL,
                                               api_key="secondary", timeout=20)
        self.assertEqual(self.ask(), "recovered")

    def test_quota_cooldown(self):
        self.primary.side_effect = [failure(429, "120"), "OK"]
        with patch.object(router.time, "monotonic", return_value=100) as clock:
            self.assertEqual(self.ask(), "B")
            self.assertEqual(self.ask(), "B")
            self.primary.assert_called_once()
            clock.return_value = 221
            self.assertEqual(self.ask(), "OK")
        self.sleep.assert_not_called()

    def test_long_backoff(self):
        self.primary.side_effect = failure(503, "300")
        self.assertEqual(self.ask(), "B")
        self.sleep.assert_not_called()

    def test_timeout_and_backup_failure(self):
        self.primary.side_effect = requests.Timeout()
        self.secondary.side_effect = failure(503)
        with self.assertRaises(requests.HTTPError):
            self.ask()
        self.primary.assert_called_once()
        self.secondary.assert_called_once()

    def test_no_budget(self):
        def slow(*args, **kwargs):
            clock.return_value = 50
            raise requests.Timeout()
        self.primary.side_effect = slow
        with patch.object(router.time, "monotonic", return_value=0) as clock:
            with self.assertRaises(requests.Timeout):
                self.ask()
        self.secondary.assert_not_called()

    def test_no_opt_in_or_bad_configuration(self):
        self.primary.side_effect = failure(503)
        for name, value in [("XENO_FALLBACK_ENABLED","false"), ("XENO_GROQ_API_KEY",""),
                            ("XENO_GROQ_MODEL",""), ("XENO_GROQ_API_KEY","primary")]:
            with patch.dict(os.environ, {name:value}), self.assertRaises(requests.HTTPError):
                self.ask()
        self.secondary.assert_not_called()

    def test_no_other_status_or_media(self):
        for code in [400,401,403,404,500]:
            self.primary.side_effect = failure(code)
            with self.assertRaises(requests.HTTPError):
                self.ask()
        self.primary.side_effect = failure(503)
        for media in ("images","audio","video"):
            with self.assertRaises(requests.HTTPError):
                self.ask(**{media: ["media"]})
        self.secondary.assert_not_called()
