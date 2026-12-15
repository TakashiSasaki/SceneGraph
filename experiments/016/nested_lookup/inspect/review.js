"use strict";
const methodNames={
 "R1-Q":"Q 単体で一括記録","R1-G":"G 単体で一括記録","R0-Q":"Q 自由記述","R0-G":"G 自由記述",
 "R2-D":"D 検出のみ","R2-geo":"D 検出と枠の包含による推定","R2-low":"D 低閾値","R2-cap12":"D 最大12枠",
 "R3-Q":"Dの候補をQが再確認","R3-G":"Dの候補をGが再確認",
 "R4-Q":"QとDの候補をQが再確認","R4-G":"GとDの候補をGが再確認",
 "R6-noD-Q":"QとGの候補をQが再確認","R6-noD-G":"QとGの候補をGが再確認",
 "R6-withD-Q":"Q・G・Dの候補をQが再確認","R6-withD-G":"Q・G・Dの候補をGが再確認"
};
function ranked(data,condition,question,method) {
 const k=condition+"/"+question, seen=new Set(), out=[];
 for (const i of data.orders[k+"/"+method]) {
   const h=data.hits[k][i];
   if (!seen.has(h.frame)) { out.push(h); seen.add(h.frame); }
 }
 return out;
}
function setup(data) {
 const $=s=>document.getElementById(s);
 const film={n01:"端末の開封",n02:"ゲーム機の開封",n03:"計測コードの開封"};
 const label=f=>film[f.film]+"　"+(f.at/1000).toFixed(3)+" 秒";
 const el=(tag,txt,cls)=>{
   const x=document.createElement(tag);
   if(txt!=null)x.textContent=txt;
   if(cls)x.className=cls;
   return x;
 };
 const add=(x,...children)=>{x.append(...children);return x;};
 const button=(txt,fn,cls)=>{
   const b=el("button",txt,cls); b.type="button"; b.onclick=fn;return b;
 };
 const link=(txt,path)=>{
   const a=el("a",txt);a.href=path;a.target="_blank";a.rel="noopener";return a;
 };
 const option=(key,txt)=>{const x=el("option",txt);x.value=key;return x;};
 const limit=(s,n)=>s.length>n?s.slice(0,n)+"…":s;
 const player=$("player"),vid=$("vid");
 player.onclose=()=>{vid.pause();vid.removeAttribute("src");vid.load();};
 function play(fid){
   const f=data.frames[fid];
   $("title").textContent=label(f);
   $("original").href=f.original+"#t="+(f.at/1000).toFixed(3);
   $("current").textContent="開始位置 "+(f.start/1000).toFixed(3)+" 秒";
   vid.poster=f.image;
   vid.src=f.video;
   vid.ontimeupdate=()=>{$("current").textContent="原本の "+(f.start/1000+vid.currentTime).toFixed(3)+" 秒";};
   $("anchor").onclick=()=>{vid.pause();vid.currentTime=f.offset/1000;};
   player.showModal();
   vid.play().catch(()=>{$("current").textContent="再生ボタンまたは原本をご利用ください。";});
 }
 function card(h,i,q,reveal,ties){
   const f=data.frames[h.frame],isRef=q.refs.includes(h.frame);
   const box=el("article",null,i===0?"best":"");
   const header=add(el("h3",null,"line"),el("span",(i+1)+"位","stamp"),label(f));
   if(h.top && ties>1)header.append(el("small","先頭で "+ties+" 枚同点","tone"));
   if(reveal && isRef)header.append(el("small","AI参考コマ","mark"));
   const picture=link("",f.image);picture.className="pic";
   const image=el("img");image.src=f.image;image.loading="lazy";image.alt=label(f)+"の候補";
   picture.append(image);
   if(h.box){
     const [x,y,u,v]=h.box;
     const r=el("span",null,"rect");
     Object.assign(r.style,{left:x*100+"%",top:y*100+"%",width:(u-x)*100+"%",height:(v-y)*100+"%"});
     picture.append(r);
   }
   const actions=add(el("div",null,"links"),button("前後を再生",()=>play(h.frame),"primary"),
       link("静止画",f.image),link("元の応答",data.sources[h.task]));
   add(box,header,picture,actions,el("p","一致した語　"+h.words.join(" ・ "),"tone"),
       el("strong",limit(h.label,94)));
   if(h.text)add(box,el("p",limit(h.text,135)));
   if(h.path.length) {
     const path=h.path.map(([r,p])=>({inside:"中",on:"上",part_of:"一部",located_in:"場所"}[r]||r)+" → "+limit(p,36));
     add(box,el("p","関係候補　"+path.join(" ／ "),"tone"));
   }
   if(!["end","caption"].includes(h.end))add(box,el("p","親の経路が確定できません。","tone"));
   if(h.label.length>94 || (h.text && h.text.length>135))add(box,add(el("details"),
        el("summary","記録の全文"),el("p",h.label+"\n"+(h.text||""))));
   return box;
 }
 function column(target,key,q,tie,reveal,max){
   const box=$(target);
   const frames=ranked(data,key,q.id,tie);
   const ties=frames.filter(h=>h.top).length;
   const s=data.stats[key];
   const note=frames.length+"枚の候補　／　正常処理 "+s.ok+"枚・上流失敗 "+(s.upstream_failed||0)+
         "枚・打切り "+(s.truncated||0)+"枚・形式不正 "+(s.invalid||0)+"枚";
   box.replaceChildren(el("p",note,"tone"));
   if(reveal && q.refs.length){
     const idx=frames.findIndex(h=>q.refs.includes(h.frame));
     box.append(el("p",idx<0?"参考コマは候補の中にありません。":"参考コマが初めに出る順位　"+(idx+1)+"位"));
   }
   if(!frames.length)box.append(el("aside","該当する候補がありません。見落としや認識失敗の可能性があります。"));
   frames.slice(0,max).forEach((h,i)=>box.append(card(h,i,q,reveal,ties)));
 }
 function render(){
   const q=data.queries.find(r=>r.id===$("q").value);
   const reveal=$("reveal").checked;
   $("hint").textContent="言い換え　"+q.alternate;
   $("alert").textContent={
     unknown:"映像からは答えを確定できません。関連する場面だけを表示します。",
     visible:"物品の候補です。実物や印刷された写真、別の同型品を見分けてください。",
     parent_only:"包みを見直すための候補です。中身や収納の経路は確認できていません。"
   }[q.status];
   const ref=$("ref");
   ref.hidden=!reveal;
   ref.replaceChildren(el("p",q.refs.length?"AIが選んだ参考例です。ほかのコマでも条件を満たす場合があります。":"置き先や総数の正解は未確認です。"));
   if(reveal && q.refs.length)ref.append(add(el("div",null,"line"),...q.refs.map(k=>button(label(data.frames[k]),()=>play(k)))));
   for(const [target,side] of [["a","left"],["b","right"]])column(target,$(side).value,q,$("tie").value,reveal,Number($("max").value));
 }
 for(const x of data.queries)$("q").append(option(x.id,x.question));
 for(const [k,v] of Object.entries(methodNames)){
   for(const id of ["left","right"])$(id).append(option(k,v+"　("+k+")"));
 }
 const p=new URLSearchParams(location.search);
 for(const [id,values,initial] of [
   ["q",data.queries.map(x=>x.id),"n01-q02"],["left",Object.keys(methodNames),"R1-G"],
   ["right",Object.keys(methodNames),"R3-Q"],["tie",["id","full_name","full_english","full_ja","full_wrap"],"id"]
 ])$(id).value=values.includes(p.get(id))?p.get(id):initial;
 for(const id of ["q","left","right","max","tie","reveal"])$(id).onchange=render;
 $("cycle").onclick=()=>{[$("left").value,$("right").value]=[$("right").value,$("left").value];render();};
 render();
}
if(typeof module!=="undefined")module.exports={ranked,methodNames,setup};
if(typeof window!=="undefined" && window.OBS)setup(window.OBS);
