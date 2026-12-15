"use strict";

const fs = require("node:fs");
const assert = require("node:assert/strict");
const ui = require("./review.js");
const {tiny,grid} = JSON.parse(fs.readFileSync(0,"utf8"));
const {e,v,f} = ui.resolve(tiny,"#video_123/0/30");
const opts = {gt:true, det:true, scope:"all"};
assert.equal(f,30);
assert.equal(ui.initial(e,v),0);
assert.equal(ui.resolve(tiny,"#video_123/2").f,45);
assert.equal(ui.resolve(tiny,"#video_123/0/invalid").f,0);
assert.equal(ui.videoAt(v,30),"v.mp4#t=1.045080");
assert.equal(ui.matches(e,{diff:true}),true);
assert.equal(ui.matches(e,{outcome:"split",arm:"grouped-30"}),true);
assert.equal(ui.matches(e,{outcome:"geometry",arm:"grouped-30"}),false);
assert.equal(ui.matches(e,{outcome:"both",arm:"grouped-20"}),true);
assert.equal(ui.matches(e,{outcome:"one",arm:"grouped-20"}),false);
assert.equal(ui.matches(e,{outcome:"failed",arm:"single-20"}),true);
assert.equal(ui.matches(e,{search:"123 / 0"}),true);
assert.equal(ui.matches(e,{verb:"pretend"}),false);
const html = ui.panels(tiny,e,v,30,opts);
assert.match(html,/A → B/);
assert.match(html,/B → A/);
assert.match(html,/IoU 1.000/);
assert.match(html,/&lt;script&gt;bad/);
assert.doesNotMatch(html,/<script>/);
assert.equal((html.match(/class="panel result"/g)||[]).length,4);
assert.match(ui.panels(tiny,e,v,15,opts),/検出の対象外/);
assert.doesNotMatch(ui.panels(tiny,e,v,30,{...opts,gt:false}),/class="box public/);
const focused = ui.panels(tiny,e,v,30,{...opts,scope:"pair"});
assert.doesNotMatch(focused,/<b>n5 /); // hide the nonparticipant overlay, retain its row below
assert.match(focused,/<td>n5<\/td>/);
assert.equal(ui.frameState(e,0,v.images[0],v.images[0].arms["grouped-30"]),"Aだけ");
assert.equal(ui.frameState(e,30,v.images[30],v.images[30].arms["grouped-30"]),"Bだけ");
assert.equal(ui.frameState(e,60,v.images[60],v.images[60].arms["single-30"]),"区間外 · 参考");

// Check all real sample references using no-detection controls in memory.
const visited = new Set(), shots = new Set();
assert.equal(grid.events.length,70);
assert.equal(grid.events.filter(x=>ui.matches(x,{verb:"pretend"})).length,8);
for (const event of grid.events) {
  const clip = grid.clips[event.clip];
  const n = ui.initial(event,clip);
  const section = ui.detail(grid,event,clip,n);
  assert(section.includes(ui.videoAt(clip,n)));
  assert(section.includes(clip.images[n].src));
  for (const point of event.arms["grouped-30"].sampled) {
    assert(section.includes(ui.videoAt(clip,point)));
    assert(section.includes(ui.route(event,point)));
  }
  const path = ui.route(event,n);
  assert(ui.entry(event,clip,event,grid.conditions).includes(path));
  assert(!visited.has(path));
  visited.add(path);
  if (!event.arms["single-30"].sampled.length) {
    assert.equal(n, event.clip==="video_3680"?195:255);
    assert.match(section,/検出用の標本はありません/);
  }
  for (const [number,shot] of Object.entries(clip.images)) {
    const k=Number(number), addr=ui.route(event,k);
    assert.equal(ui.resolve(grid,addr).f,k);
    assert(section.includes(`value="${k}"`));
    if (shots.has(shot.src)) continue;
    shots.add(shot.src);
    const view=ui.panels(grid,event,clip,k,opts);
    assert(view.includes(shot.src));
    assert.equal((view.match(/class="panel result"/g)||[]).length,shot.sampled?4:0);
  }
}
assert.equal(shots.size,1204);

// Exercise binding, filtering and metadata-delayed seeking without opening a browser.
const docText=fs.readFileSync("index.html","utf8");
const ids=new Set(Array.from(docText.matchAll(/\bid="([^"]+)"/g),m=>m[1]));
const elements={};
function getElementById(id) {
  if (!ids.has(id)) assert(elements.detail.innerHTML.includes(`id="${id}"`));
  elements[id] ??= {checked:false,value:"",innerHTML:"",querySelectorAll:()=>[],
    querySelector:()=>null,pause(){},readyState:0};
  return elements[id];
}
const win={location:{hash:"#video_123/0/30"}, addEventListener:(name,fn)=>{win[name]=fn;}};
ui.mount(tiny,{getElementById},win);
assert.equal(elements.app.hidden,false);
assert.equal(elements.empty.hidden,true);
assert.equal(elements.count.textContent,"4 / 4 件");
elements.player.onloadedmetadata();
assert.equal(elements.player.currentTime,1.04508);
elements.frame.value="15";
elements.frame.onchange();
assert.equal(win.location.hash,"#video_123/0/15");
elements.player.readyState=1;
win.hashchange();
assert.equal(elements.player.currentTime,.52254);
elements.verb.value="pretend";
elements.verb.oninput();
assert.equal(win.location.hash,"#video_123/2/45");
win.hashchange();
assert.match(elements.detail.innerHTML,/実際に入れた動作には数えません/);
elements.search.value="no such id";
elements.search.oninput();
assert.equal(elements.report.hidden,true);
elements.clear.onclick();
assert.equal(elements.report.hidden,false);
console.log(`Node verified ${visited.size} actions, ${shots.size} still links, per-frame routes and controls`);
