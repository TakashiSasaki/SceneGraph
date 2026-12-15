"use strict";
// Plain Node. Exercise the exact route, scoring and HTML functions without launching a browser.
const fs=require("node:fs"),path=require("node:path"),assert=require("node:assert/strict");
const {createHash}=require("node:crypto");
require("./evidence.js");
const v=require("./review.js");
const {frames,cases}=globalThis.reviewData;
const content=f=>fs.readFileSync(path.join(__dirname,f),"utf8");
const html=content("index.html");
assert(!/\b(?:href|src)=["'](?:https?:|data:|\/\/)/i.test(html));
for(const x of html.matchAll(/(?:href|src)="([^"]+)"/g)){
  if(x[1].startsWith("#")) assert.equal(v.page(v.parse(x[1])),x[1]);
  else assert(fs.existsSync(path.join(__dirname,x[1])),x[1]);
}
for(const x of content("review.js").matchAll(/el\("([^"]+)"\)/g)) assert(html.includes('id="'+x[1]+'"'));
for(const [fid,s] of Object.entries(frames)){
  const bytes=fs.readFileSync(path.resolve(__dirname,v.path(fid)));
  assert.equal(createHash("sha256").update(bytes).digest("hex"),s.sha256);
  assert.equal(bytes.readUInt32BE(16),640);
  assert.equal(bytes.readUInt32BE(20),480);
}
const maps=Object.fromEntries(Object.entries(v.sources).map(([key,[source]])=>[source,key]));
const states=new Set();
const rows=content("queries.tsv").trimEnd().split("\n").slice(1);
assert.equal(rows.length,5292);
for(const line of rows){
  const [cond,clip,q,yes,last,count,fid,id,iou,top,latest,top3,last3]=line.split("\t");
  const [group,job,level,method,alias,gate,mode]=cond.split("/");
  const s={source:maps[group+"/"+job],method,gate,mode,clip,q:+q,rank:1};
  const r=v.result(s);
  assert.deepEqual(v.parse(v.page(s)),s);
  assert.equal(r.count,+count);
  assert.equal(r.item?.fid??"",fid);
  assert.equal(String(r.id??""),id);
  assert.equal(r.last??"",last);
  assert.equal(r.hit,top==="1");
  assert.equal(r.latest,latest==="1");
  if(iou)assert(Math.abs(r.overlap-Number(iou))<1.e-10);
  const cards=r.ids.map((n,i)=>v.result({...s,rank:i+1}));
  assert.equal(cards.some(a=>a.hit),top3==="1");
  assert.equal(cards.some(a=>a.latest),last3==="1");
  if(yes==="0")assert.equal(r.overlap,null);
  assert(v.focus(s).includes(r.message));
  assert.equal((v.strip(s).match(/<img /g)||[]).length,8);
  assert.equal((v.comparison(s).match(/<a /g)||[]).length,3);
  states.add(r.message);
}
assert.equal(Object.keys(cases).length,rows.length);
assert.equal(states.size,6);
const totals=content("totals.tsv").trimEnd().split("\n").slice(1);
assert.equal(totals.length,84);
for(const line of totals){
  const [cond,n,held,top,mismatch,latest,third,latethird,un,offered]=line.split("\t");
  const [group,job,level,method,alias,gate,mode]=cond.split("/");
  const s={...v.first,source:maps[group+"/"+job],method,gate,mode};
  const table=v.matrix(s);
  assert.deepEqual(table.nums,[+top,+latest,+held,+offered]);
  assert.equal((table.h.match(/<td>/g)||[]).length,63);
}
assert.equal(v.parse("#__proto__/siglip/photo/recent/y049/2/1"),v.first);
assert(!v.escape("<svg onload='x'>").includes("<"));
assert.deepEqual(v.matrix(v.first).nums,[15,3,0,11]);
assert.deepEqual(v.matrix(v.parse("#gemma/fusion/photo/score/y049/3/1")).nums,[12,1,2,5]);
console.log("OK: 24 PNG hashes, 5292 cases, 84 aggregate views, 6 outcomes");
