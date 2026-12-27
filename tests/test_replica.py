import tempfile
import unittest
from unittest.mock import patch
import webhook_xeno as app
from unified_memory import Replica


class Replication(unittest.TestCase):
    def test_profiles_history_deletion_restart(self):
        with tempfile.TemporaryDirectory() as a, tempfile.TemporaryDirectory() as b:
            m, n = {"u": {"name": "vm"}}, {"u": {"age": 20, "name": "phone"}}
            h, k = {"u": [{"role": "user", "content": "topic"}]}, {}
            vm = Replica(a, "vm", m, h)
            phone = Replica(b, "phone", n, k)
            def sync():
                vm.capture(m, h)
                result = phone.merge(vm.rows, n, k, 10, lambda: None)
                vm.merge(result, m, h, 10, lambda: None)
            sync()
            self.assertEqual(m, {"u": {"age": 20, "name": "vm"}})
            self.assertEqual(h, k)
            del n["u"]["name"]
            k["u"].append({"role": "assistant", "content": "answer"})
            sync()
            self.assertNotIn("name", m["u"])
            restored = {}
            Replica(a, "vm", m, restored)
            self.assertEqual(restored, k)

    def test_private_status(self):
        with patch.object(app, "WA_BRIDGE_TOKEN", "test"), patch.object(app, "OWNER_NUMBER", "123456789012345@lid"):
            client = app.app.test_client()
            self.assertEqual(client.post("/replica", json={}).status_code, 403)
            for sender, expected in [("123456789012345@lid", True), ("987654321@lid", False)]:
                res = client.post("/replica", json={"owner": [sender, None]},
                                  headers={"X-Xeno-Bridge-Token": "test"})
                self.assertEqual(res.json["owner"], expected)

