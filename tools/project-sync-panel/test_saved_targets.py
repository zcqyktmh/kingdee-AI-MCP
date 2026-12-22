"""No real repository or account is touched."""
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import local_web as panel
import project_sync_gui as config
import push_target_store as targets
from kingdeeai_project_sync import git

REMOTE="https://git.example.invalid/org/plug.git"


class SavedTargets(unittest.TestCase):
    def test_save_restore_isolation_and_scope_guards(self):
        with tempfile.TemporaryDirectory() as td:
            home=Path(td)
            work=home/"git-work"
            work.mkdir()
            git(work,"init","-b","dev")
            git(work,"remote","add","origin",REMOTE)
            (work/"src").mkdir()
            (work/"src"/"Z.java").write_text("class Z {}",encoding="utf-8")
            cfg={"base_url":"http://127.0.0.1:4321/ierp","account_id":"fixture-a",
                 "app_id":"fixture","username":"fixture","client_secret":"private-fixture"}
            (home/"kingdeeai_config.json").write_text(json.dumps(cfg),encoding="utf-8")
            env=targets.environment(home,"current")
            state={"profile":"current","connected":env,"projects":{"P":{"name":"Fixture"}},
                   "repos":{"P":[REMOTE]},"branches":{("P",REMOTE):{"dev":"sha","main":"sha"}},"plan":None}
            with patch.object(config,"MCP_DIR",home),patch.object(panel,"STATE",state),patch.object(panel,"refs",return_value={"dev":"sha","main":"sha"}):
                selection={"project":"P","repo":REMOTE,"branch":"dev","worktree":str(work)}
                with self.assertRaisesRegex(ValueError,"先保存"):
                    panel.require_saved("P",REMOTE,"dev")
                saved=panel.dispatch("/api/save-target",selection)["saved_target"]
                self.assertEqual(saved["worktree"],str(work.resolve()))
                self.assertNotIn("private-fixture",(home/targets.TARGETS).read_text(encoding="utf-8"))
                self.assertEqual(saved,targets.read(home,"current",env))
                self.assertIsNone(targets.read(home,"current",dict(env,account="fixture-b")))
                self.assertIsNone(targets.read(home,"f"*24,env))
                self.assertEqual(panel.require_saved("P",REMOTE,"dev")["worktree"],str(work.resolve()))
                with self.assertRaisesRegex(ValueError,"当前分支"):
                    panel.dispatch("/api/save-target",dict(selection,branch="main"))
                targets.validate_source(work/"src",work)
                with self.assertRaisesRegex(ValueError,"必须在"):
                    targets.validate_source(home,work)
                with self.assertRaisesRegex(ValueError,"根目录"):
                    panel.dispatch("/api/save-target",dict(selection,worktree=str(work/"src")))
                git(work,"remote","set-url","origin","https://git.example.invalid/org/wrong.git")
                with self.assertRaisesRegex(ValueError,"origin"):
                    panel.require_saved("P",REMOTE,"dev")
                git(work,"remote","set-url","origin",REMOTE)
                git(work/"src","init")
                with self.assertRaisesRegex(ValueError,"另一个 Git"):
                    targets.validate_source(work/"src",work)


if __name__=="__main__":
    unittest.main(verbosity=2)
