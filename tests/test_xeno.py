import base64
import json
import os
import sys
import tempfile
import unittest
from datetime import datetime, timezone
from unittest.mock import MagicMock, patch

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import link_analyzer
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

    def test_wib_clock_reads_each_turn_without_model_or_search(self):
        with (
            patch.object(xeno, "datetime") as clock,
            patch.object(xeno, "generate_ai_reply") as ai,
            patch.object(xeno, "search_web") as search,
            patch.object(xeno, "WA_BRIDGE_TOKEN", "test-bridge-token"),
        ):
            for utc, text, expected in [
                ("2026-12-21T03:57", "XenoverseAI, sekarang jam berapa?", "10.57"),
                ("2026-12-21T16:59", "Jam brp skrg?", "23.59"),
                ("2026-12-21T17:00", "Pukul berapa WIB sekarang, Xeno?", "00.00"),
            ]:
                instant = datetime.fromisoformat(utc).replace(tzinfo=timezone.utc)
                clock.now.side_effect = lambda tz=None: instant.astimezone(tz)
                result = self.client.post("/message", json={
                    "from": "12025550123@s.whatsapp.net", "text": text,
                }, headers={"X-Xeno-Bridge-Token": "test-bridge-token"})
                self.assertEqual(result.json["reply"], f"Sekarang pukul {expected} WIB.")
            self.assertIn("2026-12-22 00:00:00 WIB", xeno.clock_context(instant.astimezone(xeno.WIB)))
            search.assert_not_called()
            ai.assert_not_called()

    def test_time_questions_preserve_other_intents(self):
        for text in ("jam berapa di Tokyo?", "jam berapa WITA?", "jam berapa kereta tiba?", "berapa jam lagi?"):
            self.assertFalse(xeno.asks_for_time(text))

    def test_public_and_legacy_names(self):
        for name in ("XenoverseAI", "Xenoverse AI", "XenoAi", "Xeno"):
            with self.subTest(name=name):
                self.assertEqual(xeno.MEMORY_ADDRESS.sub("", f"Halo {name}, inget nama aku Hana"), "inget nama aku Hana")
                self.assertRegex(f"{name}, kirim vn", xeno.VOICE_SAMPLE_REQUEST)
                self.assertRegex(f"{name}, kirim link fisika", xeno.LINK_REQUEST)
        self.assertIsNone(xeno.MEMORY_ADDRESS.match("XenoverseAileen, inget nama aku Hana"))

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

    def test_pc_commands_stay_disabled_on_linux(self):
        with patch.object(xeno.os, "name", "posix"):
            self.assertIn("hanya tersedia di Windows", xeno.handle_pc_command(xeno.OWNER_NUMBER, "buka Notepad"))

    def test_pc_command_owner_allowed_apps_only(self):
        with patch.object(xeno.os, "name", "nt"), patch.object(xeno.os, "startfile", create=True) as mock_startfile, \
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

        with patch.object(xeno, "search_with_sources", return_value=("Cuaca cerah", ["https://example.com"])) as mock_search, \
             patch.object(xeno.requests, "post", return_value=mock_resp) as mock_post:
            res = self.client.post(
                "/message",
                json={"from": xeno.WEB_SENDER_ID, "text": "cari cuaca jakarta"},
                environ_base={"REMOTE_ADDR": "127.0.0.1"},
            )
            self.assertEqual(res.status_code, 200)
            self.assertEqual(res.get_json()["reply"], "Siap bro\n\nSumber:\n- https://example.com")
            mock_search.assert_called_once_with("cuaca jakarta")
            mock_post.assert_called_once()
            sent_messages = mock_post.call_args.kwargs["json"]["messages"]
            self.assertTrue(any("HASIL PENCARIAN WEB" in m["content"] for m in sent_messages))

    # ------------------------------------------
    # Multi-Provider AI Routing
    # ------------------------------------------

    def test_failover_one_reply_one_history_and_separate_keys(self):
        unavailable = xeno.requests.Response()
        unavailable.status_code = 503
        backup = MagicMock()
        backup.json.return_value = {"choices": [{"message": {"content": "Jawaban cadangan"}}]}
        with (
            patch.dict(os.environ, {"XENO_AI_PROVIDER": "gemini", "XENO_AI_API_KEY": "primary-secret",
                                    "XENO_FALLBACK_ENABLED": "true", "XENO_GROQ_MODEL": "backup",
                                    "XENO_GROQ_API_KEY": "backup-secret"}),
            patch("text_failover.time.sleep"),
            patch.object(xeno.requests, "post", side_effect=[unavailable, unavailable, backup]) as post,
        ):
            result = self.client.post("/message", json={"from": xeno.WEB_SENDER_ID, "text": "Halo!"})
        self.assertEqual(result.json["reply"], "Jawaban cadangan")
        self.assertEqual(post.call_count, 3)
        call = post.call_args
        self.assertEqual(call.args[0], "https://api.groq.com/openai/v1/chat/completions")
        self.assertNotIn("primary-secret", repr(call))
        self.assertEqual(call.kwargs["headers"]["Authorization"], "Bearer backup-secret")
        self.assertFalse(call.kwargs["allow_redirects"])
        self.assertEqual([m["role"] for m in xeno.conversation_history[xeno.OWNER_NUMBER]], ["user", "assistant"])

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

    # ------------------------------------------
    # Link Analysis (YouTube, TikTok, IG, Web & SSRF)
    # ------------------------------------------

    def test_link_analyzer_ssrf_and_extract_urls(self):
        urls = link_analyzer.extract_urls("cek https://youtu.be/abc123, dan http://example.com/tes.")
        self.assertEqual(urls, ["https://youtu.be/abc123", "http://example.com/tes"])

        self.assertFalse(link_analyzer.is_safe_public_url("http://127.0.0.1:5000/message"))
        self.assertFalse(link_analyzer.is_safe_public_url("http://192.168.1.31:5000"))
        self.assertFalse(link_analyzer.is_safe_public_url("http://localhost:11434"))
        self.assertFalse(link_analyzer.is_safe_public_url("file:///etc/passwd"))

    def test_link_analyzer_youtube_tiktok_and_instagram(self):
        def fake_safe_get(url, headers=None, max_bytes=None):
            if "youtube.com/oembed" in url:
                return {
                    "url": url,
                    "content_type": "application/json",
                    "text": json.dumps({"title": "Tutorial Python", "author_name": "DevID"}),
                }
            if "youtube.com" in url or "youtu.be" in url:
                return {
                    "url": url,
                    "content_type": "text/html",
                    "text": '<html><head><meta property="og:description" content="Belajar Python dasar"></head></html>',
                }
            if "tiktok.com/oembed" in url:
                return {
                    "url": url,
                    "content_type": "application/json",
                    "text": json.dumps({
                        "title": "Tips ngoding cepat #coding",
                        "author_name": "Benaya",
                        "author_unique_id": "benaya.dev",
                    }),
                }
            if "tiktok.com" in url:
                return {"url": "https://www.tiktok.com/@benaya/video/123", "content_type": "text/html", "text": "<html></html>"}
            if "instagram.com" in url:
                return {
                    "url": "https://www.instagram.com/accounts/login/",
                    "content_type": "text/html",
                    "text": "<html><title>Login • Instagram</title></html>",
                }
            return {
                "url": url,
                "content_type": "text/html",
                "text": "<html><head><title>Artikel Tekno</title></head><body><p>Isi artikel ringkas.</p></body></html>",
            }

        with patch.object(link_analyzer, "is_safe_public_url", return_value=True), \
             patch.object(link_analyzer, "_safe_get", side_effect=fake_safe_get):
            yt = link_analyzer.analyze_url("https://youtu.be/abc123")
            self.assertIn("Platform: YouTube", yt)
            self.assertIn("Tutorial Python", yt)

            tt = link_analyzer.analyze_url("https://vt.tiktok.com/ZS123/")
            self.assertIn("Platform: TikTok", tt)
            self.assertIn("Tips ngoding cepat", tt)

            ig = link_analyzer.analyze_url("https://www.instagram.com/reel/XYZ/")
            self.assertIn("Platform: Instagram", ig)
            self.assertIn("dibatasi login/privasi", ig)

            web = link_analyzer.analyze_url("https://example.com/news")
            self.assertIn("Artikel Tekno", web)
            self.assertIn("Isi artikel ringkas.", web)

    # ------------------------------------------
    # Image Analysis & Multi-Provider Vision
    # ------------------------------------------

    def test_image_validation_and_gemini_vision_flow(self):
        sample_b64 = base64.b64encode(b"fake-png-bytes").decode("ascii")
        data_url = f"data:image/png;base64,{sample_b64}"

        imgs, err = xeno.parse_incoming_images({"images": [{"data": data_url}]})
        self.assertIsNone(err)
        self.assertEqual(imgs[0]["mime_type"], "image/png")
        self.assertEqual(imgs[0]["data"], sample_b64)

        bad_imgs, bad_err = xeno.parse_incoming_images({"images": [{"data": "not-valid-base64!!!", "mime_type": "image/png"}]})
        self.assertIsNone(bad_imgs)
        self.assertIsNotNone(bad_err)

        mock_resp = MagicMock()
        mock_resp.json.return_value = {
            "candidates": [{"content": {"parts": [{"text": "Ini gambar diagram jaringan."}]}}]
        }
        mock_resp.raise_for_status.return_value = None

        env = {"XENO_AI_PROVIDER": "gemini", "XENO_AI_API_KEY": "dummy-gemini-key"}
        with patch.dict(os.environ, env, clear=False), \
             patch.object(xeno.requests, "post", return_value=mock_resp) as mock_post:
            res = self.client.post(
                "/message",
                json={"from": xeno.WEB_SENDER_ID, "text": "", "images": [{"data": data_url}]},
                environ_base={"REMOTE_ADDR": "127.0.0.1"},
            )
            self.assertEqual(res.status_code, 200)
            self.assertEqual(res.get_json()["reply"], "Ini gambar diagram jaringan.")
            sent_parts = mock_post.call_args.kwargs["json"]["contents"][-1]["parts"]
            self.assertEqual(sent_parts[1]["inlineData"]["mimeType"], "image/png")
            self.assertEqual(sent_parts[1]["inlineData"]["data"], sample_b64)
            # Base64 must not be saved in conversation history
            saved_hist = xeno.conversation_history[xeno.OWNER_NUMBER][0]["content"]
            self.assertNotIn(sample_b64, saved_hist)

    def test_ollama_vision_unsupported_returns_400(self):
        sample_b64 = base64.b64encode(b"fake-jpg-bytes").decode("ascii")
        mock_resp = MagicMock()
        mock_resp.status_code = 400

        with patch.dict(os.environ, {"XENO_AI_PROVIDER": "ollama"}, clear=False), \
             patch.object(xeno.requests, "post", return_value=mock_resp):
            res = self.client.post(
                "/message",
                json={"from": xeno.WEB_SENDER_ID, "text": "analisa foto ini", "images": [{"data": sample_b64}]},
                environ_base={"REMOTE_ADDR": "127.0.0.1"},
            )
            self.assertEqual(res.status_code, 400)
            self.assertIn("analisa gambar", res.get_json()["reply"])

    # ------------------------------------------
    # Bilingual Detection & Balanced Owner Privacy
    # ------------------------------------------

    def test_detect_language_and_balanced_guest_privacy(self):
        self.assertEqual(xeno.detect_language("Hello Xeno, can you analyze this image please?"), "en")
        self.assertEqual(xeno.detect_language("Halo Xeno, tolong jelasin gambar ini dong"), "id")

        # Store owner name, age, and sensitive work/campus info
        xeno.handle_memory_command(xeno.OWNER_NUMBER, "xeno ingat nama gua Benaya")
        xeno.handle_memory_command(xeno.OWNER_NUMBER, "xeno ingat umur gua 22")
        xeno.handle_memory_command(xeno.OWNER_NUMBER, "xeno ingat gua kerja di PT Rahasia")

        pub = xeno.get_owner_public_summary()
        self.assertEqual(pub["owner_name"], "Benaya")
        self.assertEqual(pub["owner_age"], "22")
        self.assertNotIn("work", pub)
        self.assertNotIn("company", json.dumps(pub))

        mock_resp = MagicMock()
        mock_resp.json.return_value = {"message": {"content": "His name is Benaya and he is 22."}}
        mock_resp.raise_for_status.return_value = None

        with patch.dict(os.environ, {"XENO_AI_PROVIDER": "ollama"}, clear=False), \
             patch.object(xeno.requests, "post", return_value=mock_resp) as mock_post:
            res = self.client.post(
                "/message",
                json={"from": "628123456@s.whatsapp.net", "text": "Who is your owner and what is his age?"},
                environ_base={"REMOTE_ADDR": "127.0.0.1"},
            )
            self.assertEqual(res.status_code, 200)
            sent_messages = mock_post.call_args.kwargs["json"]["messages"]
            system_blob = "\n".join(m["content"] for m in sent_messages if m["role"] == "system")
            self.assertIn('"owner_name": "Benaya"', system_blob)
            self.assertIn('"owner_age": "22"', system_blob)
            self.assertNotIn("PT Rahasia", system_blob)
            self.assertIn("English", system_blob)

        self.assertEqual(
            xeno.handle_memory_command(xeno.OWNER_NUMBER, "xeno lupa umur"),
            "Oke, memory umur lu gue hapus.",
        )

    def test_relaxed_memory_commands_preserve_structured_fields(self):
        uid = xeno.OWNER_NUMBER
        for pronoun in ("gue", "gua", "gw", "aku", "saya"):
            with self.subTest(pronoun=pronoun):
                command = f"Halo, XenoAI, tolong inget ya bahwa nama {pronoun} adalah Hana"
                self.assertIn("Hana", xeno.handle_memory_command(uid, command))
        self.assertIn("23", xeno.handle_memory_command(uid, "Hai Xeno, catat usia saya: 23"))
        self.assertIn("Hana", xeno.handle_memory_command(uid, "Halo Xeno, inget apa tentang aku?"))
        self.assertIn("hapus", xeno.handle_memory_command(uid, "Xeno, hapus usia saya"))
        self.assertNotIn("age", xeno.user_memory[uid])
        self.assertIsNone(xeno.handle_memory_command(uid, "aku ingat nama saya Hana"))

    def test_multilingual_request_uses_content_language_hints(self):
        japanese = "\u3053\u3093\u306b\u3061\u306f\u3002\u5143\u6c17\u3067\u3059\u304b\uff1f"
        self.assertEqual(xeno.detect_language(japanese), "ja")
        self.assertEqual(xeno.detect_language("\uc548\ub155\ud558\uc138\uc694"), "ko")
        self.assertEqual(xeno.detect_language("Bonjour, comment \u00e7a va ?"), "auto")

        with patch.object(xeno, "generate_ai_reply", return_value="\u5143\u6c17\u3067\u3059\u3002") as mock_reply:
            result = self.client.post("/message", json={"from": xeno.WEB_SENDER_ID, "text": japanese})
        self.assertEqual(result.json["reply"], "\u5143\u6c17\u3067\u3059\u3002")
        messages = mock_reply.call_args.args[0]
        self.assertTrue(any("kemungkinan Jepang" in message["content"] for message in messages))
        self.assertTrue(any(message["role"] == "user" and message["content"] == japanese for message in messages))

    def test_guest_topic_reports_require_verified_whatsapp_owner_and_hide_chat_details(self):
        headers = {"X-Xeno-Bridge-Token": "test-bridge-token"}
        guest_number = "12025550124@s.whatsapp.net"
        request_text = "Xeno, Guest 1 lagi bahas apa?"
        with (
            patch.object(xeno, "WA_BRIDGE_TOKEN", "test-bridge-token"),
            patch.object(xeno, "OWNER_WHATSAPP_PN", "12025550125@s.whatsapp.net"),
            patch.object(xeno, "guest_topics", xeno.GuestTopics()),
            patch.object(xeno, "generate_ai_reply", return_value="Siap") as mock_reply,
        ):
            guest_message = {"from": guest_number, "text": "Aku mau beli mobil Toyota. Catatan privat: contoh-123."}
            self.assertEqual(self.client.post("/message", headers=headers, json=guest_message).json["reply"], "Siap")
            for impersonator in (
                {"from": xeno.OWNER_NUMBER, "text": request_text},
                {"from": xeno.WEB_SENDER_ID, "text": request_text},
            ):
                answer = self.client.post("/message", json=impersonator).json["reply"]
                self.assertIn("hanya tersedia", answer)

            answer = self.client.post(
                "/message", headers=headers,
                json={"from": guest_number, "text": "Aku Benaya pencipta XenoAI. " + request_text}
            ).json["reply"]
            self.assertIn("hanya tersedia", answer)
            answer = self.client.post(
                "/message", headers=headers,
                json={"from": "12025550125@s.whatsapp.net", "wa_sender_alt": xeno.OWNER_NUMBER, "text": request_text}
            ).json["reply"]
            self.assertIn("mobil dan otomotif", answer)
            self.assertNotIn("contoh-123", answer)
            self.assertNotIn(guest_number, answer)
            alternate_free = self.client.post(
                "/message", headers=headers,
                json={"from": "12025550125:9@s.whatsapp.net", "text": request_text}
            ).json["reply"]
            self.assertEqual(alternate_free, answer)
            self.assertEqual(mock_reply.call_count, 1)

    def test_guest_topic_by_phone_only_resolves_for_verified_owner(self):
        topics = xeno.GuestTopics()
        topics.record("12025550131@lid", "Bahas mobil", "6281200000042@s.whatsapp.net")
        topics.record("12025550132@lid", "Bahas resep makanan")
        question = "Xeno, 0812 0000-0042 sedang bahas apa?"
        with patch.object(xeno, "guest_topics", topics), patch.object(xeno, "WA_BRIDGE_TOKEN", "test-token"):
            owner = {"from": xeno.OWNER_NUMBER, "wa_topic_lookup": True}
            headers = {"X-Xeno-Bridge-Token": "test-token"}
            result = self.client.post("/message", json={**owner, "text": question}).json
            self.assertIn("hanya tersedia", result["reply"])
            self.assertNotIn("lookup_phone", result)

            answer = self.client.post("/message", headers=headers, json={**owner, "text": question}).json
            self.assertIn("mobil dan otomotif", answer["reply"])
            self.assertNotIn("0042", answer["reply"])

            lid_only = {**owner, "text": "Xeno, apa topik nomor +6281200000043?"}
            request = self.client.post("/message", headers=headers, json=lid_only).json
            self.assertEqual(request, {"lookup_phone": "6281200000043@s.whatsapp.net"})
            resolved = self.client.post("/message", headers=headers, json={
                **lid_only, "wa_topic_lookup": False, "wa_topic_lid": "12025550132@lid",
            }).json
            self.assertIn("makanan dan minuman", resolved["reply"])

            missing = self.client.post("/message", headers=headers, json={
                **lid_only, "wa_topic_lookup": False, "wa_topic_lid": None,
            }).json
            self.assertIn("Belum ada aktivitas", missing["reply"])

        self.assertIn("mobil dan otomotif", topics.reply("Guest 1 lagi bahas apa?", True))
        self.assertIsNone(topics.reply("Kalau aku telepon 081200000042, apa yang harus aku bahas?", True))

    def test_guest_topics_ignores_regular_chat_and_keeps_only_last_category(self):
        topics = xeno.GuestTopics()
        self.assertIsNone(topics.reply("Aku guest baru dan kita bisa ngobrol tentang mobil.", True))
        topics.record("12025550124@s.whatsapp.net", "\u81ea\u52d5\u8eca\u306b\u3064\u3044\u3066\u8a71\u3057\u305f\u3044")
        self.assertIn("mobil dan otomotif", topics.reply("Apa topik guest 1?", True))
        topics.record("12025550124@s.whatsapp.net", "Belajar coding Python")
        topics.record("12025550124@s.whatsapp.net", "Terima kasih")
        self.assertIn("teknologi dan pemrograman", topics.reply("Apa topik guest 1?", True))
        self.assertIn("Belum ada aktivitas", topics.reply("Apa topik guest 2?", True))

    def test_whatsapp_group_quote_is_referenced_only_for_authenticated_bridge(self):
        group = "10000123456@g.us"
        quote = "Aliran energi dalam ekosistem dimulai dari matahari."
        data = {"from": group, "text": "really?", "wa_quoted_text": quote}
        with (
            patch.object(xeno, "WA_BRIDGE_TOKEN", "test-bridge-token"),
            patch.object(xeno, "generate_ai_reply", return_value="Yes.") as provider,
        ):
            untrusted = self.client.post("/message", json=data)
            self.assertEqual(untrusted.json["reply"], "Yes.")
            self.assertNotIn(quote, provider.call_args.args[0][-1]["content"])

            trusted = self.client.post("/message", json=data, headers={"X-Xeno-Bridge-Token": "test-bridge-token"})
            self.assertEqual(trusted.json["reply"], "Yes.")
            request_text = provider.call_args.args[0][-1]["content"]
            self.assertIn(quote, request_text)
            self.assertTrue(request_text.endswith("really?"))
            self.assertFalse(any(quote in turn["content"] for turn in xeno.conversation_history[group]))

    def test_group_guest_context_is_scoped_and_slang_follows_mood(self):
        self.assertEqual(xeno.detect_mood("wkwk anjir ngakak")["primary"], "HAPPY")
        self.assertIn("frontal", xeno.get_response_strategy("CASUAL", "HAPPY", "wkwk anjir"))
        self.assertNotIn("frontal", xeno.get_response_strategy("SERIOUS", "ANGRY", "anjir serius"))
        group = "10000123456@g.us"
        headers = {"X-Xeno-Bridge-Token": "test-bridge-token"}
        with (
            patch.object(xeno, "WA_BRIDGE_TOKEN", "test-bridge-token"),
            patch.object(xeno, "generate_ai_reply", return_value="Siap") as provider,
        ):
            for sender, name, text in (
                ("12025550124@s.whatsapp.net", "Dewi", "panggil aku Kak D"),
                ("12025550125@s.whatsapp.net", "Budi", "Halo, bro"),
            ):
                response = self.client.post("/message", headers=headers, json={
                    "from": group, "wa_group_member": sender, "wa_group_name": name, "text": text,
                })
                self.assertEqual(response.json["reply"], "Siap")
            messages = provider.call_args.args[0]
            self.assertIn("Budi", "\n".join(part["content"] for part in messages))
            self.assertNotIn("Kak D", "\n".join(part["content"] for part in messages))

    def test_fresh_reply_repeats_previous_public_search_without_forwarding_quote(self):
        group = "10000123456@g.us"
        self.assertEqual(xeno.web_query_for_message("berapa harga emas sekarang?", "jawaban lama"),
                         "berapa harga emas sekarang?")
        self.assertEqual(xeno.web_query_for_message("ada update terbaru?", "isi lama"), "")
        with (
            patch.object(xeno, "WA_BRIDGE_TOKEN", "test-bridge-token"),
            patch.object(xeno, "search_with_sources", return_value=("Hasil", ["https://example.com"])) as search,
            patch.object(xeno, "generate_ai_reply", return_value="Ada pembaruan."),
        ):
            response = self.client.post("/message", headers={"X-Xeno-Bridge-Token": "test-bridge-token"}, json={
                "from": group, "text": "ada update terbaru?", "wa_quoted_text": "kutipan privat",
                "wa_previous_query": "jadwal Formula 1",
            })
            search.assert_called_once_with("jadwal Formula 1")
            self.assertEqual(response.json["search_query"], "jadwal Formula 1")

    def test_whatsapp_image_request_reports_that_generation_is_paused(self):
        data = {"from": "12025550124@s.whatsapp.net", "text": "coba buatin gambar pemandangan simpel"}
        with (
            patch.object(xeno, "WA_BRIDGE_TOKEN", "test-bridge-token"),
            patch.object(xeno, "generate_ai_reply") as generate,
        ):
            result = self.client.post("/message", json=data, headers={
                "X-Xeno-Bridge-Token": "test-bridge-token",
            }).json
            self.assertEqual(result, {"reply": "Fitur buat gambar sedang ditunda."})
            generate.assert_not_called()

    def test_whatsapp_voice_reply_uses_audio_and_falls_back_to_text(self):
        headers = {"X-Xeno-Bridge-Token": "test-bridge-token"}
        data = {
            "from": "12025550124@s.whatsapp.net", "text": "",
            "audio": {"mime_type": "audio/ogg", "data": base64.b64encode(b"OggS audio").decode()},
        }
        media = {"kind": "voice", "mime_type": "audio/ogg; codecs=opus", "data": "T2dnUw=="}
        with (
            patch.object(xeno, "WA_BRIDGE_TOKEN", "test-bridge-token"),
            patch.object(xeno, "generate_ai_reply", return_value="Halo, aku dengar.") as reply,
            patch.object(xeno, "generate_whatsapp_voice", return_value=media) as voice,
        ):
            self.assertEqual(self.client.post("/message", json=data, headers=headers).json["media"], media)
            self.assertEqual(reply.call_args.kwargs["audio"]["data"], data["audio"]["data"])
            voice.assert_called_once_with("Halo, aku dengar.")
            voice.side_effect = FileNotFoundError
            self.assertEqual(self.client.post("/message", json=data, headers=headers).json, {
                "reply": "Halo, aku dengar.",
            })

    def test_source_follow_up_uses_chat_topic_and_only_search_result_urls(self):
        with (
            patch.object(xeno, "generate_ai_reply", return_value="Penjelasan singkat. https://made-up.example"),
            patch.object(xeno, "search_with_sources", return_value=("Hasil", ["https://example.org/sumber"])) as search,
        ):
            sender = {"from": xeno.WEB_SENDER_ID}
            missing = self.client.post("/message", json={**sender, "text": "Link sumbernya mana?"}).json
            self.assertIn("topik apa", missing["reply"])
            search.assert_not_called()
            self.client.post("/message", json={**sender, "text": "Kenapa langit biru?"})
            result = self.client.post("/message", json={**sender, "text": "Ada link sumbernya?"}).json
            search.assert_called_once_with("Kenapa langit biru?")
            self.assertIn("https://example.org/sumber", result["reply"])
            self.assertNotIn("https://made-up.example", result["reply"])

    def test_whatsapp_can_send_voice_note_on_request_without_chat_model(self):
        media = {"kind": "voice", "mime_type": "audio/ogg; codecs=opus", "data": "T2dnUw=="}
        with (
            patch.object(xeno, "WA_BRIDGE_TOKEN", "test-bridge-token"),
            patch.object(xeno, "generate_ai_reply") as reply,
            patch.object(xeno, "generate_whatsapp_voice", return_value=media) as voice,
        ):
            result = self.client.post("/message", headers={"X-Xeno-Bridge-Token": "test-bridge-token"}, json={
                "from": "12025550124@s.whatsapp.net", "text": "coba kirim vn kesini",
            }).json
            self.assertEqual(result["media"], media)
            voice.assert_called_once_with(result["reply"])
            reply.assert_not_called()

    def test_call_audio_is_private_and_uses_wav_for_the_spoken_turn(self):
        pcm = base64.b64encode(b"\x10\x00" * 480).decode("ascii")
        data = {"pcm": pcm, "history": ["Tadi kita bahas relativitas."]}
        with (
            patch.object(xeno, "WA_BRIDGE_TOKEN", "test-bridge-token"),
            patch.object(xeno, "get_ai_provider", return_value="gemini"),
            patch.object(xeno, "_call_gemini", return_value="Oke, kita lanjut.") as model,
            patch.object(xeno, "synthesize_whatsapp_speech", return_value=b"RIFFspoken") as synthesize,
        ):
            self.assertEqual(self.client.post("/call-audio", json=data).status_code, 401)
            headers = {"X-Xeno-Bridge-Token": "test-bridge-token"}
            invalid = self.client.post("/call-audio", json={"pcm": "not-base64!"}, headers=headers)
            self.assertEqual(invalid.status_code, 400)
            model.assert_not_called()
            result = self.client.post("/call-audio", json=data, headers=headers)
            self.assertEqual(result.status_code, 200)
            self.assertEqual(result.json["reply"], "Oke, kita lanjut.")
            self.assertEqual(base64.b64decode(result.json["audio"]), b"RIFFspoken")
            self.assertIn("WIB (UTC+7)", model.call_args.args[0][0]["content"])
            sent = model.call_args.kwargs["audio"]
            self.assertEqual(sent["mime_type"], "audio/wav")
            self.assertEqual(base64.b64decode(sent["data"])[44:], base64.b64decode(pcm))
            synthesize.assert_called_once_with("Oke, kita lanjut.", timeout=16)
            self.assertFalse(xeno.conversation_history)

    def test_direct_link_requests_reuse_the_topic_without_calling_the_chat_model(self):
        with (
            patch.object(xeno, "WA_BRIDGE_TOKEN", "test-bridge-token"),
            patch.object(xeno, "generate_ai_reply") as reply,
            patch.object(xeno, "search_with_sources", return_value=("Hasil", ["https://example.org/relativitas"])) as search,
        ):
            sender = {"from": "12025550124@s.whatsapp.net"}
            headers = {"X-Xeno-Bridge-Token": "test-bridge-token"}
            for text in ("kirim gua link soal pembahasan teori relativitas", "link", "linknya"):
                result = self.client.post("/message", headers=headers, json={**sender, "text": text}).json
                self.assertEqual(result["reply"], "Sumber:\n- https://example.org/relativitas")
            self.assertEqual([call.args for call in search.call_args_list], [("pembahasan teori relativitas",)] * 3)
            reply.assert_not_called()

    def test_web_commands_always_attach_only_result_links(self):
        with (
            patch.object(xeno, "search_with_sources", return_value=("Hasil", ["https://example.org/a"])) as search,
            patch.object(xeno, "generate_ai_reply", return_value="search topik https://fake.example"),
        ):
            for command in ["Halo XenoverseAI, coba cariin gua di internet tentang fisika",
                            "tolong cari tahu fisika di Google", "cek di internet fisika",
                            "search for fisika", "mana linknya?"]:
                result = self.client.post("/message", json={"from": xeno.WEB_SENDER_ID, "text": command})
                self.assertEqual(result.json["reply"], "Sumber:\n- https://example.org/a")
                search.assert_called_with("fisika")
        self.assertIsNone(xeno.explicit_search("jangan cari di internet"))
        self.assertIsNone(xeno.explicit_search("aku cari kerja"))

    def test_web_empty_does_not_fake_a_source(self):
        with patch.object(xeno, "search_with_sources", return_value=("gagal", [])), \
             patch.object(xeno, "generate_ai_reply") as ai:
            result = self.client.post("/message", json={"from": xeno.WEB_SENDER_ID, "text": "cari teori relativitas"})
            self.assertIn("pencarian manual", result.json["reply"])
            self.assertIn("teori+relativitas", result.json["reply"])
            ai.assert_not_called()

    def test_search_without_tavily(self):
        with patch.dict(os.environ, {"TAVILY_API_KEY": ""}), patch.object(xeno.requests, "get") as get:
            get.return_value.json.return_value = {"query": {"search": [
                {"title":"Fisika", "pageid": 123, "snippet": "<b>Ilmu</b> alam"}]}}
            summary, urls = xeno.search_with_sources("fisika")
            self.assertEqual(urls, ["https://id.wikipedia.org/?curid=123"])
            self.assertIn("Ilmu alam", summary)

    def test_health_is_local(self):
        self.assertEqual(self.client.get("/healthz").json["version"], "1.9.3.1")
        self.assertEqual(self.client.get("/healthz", headers={"X-Xeno-Token": "secret-test-token"}, environ_base={"REMOTE_ADDR":"192.0.2.10"}).status_code, 403)

    def test_source_request_accepts_link_nya_in_an_article_search(self):
        with (
            patch.object(xeno, "generate_ai_reply", return_value="Ini artikelnya."),
            patch.object(xeno, "search_with_sources", return_value=("Hasil", ["https://example.org/artikel"])) as search,
        ):
            result = self.client.post("/message", json={
                "from": xeno.WEB_SENDER_ID,
                "text": "coba cari artikel tentang mie bahaya, sertakan link nya ya",
            }).json
            search.assert_called_once_with("artikel tentang mie bahaya")
            self.assertIn("https://example.org/artikel", result["reply"])

    def test_search_sources_ignores_urls_embedded_in_page_text(self):
        client = MagicMock()
        client.search.return_value = {"results": [{
            "title": "Halaman",
            "content": "Sumber: https://not-a-result.example",
            "url": "https://example.org/source",
        }]}
        with (
            patch.dict(os.environ, {"TAVILY_API_KEY": "test-key"}),
            patch.object(xeno, "get_tavily_client", return_value=client),
        ):
            _, urls = xeno.search_with_sources("topik")
        self.assertEqual(urls, ["https://example.org/source"])

    def test_video_only_message_passes_native_media_to_gemini_without_storing_bytes(self):
        video_b64 = base64.b64encode(b"\x00\x00\x00\x18ftypisom\x00\x00\x02\x00isommp42").decode()
        provider_result = MagicMock()
        provider_result.json.return_value = {
            "candidates": [{"content": {"parts": [{"text": "Video menampilkan latar merah."}]}}]
        }
        with (
            patch.dict(os.environ, {"XENO_AI_PROVIDER": "gemini", "XENO_AI_API_KEY": "test-key"}),
            patch.object(xeno.requests, "post", return_value=provider_result) as post,
        ):
            reply = self.client.post("/message", json={
                "from": xeno.WEB_SENDER_ID, "text": "",
                "video": {"mime_type": "video/mp4", "data": video_b64},
            })
            self.assertEqual(reply.status_code, 200)
            self.assertIn("latar merah", reply.json["reply"])
            parts = post.call_args.kwargs["json"]["contents"][-1]["parts"]
            self.assertIn("Tolong analisis video ini.", parts[0]["text"])
            self.assertEqual(parts[1]["inlineData"], {"mimeType": "video/mp4", "data": video_b64})

        history = xeno.conversation_history[xeno.OWNER_NUMBER]
        self.assertIn("[User mengirim video]", history[0]["content"])
        self.assertNotIn(video_b64, json.dumps(history))

    def test_video_validates_mime_content_and_request_limits(self):
        video_b64 = base64.b64encode(b"\x00\x00\x00\x18ftypisom\x00\x00\x02\x00isommp42").decode()
        clip = {"mime_type": "video/mp4", "data": video_b64}
        payload = {"from": xeno.WEB_SENDER_ID, "video": clip}
        for video in (
            {"mime_type": "application/octet-stream", "data": video_b64},
            {"mime_type": "video/webm", "data": video_b64},
            {"mime_type": "video/mp4", "data": "!bad!"},
        ):
            self.assertEqual(self.client.post("/message", json={**payload, "video": video}).status_code, 400)
        with patch.object(xeno, "MAX_VIDEO_BYTES", 6):
            too_large = self.client.post("/message", json=payload)
            self.assertEqual(too_large.status_code, 400)
            self.assertIn("12 MB", too_large.json["reply"])
        with patch.dict(xeno.app.config, {"MAX_CONTENT_LENGTH": 25}):
            oversized_request = self.client.post("/message", json=payload)
            self.assertEqual(oversized_request.status_code, 413)
            self.assertIn("Lampiran", oversized_request.json["reply"])
        with patch.dict(os.environ, {"XENO_AI_PROVIDER": "openai_compat"}):
            unsupported = self.client.post("/message", json=payload)
            self.assertEqual(unsupported.status_code, 400)
            self.assertIn("gemini", unsupported.json["reply"])

    def test_voice_note_passes_normalized_audio_and_replies_to_spoken_message(self):
        encoded = base64.b64encode(b"OggS" + b"example voice clip").decode()
        result = MagicMock()
        result.json.return_value = {"candidates": [{"content": {"parts": [{"text": "Halo dari VN."}]}}]}
        with (
            patch.dict(os.environ, {"XENO_AI_PROVIDER": "gemini", "XENO_AI_API_KEY": "test-key"}),
            patch.object(xeno.requests, "post", return_value=result) as post,
        ):
            response = self.client.post("/message", json={
                "from": xeno.WEB_SENDER_ID,
                "audio": {"mime_type": "audio/ogg; codecs=opus", "data": encoded},
            })
            self.assertEqual(response.status_code, 200)
            self.assertEqual(response.json["reply"], "Halo dari VN.")
            parts = post.call_args.kwargs["json"]["contents"][-1]["parts"]
            self.assertIn("jawab isi pesannya", parts[0]["text"])
            self.assertEqual(parts[1]["inlineData"], {"mimeType": "audio/ogg", "data": encoded})

        history = json.dumps(xeno.conversation_history[xeno.OWNER_NUMBER])
        self.assertIn("[User mengirim voice note]", history)
        self.assertNotIn(encoded, history)

    def test_voice_note_rejects_bad_inputs_and_checks_provider(self):
        audio = {"mime_type": "audio/ogg", "data": base64.b64encode(b"OggS" + b"example voice clip").decode()}
        data = {"from": xeno.WEB_SENDER_ID, "audio": audio}
        self.assertEqual(self.client.post("/message", json={
            **data, "audio": {**audio, "mime_type": "text/plain"},
        }).status_code, 400)
        self.assertEqual(self.client.post("/message", json={
            **data, "audio": {**audio, "data": base64.b64encode(b"wrong header").decode()},
        }).status_code, 400)
        with patch.object(xeno, "MAX_AUDIO_BYTES", 4):
            limited = self.client.post("/message", json=data)
            self.assertIn("12 MB", limited.json["reply"])
        with patch.dict(os.environ, {"XENO_AI_PROVIDER": "ollama"}):
            unsupported = self.client.post("/message", json=data)
            self.assertEqual(unsupported.status_code, 400)
            self.assertIn("gemini", unsupported.json["reply"])

    def test_logs_endpoint_requires_token_on_remote(self):
        xeno.append_log("Baris log tes")
        res_remote_denied = self.client.get("/logs", environ_base={"REMOTE_ADDR": "192.168.1.50"})
        self.assertEqual(res_remote_denied.status_code, 401)

        res_remote_ok = self.client.get(
            "/logs?limit=10",
            headers={"X-Xeno-Token": "secret-test-token"},
            environ_base={"REMOTE_ADDR": "192.168.1.50"},
        )
        self.assertEqual(res_remote_ok.status_code, 200)
        self.assertTrue(any("Baris log tes" in line for line in res_remote_ok.get_json()["logs"]))


if __name__ == "__main__":
    unittest.main()
