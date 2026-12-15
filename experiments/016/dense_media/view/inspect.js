"use strict";

// The origin is always top left. All rendered rectangles use exclusive right/bottom edges.
const W = 1280, H = 720;
const states = {same:"一致", different:"枠差", hidden:"非可視"};
const pad = (n, digits = 2) => String(n).padStart(digits, "0");
const anchor = (s, item) => "#s" + s.scene + "-i" + item.index;
const initial = s => s.items.find(o => o.state !== "same") || s.items[0];
const percent = x => (x * 100).toFixed(2) + "%";

function resolveItem(scenes, hash) {
    const pair = /^#s(\d+)-i(\d+)$/.exec(hash);
    if (!pair) return null;
    const scene = scenes.find(s => s.scene === Number(pair[1]));
    const item = scene && scene.items.find(o => o.index === Number(pair[2]));
    return item ? {scene,item} : null;
}

function geometry(item, zoom) {
    const [x,y,w,h] = item.coco;
    const extra = item.bop ? 1 : 0;
    const coco = [x,y,x+w+extra,y+h+extra];
    const bop = item.mask_edges;
    const [a,b,c,d] = bop || coco;
    const left = Math.min(x,a), top = Math.min(y,b);
    const right = Math.max(c,coco[2]), bottom = Math.max(d,coco[3]);
    const z = zoom ? Math.min(16,W/(1.5*(right-left)),H/(1.5*(bottom-top))) : 1;
    const clamp = (min,n,max) => Math.max(min,Math.min(n,max));
    const dx = clamp(0,(left+right-W/z)/2,W-W/z);
    const dy = clamp(0,(top+bottom-H/z)/2,H-H/z);
    return {bop,coco,z,dx,dy};
}

function start() {
    const el = id => document.getElementById(id);
    const text = (id, value) => { el(id).textContent = value; };
    const scenes = JSON.parse(el("data").textContent);
    let selection, zoom = false;
    for (const scene of scenes) {
        const option = document.createElement("option");
        option.value = scene.scene;
        option.textContent = pad(scene.scene,4) + "　" + scene.items.length + " 個体";
        el("scene").append(option);
    }

    function rectangle(id, coords, enabled) {
        const node = el(id);
        node.style.display = coords && enabled ? "" : "none";
        if (!coords) return;
        const [x,y,r,b] = coords;
        for (const [key,num] of Object.entries({x,y,width:r-x,height:b-y})) {
            node.setAttribute(key,num);
        }
    }

    function draw() {
        const {item} = selection;
        const {bop,coco,z,dx,dy} = geometry(item,zoom);
        Object.assign(el("rgb").style, {width:z*100+"%", left:-100*dx*z/W+"%", top:-100*dy*z/H+"%"});
        el("layer").setAttribute("viewBox",[dx,dy,W/z,H/z].join(" "));
        rectangle("bop",bop,el("showBop").checked);
        rectangle("coco",coco,el("showCoco").checked);
        el("fit").setAttribute("aria-pressed",String(!zoom));
        el("zoom").setAttribute("aria-pressed",String(zoom));
        text("scale", "全景比 " + z.toFixed(1) + "×");
    }

    function choose(next) {
        const {scene:s,item:o} = next;
        const i = scenes.indexOf(s);
        const table = el("objects");
        el("viewer").hidden = false;
        if (!selection || s !== selection.scene) {
            el("scene").value = String(s.scene);
            for (const [name,offset] of [["prev",-1],["next",1]]) {
                const adjacent = scenes[(i+offset+scenes.length)%scenes.length];
                el(name).href = anchor(adjacent,initial(adjacent));
            }
            el("raw").href = s.href;
            el("missing").hidden = true;
            el("rgb").src = s.href;
            el("rgb").alt = "場面 " + pad(s.scene,4) + " の合成画像";
            text("count","個体一覧　可視 " + s.visible + " / " + s.items.length);
            text("key","場面 " + pad(s.scene,6) + "　BOP フレーム " + s.frame + "　" + s.id);
            table.replaceChildren();
            for (const other of s.items) {
                const row = document.createElement("a");
                row.href = anchor(s,other);
                row.className = "row " + other.state;
                for (const val of ["#"+pad(other.index),other.label,percent(other.fraction),states[other.state]]) {
                    const cell = document.createElement("span");
                    cell.textContent = val;
                    row.append(cell);
                }
                table.append(row);
            }
        }
        selection = next;
        for (const link of document.querySelectorAll(".issue")) {
            link.setAttribute("aria-current",String(link.hash === anchor(s,o)));
        }
        for (const link of document.querySelectorAll(".thumb")) {
            link.setAttribute("aria-current",String(link.hash.startsWith("#s"+s.scene+"-")));
        }
        for (const [n,row] of Array.from(table.children).entries()) {
            row.setAttribute("aria-current",String(n === o.index));
            if (n === o.index) {
                if (row.offsetTop < table.scrollTop) table.scrollTop = row.offsetTop;
                if (row.offsetTop+row.offsetHeight > table.scrollTop+table.clientHeight)
                    table.scrollTop = row.offsetTop+row.offsetHeight-table.clientHeight;
            }
        }
        el("showBop").disabled = !o.bop;
        el("state").className = o.state;
        text("state",states[o.state]);
        text("name","#"+pad(o.index)+"　"+o.label+"　"+o.type);
        text("info","モデル "+o.model+"　COCO ID "+o.coco_id+"　可視 "+o.pixels.toLocaleString("ja-JP")+" px　"+percent(o.fraction));
        text("bopXY",o.bop ? o.bop.join(", ") : "可視画素なし");
        text("cocoXY",o.coco.join(", ")+(o.bop ? "" : " （参考）"));
        text("edges",o.mask_edges ? o.mask_edges.join(", ") : "なし");
        text("delta",o.delta ? o.delta.map(x => x>0 ? "+"+x : String(x)).join(", ")+" px　（左・上・右・下）" : "比較対象外");
        draw();
    }

    el("scene").onchange = event => {
        const scene = scenes.find(s => s.scene === Number(event.target.value));
        location.hash = anchor(scene,initial(scene));
    };
    el("rgb").onerror = () => { el("missing").hidden = false; };
    el("showBop").onchange = draw;
    el("showCoco").onchange = draw;
    el("zoom").onclick = () => { zoom = true; draw(); };
    el("fit").onclick = () => { zoom = false; draw(); };
    // Avoid reloading the page for file:// links. The fragment alone encodes the selection.
    window.addEventListener("hashchange", () => {
        const next = resolveItem(scenes,location.hash);
        if (next) choose(next);
    });
    document.addEventListener("click", e => {
        if (e.ctrlKey || e.metaKey || e.shiftKey || e.altKey) return;
        if (e.target.closest(".issue, .thumb") ||
            (e.target.closest("a.row") && window.matchMedia("(max-width:920px)").matches)) {
            el("viewer").scrollIntoView({block:"start"});
        }
    });
    const fallback = document.querySelector("a.issue").hash;
    choose(resolveItem(scenes,location.hash) || resolveItem(scenes,fallback));
}

if (typeof module !== "undefined") module.exports = {geometry,resolveItem,anchor,initial};
if (typeof document !== "undefined") start();
