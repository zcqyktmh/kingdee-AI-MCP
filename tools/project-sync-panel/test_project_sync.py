import tempfile
import unittest
from pathlib import Path
import subprocess
from unittest.mock import patch
from kingdeeai_project_sync import refs, repository, snapshot, make_plan, publish


class SyncTests(unittest.TestCase):
    def test_reject_bad_repos(self):
        for address in ("file:///tmp/a.git","https://user:[REDACTED_EMAIL]/a.git",
                        "https://example.com/../a.git","https://example.com/a.git?token=1"):
            with self.assertRaises(ValueError):
                repository(address)

    def test_selected_source_only(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            (root/"Plugin.java").write_text("class Plugin {}",encoding="utf-8")
            (root/"Config.java").write_text('class Config { String api_key="example-value"; }',encoding="utf-8")
            (root/"backup.jar").write_bytes(b"binary")
            self.assertEqual(list(snapshot(root,[root/"Plugin.java"])),["Plugin.java"])
            for name in ("Config.java","backup.jar"):
                with self.assertRaises(ValueError):
                    snapshot(root,[root/name])

    def test_preview_publish_and_stale_guard(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            seed=root/"seed"
            seed.mkdir()
            bare=root/"remote.git"
            def cmd(w,*args):
                return subprocess.check_output(["git",*args],cwd=w,stderr=subprocess.DEVNULL,text=True).strip()
            cmd(root,"init","--bare",str(bare))
            cmd(seed,"init","-b","main")
            cmd(seed,"config","user.name","Fixture")
            cmd(seed,"config","user.email","[REDACTED_EMAIL]")
            (seed/"keep.txt").write_text("preserve")
            cmd(seed,"add","keep.txt")
            cmd(seed,"commit","-m","seed")
            cmd(seed,"push",str(bare),"main")
            cmd(seed,"push",str(bare),"main:refs/heads/dev/test")
            initial=refs(str(bare))
            src=root/"src"
            src.mkdir()
            plugin=src/"Plugin.java"
            plugin.write_text("class Plugin {}",encoding="utf-8")
            first=make_plan(str(bare),"dev/test","custom/src",src,[plugin])
            self.addCleanup(first["temp"].cleanup)
            stale=make_plan(str(bare),"dev/test","custom/src",src,[plugin])
            self.addCleanup(stale["temp"].cleanup)
            self.assertEqual(refs(str(bare)),initial)
            self.assertIn("custom/src/Plugin.java",first["diff"])
            self.assertNotIn("keep.txt",first["diff"])
            import os
            with patch.dict(os.environ,{"GIT_AUTHOR_NAME":"Fixture","GIT_AUTHOR_EMAIL":"[REDACTED_EMAIL]",
                        "GIT_COMMITTER_NAME":"Fixture","GIT_COMMITTER_EMAIL":"[REDACTED_EMAIL]"}):
                sha=publish(first,"FIXTURE")
            self.assertEqual(refs(str(bare)),{"main":initial["main"],"dev/test":sha})
            self.assertEqual(cmd(bare,"show",sha+":keep.txt"),"preserve")
            self.assertEqual(cmd(bare,"show",sha+":custom/src/Plugin.java"),"class Plugin {}")
            with self.assertRaisesRegex(ValueError,"重新预览"):
                publish(stale,"FIXTURE")
            with self.assertRaisesRegex(ValueError,"不存在"):
                make_plan(str(bare),"missing","custom/src",src,[plugin])


if __name__=="__main__":
    unittest.main(verbosity=2)
