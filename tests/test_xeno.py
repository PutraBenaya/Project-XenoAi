import json
import os
import sys
import tempfile
import unittest
from unittest.mock import MagicMock, patch

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import webhook_xeno as xeno


class XenoTestCase(unittest.TestCase):
    """Unit tests for XenoAi Flask backend, memory, PC commands, and PWA auth guard."""

    def setUp(self):
        self.tmp_dir = tempfile.TemporaryDirectory()
        self.orig_memory_file = xeno.MEMORY_FILE
        self.orig_web_token = xeno.WEB_TOKEN

        xeno.MEMORY_FILE = os.path.join(self.tmp_dir.name, "XenoMemory.json")
        xeno.WEB_TOKEN = "secret-test-token"
        with xeno.memory_lock:
            xeno.user_memory.clear()
        with xeno.history_lock:
            xeno.conversation_history.clear()

        self.client = xeno.app.test_client()

    def tearDown(self):
        xeno.MEMORY_FILE = self.orig_memory_file
        xeno.WEB_TOKEN = self.orig_web_token
        with xeno.memory_lock:
            xeno.user_memory.clear()
        with xeno.history_lock:
            xeno.conversation_history.clear()
        self.tmp_dir.cleanup()

    # ------------------------------------------
    # PWA & Remote Auth Guard
    # ------------------------------------------

    def test_remote_can_load_pwa_shell_without_token(self):
        for path in ("/", "/manifest.webmanifest", "/icon.svg", "/service-worker.js"):
            with self.client.get(path, environ_base={"REMOTE_ADDR": "192.168.1.50"}) as res:
                self.assertEqual(res.status_code, 200, f"Expected 200 for {path}")

    def test_remote_api_requires_valid_token(self):
        res_no_token = self.client.post(
            "/message",
            json={"from": xeno.WEB_SENDER_ID, "text": "halo"},
            environ_base={"REMOTE_ADDR": "192.168.1.50"},
        )
        self.assertEqual(res_no_token.status_code, 401)

        res_bad_token = self.client.post(
            "/message",
            json={"from": xeno.WEB_SENDER_ID, "text": "halo"},
            headers={"X-Xeno-Token": "wrong-token"},
            environ_base={"REMOTE_ADDR": "192.168.1.50"},
        )
        self.assertEqual(res_bad_token.status_code, 401)

        res_tts_no_token = self.client.post(
            "/tts",
            json={"text": "tes"},
            environ_base={"REMOTE_ADDR": "192.168.1.50"},
        )
        self.assertEqual(res_tts_no_token.status_code, 401)

    def test_remote_api_allows_valid_token_and_localhost_allows_no_token(self):
        res_remote = self.client.post(
            "/message",
            json={"from": xeno.WEB_SENDER_ID, "text": "   "},
            headers={"X-Xeno-Token": "secret-test-token"},
            environ_base={"REMOTE_ADDR": "192.168.1.50"},
        )
        self.assertEqual(res_remote.status_code, 200)
        self.assertEqual(res_remote.get_json()["reply"], "Eh, pesannya kosong.")

        res_local = self.client.post(
            "/message",
            json={"from": xeno.WEB_SENDER_ID, "text": "   "},
            environ_base={"REMOTE_ADDR": "127.0.0.1"},
        )
        self.assertEqual(res_local.status_code, 200)

    # ------------------------------------------
    # Input Validation
    # ------------------------------------------

    def test_message_input_validation(self):
        res_missing_from = self.client.post(
            "/message",
            json={"text": "halo"},
            environ_base={"REMOTE_ADDR": "127.0.0.1"},
        )
        self.assertEqual(res_missing_from.status_code, 400)

        res_bad_text = self.client.post(
            "/message",
            json={"from": "web-local", "text": 12345},
            environ_base={"REMOTE_ADDR": "127.0.0.1"},
        )
        self.assertEqual(res_bad_text.status_code, 400)

    # ------------------------------------------
    # PC Command Handler
    # ------------------------------------------

    def test_pc_command_owner_allowed_apps_only(self):
        with patch.object(xeno.os, "startfile", create=True) as mock_startfile, \
             patch.object(xeno.subprocess, "Popen") as mock_popen, \
             patch.object(xeno.shutil, "which", return_value="C:\\VSCode\\code.cmd"):

            res_notepad = self.client.post(
                "/message",
                json={"from": xeno.WEB_SENDER_ID, "text": "Xeno, buka Notepad"},
                environ_base={"REMOTE_ADDR": "127.0.0.1"},
            )
            self.assertEqual(res_notepad.status_code, 200)
            self.assertEqual(res_notepad.get_json()["reply"], "Oke, gue buka Notepad.")
            mock_startfile.assert_called_once_with("notepad.exe")

            res_vscode = xeno.handle_pc_command(xeno.OWNER_NUMBER, "tolong buka vs code dong")
            self.assertEqual(res_vscode, "Oke, gue buka Visual Studio Code.")
            mock_popen.assert_called_once_with(["C:\\VSCode\\code.cmd"], close_fds=True)

            # Disallowed shell / app should not trigger
            self.assertIsNone(xeno.handle_pc_command(xeno.OWNER_NUMBER, "Xeno, buka cmd"))
            self.assertIsNone(xeno.handle_pc_command(xeno.OWNER_NUMBER, "Xeno, buka powershell"))

            # Guest must never run PC apps
            self.assertIsNone(xeno.handle_pc_command("628111111@s.whatsapp.net", "Xeno, buka Notepad"))

    # ------------------------------------------
    # Memory Commands & Persistence
    # ------------------------------------------

    def test_memory_commands_and_persistence(self):
        uid = xeno.OWNER_NUMBER

        self.assertEqual(
            xeno.handle_memory_command(uid, "xeno ingat nama gua Budi"),
            "Oke, gue ingat. Nama lu Budi.",
        )
        self.assertEqual(
            xeno.handle_memory_command(uid, "xeno ingat gua kerja di PT Maju"),
            "Oke, gue ingat. Lu kerja di PT Maju.",
        )
        self.assertEqual(
            xeno.handle_memory_command(uid, "xeno ingat gua kuliah di Universitas Terbuka"),
            "Oke, gue ingat. Lu kuliah di Universitas Terbuka.",
        )
        self.assertEqual(
            xeno.handle_memory_command(uid, "xeno ingat gua ambil jurusan Ilmu Komunikasi"),
            "Oke, gue ingat. Jurusan lu Ilmu Komunikasi.",
        )
        self.assertEqual(
            xeno.handle_memory_command(uid, "xeno ingat suka kopi hitam"),
            "Oke, gue ingat.",
        )

        # Verify persisted atomically to disk
        with open(xeno.MEMORY_FILE, "r", encoding="utf-8") as f:
            saved = json.load(f)
        self.assertEqual(saved[uid]["name"], "Budi")
        self.assertEqual(saved[uid]["work"]["company"], "PT Maju")
        self.assertEqual(saved[uid]["education"]["campus"], "Universitas Terbuka")
        self.assertEqual(saved[uid]["education"]["major"], "Ilmu Komunikasi")
        self.assertEqual(saved[uid]["notes"], ["suka kopi hitam"])

        recalled = xeno.handle_memory_command(uid, "xeno apa yang lu ingat")
        self.assertIn("Nama lu: Budi", recalled)
        self.assertIn("Kerja di: PT Maju", recalled)
        self.assertIn("Kuliah di: Universitas Terbuka", recalled)
        self.assertIn("Jurusan: Ilmu Komunikasi", recalled)
        self.assertIn("- suka kopi hitam", recalled)

        # Selective forget & cleanup
        self.assertEqual(
            xeno.handle_memory_command(uid, "xeno lupa jurusan"),
            "Oke, memory jurusan lu gue hapus.",
        )
        self.assertNotIn("major", xeno.user_memory[uid]["education"])

        self.assertEqual(
            xeno.handle_memory_command(uid, "xeno lupa kampus"),
            "Oke, memory kampus lu gue hapus.",
        )
        self.assertNotIn("education", xeno.user_memory[uid])

        self.assertEqual(
            xeno.handle_memory_command(uid, "xeno lupa semua"),
            "Oke, semua memory tentang lu gue hapus.",
        )
        self.assertEqual(xeno.user_memory[uid], {})

    def test_auto_update_memory(self):
        uid = "guest-1@lid"
        xeno.update_memory(uid, "nama gue Andi, dan gua kerja")
        self.assertEqual(xeno.user_memory[uid]["name"], "Andi")

        xeno.update_memory(uid, "gua kerja di Studio A")
        self.assertEqual(xeno.user_memory[uid]["work"]["company"], "Studio A")

    # ------------------------------------------
    # Context, Mood, Emoji, and End-to-End Message Flow
    # ------------------------------------------

    def test_context_mood_and_remove_emoji(self):
        self.assertEqual(xeno.detect_context("bantuin debug python flask"), "TECHNICAL")
        self.assertEqual(xeno.detect_context("jam berapa sekarang?"), "QUESTION")
        mood = xeno.detect_mood("pusing banget tapi akhirnya berhasil juga")
        self.assertIn(mood["primary"], ("CONFUSED", "EXCITED"))
        self.assertIsNotNone(mood["secondary"])
        self.assertEqual(xeno.remove_emoji("Halo bro 😀🔥"), "Halo bro")

    def test_message_flow_with_mocked_ollama_and_search(self):
        mock_resp = MagicMock()
        mock_resp.json.return_value = {"message": {"content": "Siap bro 😎"}}
        mock_resp.raise_for_status.return_value = None

        with patch.object(xeno, "search_web", return_value="Judul: Cuaca\nIsi: Cerah\nSumber: https://example.com") as mock_search, \
             patch.object(xeno.requests, "post", return_value=mock_resp) as mock_post:
            res = self.client.post(
                "/message",
                json={"from": xeno.WEB_SENDER_ID, "text": "cari cuaca jakarta"},
                environ_base={"REMOTE_ADDR": "127.0.0.1"},
            )
            self.assertEqual(res.status_code, 200)
            self.assertEqual(res.get_json()["reply"], "Siap bro")
            mock_search.assert_called_once_with("cuaca jakarta")
            mock_post.assert_called_once()
            sent_messages = mock_post.call_args.kwargs["json"]["messages"]
            self.assertTrue(any("HASIL PENCARIAN WEB" in m["content"] for m in sent_messages))

    # ------------------------------------------
    # Multi-Provider AI Routing
    # ------------------------------------------

    def test_gemini_provider_formats_payload_and_header_key(self):
        mock_resp = MagicMock()
        mock_resp.json.return_value = {
            "candidates": [{"content": {"parts": [{"text": "Halo dari Gemini!"}]}}]
        }
        mock_resp.raise_for_status.return_value = None

        env = {
            "XENO_AI_PROVIDER": "gemini",
            "XENO_AI_API_KEY": "dummy-gemini-key",
            "XENO_AI_MODEL": "gemini-3.5-flash-lite",
        }
        with patch.dict(os.environ, env, clear=False), \
             patch.object(xeno.requests, "post", return_value=mock_resp) as mock_post:
            reply = xeno.generate_ai_reply([
                {"role": "system", "content": "Kamu Xeno."},
                {"role": "user", "content": "Halo"},
                {"role": "assistant", "content": "Hai"},
                {"role": "user", "content": "Apa kabar?"},
            ])
            self.assertEqual(reply, "Halo dari Gemini!")
            call_url = mock_post.call_args.args[0]
            self.assertIn("gemini-3.5-flash-lite:generateContent", call_url)
            self.assertNotIn("dummy-gemini-key", call_url)
            self.assertEqual(mock_post.call_args.kwargs["headers"]["x-goog-api-key"], "dummy-gemini-key")
            payload = mock_post.call_args.kwargs["json"]
            self.assertEqual(payload["systemInstruction"]["parts"][0]["text"], "Kamu Xeno.")
            self.assertEqual([c["role"] for c in payload["contents"]], ["user", "model", "user"])

    def test_openai_compat_provider_and_missing_key_error(self):
        mock_resp = MagicMock()
        mock_resp.json.return_value = {
            "choices": [{"message": {"content": "Halo dari Groq!"}}]
        }
        mock_resp.raise_for_status.return_value = None

        env = {
            "XENO_AI_PROVIDER": "openai_compat",
            "XENO_AI_API_KEY": "dummy-groq-key",
            "XENO_OPENAI_BASE_URL": "https://api.groq.com/openai/v1",
            "XENO_AI_MODEL": "llama-3.3-70b-versatile",
        }
        with patch.dict(os.environ, env, clear=False), \
             patch.object(xeno.requests, "post", return_value=mock_resp) as mock_post:
            reply = xeno.generate_ai_reply([{"role": "user", "content": "Tes"}])
            self.assertEqual(reply, "Halo dari Groq!")
            self.assertEqual(
                mock_post.call_args.args[0],
                "https://api.groq.com/openai/v1/chat/completions",
            )
            self.assertEqual(
                mock_post.call_args.kwargs["headers"]["Authorization"],
                "Bearer dummy-groq-key",
            )

        with patch.dict(os.environ, {"XENO_AI_PROVIDER": "gemini", "XENO_AI_API_KEY": "", "GEMINI_API_KEY": ""}, clear=False):
            with self.assertRaises(ValueError):
                xeno.generate_ai_reply([{"role": "user", "content": "Tes"}])

    def test_search_web_falls_back_to_requests_without_tavily_sdk(self):
        mock_resp = MagicMock()
        mock_resp.json.return_value = {
            "results": [{"title": "Berita", "content": "Ringkas", "url": "https://example.com"}]
        }
        mock_resp.raise_for_status.return_value = None

        with patch.dict(os.environ, {"TAVILY_API_KEY": "dummy-tavily-key"}, clear=False), \
             patch.object(xeno, "TavilyClient", None), \
             patch.object(xeno.requests, "post", return_value=mock_resp) as mock_post:
            result = xeno.search_web("berita hari ini")
            self.assertIn("Judul: Berita", result)
            self.assertIn("Sumber: https://example.com", result)
            self.assertEqual(mock_post.call_args.args[0], "https://api.tavily.com/search")


if __name__ == "__main__":
    unittest.main()
