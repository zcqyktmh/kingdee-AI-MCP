"use strict";
const $=id=>document.getElementById(id);
const token=document.querySelector('meta[name="local-token"]').content;
let busy=false, previewId="", savedTarget=null;
function winPath(s){return (s||"").trim().replaceAll("/","\\").replace(/[\\]+$/,"").toLowerCase();}
function savedMatches(s){return Boolean(savedTarget?.worktree&&s.project===savedTarget.project&&s.repo===savedTarget.repo&&s.branch===savedTarget.branch&&winPath($("worktree").value)===winPath(savedTarget.worktree));}
function opts(id,list,hint) {
  const el=$(id); el.replaceChildren(new Option(hint,""));
  for(const [value,label] of list)el.add(new Option(label,value));
  refresh();
}
function flash(text,error=false){$("message").textContent=text;$("message").classList.toggle("error",error)}
function scope(){return {project:$("project").value,repo:$("repo").value,branch:$("branch").value}}
function refresh(){
  for(const id of ["project","repo","branch"])$(id).disabled=busy||$(id).options.length<2;
  $("connect").disabled=busy;
  for(const id of ["profile","save-config","reload-config","add-profile"]) if($(id))$(id).disabled=busy;
  $("save-target").disabled=busy||!$("worktree").value.trim()||Object.values(scope()).some(x=>!x)||Boolean(savedMatches(scope()));
  $("saved-target").textContent=savedTarget?("已保存："+(savedTarget.name||savedTarget.project)+" · "+savedTarget.repo.split("/").at(-1)+" → "+savedTarget.branch+(savedTarget.worktree?" · "+savedTarget.worktree:"")):"当前账套尚未保存推送目标。";
  $("preview").disabled=busy||!savedMatches(scope())||!$("files").value.trim();
  $("push").disabled=busy||!previewId;
  const s=scope();
  $("destination").textContent=s.repo?(s.repo+(s.branch?" → "+s.branch:"")):"未选择同步目标。";
}
function clearPreview(){previewId="";$("diff").hidden=true;$("diff").textContent="";refresh()}
async function api(route,data){
  const r=await fetch("/api/"+route,{method:"POST",headers:{"Content-Type":"application/json","X-Local-Token":token},body:JSON.stringify(data)});
  const out=await r.json();
  if(!r.ok)throw new Error(out.error||"操作未完成");
  return out;
}
async function run(label,fn){
  if(busy)return;
  busy=true;refresh();flash(label);
  try{await fn()}catch(e){flash(e.message,true)}finally{busy=false;refresh()}
}
async function branches(preferred,strict=false){
  const target=scope(), result=await api("branches",{project:target.project,repo:target.repo});
  opts("branch",result.branches.map(b=>[b,b+(b===result.default?"（平台默认）":"")]),"请选择目标分支");
  if(preferred&&result.branches.includes(preferred))$("branch").value=preferred;
  else if(!strict&&result.branches.includes(result.default))$("branch").value=result.default;
  if(strict&&!$("branch").value)flash("已保存的分支已不存在，请重新选择并保存。",true);
  else if(strict)flash("已恢复并核对当前账套的推送目标。");
  else flash(result.branches.length?"选择目标分支后，请点「保存推送目标」。":"仓库还没有可选分支。");
}
$("connect").onclick=()=>run("正在读取账套关联项目…",async()=>{
  clearPreview();opts("project",[],"正在读取…");opts("repo",[],"先选项目");opts("branch",[],"先选仓库");
  const result=await api("connect",{});
  $("env").textContent=[result.tenant,result.account].filter(Boolean).join(" · ")||"当前配置账套";
  savedTarget=result.saved_target;
  $("worktree").value=savedTarget?.worktree||"";
  opts("project",result.projects.map(p=>[p.code,p.name+" · "+p.code]),"请选择项目");
  if(savedTarget&&result.projects.some(p=>p.code===savedTarget.project)){
    $("project").value=savedTarget.project;
    await repositories(true);
  }else if(savedTarget)flash("已保存的项目不在当前账套关联列表，请重新选择并保存。",true);
  else flash("已读取 "+result.projects.length+" 个关联项目。");
});
$("project").onchange=()=>{
  clearPreview();opts("repo",[],"请选择仓库");opts("branch",[],"先选仓库");
  if(!$("project").value)return;
  run("正在读取项目绑定仓库…",()=>repositories(false));
};
async function repositories(restore){
  const result=await api("repos",{project:$("project").value});
  opts("repo",result.repos.map(r=>[r,r.split("/").at(-1)]),"请选择仓库");
  if(restore){
    if(!result.repos.includes(savedTarget.repo)){flash("已保存的仓库未绑定到当前项目，请重新选择并保存。",true);return;}
    $("repo").value=savedTarget.repo;await branches(savedTarget.branch,true);
  }else if(result.repos.length===1){$("repo").value=result.repos[0];await branches()}
  else flash(result.repos.length?"请选择绑定仓库。":"未找到可用 HTTPS 仓库。");
}
$("save-target").onclick=()=>run("正在保存推送目标…",async()=>{
  const out=await api("save-target",{...scope(),worktree:$("worktree").value});
  savedTarget=out.saved_target;
  $("worktree").value=savedTarget.worktree;
  clearPreview();
  flash("推送目标已保存。下次读取这个账套会自动恢复。");
});
$("repo").onchange=()=>{clearPreview();opts("branch",[],"请选择目标分支");if($("repo").value)run("正在读取仓库分支…",branches)};
$("branch").onchange=clearPreview;
$("worktree").oninput=clearPreview;
$("files").oninput=clearPreview;
$("preview").onclick=()=>run("正在读取远端差异，不会推送…",async()=>{
  clearPreview();
  const out=await api("preview",{...scope(),files:$("files").value});
  previewId=out.preview;
  $("diff").textContent=out.diff?("基线提交 "+out.base+"\n\n"+out.diff):"没有差异。";
  $("diff").hidden=false;
  flash(out.diff?"预览已生成。确认后才会向目标 GitLab 分支推送。":"源文件与目标分支一致。");
});
$("push").onclick=()=>{
  const target=scope();
  if(!previewId||!confirm("确认只向以下 GitLab 分支推送已预览的源码？\n\n"+target.repo+"\n分支："+target.branch))return;
  run("正在核对绑定、推送并回读提交…",async()=>{
    const key=previewId;
    previewId="";
    const out=await api("push",{...target,preview:key});
    flash("同步完成，远端提交："+out.commit.slice(0,12));
  });
};
refresh();

const publicKeys=["base_url","app_id","username","account_id"];
const privateKeys=["client_secret","gateway_identity"];
function showConfig(cfg){
  savedTarget=cfg.saved_target;
  $("worktree").value=savedTarget?.worktree||"";
  opts('profile',cfg.profiles.map(p=>[p.id,p.name]),'请选择账套');
  $('profile').value=cfg.selected;
  for(const k of publicKeys)$(k).value=cfg.fields[k]||"";
  for(const k of privateKeys){
    $(k).value="";
    $(k).placeholder=cfg.configured[k]?"已设置，留空保留":"未设置";
  }
  if(!cfg.fields.account_id)$("account-setup").open=true;
}
$("reload-config").onclick=()=>run("正在读取本机账套配置…",async()=>{
  showConfig(await api("config",{}));flash("已读取账套配置，密钥不显示。");
});
$("save-config").onclick=()=>run("正在保存账套配置…",async()=>{
  const values=Object.fromEntries([...publicKeys,...privateKeys].map(k=>[k,$(k).value]));
  showConfig(await api("save-config",values));
  clearPreview();opts("project",[],"请重新读取关联项目");opts("repo",[],"先选项目");opts("branch",[],"先选仓库");
  $("env").textContent="已保存，待读取关联项目";
  flash("账套配置已保存。现在可点击「读取关联项目」。");
});
function resetSelection(){
  clearPreview();opts("project",[],"请重新读取关联项目");opts("repo",[],"先选项目");opts("branch",[],"先选仓库");
  $("env").textContent="待读取当前账套的关联项目";
}
$("profile").onchange=()=>{const id=$("profile").value;if(!id)return;run("正在切换账套…",async()=>{
  showConfig(await api("select-profile",{id}));resetSelection();flash("已切换账套，请读取关联项目。");
});};
$("add-profile").onclick=()=>{
  const label=prompt("给这套账套配置起个名称");
  if(!label?.trim())return;
  run("正在另存账套…",async()=>{
    const values=Object.fromEntries([...publicKeys,...privateKeys].map(k=>[k,$(k).value]));
    showConfig(await api("add-profile",{...values,label}));resetSelection();flash("新账套已保存，可从下拉框切换。");
  });
};
api("config",{}).then(showConfig).catch(e=>flash(e.message,true));

$("handoff-template").onclick=()=>{
  const target=scope();
  if(!savedMatches(target)){flash("请先保存这个账套的推送目标。",true);return}
  const data={version:2,...target,worktree:savedTarget.worktree,
    files:$("files").value.split(/\r?\n/).map(x=>x.trim()).filter(Boolean)};
  const url=URL.createObjectURL(new Blob([JSON.stringify(data,null,2)+"\n"],{type:"application/json"}));
  const a=document.createElement("a");a.href=url;a.download="kingdeeai-plugin-handoff.json";a.click();
  setTimeout(()=>URL.revokeObjectURL(url),5000);
};
$("handoff-file").onchange=async()=>{
  const f=$("handoff-file").files[0];
  $("handoff-file").value="";
  if(!f)return;
  try{
    if(f.size>24000)throw new Error("交接单过大。");
    const data=JSON.parse(await f.text()), target=scope();
    if(!data||data.version!==2||!savedMatches(target)||winPath(data.worktree)!==winPath(savedTarget.worktree)||Object.keys(target).some(k=>!target[k]||target[k]!==data[k]))
      throw new Error("交接单与当前项目、仓库或分支不一致，请先选择对应目标。");
    if(!Array.isArray(data.files)
        ||data.files.length<1||data.files.length>100||data.files.some(x=>typeof x!=="string"||/[\r\n]/.test(x)))
      throw new Error("交接单格式不正确。");
    $("files").value=data.files.join("\n");
    clearPreview();flash("开发交接单已导入，请生成差异预览。");
  }catch(e){flash(e instanceof SyntaxError?"不是有效的交接单 JSON。":e.message,true)}
};
