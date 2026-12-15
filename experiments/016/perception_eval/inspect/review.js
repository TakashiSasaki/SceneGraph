"use strict";

const label = {book:"本", box:"箱", bottle:"ボトル", bag:"かばん", pen:"ペン"};
const names = {"grouped-30":"10語ずつ · 0.30", "grouped-20":"10語ずつ · 0.20",
               "single-30":"1語ずつ · 0.30", "single-20":"1語ずつ · 0.20"};
const verbs = {put:"入れる", take:"取り出す", pretend:"入れるふり"};
const states = {both:"同時に発見",left:"Aだけ",right:"Bだけ",split:"別々のコマ",
  none:"両方とも未対応",failed:"処理失敗",unlabelled:"機会なし · 両者の注釈なし",unsampled:"機会なし · 標本なし"};
const signs = {both:"●",left:"◐",right:"◐",split:"◇",none:"×",failed:"!",unlabelled:"–",unsampled:"–"};
const esc = s => String(s).replace(/[&<>"']/g, x => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"})[x]);
const time = us => (us / 1e6).toFixed(3) + "秒";
const nameOf = value => label[value] || value;
const key = e => e.clip + "/" + e.action;
const route = (e,f) => "#" + key(e) + "/" + f;
const link = (href,text) => `<a href="${esc(href)}" target="_blank" rel="noopener">${esc(text)} ↗</a>`;
const videoAt = (v,f) => v.src + "#t=" + (v.times[f]/1e6).toFixed(6);
const options = items => items.map(([k,s])=>`<option value="${esc(k)}">${esc(s)}</option>`).join("");
const frameIds = v => Object.keys(v.images).map(Number).sort((x,y)=>x-y);
const inEvent = (e,f) => e.start<=f && f<=e.end;
const title = e => {
  const [a,b] = e.pair.split("-").map(nameOf);
  return a+"を"+b+(e.verb==="take"?"から":"に")+verbs[e.verb];
};
const badge = state => `<span class="badge ${state}">${esc(states[state])}</span>`;

function matches(e, filter) {
  if (filter.verb && e.verb!==filter.verb || filter.pair && e.pair!==filter.pair) return false;
  if (filter.search && !key(e).includes(filter.search.toLowerCase().replace(/\s+/g,""))) return false;
  const arms = Object.values(e.arms);
  if (filter.diff && new Set(arms.map(a=>a.state==="both")).size===1) return false;
  const chosen = filter.arm ? [e.arms[filter.arm]] : arms;
  const k = filter.outcome;
  return !k || chosen.some(a => a.state===k || k==="one" && ["left","right"].includes(a.state)
    || k==="no" && !a.joint.length || k==="geometry" && a.either.length>0);
}

function initial(e,v) {
  const arms = Object.values(e.arms);
  // Shared first opportunity, never pick a favourable condition.
  return arms[0].joint[0] ?? arms[0].sampled[0] ?? frameIds(v).find(f=>inEvent(e,f)) ??
    frameIds(v).reduce((a,b)=>Math.abs(b-e.start)<Math.abs(a-e.start) ? b : a);
}

function resolve(data, hash) {
  const [cid,id,frame] = hash.replace(/^#/,"").split("/");
  const e = data.events.find(x=>x.clip===cid && String(x.action)===id) || data.events[0];
  const v = data.clips[e.clip];
  const f = key(e)===cid+"/"+id && /^\d+$/.test(frame) && v.images[Number(frame)] ?
    Number(frame) : initial(e,v);
  return {e,v,f};
}

function metrics(data) {
  const hits = data.conditions.map(c=>{
    const s = data.summary[c];
    return `<div class="metric"><span>${names[c]}</span><strong>${s.both_events}<small> / ${s.events}</small></strong>
      <div class="meter"><i style="width:${100*s.both_events/s.events}%"></i></div>
      <small>inside いずれか ${s.either_events}件</small></div>`;
  }).join("");
  return `<div class="metricLead"><b>同時に発見した動作</b><small>全${data.events.length}件を分母に集計<br>フィルターによらず固定</small></div>` + hits;
}

function entry(e,v,selected,conditions) {
  const flags = conditions.map(c=>{
    const state = e.arms[c].state;
    const text = names[c]+" "+states[state];
    return `<span class="${state}" title="${text}" aria-label="${text}">${signs[state]}</span>`;
  }).join("");
  return `<a href="${route(e,initial(e,v))}" ${key(e)===key(selected)?'aria-current="true"':""}>
    <span class="line"><b>${esc(title(e))}</b><span class="signs">${flags}</span></span>
    <span class="small">${esc(e.clip)} / ${e.action}　${time(v.times[e.start])}</span></a>`;
}

function frameLink(e,v,f,text,active) {
  return `<a class="jump" href="${route(e,f)}" title="コマ${f} · ${time(v.times[f])}"${active?' aria-current="true"':""}>${esc(text)}</a>`;
}
function statusTable(data,e,v,f) {
  const rows = data.conditions.map(c=>{
    const a = e.arms[c];
    const n = a.both[0] ?? a.joint[0] ?? a.sampled[0];
    const order = a.forward.map(i=>frameLink(e,v,i,"A→B",i===f))
      .concat(a.reverse.map(i=>frameLink(e,v,i,"B→A",i===f))).join(" ");
    return `<tr><th>${names[c]}</th><td>${badge(a.state)}</td>
      <td>${n!==undefined?frameLink(e,v,n,a.both.length+" / "+a.joint.length,n===f):"—"}</td>
      <td>${order || "—"}</td></tr>`;
  }).join("");
  return `<div class="scroll"><table><thead><tr><th>検出条件</th><th>区間の対応</th><th>同時 / 機会</th><th>幾何 inside</th></tr></thead>
    <tbody>${rows}</tbody></table></div>`;
}

function timeline(e,v,f) {
  const ids = frameIds(v);
  const inside = ids.filter(n=>inEvent(e,n));
  const entries = [...ids.filter(n=>n<e.start).slice(-1), ...inside, ...ids.filter(n=>n>e.end).slice(0,1)];
  if (!entries.includes(f)) entries.push(f);
  const shots = entries.sort((a,b)=>a-b).map(n=>{
    const image = v.images[n];
    const context = !inEvent(e,n);
    const kind = context ? (n<e.start?"区間前":"区間後") : image.sampled?"検出":"参考";
    return `<a class="shot ${context?'context':''}" href="${route(e,n)}"${n===f?' aria-current="true"':""}>
      <img src="${esc(image.src)}" alt="コマ${n}"><span>${n} · ${kind}</span><small>${time(v.times[n])}</small></a>`;
  }).join("");
  const choices = ids.map(n=>`<option value="${n}"${n===f?" selected":""}>${n} · ${time(v.times[n])} ${inEvent(e,n)?"区間内":"区間外"} ${v.images[n].sampled?"検出":"参考"}</option>`).join("");
  return `<div class="line selectedFrame"><b>コマ ${f}　${time(v.times[f])}</b>
    <label class="inline">全時点<select id="frame">${choices}</select></label>
    ${link(v.images[f].src,"静止画")}</div><nav class="shots" aria-label="動作前後の時点">${shots}</nav>`;
}

function pointTable(data,e,v,f) {
  const sampled=e.arms[data.conditions[0]].sampled;
  if (!sampled.length) return "";
  const columns=data.conditions.map(c=>`<th>${names[c]}</th>`).join("");
  const lines=sampled.map(n=>{
    const frame=v.images[n];
    const results=data.conditions.map(c=>{
      const arm=frame.arms[c], state=frameState(e,n,frame,arm);
      const left=state===states.both ? direction(e,arm) : "";
      const inferred=left.includes("→") ? `<br><small>幾何 ${left}</small>` : "";
      return `<td${state===states.both?' class="both"':""}>${state}${inferred}</td>`;
    }).join("");
    return `<tr><th>${frameLink(e,v,n,`${n} · ${time(v.times[n])}`,f===n)}</th>${results}
      <td>${link(videoAt(v,n),"動画")}　${link(frame.src,"画像")}</td></tr>`;
  }).join("");
  return `<details class="points"><summary>区間内の検出標本 ${sampled.length} 枚を一覧で比較</summary>
    <div class="scroll"><table><thead><tr><th>コマ · 時刻</th>${columns}<th>原資料</th></tr></thead>
    <tbody>${lines}</tbody></table></div></details>`;
}

function detail(data,e,v,f) {
  const [a,b] = e.pair.split("-").map(nameOf);
  const info = e.same_class ? "同じ種類のため、方向は公開の参加者順で参考表示します。" :
    e.swapped ? "種類を基準に公開の参加者順を入れ替えています。" : "";
  const summary = Object.values(e.arms)[0];
  const note = !summary.sampled.length ? "この区間に検出用の標本はありません。参考画像や区間外の結果は集計に入りません。" :
    !summary.joint.length ? "区間の標本には両者の公開枠がそろわず、同時検出を判定できません。" : "";
  const scene = e.verb==="pretend" ? "公開注釈は「入れるふり」です。実際に入れた動作には数えません。" :
    "公開注釈が示すのは動作です。その後の所在を示すものではありません。";
  return `<div class="line"><span class="eyebrow">${esc(e.clip)}　 /　 動作 ${e.action}</span>
    <a href="${route(e,f)}">この時点のリンク</a></div>
    <h2>${esc(title(e))}<span class="tag ${e.verb}">公開注釈</span></h2>
    <p class="quiet">A ${a} #${e.left}　 B ${b} #${e.right}　${info}</p>
    <div class="overview"><div class="movie">
      <video id="player" src="${esc(v.src)}" muted controls playsinline preload="metadata" aria-label="元動画"></video>
      <div class="line"><button data-seek="${e.start}">開始 ${time(v.times[e.start])}</button>
        <button data-seek="${e.end}">終了 ${time(v.times[e.end])}</button></div>
      <div class="line"><button data-seek="${f}">選択コマに戻る</button>${link(videoAt(v,f),"原動画のこの時刻")}</div>
    </div><div class="eventStats">
      <p class="callout ${e.verb}">${scene}</p>
      ${statusTable(data,e,v,f)}
      <p class="small">区間は ${e.start}〜${e.end} コマ。検出標本 ${summary.sampled.length} 枚、両者の公開枠がそろう機会 ${summary.joint.length} 枚。数値や矢印で該当コマに移動できます。</p>
      <p class="small">A→B は A の枠の中心が B の枠内にあるという推定です。動作の方向とは別です。</p>
    </div></div>${note?`<p class="notice">${note}</p>`:""}${timeline(e,v,f)}${pointTable(data,e,v,f)}`;
}

function overlay(r,text,kind) {
  const [l,t,x,y] = r.bbox;
  const align = l>.7 ? "alignR" : "";
  const edge = kind==="public" ? t<.1 : y>.9;
  const style = `left:${l*100}%;top:${t*100}%;width:${(x-l)*100}%;height:${(y-t)*100}%`;
  return `<span class="box ${kind} ${align} ${edge?"inset":""}" style="${style}"><b>${esc(text)}</b></span>`;
}

function graphic(e,image,a,opts) {
  const participants = k => k===e.left || k===e.right;
  const relevant = r => opts.scope==="all" || opts.scope==="types" && e.pair.split("-").includes(r.label);
  const tracks = Object.values(image.gt);
  const mark = k => k===e.left?"A":k===e.right?"B":"#"+k;
  const gt = opts.gt ? tracks.filter(g=>participants(g.track) || relevant(g))
    .map(g=>overlay(g,mark(g.track)+" "+nameOf(g.label),"public")).join("") : "";
  const nodes = opts.det && a ? a.nodes.filter(n=>relevant(n) || [e.left,e.right].some(k=>a.matches[k]?.node===n.id))
    .map(n=>overlay(n,n.id+" "+nameOf(n.label),"model")).join("") : "";
  return `<div class="canvas" aria-label="同時点の矩形">
    <img src="${esc(image.src)}" width="${image.w}" height="${image.h}" alt="選択コマの原寸画像">${nodes}${gt}</div>`;
}

function frameState(e,f,image,a) {
  if (!inEvent(e,f)) return "区間外 · 参考";
  if (!image.sampled) return "標本外 · 参考";
  if (!image.gt[e.left] || !image.gt[e.right]) return "両者の枠がそろわず";
  if (a.status!=="ok") return states.failed;
  const x = a.matches[e.left].node, y = a.matches[e.right].node;
  return states[x ? (y?"both":"left") : y?"right":"none"];
}

function matchRow(e,k,image,a) {
  const g = image.gt[k], m = a?.matches[k];
  const side = k===e.left?"A":"B";
  let result = "公開枠なし";
  if (g) {
    if (!a) result = "標本外";
    else if (a.status!=="ok") result = "処理失敗";
    else if (m.node!==null) {
      const node = a.nodes.find(n=>n.id===m.node);
      const confidence = node.score==null?"":` · 検出 ${node.score.toFixed(3)}`;
      result = `<b>${esc(m.node)}</b>　IoU ${m.assigned_iou.toFixed(3)}${confidence}`;
    } else {
      const reason = m.competed?"一対一で競合":a.nodes.some(n=>n.label===g.label)?"未対応":"同種候補なし";
      result = reason+` · 最大IoU ${m.best_iou.toFixed(3)}`;
    }
  }
  return `<div class="match"><b>${side} ${esc(nameOf(e.pair.split("-")[side==="A"?0:1]))} #${k}</b><span>${result}</span></div>`;
}

function direction(e,a) {
  const x = a.matches[e.left]?.node, y = a.matches[e.right]?.node;
  if (!x || !y) return "両者の対応なし";
  if (a.inside.some(([p,q])=>p===x && q===y)) return "A → B";
  if (a.inside.some(([p,q])=>p===y && q===x)) return "B → A";
  return "この組に推定なし";
}

function library(image,a) {
  const edges = a.inside.map(([x,y])=>esc(x)+"→"+esc(y)).join("、") || "なし";
  const paired = Object.values(a.matches).filter(m=>m.node).length;
  const details = a.nodes.map(n=>{
    const k = Object.keys(a.matches).find(k=>a.matches[k].node===n.id);
    const id = n.raw_index ? n.raw_index.join("/") : "—";
    return `<tr><td>${esc(n.id)}</td><td>${esc(n.label)}</td><td>${n.score?.toFixed(3)??"—"}</td>
      <td>${k===undefined?"—":"#"+esc(k)}</td><td>${esc(id)}</td></tr>`;
  }).join("");
  return `<details><summary>${a.nodes.length} 候補　／　対象の公開枠 ${Object.keys(image.gt).length} 件に ${paired} 対応</summary>
    <p class="small">処理 ${esc(a.status)}　幾何 inside 全組 ${edges}</p>
    ${details?`<div class="scroll"><table><thead><tr><th>ID</th><th>名称</th><th>スコア</th><th>対応</th><th>群 / 候補</th></tr></thead><tbody>${details}</tbody></table></div>`:""}
    <p class="small">「群 / 候補」は原結果の raw_index。未対応の候補も表示しています。</p></details>`;
}

function panels(data,e,v,f,opts) {
  const image = v.images[f];
  if (!image.sampled) return `<article class="panel only">${graphic(e,image,null,opts)}
    <h3>参考コマ ${f}　${time(v.times[f])}</h3>
    <p>この静止画は検出の対象外です。${Object.keys(image.gt).length?"対象の公開枠のみ表示できます。":"対象の公開枠もありません。"}</p>
    ${link(image.src,"JPEGを開く")}</article>`;
  return data.conditions.map(c=>{
    const a = image.arms[c];
    const caption = frameState(e,f,image,a);
    return `<article class="panel result">
      <div class="line"><h3>${names[c]}</h3><span class="badge ${caption===states.both?"both":""}">${caption}</span></div>
      ${graphic(e,image,a,opts)}
      ${matchRow(e,e.left,image,a)}${matchRow(e,e.right,image,a)}
      <div class="line geometry"><span>幾何 inside</span><b>${direction(e,a)}</b>
        <button class="expand" aria-pressed="false">拡大</button></div>
      ${library(image,a)}</article>`;
  }).join("");
}

function mount(data,doc,win) {
  if (!data) return;
  const $ = id=>doc.getElementById(id);
  let current;
  const filters = ["verb","pair","arm","outcome","search"];
  function list() {
    const filter = Object.fromEntries(filters.map(k=>[k,$(k).value]));
    filter.diff = $("diff").checked;
    const found = data.events.filter(e=>matches(e,filter));
    $("list").innerHTML = found.map(e=>entry(e,data.clips[e.clip],current.e,data.conditions)).join("")
      || '<p class="pad">該当する動作はありません。</p>';
    $("count").textContent = `${found.length} / ${data.events.length} 件`;
    return found;
  }
  function redraw() {
    const {e,v,f} = current;
    $("panels").innerHTML = panels(data,e,v,f,{scope:$("scope").value,gt:$("gt").checked,det:$("det").checked});
  }
  function seek(player,v,f) {
    player.pause();
    const align = ()=>{player.currentTime=v.times[f]/1e6;};
    if (player.readyState>=1) align();
    else player.onloadedmetadata=align;
  }
  function show() {
    current = resolve(data,win.location.hash);
    const {e,v,f} = current;
    $("detail").innerHTML=detail(data,e,v,f);
    $("frame").onchange=()=>{win.location.hash=route(e,Number($("frame").value));};
    const player = $("player");
    seek(player,v,f);
    $("detail").querySelectorAll("button[data-seek]").forEach(b=>b.onclick=()=>seek(player,v,Number(b.dataset.seek)));
    $("report").hidden=false;
    redraw();
    const found = list();
    if (!found.includes(e)) reset();
    const nav=$("list");
    const selected=nav.querySelector('[aria-current="true"]');
    if (selected && nav.scrollHeight>nav.clientHeight) {
      const p=selected.getBoundingClientRect(), r=nav.getBoundingClientRect();
      if (p.top<r.top || p.bottom>r.bottom) nav.scrollTop+=p.top-r.top-12;
    }
    const shot=$("detail").querySelector(".shot[aria-current]");
    if (shot) shot.parentElement.scrollLeft=Math.max(0,shot.offsetLeft-shot.parentElement.clientWidth/2);
  }
  function apply() {
    const found=list();
    $("report").hidden=!found.length;
    if (found.length && !found.includes(current.e)) {
      const e=found[0];
      win.location.hash=route(e,initial(e,data.clips[e.clip]));
    }
  }
  function reset() {
    filters.forEach(id=>$(id).value="");
    $("diff").checked=false;
    apply();
  }
  $("pair").innerHTML = options([["","すべて"], ...[...new Set(data.events.map(e=>e.pair))].map(k=>[k,k.split("-").map(nameOf).join("・")])]);
  $("arm").innerHTML=options([["","いずれか"], ...data.conditions.map(c=>[c,names[c]])]);
  $("metrics").innerHTML=metrics(data);
  $("clear").onclick=reset;
  for (const id of [...filters,"diff"]) $(id).oninput=apply;
  for (const id of ["scope","gt","det"]) $(id).onchange=redraw;
  $("panels").onclick=ev=>{
    const btn=ev.target.closest("button.expand");
    if (btn) {
      const card=btn.closest("article");
      const wide=card.classList.toggle("wide");
      btn.textContent=wide?"縮小":"拡大";
      btn.setAttribute("aria-pressed",String(wide));
      card.scrollIntoView({block:"nearest"});
    }
  };
  win.addEventListener("hashchange",()=>{if(win.location.hash!=="#guide") show();});
  $("empty").hidden=true;
  $("app").hidden=false;
  show();
}

if (typeof module!=="undefined" && module.exports) {
  module.exports={matches,resolve,initial,metrics,entry,detail,panels,frameState,direction,mount,route,videoAt,esc};
} else {
  mount(globalThis.perceptionEvidence,document,window);
}
