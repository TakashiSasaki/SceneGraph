"use strict";
const fs=require("node:fs"), path=require("node:path"),assert=require("node:assert/strict");
const {ranked,methodNames,setup}=require("./review.js");
const file=rel=>fs.readFileSync(path.join(__dirname,rel),"utf8");
const data=JSON.parse(file(".local/data.js").slice("window.OBS=".length).trim().slice(0,-1));
const [head,...lines]=file("../shared_ties/reports/cases.tsv").trim().split(/\r?\n/);
const keys=head.split("\t");
assert.equal(lines.length,960);
let n=0;
for(const line of lines) {
 const fields=line.split("\t"),row=Object.fromEntries(keys.map((k,i)=>[k,fields[i]]));
 const result=ranked(data,row.condition,row.id,row.method);
 assert(methodNames[row.condition]);
 assert.equal(result.slice(0,3).map(h=>h.frame).join("|")||"-",row.top3);
 assert.equal(result.length,Number(row.frames));
 const ref=data.queries.find(q=>q.id===row.id).refs;
 const i=result.findIndex(h=>ref.includes(h.frame));
 assert.equal(i===-1?"-":String(i+1),row.rank);
 for(const h of result) {
   assert(data.sources[h.task]);assert(data.frames[h.frame]);
   if(h.box){
     assert(h.box.length===4 && h.box.every(x=>Number.isFinite(x)&&x>=0&&x<=1));
     assert(h.box[2]>h.box[0] && h.box[3]>h.box[1]);
   }
 }
 n+=result.length;
}
class Element {
 constructor(tag){this.tag=tag;this.style={};this.kids=[];}
 append(...args){this.kids.push(...args);}
 replaceChildren(...args){this.kids=[...args];}
 *all(){yield this;for(const c of this.kids)if(c instanceof Element)yield* c.all();}
 showModal(){this.open=true;}
 play(){return Promise.resolve();}
 pause(){this.paused=true;}
 removeAttribute(k){delete this[k];}
 load(){}
}
const elements=Object.fromEntries([...file("index.html").matchAll(/<(\w+) [^>]*\bid="([^"]+)"/g)].map(m=>[m[2],new Element(m[1])]));
const $=id=>{assert(elements[id],"Missing element "+id);return elements[id];};
global.location={search:""};
global.document={getElementById:$,createElement:tag=>new Element(tag)};
$("max").value="3";
setup(data);
assert.equal($("q").kids.length,12);
assert.equal($("left").kids.length,16);
assert($("ref").hidden);
const cards=key=>$(key).kids.filter(c=>c.tag==="article");
const first=cards("b")[0];
assert(first);
const start=[...first.all()].find(e=>e.tag==="button");start.onclick();
assert($("player").open);
assert.equal($("vid").src,"preview/.local/n01_00000617.mp4");
$("anchor").onclick();
assert($("vid").paused);
assert.equal($("vid").currentTime,data.frames["n01:00000617"].offset/1000);
assert($("original").href.endsWith("#t=20.587"));
$("player").onclose();
assert(!$("vid").src);
$("cycle").onclick();
assert.equal($("left").value,"R3-Q");
$("q").value="n03-q02";$("q").onchange();
assert.equal(cards("a").length,0);
$("q").value="n03-q04";$("reveal").checked=true;$("reveal").onchange();
assert(!$("ref").hidden);
assert($("alert").textContent.includes("確定できません"));
for(const q of data.queries)for(const tie of ["full_english","id","full_ja","full_wrap","full_name"]){
 $("q").value=q.id;$("tie").value=tie;
 for(const arm of Object.keys(methodNames)){
   $("left").value=arm;$("left").onchange();
   assert.equal(cards("a").length,Math.min(3,ranked(data,arm,q.id,tie).length));
 }
}
console.log(lines.length,"rankings,",n,"distinct frame positions, controls and time links verified");
