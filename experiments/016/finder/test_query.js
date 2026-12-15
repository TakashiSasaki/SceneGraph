"use strict";
const assert = require("node:assert/strict");
const fs = require("node:fs");
const crypto = require("node:crypto");
const path = require("node:path");
const vm = require("node:vm");
const {searchEvidence:search} = require("./query.js");
const dir = path.join(__dirname,".local");
const html = fs.readFileSync(path.join(dir,"index.html"),"utf8");
const catalogue = fs.readFileSync(path.join(dir,"catalog.json"));
const receipt = JSON.parse(fs.readFileSync(path.join(__dirname,"receipt.json")));
for (const [name,data] of [["catalog.json",catalogue],["index.html",html]])
  assert.equal(crypto.createHash("sha256").update(data).digest("hex"),receipt.files[name]);
const rows = JSON.parse(catalogue);
assert.equal(rows.length,3349);
const ego = {family:"室内・手元",clip:"ego_7115c084e3af"};
assert.equal(search(rows,"箱を最後に見た場所",ego)[0].t,18967);
assert.equal(search(rows,"箱を最後に見た場所",{...ego,seconds:13})[0].t,12267);
assert(search(rows,"箱の中身",ego).every(r=>r.route.at(-1)==="箱" && r.model==="R2-geo"));
assert.throws(()=>search(rows,"箱",{seconds:2}));
assert.throws(()=>search(rows,"箱",{clip:ego.clip,seconds:-1}));
assert.equal(search(rows,"MEMORY",{family:"本棚"}).length,1);
assert.equal(search(rows,"第２巻",{family:"本棚"}).length,31);
assert.deepEqual(search(rows,"配置371 高解像度",{family:"箱の個数"}).map(r=>r.count).sort(),[2,9]);
assert.equal(search(rows,"砂糖",{family:"日用品"}).length,6);
assert.equal(search(rows,"保留",{family:"日用品"}).length,30);
const sample={family:"仮の収納履歴",clip:"u05"};
assert.equal(search(rows,"小瓶候補B").length,0);
assert.equal(search(rows,"小瓶",sample).length,2);
const [b]=search(rows,"小瓶候補B",sample);
assert.equal(b.t,16399.897);
assert.equal(b.lead.place,"低い棚の下段");
assert.equal(b.lead.t,22199.988);
assert(!search(rows,"小瓶候補B",{...sample,seconds:17})[0].lead);
assert.equal(search(rows,"小瓶候補B",{...sample,seconds:10}).length,0);
const view = html.match(/<script>([\s\S]+)<\/script>/)[1];
assert(view.includes(fs.readFileSync(path.join(__dirname,"query.js"),"utf8")));
assert(!view.includes("/*SEARCH_ROWS*/"));
// Exercise the generated UI with a minimal event/DOM test double, no browser or web requests.
class Node {
  constructor(tag) {this.tag=tag;this.children=[];this.value="";}
  setAttribute(k,v) {this[k]=v;}
  appendChild(n) {this.children.push(n);}
  replaceChildren(){this.children=[];}
  set src(s) {this.url=s;this.naturalWidth=640;this.naturalHeight=480;this.onload();}
  get src() {return this.url;}
}
const elements={};
const document={
  getElementById:id=>elements[id]??=(new Node(id)),
  createElement:tag=>new Node(tag), createElementNS:(_,tag)=>new Node(tag)
};
const ctx=vm.createContext({document,Image:Node});
vm.runInContext(view,ctx);
const examples=elements.examples.children;
assert.equal(examples.length,7);
let links=0;
function inspect(e) {
  if (e.href) {
    assert(!/^\w+:/.test(e.href));
    assert(fs.existsSync(path.resolve(dir,decodeURIComponent(e.href.split("#")[0]))),e.href);
    links++;
  }
  e.children.forEach(inspect);
}
for(const item of examples) {
  item.onclick();
  assert(elements.cards.children.length>0,item.textContent);
  inspect(elements.cards);
}
assert(links>100);
const start = elements.cards.children.length;
elements.more.onclick();
assert.equal(elements.cards.children.length,start+9);
elements.q.value="存在を確認していない品名";
elements.go.onclick();
assert.equal(elements.cards.children.length,0);
assert(elements.info.textContent.includes("判断できません"));
console.log("Verified search, time bounds, 7 examples, local links:",links);
