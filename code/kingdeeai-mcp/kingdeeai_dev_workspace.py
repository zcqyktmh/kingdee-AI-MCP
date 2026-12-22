"""Read-only discovery of a bound local DCS Java workspace. Never runs Gradle."""
import json
from pathlib import Path
import re
import subprocess
from urllib.parse import urlsplit

IDENT = re.compile(r"[a-zA-Z_][a-zA-Z_0-9]*\Z")
SEG = r"[a-zA-Z0-9_][a-zA-Z0-9_-]*"
MODULE_ID = re.compile(rf":?{SEG}(?::{SEG})*\Z")


TEMPLATE_VERSION = "2.4.5-GA"
PLUGIN_FOLDERS = ("form", "operate", "other", "report", "workflow")
PLACEHOLDERS = {"devflg", "projectflg", "cloudflg", "appflg"}
RESERVED_CLOUDS = {"base", "debug"}


def official_layout_reference():
    return {
        "plugin_version": TEMPLATE_VERSION,
        "by_cloud": "code/<云>/<开发商>-<项目>-<云>",
        "by_application": "code/<云>/<开发商>-<项目>-<云>-<应用>",
        "java_plugin": "src/main/java/<开发商>/<项目>/<云>/<应用>/plugin/<类型>/<类名>.java",
        "plugin_types": list(PLUGIN_FOLDERS),
        "scope": "仅核对模板布局，不复制 JAR、不执行 Gradle 或扫描器；不等于已经构建、上线。"
    }


def _valid_flag(value):
    return isinstance(value, str) and IDENT.fullmatch(value) and value.casefold() not in PLACEHOLDERS


def _text(path, root):
    if path.resolve() != path or not path.is_relative_to(root) or path.stat().st_size > 1_000_000:
        raise ValueError("工程配置文件不是受支持的本地普通文件。")
    return path.read_text(encoding="utf-8-sig")


def _git(root, *args):
    result = subprocess.run(["git", "-C", str(root), *args], stdin=subprocess.DEVNULL, capture_output=True,
                            encoding="utf-8", errors="replace", timeout=8, check=False)
    if result.returncode:
        raise ValueError("无法读取 Git 工作区。")
    return result.stdout.strip()


def _origin(value):
    u = urlsplit(value)
    if (u.scheme not in ("https", "http") or not u.hostname or u.username or u.password
            or u.query or u.fragment or not re.fullmatch(r"/[A-Za-z0-9_.\-/]+\.git", u.path)
            or set(u.path.split("/")) & {".", ".."}):
        raise ValueError("GitLab 仓库地址无效。")
    return u.netloc.lower(), u.path


def _safe_dir(root, path):
    return path.is_dir() and path.resolve() == path and path.is_relative_to(root)


def _settings(root):
    settings = next((root / name for name in ("settings.gradle", "settings.gradle.kts")
                     if (root / name).is_file()), None)
    if not settings:
        return {}
    text = _text(settings, root)
    text = re.sub(r"/\*[\s\S]*?\*/", "", text)
    text = re.sub(r"(?m)^\s*//[^\n]*", "", text)
    names = set()
    for call in re.finditer(r"(?m)^\s*include\b[ \t]*(?:\(([^)]*)\)|([^\n;]*))", text):
        for value in re.findall(r"""['"]([^'"]+)['"]""", call.group(1) or call.group(2) or ""):
            if MODULE_ID.fullmatch(value):
                names.add(":" + value.lstrip(":"))
    mapped = {}
    for match in re.finditer(
        r"""project\s*\(\s*["']([^"']+)["']\s*\)\s*\.projectDir\s*=\s*(?:new\s+File\s*\(\s*(?:(?:rootDir|settingsDir)\s*,)?|(?:file|rootDir\.resolve|settingsDir\.resolve)\s*\()\s*["']([^"']+)["']\s*\)""", text):
        module, folder = match.groups()
        if MODULE_ID.fullmatch(module):
            mapped[":" + module.lstrip(":")] = folder
    mapping_count = len(re.findall(r"\.projectDir\s*=", text))
    if mapping_count != len(mapped):
        # A dynamic or ambiguous mapping must not silently fall back to a guessed path.
        return {}
    return {name: mapped.get(name, name.lstrip(":").replace(":", "/")) for name in sorted(names)}


def inspect_workspace(target):
    given = Path(target["worktree"])
    if not given.is_absolute() or (given.drive and given.drive.startswith("\\")):
        raise ValueError("请选择本机 Git 根目录。")
    root = given.resolve(strict=True)
    if root != given or Path(_git(root, "rev-parse", "--show-toplevel")).resolve() != root:
        raise ValueError("配置不是 Git 仓库根目录。")
    if _git(root, "branch", "--show-current") != target["branch"]:
        raise ValueError("本地分支与绑定不一致。")
    expected = _origin(target["repo"])
    for flags in (("--all",), ("--push", "--all")):
        urls = _git(root, "remote", "get-url", *flags, "origin").splitlines()
        if not urls or any(_origin(url) != expected for url in urls):
            raise ValueError("本地 origin 与绑定仓库不一致。")
    result = {k: target[k] for k in ("project", "repo", "branch", "worktree")}
    result.update(git_ready=True, source_layout_ready=False, modules=[], selected_module="")
    result["message"] = "Git 已绑定，但未识别到金蝶标准 Gradle 源码模块。请使用苍穹开发助手初始化或导入标准工程，再重新识别。"
    cosmic = root / "cosmic.json"
    if not cosmic.is_file():
        return result
    conf = json.loads(_text(cosmic, root))
    if not isinstance(conf, dict):
        raise ValueError("cosmic.json 格式无效。")
    dev, project = (conf.get(k) for k in ("COSMIC_DEVELOPER_FLAG", "COSMIC_PROJECT_FLAG"))
    if not all(_valid_flag(x) for x in (dev, project)):
        return result
    result.update(developer_flag=dev, project_flag=project)
    discovered = []
    for module, folder in _settings(root).items():
        rel = Path(folder)
        if (rel.anchor or ".." in rel.parts or len(rel.parts) != 3 or rel.parts[0] != "code"
                or not all(re.fullmatch(SEG, segment) for segment in rel.parts)):
            continue
        cloud = rel.parts[1]
        if not _valid_flag(cloud) or cloud.casefold() in RESERVED_CLOUDS:
            continue
        mod = root / rel
        src = mod / "src/main/java"
        base_name = f"{dev}-{project}-{cloud}"
        if mod.name == base_name:
            layout, app_hint = "by_cloud", ""
        elif mod.name.startswith(base_name + "-") and _valid_flag(mod.name[len(base_name)+1:]):
            layout, app_hint = "by_application", mod.name[len(base_name)+1:]
        else:
            continue
        if not _safe_dir(root, src):
            continue
        if not any((mod / f).is_file() and (mod / f).resolve() == mod / f
                   for f in ("build.gradle", "build.gradle.kts")):
            continue
        package = src / dev / project / cloud
        if not _safe_dir(root, package) or Path(_git(package, "rev-parse", "--show-toplevel")).resolve() != root:
            continue
        apps = sorted(child.name for child in package.iterdir()
                      if _valid_flag(child.name) and child.name not in RESERVED_CLOUDS
                      and _safe_dir(root, child) and (not app_hint or child.name==app_hint)
                      and any(_safe_dir(root,child/sub) for sub in ("plugin","business","common","mservice")))
        if not apps:
            continue
        discovered.append(dict(id=module, directory=rel.as_posix(), solution_folder=cloud,
                               cloud_flag=cloud, module_layout=layout, applications=apps,
                               java_root=src.relative_to(root).as_posix(),
                               package_root=package.relative_to(root).as_posix(),
                               package_prefix=".".join((dev, project, cloud))))
    result["modules"] = discovered
    if not discovered:
        return result
    result.update(source_layout_ready=True, message="已识别本地源码模块。此检查不等于编译、DCS 构建或云端部署通过。")
    selection = target.get("module", "")
    auto = discovered[0]["id"] if len(discovered) == 1 and not selection else ""
    if selection and not any(m["id"] == selection for m in discovered):
        result["message"] = "已保存的模块不再可用，请重新选择。"
    elif selection or auto:
        result["selected_module"] = selection or auto
    else:
        result["message"] = "检测到多个模块，请先指定源码所属模块。"
    return result


def saved_workspace(config, root):
    expected = dict(url=str(config.get("base_url") or "").rstrip("/"),
                    account=str(config.get("account_id") or "").strip())
    if not all(expected.values()):
        raise ValueError("当前 MCP 未配置有效账套。")
    try:
        raw = json.loads((root / "kingdeeai_push_targets.json").read_text(encoding="utf-8"))
        if raw.get("version") != 1:
            raise ValueError("本机项目绑定格式无效。")
        target = raw["profiles"].get("current")
    except FileNotFoundError:
        target = None
    if not isinstance(target, dict) or target.get("environment") != expected:
        raise ValueError("当前 MCP 账套还没有有效的本地项目绑定。")
    return inspect_workspace(target)


def _linked_dcs(config, project):
    """Read the real linked-project list in a dedicated signed-in browser tab."""
    from datetime import datetime, timezone
    import os
    import shutil
    import tempfile

    raw = str(config.get("base_url") or "").rstrip("/")
    parsed = urlsplit(raw)
    account = str(config.get("account_id") or "").strip()
    if (parsed.scheme not in ("http", "https") or not parsed.hostname or parsed.username
            or parsed.password or parsed.query or parsed.fragment or not re.fullmatch(r"\d{16,22}", account)):
        raise ValueError("当前 MCP 环境没有可核对的服务地址或数据中心 ID。")
    ego = shutil.which("ego-browser")
    script = Path(__file__).with_name("kingdeeai_dcs_link_read.mjs")
    if not ego or not script.is_file():
        raise ValueError("缺少金蝶关联项目只读校验入口。未通过开工检查。")
    with tempfile.TemporaryDirectory(prefix="kingdee-dev-preflight-") as td:
        p = Path(td) / "read-project.mjs"
        args = {"url": raw, "account": account, "project": project}
        p.write_text("const CONFIG = " + json.dumps(args) + ";\n" + script.read_text(encoding="utf-8"),
                     encoding="utf-8")
        result = subprocess.run([ego, "nodejs", "-e", f"await import('{p.as_uri()}')"],
                                stdin=subprocess.DEVNULL, capture_output=True, encoding="utf-8",
                                errors="replace", timeout=110, env=os.environ.copy())
    lines = [line[10:] for line in (result.stdout + "\n" + result.stderr).splitlines() if line.startswith("KDAI_SYNC ")]
    if not lines:
        raise ValueError("未读到 DCS 关联项目。请确认 Ego 已登录当前 MCP 环境且有项目查看权限。")
    data = json.loads(lines[-1])
    if not isinstance(data, dict) or data.get("error"):
        raise ValueError("无法核验 DCS 当前账套的项目绑定。请检查 Ego 登录、数据中心及项目查看权限。")
    if data.get("account") != account:
        raise ValueError("实际数据中心与 MCP 账套不一致。")
    if not any(isinstance(row, dict) and row.get("code") == project for row in data.get("projects", [])):
        raise ValueError("该项目不在当前 MCP 环境的已关联项目中。")
    return data.get("repos", []), datetime.now(timezone.utc).isoformat(timespec="seconds")


def _receive_probe(folder, branch):
    """No refs are written. A dry run cannot prove future protected-branch writes."""
    import os

    env = dict(os.environ, GIT_TERMINAL_PROMPT="0", GCM_INTERACTIVE="Never")
    ref = f"refs/heads/{branch}"
    for args in (("ls-remote", "--exit-code", "origin", ref),
                 ("push", "--dry-run", "--no-verify", "--porcelain", "origin", f"HEAD:{ref}")):
        r = subprocess.run(["git", "-C", str(folder), *args], stdin=subprocess.DEVNULL,
                           capture_output=True, env=env, timeout=18, check=False)
        if r.returncode:
            raise ValueError("未能通过远端分支读取或推送预检。请核对 GitLab 权限、分支和本地提交状态。")


def _source_location(root, selected, source_file):
    segments = source_file.replace("\\", "/").split("/")
    reserved = re.compile(r"(?:con|prn|aux|nul|com[1-9]|lpt[1-9])\Z", re.I)
    if (len(segments) > 16 or not segments[-1].endswith(".java")
            or not all(IDENT.fullmatch(x) and not reserved.fullmatch(x)
                       for x in [*segments[:-1], segments[-1][:-5]])):
        raise ValueError("请填写相对 Java 包根目录的合法 .java 路径，不允许绝对路径、跨目录或保留文件名。")
    if len(segments) < 3 or segments[0] not in selected["applications"]:
        raise ValueError("源码必须位于该模块下已识别的应用 Java 包。请把实际应用标识写在路径第一段。")
    if segments[1] not in {"plugin","business","common","mservice"}:
        raise ValueError("请选择应用内对应的 plugin、business、common 或 mservice 包。")
    package = root / selected["package_root"]
    if segments[1] == "plugin":
        if len(segments) < 4 or (segments[2] not in PLUGIN_FOLDERS
                and not _safe_dir(root, package.joinpath(*segments[:3]))):
            raise ValueError("插件类型须匹配官方模板类型，或使用此应用已存在的插件子包。")
    path = package.joinpath(*segments)
    if path.resolve() != path or not path.is_relative_to(package):
        raise ValueError("源码路径不在已确认的金蝶模块内，或经过重定向。")
    ancestor = path.parent
    while not ancestor.exists():
        ancestor = ancestor.parent
    if (not ancestor.is_dir() or (path.exists() and not path.is_file())
            or Path(_git(ancestor, "rev-parse", "--show-toplevel")).resolve() != root):
        raise ValueError("源码父目录不在同一个可写 Git 工作区。")
    return path, ancestor, selected["package_prefix"] + ("." + ".".join(segments[:-1]) if len(segments) > 1 else "")


def _write_probe(path, parent):
    import os
    import tempfile

    if path.is_file():
        # Open without truncating or writing bytes to the existing source.
        fd = os.open(path, os.O_WRONLY)
        os.close(fd)
    fd, temporary = tempfile.mkstemp(prefix=".kingdee-write-check-", dir=parent)
    try:
        os.close(fd)
    finally:
        os.unlink(temporary)


RULE_NAME = "KINGDEE_LAYOUT.md"


def _directory_rule_content():
    reference = official_layout_reference()
    rows = [
        "# 金蝶二开目录规范",
        "",
        "<!-- kingdee-mcp-layout: v1 -->",
        "",
        f"参考：苍穹开发助手 {reference['plugin_version']} 的标准 Gradle 模板。",
        "",
        f"- 按云：{reference['by_cloud']}",
        f"- 按应用：{reference['by_application']}",
        f"- Java 插件：{reference['java_plugin']}",
        "- 标准插件类型：" + "、".join(reference["plugin_types"]) + "。",
        "- 每次二开先做 MCP 开工检查：当前账套的 DCS 项目、远端仓库、本地 Git 根目录、分支、权限、解决方案、模块和应用均须一致。",
        "- code 下第一层是云标识，不是开发商标识。名称以实际金蝶工程为准，不使用示例或占位标识。",
        "- debug 模块只做调试，不放业务插件。字段、表单及插件绑定走金蝶元数据流程。",
        "- 本文件只约束目录，不代表工程已初始化、编译、构建或部署通过。",
        "",
    ]
    return "\n".join(rows)


def _ensure_directory_rule(root):
    import os
    import tempfile

    destination = root / RULE_NAME
    expected = _directory_rule_content()
    created = False
    if destination.is_symlink() or destination.resolve() != destination:
        raise ValueError("目录规则路径被重定向，不读写该文件。")
    if not destination.exists():
        if _git(root, "ls-files", "--", RULE_NAME):
            raise ValueError("目录规则已被 Git 跟踪但工作区中缺失；不覆盖本地删除。")
        ignored = subprocess.run(["git", "-C", str(root), "check-ignore", "-q", "--", RULE_NAME],
                                 stdin=subprocess.DEVNULL, capture_output=True, timeout=8, check=False)
        if ignored.returncode != 1:
            raise ValueError("目录规则路径被 Git 忽略或无法核对，不自动写入。")
        fd, stage = tempfile.mkstemp(prefix=".kingdee-layout-", suffix=".tmp", dir=root)
        try:
            with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as stream:
                stream.write(expected)
                stream.flush()
                os.fsync(stream.fileno())
            try:
                os.link(stage, destination)
                created = True
            except FileExistsError:
                pass
        finally:
            os.unlink(stage)
    if not destination.is_file() or destination.is_symlink() or destination.resolve() != destination:
        raise ValueError("已有目录规则不是仓库根目录中的普通文件，未覆盖。")
    try:
        content = _text(destination, root)
    except (ValueError, UnicodeError):
        raise ValueError("目录规则不可读或不是有效文本，未覆盖。") from None
    if content.strip() != expected.strip():
        raise ValueError("已存在的 KINGDEE_LAYOUT.md 与当前官方模板规则不一致；未覆盖，暂停开发。")
    return {"path": str(destination), "created": created, "valid": True,
            "template_version": TEMPLATE_VERSION}


def check_development(config, project="", repository_url="", branch="", worktree="",
                      solution="", module="", source_file="", confirm_solution=False):
    core = {"project": project, "repository_url": repository_url, "branch": branch, "worktree": worktree}
    selection = {"solution": solution, "module": module, "source_file": source_file}
    result = {"ready_for_local_development": False, "ready_to_push": False, "verified": [],
              "no_saved_binding": True, "official_template": official_layout_reference()}
    if (any(len(value) > 700 or value != value.strip() for value in [*core.values(), *selection.values()])):
        return dict(result, message="配置过长或包含前后空格。")
    missing = [k for k, v in core.items() if not v]
    if missing:
        return dict(result, missing=missing, message="每次二开先提供实际环境的 DCS 项目编号、项目仓库、分支和本地仓库根目录。仅提供本地路径不能通过校验。")
    if (not re.fullmatch(r"P\d{8}-\d{1,10}", project)
            or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._/-]{0,140}", branch)
            or ".." in branch or "//" in branch):
        return dict(result, message="DCS 项目编号或 Git 分支格式不正确。")
    try:
        expected = _origin(repository_url)
        local = inspect_workspace({"project": project, "repo": repository_url, "branch": branch, "worktree": worktree})
        result["verified"].append("本机 Git 根目录、当前分支、拉取与推送 origin")
        repos, stamp = _linked_dcs(config, project)
        matches = []
        for candidate in repos:
            try:
                matches.append(_origin(candidate))
            except (ValueError, TypeError):
                continue
        if expected not in matches:
            return dict(result, message="本地仓库不是当前账套下该 DCS 项目绑定的仓库。未开始开发。")
        result["verified"].append("当前 MCP 数据中心的实际 DCS 项目仓库（Ego 只读证据，不是 MCP 业务验收）")
        # The checkout may have changed during the live DCS read.
        local = inspect_workspace({"project": project, "repo": repository_url, "branch": branch, "worktree": worktree})
        root = Path(worktree)
        result.update(project=project, branch=branch, worktree=worktree, checked_at=stamp,
                      modules=local["modules"], directory_rule={"path":str(root/RULE_NAME),"valid":False})
        result["directory_rule"] = _ensure_directory_rule(root)
        if not local["source_layout_ready"]:
            return dict(result, message="项目仓库一致，但没有识别到标准 Gradle 源码模块。请先用金蝶开发助手初始化或导入解决方案，再复核；不要手建目录冒充模块。")
        if not all(selection.values()) or not confirm_solution:
            return dict(result, message="请先确认解决方案、Gradle 模块和相对源码路径，再重新检查。需要新建解决方案时，先明确名称和目标应用，再走金蝶标准工程生成流程。")
        picked = next((m for m in local["modules"] if m["id"] == module and m["solution_folder"] == solution), None)
        if picked is None:
            return dict(result, message="所选解决方案和模块不在同一个已识别的金蝶工程中。")
        root = Path(worktree)
        path, parent, package = _source_location(root, picked, source_file)
        _write_probe(path, parent)
        result["verified"].append("解决方案、模块、目标源码位置及本地实际写入权限")
        _receive_probe(root, branch)
        result["verified"].append("远端分支存在且 Git 推送预检通过（未推送）")
        return dict(result, ready_for_local_development=True, solution=solution, module=module,
                    source_path=str(path), java_package=package, application=source_file.replace("\\", "/").split("/")[0],
                    message="可在此文件位置开始本地二开。真正推送仍须单独确认受保护分支权限和交付范围。")
    except ValueError as exc:
        error = str(exc) if type(exc) is ValueError and any("\u4e00" <= ch <= "\u9fff" for ch in str(exc)) else "本地或平台校验失败。"
        return dict(result, message=error)
    except (OSError, subprocess.SubprocessError, TypeError, KeyError):
        return dict(result, message="无法访问目录、无本地写权限或平台查询超时。未通过开工检查。")


def register_workspace_tool(mcp, config, root):
    @mcp.tool(name="get_local_development_workspace")
    def get_local_development_workspace(project: str = "", repository_url: str = "",
                                        branch: str = "", worktree: str = "", solution: str = "",
                                        module: str = "", source_file: str = "",
                                        confirm_solution: bool = False) -> dict:
        """每次金蝶二开前检查本地仓库、实际环境的 DCS 仓库绑定、明确的解决方案及源码位置。
        source_file 是相对于已选模块 Java 包根的路径（如实际应用标识/plugin/form/Example.java）。
        只有 ready_for_local_development=true 才能在返回位置写源码。无参数列出必填项。
        仓库绑定通过后，缺失时仅创建仓库根目录 KINGDEE_LAYOUT.md，已有则校验、不覆盖。不保存绑定、不生成工程、不提交或推送；当前 DCS 项目绑定通过 Ego 获取只读证据。
        """
        return check_development(config, project, repository_url, branch, worktree,
                                 solution, module, source_file, confirm_solution)
