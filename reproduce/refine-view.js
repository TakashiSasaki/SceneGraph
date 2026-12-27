function flowView(fr,pane){
 const t=fr.review;
 if(!t)return;
 const skipped=t.failed!=="-", missing=Number(t.no_candidates);
 let msg=skipped?"前段が成立しなかったため再確認なし　"+t.failed:
   missing?"入力候補が0件のためモデルを呼び出していません。":
   "提案 "+t.proposed+" ／ 重複を統合 "+t.merged+" ／ 提示 "+t.offered+"（DINO由来 "+t.from_dino+"）";
 if(!skipped&&!missing&&fr.state==="ok")msg+=" ／ 残した枠 "+t.nodes+" ／ 名称変更 "+t.renamed;
 if(fr.state==="invalid"||fr.state==="truncated")msg+=" ／ 再確認の出力を利用できません。";
 pane.append(el("p",msg,"current"));
 if(fr.disputes.length){
   const note=el("div","","current disputed");
   note.append(el("strong","親が複数あるため検索から外れた枠（赤紫の点線）"));
   for(const [key,label,n,parents] of fr.disputes){
     note.append(el("p",key+"　"+label+"　親候補 "+n+"件","muted"));
     const more=el("details");
     more.append(el("summary","関係を表示"));
     for(const option of parents.split("|")){
       const [relation,other]=option.split(".");
       more.append(el("p",key+" "+relation+" "+other+" "+fr.nodes[other][0]));
     }
     note.append(more)
   }
   const d=fr.diagnostics[selected];
   if(d){
     const show=v=>v==="1"?"あり":"なし";
     let change=d.case==="positive"?"1位一致　"+show(d.top1_a)+" → "+show(d.top1_b):"不在なのに回答　"+show(d.returned_a)+" → "+show(d.returned_b);
     if(d.order_changed==="1"&&d.top_b!=="-")change+="　試算後の先頭 "+d.top_b.split(".").pop();
     note.append(el("p","競合した親子関係だけを外す試算　"+change));
     note.append(el("small","表と順位は元の結果です。正しい親を選べたかは採点していません。"))
   }
   pane.append(note)
 }
 if(!fr.candidates.length)return;
 const more=el("details");
 more.append(el("summary","提示した枠を1件ずつ確認（"+fr.candidates.length+"件）"));
 const tab=el("table"),th=el("tr");
 for(const name of ["枠","出所","提示した名前","再確認の名前"])th.append(el("th",name));
 tab.append(th);
 for(const a of fr.candidates){
    const tr=el("tr");
    if(a.renamed==="1")tr.className="focus";
    const label=a.kept==="1"?a.after:fr.state==="ok"?"残さず":"出力を利用できず";
    for(const v of [a.node,a.origin,a.before,label])tr.append(el("td",v));
    tab.append(tr)
 }
 const wrap=el("div","","scroll");wrap.style.overflowX="auto";wrap.append(tab);more.append(wrap);pane.append(more)
}
