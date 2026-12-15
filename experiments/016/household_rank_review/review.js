"use strict";
(() => {
  const {frames,products,cases,questions,nodes,status}=globalThis.reviewData;
  const sources={
    product:["oneproduct/R2-D","DINO・商品別"],
    gemma:["common/R1-G","Gemma・単体の枠"],
    qwen:["common/R1-Q","Qwen・単体の枠"],
    common:["common/R2-D","DINO・共通語"],
    geometry:["common/R2-geo","DINO・共通語＋幾何"],
    low:["common/R2-low","DINO・共通語・低しきい値"],
    productlow:["oneproduct/R2-low","DINO・商品別・低しきい値"]
  };
  const gates={any:"全候補",photo:"画像",both:"画像と文"};
  const clips=["y049","y050","y059"];
  const vocabulary=questions.map(q=>q.text.slice("どの映像で、".length,-"が写っていますか？".length));
  const timeline=Object.fromEntries(clips.map(c=>[c,Object.keys(frames).filter(f=>frames[f].clip===c)
      .sort((a,b)=>frames[a].time-frames[b].time)]));
  const first={source:"product",method:"siglip",gate:"photo",mode:"score",clip:"y049",q:3,rank:1};
  const page=s=>"#"+[s.source,s.method,s.gate,s.mode,s.clip,s.q,s.rank].join("/");
  function parse(hash){
    const [source,method,gate,mode,clip,id,rank,...more]=hash.slice(1).split("/");
    if(more.length || !Object.hasOwn(sources,source) || !["siglip","fusion"].includes(method) ||
        !Object.hasOwn(gates,gate) || !["score","recent"].includes(mode) || !clips.includes(clip) ||
        !questions.some(q=>String(q.id)===id) || !["1","2","3"].includes(rank)) return first;
    return {source,method,gate,mode,clip,q:Number(id),rank:Number(rank)};
  }
  const escape=value=>String(value).replaceAll("&","&amp;").replaceAll("<","&lt;").replaceAll(">","&gt;")
      .replaceAll('"',"&quot;").replaceAll("'","&#39;");
  const path=fid=>"../../../.local/data/household016/rgb/"+fid.replace(":","_")+".png";
  const ref=s=>timeline[s.clip].filter(f=>frames[f].boxes[s.q]).at(-1);
  const stamp=fid=>String(Number(fid.split(":")[1]))+" コマ目 ・ "+(frames[fid].time/1000).toFixed(3)+" 秒";
  function iou(a,b){
    if(!a||!b)return null;
    const area=r=>(r[2]-r[0])*(r[3]-r[1]);
    const inner=[0,1].reduce((v,j)=>v*Math.max(0,Math.min(a[j+2],b[j+2])-Math.max(a[j],b[j])),1);
    return inner/(area(a)+area(b)-inner);
  }
  function result(s){
    const key=[sources[s.source][0],s.method,s.gate,s.mode,s.clip,s.q].join("|");
    const [count,ids]=cases[key], id=ids[s.rank-1],item=nodes[id],last=ref(s);
    const overlap=item?iou(item.box,frames[item.fid].boxes[s.q]):null;
    const hit=!!last&&overlap!==null&&overlap>=0.5;
    const latest=hit&&last===item.fid;
    let kind,short,message;
    if(!last) [kind,short,message]=item?["unknown","？","注釈外・提示あり"]:["","—","注釈外・提示なし"];
    else if(!item) [kind,short,message]=["hold","保留","候補なし"];
    else if(latest) [kind,short,message]=["hit","◎","最終コマで位置一致"];
    else if(hit) [kind,short,message]=["hit","○","以前のコマで位置一致"];
    else [kind,short,message]=["miss","×","位置違い"];
    return {count,ids,id,item,last,overlap,hit,latest,kind,short,message};
  }
  function matrix(s){
    const nums=[0,0,0,0];
    const body=questions.map(({id:q})=>{
      const name=vocabulary[q-1];
      const columns=clips.map(clip=>{
        const next={...s,q,clip,rank:1},r=result(next);
        const label=name+"・"+clip+"・"+r.message;
        nums[0]+=Number(r.hit);
        nums[1]+=Number(r.latest);
        nums[2]+=Number(!!r.last&&!r.item);
        nums[3]+=Number(!r.last&&!!r.item);
        const cur=q===s.q && clip===s.clip?' aria-current="true"':"";
        return '<td><a class="'+r.kind+'" href="'+page(next)+'" title="'+escape(label)+'" aria-label="'+escape(label)+'"'+cur+'>'+r.short+'</a></td>';
      }).join("");
      return '<tr class="'+(q===s.q?"here":"")+'"><th scope="row">'+escape(name)+'</th>'+columns+'</tr>';
    }).join("");
    const h='<table><thead><tr><th scope="col">検索語</th>'+clips.map(c=>'<th scope="col">'+c+'</th>').join("")+'</tr></thead><tbody>'+body+'</tbody></table>';
    const metrics=["先頭の位置一致","うち最終コマで一致","注釈あり・候補なし","注釈外・提示あり"]
        .map((v,i)=>'<div>'+v+'<strong class="count">'+nums[i]+'<small> / '+(i===3?48:15)+'</small></strong></div>').join("");
    return {nums,h,metrics};
  }
  function rect(box,truth){
    if(!box)return "";
    const [l,t,r,b]=box;
    const geometry='x="'+(l*640)+'" y="'+(t*480)+'" width="'+((r-l)*640)+'" height="'+((b-t)*480)+'"';
    const attr=truth?'stroke-dasharray="12 8"':'';
    return '<rect '+geometry+' fill="none" stroke="#082331" stroke-width="7" '+attr+'/><rect '+geometry+
          ' fill="none" stroke="'+(truth?"#ffce51":"#37dbf8")+'" stroke-width="4" '+attr+'/>';
  }
  const openImage=(fid,inside,cls)=>'<a href="'+path(fid)+'" class="'+cls+'" target="_blank" rel="noopener" title="原画像を開く">'+inside+'</a>';
  function picture(fid,pred,target,title,info){
    const img='<img width="640" height="480" src="'+path(fid)+'" alt="'+escape(title+' '+fid)+'">'+
      '<svg viewBox="0 0 640 480" aria-hidden="true">'+rect(pred,false)+rect(target,true)+'</svg>';
    return '<figure>'+openImage(fid,img,"shot")+'<figcaption><b>'+escape(title)+'</b>'+stamp(fid)+'<br>'+escape(info)+'</figcaption></figure>';
  }
  function focus(s){
    const r=result(s);
    const q=s.q,n=r.item;
    const links=r.ids.map((i,k)=>'<a href="'+page({...s,rank:k+1})+'"'+(s.rank===k+1?' aria-current="true"':'')+'>'+(k+1)+'位</a>').join("");
    const title='<div class="line"><h2>'+escape(vocabulary[q-1])+'　'+s.clip+'</h2><span class="tag '+r.kind+'">'+r.message+'</span></div>';
    const heading='<p class="small">'+escape(questions[q-1].text)+'　指定語　'+escape(products[q-1])+'</p>'+
      '<div class="tabs">'+links+'<span>条件に合う枠 '+r.count+' 件　・　集計と一覧は常に1位</span></div>';
    const legend='<div class="legend"><span><i></i>水色の実線は候補</span><span><i></i>黄の破線は公開注釈</span><span>画像を選ぶと原寸で開きます</span></div>';
    const candidate=n?picture(n.fid,n.box,frames[n.fid].boxes[q],"候補 "+s.rank+"位","枠 "+n.key+" ・ 番号 "+r.id+
      (r.overlap===null?" ・ 対象の注釈なし":" ・ IoU "+r.overlap.toFixed(3))):'<div class="shot"><div class="warning">この条件では候補が残りませんでした。</div></div>';
    const right=r.last||timeline[s.clip].at(-1);
    const reference=picture(right,null,frames[right].boxes[q],r.last?"最後に注釈のあるコマ":"収録の最後の標本",
      r.last?"抽出した8コマの範囲":"指定した商品の注釈なし。所在は不明です。");
    const coded=i=>i?escape(vocabulary[i-1]):"同点";
    const detail=n?'<div class="paths"><b>検出名</b>　'+escape(n.label)+'<br><b>記録した記述</b>　'+escape(n.text)+
      '<br><b>画像の21択</b>　'+coded(n.image)+'　　<b>文の21択</b>　'+coded(n.e5)+'</div>':'';
    return title+heading+legend+'<div class="duo">'+candidate+reference+'</div>'+detail;
  }
  function strip(s){
    const r=result(s), seen={ok:"正常",invalid:"無効",truncated:"打切",upstream_failed:"上流失敗"};
    const content=timeline[s.clip].map(fid=>{
      const raw=status[sources[s.source][0]+"/"+fid];
      const label=Number(fid.split(":")[1])+"<br>"+escape(seen[raw]||raw);
      return openImage(fid,'<img alt="'+fid+'" src="'+path(fid)+'">'+label,r.item?.fid===fid?"active":"");
    });
    return '<h3>採用した8コマと認識処理の結果</h3><div class="rail">'+content.join("")+'</div>';
  }
  function comparison(s){
    return '<div class="choices">'+Object.entries(gates).map(([gate,label])=>{
      const next={...s,gate,rank:1},r=result(next);
      return '<a href="'+page(next)+'"'+(s.gate===gate?' aria-current="true"':'')+'>'+label+' ・ '+r.count+
        '枠<small>先頭　'+r.message+'</small></a>';
    }).join("")+'</div>';
  }
  if(typeof module!=="undefined"&&module.exports){
    module.exports={parse,page,result,matrix,focus,strip,comparison,sources,path,first,escape};
    return;
  }
  const el=id=>document.getElementById(id);
  el("source").innerHTML=Object.entries(sources).map(([key,x])=>'<option value="'+key+'">'+x[1]+'</option>').join("");
  function current(){
    const s=parse(location.hash);
    return s.rank>1&&!result(s).item?{...s,rank:1}:s;
  }
  const keys=["source","method","gate","mode"];
  for(const name of keys) el(name).onchange=()=>{location.hash=page({...current(),[name]:el(name).value,rank:1})};
  function draw(){
    const s=current(),table=matrix(s);
    for(const name of keys)el(name).value=s[name];
    el("scope").textContent=(s.source.startsWith("product")?"検出時に英語の商品句21個を1個ずつ提示。":
       ["gemma","qwen"].includes(s.source)?"自由な名称を付けた正常終了の枠を使用。":"共通語で検出した枠を使用。")+
       "　"+(s.mode==="recent"?"新しい順では同じコマ内で得点を使います。":"得点は収録をまたいで比較しません。");
    el("numbers").innerHTML=table.metrics;
    el("matrix").innerHTML=table.h;
    el("case").innerHTML=focus(s);
    el("timeline").innerHTML=strip(s);
    el("compare").innerHTML=comparison(s);
  }
  document.addEventListener("error",e=>{
    if(e.target.tagName==="IMG" && e.target.parentElement.classList.contains("shot")){
      e.target.parentElement.innerHTML='<span class="warning">原画像を開けません。保存先とファイル名を確認してください。</span>';
    }
  },true);
  window.addEventListener("hashchange",draw);
  draw();
})();
