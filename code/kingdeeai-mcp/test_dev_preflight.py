import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import kingdeeai_dev_workspace as ws


class DevPreflightTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        ws._git(self.root, "init", "-b", "dev")
        self.url = "https://git.example.invalid/team/fixture.git"
        ws._git(self.root, "remote", "add", "origin", self.url)
        self.args = dict(project="P20261212-000001", repository_url=self.url, branch="dev", worktree=str(self.root))
        (self.root / "cosmic.json").write_text('{"COSMIC_DEVELOPER_FLAG":"vendor","COSMIC_PROJECT_FLAG":"fixture"}',encoding="utf-8")

    def module(self, by_application=False):
        segment="vendor-fixture-proc"+("-app" if by_application else "")
        p=self.root/"code"/"proc"/segment
        self.java=p/"src/main/java/vendor/fixture/proc/app/plugin/form"
        self.java.mkdir(parents=True)
        (p/"build.gradle").write_text("",encoding="utf-8")
        (self.root/"settings.gradle").write_text(f"include(':module')\nproject(':module').projectDir = new File('code/proc/{segment}')\n",encoding="utf-8")
        return dict(solution="proc",module=":module",source_file="app/plugin/form/Probe.java",confirm_solution=True)

    def test_missing_checkout_is_blocked_without_browser(self):
        with patch.object(ws,"_linked_dcs") as dcs:
            info=ws.check_development({})
            self.assertFalse(info["ready_for_local_development"])
            self.assertIn("worktree",info["missing"])
            dcs.assert_not_called()

    def test_remote_mismatch_blocks_before_opening_dcs(self):
        with patch.object(ws,"_linked_dcs") as dcs:
            info=ws.check_development({},**dict(self.args,repository_url=self.url.replace("fixture","different")))
            self.assertIn("origin",info["message"])
            dcs.assert_not_called()

    def test_linked_dcs_repo_mismatch(self):
        with patch.object(ws,"_linked_dcs",return_value=(["https://git.example.invalid/team/other.git"],"now")):
            info=ws.check_development({},**self.args)
        self.assertIn("不是",info["message"])
        self.assertFalse(info["ready_for_local_development"])

    def test_empty_dcs_checkout_needs_standard_solution(self):
        with patch.object(ws,"_linked_dcs",return_value=([self.url],"now")):
            info=ws.check_development({},**self.args)
        self.assertEqual(len(info["verified"]),2)
        self.assertFalse(info["ready_for_local_development"])
        self.assertIn("初始化",info["message"])

    def test_explicit_valid_solution_and_write_probe(self):
        selection=self.module()
        with patch.object(ws,"_linked_dcs",return_value=([self.url],"now")), patch.object(ws,"_receive_probe") as remote:
            status=ws.check_development({},**self.args,**dict(selection,confirm_solution=False))
            self.assertFalse(status["ready_for_local_development"])
            remote.assert_not_called()
            status=ws.check_development({},**self.args,**selection)
        self.assertTrue(status["ready_for_local_development"])
        self.assertFalse(status["ready_to_push"])
        self.assertEqual(status["source_path"],str(self.java/"Probe.java"))
        self.assertEqual(status["java_package"],"vendor.fixture.proc.app.plugin.form")
        self.assertFalse(any(self.java.iterdir()))

    def test_wrong_solution_and_path_traversal_blocked(self):
        selection=self.module()
        with patch.object(ws,"_linked_dcs",return_value=([self.url],"now")),patch.object(ws,"_write_probe") as write:
            for changed in (dict(solution="unrelated"),dict(source_file="../Probe.java"),dict(source_file="D:/Probe.java")):
                status=ws.check_development({},**self.args,**(selection|changed))
                self.assertFalse(status["ready_for_local_development"])
            write.assert_not_called()

    def test_permission_failures_stop_work(self):
        selection=self.module()
        with patch.object(ws,"_linked_dcs",return_value=([self.url],"now")):
            with patch.object(ws,"_write_probe",side_effect=PermissionError),patch.object(ws,"_receive_probe") as remote:
                self.assertFalse(ws.check_development({},**self.args,**selection)["ready_for_local_development"])
                remote.assert_not_called()
            with patch.object(ws,"_receive_probe",side_effect=ValueError("没有远端权限")):
                self.assertFalse(ws.check_development({},**self.args,**selection)["ready_for_local_development"])

    def test_by_application_validates_cloud_and_application(self):
        selection=self.module(by_application=True)
        with patch.object(ws,"_linked_dcs",return_value=([self.url],"now")),patch.object(ws,"_receive_probe"):
            valid=ws.check_development({},**self.args,**selection)
            invalid=ws.check_development({},**self.args,**dict(selection,source_file="other/plugin/form/Probe.java"))
        self.assertTrue(valid["ready_for_local_development"])
        self.assertEqual(valid["modules"][0]["module_layout"],"by_application")
        self.assertEqual(valid["modules"][0]["cloud_flag"],"proc")
        self.assertEqual(valid["application"],"app")
        self.assertFalse(invalid["ready_for_local_development"])

    def test_no_placeholders_or_debug_modules(self):
        selection=self.module()
        (self.root/"cosmic.json").write_text('{"COSMIC_DEVELOPER_FLAG":"devflg","COSMIC_PROJECT_FLAG":"fixture"}',encoding="utf-8")
        self.assertFalse(ws.inspect_workspace({"project":self.args["project"],"repo":self.url,"branch":"dev","worktree":str(self.root)})["source_layout_ready"])
        self.assertEqual(ws.official_layout_reference()["plugin_version"],"2.4.5-GA")

    def test_add_rule_once_only_after_verified_binding(self):
        path=self.root/ws.RULE_NAME
        with patch.object(ws,"_linked_dcs",return_value=(["https://git.example.invalid/org/other.git"],"now")):
            wrong=ws.check_development({},**self.args)
        self.assertNotIn("directory_rule",wrong)
        self.assertFalse(path.exists())
        with patch.object(ws,"_linked_dcs",return_value=([self.url],"now")):
            first=ws.check_development({},**self.args)
            stamp=path.stat().st_mtime_ns
            second=ws.check_development({},**self.args)
        self.assertTrue(first["directory_rule"]["created"])
        self.assertTrue(second["directory_rule"]["valid"])
        self.assertFalse(second["directory_rule"]["created"])
        self.assertEqual(path.stat().st_mtime_ns,stamp)
        self.assertFalse(second["ready_for_local_development"])

    def test_invalid_rule_does_not_get_overwritten_even_with_valid_module(self):
        selection=self.module()
        path=self.root/ws.RULE_NAME
        path.write_text("existing custom policy",encoding="utf-8")
        with patch.object(ws,"_linked_dcs",return_value=([self.url],"now")),patch.object(ws,"_write_probe") as permission:
            result=ws.check_development({},**self.args,**selection)
            permission.assert_not_called()
        self.assertFalse(result["directory_rule"]["valid"])
        self.assertFalse(result["ready_for_local_development"])
        self.assertEqual(path.read_text(encoding="utf-8"),"existing custom policy")

    def test_ignored_rule_is_not_created(self):
        (self.root/".gitignore").write_text(ws.RULE_NAME+"\n",encoding="utf-8")
        with self.assertRaisesRegex(ValueError,"忽略"):
            ws._ensure_directory_rule(self.root)
        self.assertFalse((self.root/ws.RULE_NAME).exists())

    def test_tracked_missing_rule_respects_user_deletion(self):
        path=self.root/ws.RULE_NAME
        path.write_text(ws._directory_rule_content(),encoding="utf-8")
        ws._git(self.root,"add","--",ws.RULE_NAME)
        path.unlink()
        with self.assertRaisesRegex(ValueError,"已被 Git 跟踪"):
            ws._ensure_directory_rule(self.root)
        self.assertFalse(path.exists())
