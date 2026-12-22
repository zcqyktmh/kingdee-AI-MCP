
const t=await taskSpace("KingdeeAI 项目读取 "+Date.now());
const p=t.page("p1");
let stage="连接账套";
try {
  await p.goto(CONFIG.url,{timeout:16000});
  await p.waitForSelector(".xk-full-func-icon",{state:"visible",timeout:18000});
  stage="打开应用菜单";
  const xy=await p.evaluate(()=>{const r=document.querySelector(".xk-full-func-icon").getBoundingClientRect();return [r.x+r.width/2,r.y+r.height/2]});
  await p.mouse.click(...xy,{label:"打开应用菜单"});
  const search="loc=role:textbox[name='请输入应用/业务对象']";
  await p.waitForSelector(search,{state:"visible",timeout:6000});
  await p.fill(search,"项目管理");
  stage="定位协同开发项目";
  const route="[title='协同开发云>协同开发平台>项目管理']";
  await p.waitForSelector(route,{state:"visible",timeout:8000});
  await p.click(route,{label:"打开协同开发项目"});
  await p.waitForSelector('text="已关联项目"',{state:"visible",timeout:15000});
  stage="识别关联项目列表";
  await p.waitForFunction(()=>[...document.querySelectorAll("[title]")].some(e=>e.getClientRects().length&&/^P\d{8}-\d+$/.test(e.title)),undefined,{timeout:11000});
  const result=await p.evaluate(()=>{
    const visible=e=>e.getClientRects().length>0;
    const active=[...document.querySelectorAll("[title]")].filter(e=>visible(e)&&/^P\d{8}-\d+$/.test(e.title));
    const seen=new Map();
    for(const e of active) {
      const row=e.closest("[role=row],tr")||e.parentElement.parentElement;
      const c=[...row.children].map(q=>q.innerText.trim());
      const i=c.indexOf(e.title);
      if(i>=0&&c[i+6]==="已关联"&&c[i+10])seen.set(e.title,{code:e.title,name:c[i+1],branch:c[i+10]});
    }
    const tenants=[...document.querySelectorAll("[title]")].filter(e=>visible(e)&&e.getBoundingClientRect().top<80).map(e=>e.title);
    const tenant=tenants.find(x=>x.includes("蝶云本机开发"))||"";
    const inputs=[...document.querySelectorAll("input")].filter(visible).map(x=>x.value);
    const account=inputs.find(x=>/^\d{16,22}$/.test(x))||"";
    return {projects:[...seen.values()],tenant,account};
  });
  if(!result.projects.length) throw Error("没有读到已关联项目。确认 Ego 已登录，并核对列表或页面版本。");
  if(CONFIG.account&&CONFIG.account!==result.account) throw Error("页面数据中心与 MCP 配置不一致，已阻止绑定。");
  if(CONFIG.project) {
    if(!result.projects.some(x=>x.code===CONFIG.project))throw Error("项目不在当前已关联列表。");
    stage="打开项目仓库";
    await p.click('text="'+CONFIG.project+'"',{label:"读取项目仓库列表"});
    await p.waitForSelector('text="仓库路径"',{state:"visible",timeout:15000});
    await p.waitForFunction(()=>[...document.querySelectorAll("[title]")].some(x=>x.getClientRects().length&&/^https?:\/\/[^ ?#]+\.git$/.test(x.title)),undefined,{timeout:10000});
    result.repos=await p.evaluate(()=>[...new Set([...document.querySelectorAll("[title]")].filter(e=>e.getClientRects().length&&/^https?:\/\/[^ ?#]+\.git$/.test(e.title)).map(e=>e.title))]);
  }
  console.log("KDAI_SYNC "+JSON.stringify(result));
} catch(e) {
  console.log("KDAI_SYNC "+JSON.stringify({error:String(e.message).includes("数据中心与")?"页面数据中心与 MCP 配置不一致。":stage+"失败。请确认 Ego 已登录该环境，且账号能打开协同开发项目管理。"}));
} finally {await t.finish({keep:[]});}
