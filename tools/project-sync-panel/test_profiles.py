import json
from pathlib import Path
import shutil
import tempfile
import unittest
from unittest.mock import patch

import local_web as panel
import project_sync_gui as gui


class Profiles(unittest.TestCase):
    def test_separate_config_and_redaction(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            shutil.copyfile(gui.MCP_DIR/"kingdeeai_config.py",root/"kingdeeai_config.py")
            with patch.object(gui,"MCP_DIR",root),patch.object(panel,"STATE",{
                "projects":{},"repos":{},"branches":{},"plan":None,"connected":None,"profile":"current"
            }):
                seed=dict.fromkeys(panel.CONFIG_KEYS,"fixture")
                seed.update(base_url="http://127.0.0.1:9999/ierp",client_secret="fixture-only-secret",
                            gateway_identity="fixture-only-gateway",account_id="test-account-1")
                r=panel.dispatch("/api/save-config",seed)
                self.assertNotIn(seed["client_secret"],json.dumps(r))
                candidate=dict(seed,account_id="test-account-2",label="测试二号",client_secret="",gateway_identity="")
                b=panel.dispatch("/api/add-profile",candidate)
                cfg=b["selected"]
                self.assertNotEqual(cfg,"current")
                self.assertEqual(panel.selected_connection()["account"],"test-account-2")
                self.assertEqual(json.loads((root/"kingdeeai_config.json").read_text())["account_id"],"test-account-1")
                self.assertEqual(json.loads(panel.profile_file(root,cfg).read_text())["client_secret"],seed["client_secret"])
                panel.STATE["projects"]={"stale":{}}
                a=panel.dispatch("/api/select-profile",{"id":"current"})
                self.assertEqual(a["selected"],"current")
                self.assertEqual(panel.selected_connection()["account"],"test-account-1")
                self.assertEqual(panel.STATE["projects"],{})
                self.assertNotIn(seed["gateway_identity"],json.dumps(a))
                self.assertEqual(len(a["profiles"]),2)
                with self.assertRaises(ValueError):
                    panel.dispatch("/api/select-profile",{"id":"../other"})


if __name__=="__main__":
    unittest.main(verbosity=2)
