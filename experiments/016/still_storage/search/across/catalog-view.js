"use strict";
const $ = id => document.getElementById(id);
const db = SG_CATALOG;
const params = new URLSearchParams(location.hash.slice(1));
const names = {all:"基本",transfer:"転用",subject:"主語先",vocabulary:"追加語の診断"};
const notes = {plain:"指定の文字、色や位置の一致を優先します。同じ写真の候補も続けて表示します。",
  spread:"まず各写真の先頭候補を並べます。同じ写真の2位以下は後に回ります。",
  linked:"経路が一意にたどれる候補を先に出します。物品や答えの正しさは別途確認が必要です。"};
const state = {answered:"経路あり",unknown:"位置のみ",ambiguous:"相手が複数",cycle:"経路が循環"};
const links = {inside:"の中",on:"の上",part_of:"の一部",located_in:"に所在",left_of:"右隣"};
const issues = {ok:"正常",upstream_failed:"前段で失敗",invalid:"形式不適合",truncated:"途中終了"};
let order = Object.hasOwn(notes,params.get("o")) ? params.get("o") : "linked";
function put(parent,tag,value,css) {
  const item=document.createElement(tag);
  if(css) item.className=css;
  if(value!=null) item.textContent=value;
  parent.append(item);
  return item;
}
function anchor(parent,text,url) {
  const a=put(parent,"a",text);
  a.href=url; a.target="_blank"; a.rel="noopener";
  return a;
}
function draw(area,photo,boxes) {
  const ns="http://www.w3.org/2000/svg";
  const [w,h]=photo.size;
  const svg=document.createElementNS(ns,"svg");
  svg.setAttribute("viewBox","0 0 "+w+" "+h);
  svg.setAttribute("aria-hidden","true");
  boxes.map((b,n)=>({b,n})).reverse().forEach(({b:[l,t,r,d],n})=>{
    for(const dark of [true,false]){
      const rect=document.createElementNS(ns,"rect");
      const props={x:l*w,y:t*h,width:(r-l)*w,height:(d-t)*h,fill:"none",
        stroke:dark?"#0c1e28":n?"#ffdc53":"#4bffdb",
        "stroke-width":dark?5:3,"vector-effect":"non-scaling-stroke"};
      if(n) props["stroke-dasharray"]="7 5";
      for(const [k,v] of Object.entries(props)) rect.setAttribute(k,v);
      svg.append(rect);
    }
  });
  area.append(svg);
}
function showCard(card,pos,m,truth) {
  const [i,path,relations,status,lo,hi,match]=card;
  const photo=db.photos[i], graph=db.index[m][i], nodes=path.map(k=>graph.nodes[k]);
  const block=put($("cards"),"article");
  const head=put(block,"div",null,"row cardhead");
  put(head,"b",pos+"位　"+photo.scene+"　"+i);
  put(head,"span",photo.medium==="real"?"実写":"合成");
  const area=anchor(block,null,photo.file);
  area.className="stage";
  const picture=put(area,"img");
  picture.alt=i+"　"+photo.scene+"の"+nodes[0].label+"を原寸で見る";
  picture.onerror=()=>{$("warning").textContent="元画像が読み込めません。実験端末の保存場所を確認してください。";$("warning").hidden=false;};
  picture.src=photo.file;
  if($("boxes").checked) draw(area,photo,nodes.map(n=>n.bbox));
  const info=put(block,"div",null,"info");
  put(info,"h3",nodes[0].label+"　·　"+state[status]);
  put(info,"p","読み取った文字　"+(nodes[0].text||"記録なし")+"　／　色　"+(nodes[0].color||"記録なし"),"notes");
  if(relations.length) {
    const phrase=relations.map((r,j)=>r==="left_of"?"右隣は "+nodes[j+1].label:nodes[j+1].label+links[r]);
    put(info,"p",phrase.join("  →  ")+(status==="answered"?"":"（途中まで）"));
  }
  if(truth) put(info,"span",match===2?"指定区間まで一致":match===1?"物品のみ一致":status==="answered"?"経路は要確認":"参照と一致せず",
    match===2?"badge good":"badge");
  put(info,"p",lo===hi?"写真間の同順位なし":"写真間の同順位を入れ替えると "+lo+"〜"+hi+"位","notes");
  const detail=put(info,"details");
  put(detail,"summary","根拠と物品ID");
  put(detail,"p",path.join(" → "));
  put(detail,"p","画像 SHA-256　"+photo.sha256,"notes");
  put(detail,"p","グラフ SHA-256　"+graph.graph,"notes");
  anchor(detail,"出典記録",photo.credits);
}
function update(){
  const q=$("query").value, m=$("method").value, cue=$("cue").value;
  const truth=$("truth").checked, limit=Number($("count").value);
  const [size,ranked,positive]=db.results[m][q][cue+"/"+order];
  const visible=ranked.slice(0,limit), photos=new Set(visible.map(x=>x[0]));
  document.querySelectorAll("[data-order]").forEach(b=>b.setAttribute("aria-pressed",String(b.dataset.order===order)));
  $("explain").textContent=notes[order];
  $("headline").textContent=size?size+"件の候補から "+visible.length+"件を表示":"該当する候補なし";
  const ok=Object.values(db.index[m]).filter(r=>r.status==="ok").length;
  $("counts").textContent="表示した写真 "+photos.size+"枚　／　正常なグラフ "+ok+"枚中";
  $("warning").hidden=true;
  const evidence=$("evidence");
  evidence.replaceChildren();evidence.hidden=!truth;
  if(truth){
    const hits=visible.filter(x=>x[6]).length, full=visible.filter(x=>x[6]===2).length;
    put(evidence,"b","参照 "+Object.keys(positive).length+"個のうち、表示内で物品が一致 "+hits+"個、指定区間まで一致 "+full+"個");
    for(const [i,[n,low,high]] of Object.entries(positive)){
      const p=put(evidence,"p");
      const im=db.photos[i], status=db.index[m][i].status;
      anchor(p,im.scene+" "+i+" ↗","../inspect/index.html#"+new URLSearchParams({q:i,m,p:"top3"}));
      p.append("　"+(n?n+"位"+(low===high?"":"（同順位の範囲 "+low+"〜"+high+"位）"):
        status==="ok"?"指定個体の一致なし":issues[status]));
    }
    if(db.queries[q].code) put(evidence,"p","指定文字は「"+db.queries[q].code+"」。位置や経路が一致しても、文字が正しく読めたとは限りません。");
  }
  $("cards").replaceChildren();
  visible.forEach((r,j)=>showCard(r,j+1,m,truth));
  if(size===0) put($("cards"),"p","物品の見逃しや認識の失敗もあり得ます。別の作成方法や手がかりでも確認できます。","empty");
  const hash=new URLSearchParams({q,m,cue,o:order,n:limit,ref:Number(truth),box:Number($("boxes").checked)});
  try {history.replaceState(null,"","#"+hash)} catch{}
}
function select(id,param,fallback){
  const el=$(id), v=params.get(param);
  el.value=Array.from(el.options).some(x=>x.value===v)?v:fallback;
}
for(const [key,row] of Object.entries(db.queries)) $("query").add(new Option(row.ja,key));
for(const key of db.methods){
  const cut=key.indexOf("/");
  $("method").add(new Option(names[key.slice(0,cut)]+"　"+key.slice(cut+1),key));
}
select("query","q","q012");select("method","m","subject/Q+G+D/plain");select("cue","cue","parsed");select("count","n","3");
$("truth").checked=params.get("ref")==="1";$("boxes").checked=params.get("box")!=="0";
$("proof").textContent="検索記録 SHA-256　"+db.source;
for(const id of ["query","method","cue","count","truth","boxes"]) $(id).onchange=update;
document.querySelectorAll("[data-order]").forEach(b=>{b.onclick=()=>{order=b.dataset.order;update()}});
update();
