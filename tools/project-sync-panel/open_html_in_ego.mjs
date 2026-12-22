const name="KingdeeAI MCP 配置页";
const existing=(await listTaskSpaces()).find(x=>x.name===name);
const t=existing?.ownership==="user"?await claimTaskSpace(existing.id):
        existing?.ownership==="agent"?await taskSpace(existing.id):await taskSpace(name);
const pages=await t.pages();
const tabs=await t.tabs();
const p=pages[0]??(tabs[0]?await t.adopt(tabs[0].page):await t.newPage());
await p.goto("http://127.0.0.1:18746/",{timeout:10000});
await p.waitForSelector("#account-setup",{state:"visible",timeout:8000});
console.log({space:t.spaceId, result:"HTML loaded"});
await t.finish({keep:[p.label]});
