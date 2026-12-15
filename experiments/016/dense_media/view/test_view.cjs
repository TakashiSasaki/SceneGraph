"use strict";
// Exercise routing and SVG geometry locally in Node. No remote modules or browser.
const assert = require("node:assert/strict");
const path = require("node:path");
const fs = require("node:fs");
const view = require("./inspect.js");
const html = fs.readFileSync(path.join(__dirname,"index.html"),"utf8");
const json = html.match(/<script id="data" type="application\/json">([\s\S]*?)<\/script>/)[1];
const scenes = JSON.parse(json);
const visited = new Set();
const limits = [1280,720];
for (const s of scenes) {
    for (const item of s.items) {
        const route = view.anchor(s,item);
        visited.add(route);
        const resolved = view.resolveItem(scenes,route);
        assert.equal(resolved.scene,s);
        assert.equal(resolved.item,item);
        for (const zoom of [false,true]) {
            const g = view.geometry(item,zoom);
            const origin = [g.dx,g.dy];
            if (!zoom) assert.equal(g.z,1);
            assert.ok(g.z >= 1 && g.z <= 16);
            if (item.state === "hidden") {
                assert.equal(g.bop,null);
                assert.ok(Math.abs(g.coco[2]-g.coco[0]-item.coco[2]) < 1e-9);
            } else {
                assert.deepEqual(g.coco.map((n,i) => n-g.bop[i]),item.delta);
            }
            for (const box of [g.coco,g.bop].filter(Boolean)) {
                for (const i of [0,1]) {
                    const edge = origin[i]+limits[i]/g.z;
                    assert.ok(origin[i] >= 0 && edge <= limits[i]+1e-9);
                    assert.ok(origin[i] <= box[i] && box[i] < box[i+2] && box[i+2] <= edge+1e-9);
                }
            }
        }
    }
}
assert.equal(visited.size,696);
assert.equal(view.resolveItem(scenes,"#gallery"),null);
assert.equal(view.resolveItem(scenes,"#s877-i41"),null);
const matches = cls => [...html.matchAll(new RegExp('<a class="'+cls+'[^"]*" href="(#[^"]+)"','g'))]
    .map(result => ({hash:result[1],setAttribute(){}}));
const issues = matches("issue"), gallery = matches("thumb");
assert.equal(issues.length,8);
assert.equal(gallery.length,32);
assert.equal(new Set(gallery.map(a => view.resolveItem(scenes,a.hash).scene)).size,32);
for (const a of [...issues,...gallery]) assert.ok(visited.has(a.hash));

// Minimal DOM substitute. Missing IDs, stale links or an SVG left on a hidden item fail.
function node() {
    return {style:{}, children:[], attrs:{}, checked:true, setAttribute(k,v){this.attrs[k]=v;},
            replaceChildren(){this.children=[];}, append(n){this.children.push(n);}};
}
const elements = new Map([...html.matchAll(/\bid="([^"]+)"/g)].map(m => [m[1],node()]));
const el = key => elements.get(key);
el("data").textContent = json;
const events = {};
const location = {hash:""};
const document = {getElementById:el, createElement:node, querySelector:()=>issues[0],
                  querySelectorAll:q=>q===".issue" ? issues : gallery, addEventListener(){}};
const window = {addEventListener(name,cb){events[name]=cb;}};
require("node:vm").runInNewContext(fs.readFileSync(path.join(__dirname,"inspect.js"),"utf8"),
                                    {document,window,location});
assert.equal(el("scene").value,"700");
for (const route of visited) {
    const {scene,item} = view.resolveItem(scenes,route);
    location.hash = route;
    events.hashchange();
    assert.equal(el("raw").href,scene.href);
    assert.equal(el("rgb").src,scene.href);
    assert.equal(el("objects").children.length,scene.items.length);
    assert.equal(el("objects").children[item.index].attrs["aria-current"],"true");
    assert.equal(el("bop").style.display,item.pixels ? "" : "none");
    assert.equal(el("coco").style.display,"");
    assert.ok(visited.has(el("next").href) && visited.has(el("prev").href));
}
el("showCoco").checked = false;
el("showCoco").onchange();
assert.equal(el("coco").style.display,"none");
el("zoom").onclick();
assert.notEqual(el("rgb").style.width,"100%");
el("fit").onclick();
assert.equal(el("rgb").style.width,"100%");
console.log("Verified 696 routes, both zoom levels, 32 scene links, 8 shortcuts and DOM state.");
