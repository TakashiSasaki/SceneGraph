"use strict";
const $ = id => document.getElementById(id);
const methods = ["同名・位置とRGB","同名・色分布","全候補・色分布","全候補・外観と位置"];
let active, method=2, pick=0;
function label(parent,tag,txt) {
  const e=document.createElement(tag);
  e.textContent=txt;
  parent.append(e);
  return e;
}
function action(parent,caption,on,fn) {
  const el=label(parent,"button",caption);
  el.setAttribute("aria-pressed",String(on));
  el.onclick=fn;
  return el;
}
function eligible(x) {
  switch($("filter").value) {
    case "win": return x.rules[0].rank!==1 && x.rules[2].rank===1;
    case "loss":return x.rules[0].rank===1 && x.rules[2].rank!==1;
    case "missing":return x.status!=="matched";
    case "change":return x.tags.includes("parent_changed");
    case "gap":return x.tags.includes("closed_gap");
    default:return true;
  }
}
function list() {
  const menu=$("item");
  menu.replaceChildren();
  for(const [i,x] of moves.cases.entries()) {
    if(!eligible(x))continue;
    const a=moves.photos[x.before], b=moves.photos[x.after];
    menu.add(new Option(x.instance+"　"+a.truth[x.key].name+"　"+a.seconds+" → "+b.seconds+" 秒",i));
  }
  select(0);
}
function select(step) {
  const menu=$("item");
  menu.selectedIndex=(menu.selectedIndex+step+menu.length)%menu.length;
  active=moves.cases[Number(menu.value)];
  $("count").textContent=(menu.selectedIndex+1)+" / "+menu.length;
  pick=0;
  display();
}
function photo(id,uid,first) {
  const f=moves.photos[id], obj=f.truth[active.key], n=f.nodes[uid];
  const el=label($("photos"),"figure","");
  label(el,"small",(first?"移動前　":"移動後　")+f.seconds+" 秒　／　親 "+obj.parent);
  const pic=label(el,"div","");
  pic.className="pic";
  const link=label(pic,"a","");
  link.href=f.file;
  link.target="_blank";
  link.rel="noopener";
  const im=label(link,"img","");
  im.alt=id;
  im.src=f.file;
  im.onerror=()=>{im.alt="画像がありません　"+f.file};
  const ns="http://www.w3.org/2000/svg";
  const svg=document.createElementNS(ns,"svg");
  svg.setAttribute("viewBox","0 0 960 640");
  pic.append(svg);
  function box([x,y,r,b],stroke,width,dash="none") {
    const rect=document.createElementNS(ns,"rect");
    for(const [key,v] of Object.entries({x:x*960,y:y*640,width:(r-x)*960,height:(b-y)*640,fill:"none",stroke,"stroke-width":width,"stroke-dasharray":dash}))
      rect.setAttribute(key,v);
    svg.append(rect);
  }
  if(n){box(n.box,"#152128",9);box(n.box,first?"#41dbff":"#ff9537",6)}
  if($("truth").checked){box(obj.box,"#16272d",4);box(obj.box,"white",3,"8 5")}
  label(el,"figcaption",n?(first?"検出　":(pick+1)+"位　")+n.label+"　"+uid:(first?"検出の対応なし":"候補なし"));
}
function display() {
  const x=active, q=x.rules[method], obj=moves.photos[x.before].truth[x.key];
  $("title").textContent=obj.name+"　"+x.instance;
  $("methods").replaceChildren();
  for(const [i,r] of x.rules.entries()) {
    const btn=action($("methods"),methods[i],method===i,()=>{method=i;pick=0;display()});
    label(btn,"span",x.status!=="matched"?"照合不能":r.rank?r.rank+"位":r.ids.length?"上位3件の外":"候補なし");
  }
  $("photos").replaceChildren();
  photo(x.before,x.left,true);
  photo(x.after,q.ids[pick],false);
  const matched=x.right && x.right===q.ids[pick];
  $("status").className=matched?"":"warn";
  $("status").textContent=(!x.left?"移動前に対応する検出なし":!x.right?"移動後に対応する検出なし":
    !q.ids.length?"候補なし":matched?"選択した候補は同じ個体":"選択した候補は正解の枠と不一致")+
    (q.ties>1?"　先頭同点 "+q.ties+" 件":"")+(q.gap===null?"":"　1位と2位の差 "+q.gap.toFixed(5));
  $("candidates").replaceChildren();
  if(!q.ids.length)label($("candidates"),"small","この条件では表示する候補がありません。");
  q.ids.forEach((uid,i)=>action($("candidates"),(i+1)+"位　"+moves.photos[x.after].nodes[uid].label+
       "　"+uid.split(".").pop(),pick===i,()=>{pick=i;display()}));
}
$("filter").onchange=list;
$("item").onchange=()=>select(0);
$("prev").onclick=()=>select(-1);
$("next").onclick=()=>select(1);
$("truth").onchange=display;
list();
