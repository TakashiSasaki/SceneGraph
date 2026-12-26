// Compare the two annotated endpoints of the 015 primary graphs. No network reads.
let geometryPromise;
const sourcePhotos=new Map();
let localPhotoData;
const graphPositions={forward:"正向きのみ",both:"両方向",reverse:"逆向きのみ",neither:"対象の関係なし",missing:"グラフ未生成"};
const graphRoles={forward:"正向き",reverse:"逆向き",both:"両方向",other_predicate:"別の関係",other_reverse:"別の関係・逆向き",other_pair:"別のペア"};
const graphArchive=D.packages.find(p=>p.package==="test-images");
const graphKey=(key,image)=>key+"|"+image;
async function graphStore(){
    if(!geometryPromise)geometryPromise=payload("graphData").then(raw=>{
        function group(rows,k){
            const m=new Map();
            for(const row of rows){
                const id=k(row);
                if(!m.has(id))m.set(id,[]);
                m.get(id).push(row);
            }
            return m;
        }
        const data={};
        for(const [name,{columns,rows}] of Object.entries(JSON.parse(raw)))
            data[name]=rows.map(cells=>Object.fromEntries(columns.map((field,i)=>[field,cells[i]])));
        return {targets:new Map(data.graph_targets.map(r=>[r.image_id,r])),
                graphs:new Map(data.graph_results.map(r=>[graphKey(r.key,r.image_id),r])),
                nodes:group(data.graph_nodes,r=>r.pool_id),
                edges:group(data.graph_edges,r=>graphKey(r.key,r.image_id))};
    });
    return geometryPromise;
}
async function readGraphPhotos(file,info,current){
    if(!file)return;
    if(!crypto.subtle)throw Error("照合に必要な機能が使えません。ローカルファイルで開いてください。");
    const t=info.targets.get(current),batch=file.size===graphArchive.bytes;
    if(!batch&&file.size>5000000)throw Error("対象画像のJPEGか test-images.zip を選んでください。");
    const h=await hashBlob(file),ok=new Map();
    if(batch){
        if(h!==graphArchive.sha256)throw Error("登録した test-images.zip と内容が違います。");
        for(const [id,r] of info.targets){
            if(!r.zip_length)continue;
            const jpg=file.slice(r.zip_offset,r.zip_offset+r.zip_length,"image/jpeg");
            if(await hashBlob(jpg)!==r.image_sha256)throw Error("画像の照合失敗　"+id);
            ok.set(id,jpg);
        }
        if(ok.size!==60)throw Error("原画の枚数が違います。");
    }else{
        if(h!==t.image_sha256)throw Error("選択中の画像と一致する元のJPEGを指定してください。");
        ok.set(current,file.slice(0,file.size,"image/jpeg"));
    }
    for(const [id,jpg] of ok){
        if(sourcePhotos.has(id))URL.revokeObjectURL(sourcePhotos.get(id));
        sourcePhotos.set(id,URL.createObjectURL(jpg));
    }
    toast(ok.size+"枚の原画が一致しました");
}
function targetBox(t,side){
    return Object.fromEntries(["x1","y1","x2","y2"].map(k=>[k,t[side+"_"+k]]));
}
function diagramSvg(t,nodes,edges,selection,all,showGT,photo){
    const W=t.width,H=t.height;
    const box=(b,color,dash,label)=>{
        const d=dash?' stroke-dasharray="6 4"':'';
        return '<rect x="'+(W*b.x1)+'" y="'+(H*b.y1)+'" width="'+(W*(b.x2-b.x1))+'" height="'+(H*(b.y2-b.y1))+
               '" stroke="'+color+'" fill="none" stroke-width="'+(dash?1.6:2.15)+'" vector-effect="non-scaling-stroke"'+d+'><title>'+esc(label)+'</title></rect>';
    };
    const registry=new Map(nodes.map(n=>[n.uid,n]));
    const selected=edges.filter(e=>selection?String(e.edge)===selection:["forward","reverse","both"].includes(e.role));
    const used=new Set(selected.flatMap(e=>[e.subject_id,e.object_id]));
    let out='<svg viewBox="0 0 '+W+' '+H+'" role="img" aria-label="対象の枠と予測した関係の向き">';
    if(photo)out+='<image width="'+W+'" height="'+H+'" href="'+esc(photo)+'"/>';
    if(showGT)for(const s of ["subject","object"]){
        const b=targetBox(t,s);
        out+=box(b,photo?"#fcfcfa":"#586979",true,"注釈 "+t[s]);
    }
    if(all)for(const n of nodes)if(!used.has(n.uid)&&!n.subject_match&&!n.object_match)
        out+=box(n,photo?"#ffffff94":"#9aafb7",false,n.uid+" "+n.label);
    for(const n of nodes){
        if(!used.has(n.uid)&&!n.subject_match&&!n.object_match)continue;
        const color=n.subject_match?(photo?"#32e4ef":"#00708b"):n.object_match?(photo?"#ffbe30":"#b05500"):(photo?"#e8b9ff":"#7650a2");
        out+=box(n,color,false,n.uid+" "+n.label);
    }
    const center=b=>[W*(b.x1+b.x2)/2,H*(b.y1+b.y2)/2];
    for(const e of selected){
        const [a,b]=center(registry.get(e.subject_id)),[c,d]=center(registry.get(e.object_id));
        const dx=c-a,dy=d-b,dist=Math.max(1,Math.hypot(dx,dy)),nx=-dy/dist,ny=dx/dist;
        const bend=Math.min(0.22*dist,0.053*W),mx=(a+c)/2+nx*bend,my=(b+d)/2+ny*bend;
        const angle=Math.atan2(d-my,c-mx)*180/Math.PI;
        const color=e.role==="forward"?"#00774b":e.role==="reverse"?"#b72461":"#653db6";
        const size=Math.min(dist*.32,Math.max(W,H)*.029);
        const curve='M'+a+' '+b+' Q'+mx+' '+my+' '+c+' '+d;
        out+='<g><title>'+esc(e.subject_id+" → "+e.predicate+" → "+e.object_id)+'</title>'+
             '<path fill="none" stroke="white" stroke-width="5" vector-effect="non-scaling-stroke" d="'+curve+'"/>'+
             '<path fill="none" stroke="'+color+'" stroke-width="2.7" vector-effect="non-scaling-stroke" d="'+curve+'"/>'+
             '<path d="M0 0 L-'+size+' '+size*.55+' L-'+size+' -'+size*.55+' Z" fill="'+color+'" stroke="white" stroke-width=".65" vector-effect="non-scaling-stroke" transform="translate('+c+' '+d+') rotate('+angle+')"/></g>';
    }
    return out+"</svg>";
}
function graphSide(box,info,key,id,host){
    const ref=graphKey(key,id),t=info.targets.get(id),g=info.graphs.get(ref);
    const nodes=info.nodes.get(g.pool_id)||[],edges=info.edges.get(ref)||[];
    const byID=new Map(nodes.map(n=>[n.uid,n]));
    const showNode=k=>byID.get(k).label+" "+k;
    const priority=e=>({forward:0,both:0,reverse:1,other_predicate:2,other_reverse:3,other_pair:4})[e.role];
    const order=edges.slice().sort((a,b)=>priority(a)-priority(b));
    const count=g.direction==="missing"?"前段で停止　同じ候補集合に "+g.nodes+"物体":g.nodes+"物体 ／ "+g.edges+"関係";
    const label=e=>showNode(e.subject_id)+" → "+e.predicate+" → "+showNode(e.object_id);
    box.innerHTML='<div class="sgTitle"><b>'+esc(key)+'</b>'+tag(graphPositions[g.direction],g.direction==="forward"?"go":"warn")+'</div>'+
       '<div class="sgPlot"></div>'+note(count)+
       (edges.length?'<label>表示する関係<select class="sgPick">'+options([["","対象の関係と逆向き"],...order.map(e=>[String(e.edge),graphRoles[e.role]+"　"+label(e)])],"")+'</select></label>':"")+
       '<div class="sgLinks"></div>'+
       (nodes.length?'<details class="sgNodes"><summary>候補の名前と枠の重なり</summary>'+
             note("同じ種類とみなされ、枠の重なり（IoU）が0.5以上なら ✓。数字は表示用に丸めています。")+
             table(["ID","候補","主語","相手"],nodes.map(n=>[n.uid,n.label,...["subject","object"].map(k=>(n[k+"_match"]?"✓ ":"")+n[k+"_iou"].toFixed(2))]))+
             '</details>':"");
    const pick=box.querySelector(".sgPick");
    const display=()=>{
        const sel=pick?.value||"", photo=sourcePhotos.get(id);
        box.querySelector(".sgPlot").innerHTML=diagramSvg(t,nodes,order,sel,
            host.querySelector(".sgAll").checked,host.querySelector(".sgRef").checked,photo);
        const chosen=order.filter(e=>sel?String(e.edge)===sel:priority(e)<2);
        box.querySelector(".sgLinks").innerHTML=chosen.map(e=>{
            const cmd="python -X utf8 catalog/trace.py "+key+" "+id+" --step "+e.source_step;
            return '<div class="sgLink">'+tag(graphRoles[e.role],e.role==="forward"?"go":"warn")+
               '<span>'+esc(label(e))+'</span><button class="linkbtn" data-copy="'+esc(cmd)+'">処理 '+e.source_step+' の照合コマンド</button>'+
               (e.verification_step?'<button class="linkbtn" data-copy="'+esc(cmd.slice(0,cmd.lastIndexOf(" ")+1)+e.verification_step)+'">再判定 '+e.verification_step+'</button>':"")+'</div>';
        }).join("")||note(g.direction==="missing"?"関係の出力はありません。":"対象の2物体を指定の関係で結んだ出力はありません。");
    };
    if(pick)pick.onchange=display;
    return display;
}
let showCallGraphs=false;
function attachOverlay(host,id,keys,opened=false){
    if(!host||!keys.length)return;
    host.innerHTML='<details class="sgCompare" '+(opened||showCallGraphs?'open':'')+'><summary>物体の枠と関係の向きを見る</summary><div class="sgBody"></div></details>';
    const panel=host.firstElementChild,body=panel.lastElementChild;
    let started=false;
    const load=async()=>{
        if(!panel.open||started)return;
        started=true;
        try{
            const data=await graphStore();
            if(!panel.isConnected)return;
            const target=data.targets.get(id),publicImage=!!target.zip_length;
            const embedded=$("localPhotos");
            if(embedded&&!sourcePhotos.has(id)){
                localPhotoData??=JSON.parse(embedded.textContent);
                const bytes=Uint8Array.from(atob(localPhotoData[id]),c=>c.charCodeAt(0));
                const picture=new Blob([bytes],{type:"image/jpeg"});
                if(await hashBlob(picture)!==target.image_sha256)throw Error("photo");
                sourcePhotos.set(id,URL.createObjectURL(picture));
            }
            const title=[target.subject,target.predicate,target.object].map(esc).join("　→　");
            const credit=publicImage?"experiments/015/dataset/ATTRIBUTION.md":"experiments/003/ATTRIBUTION.md";
            body.innerHTML='<div class="sgStory"><b>'+title+'</b><div class="sgLegend"><span>破線　採点枠</span><span>青　主語</span><span>橙　相手</span></div></div>'+
              '<div class="sgBar"><label><input type="checkbox" class="sgRef" checked> 採点枠</label><label><input type="checkbox" class="sgAll"> ほかの物体</label>'+
              (embedded?"":'<label class="btn sgUpload">'+(publicImage?"ZIPまたはJPEGを開く":"原画のJPEGを開く")+'<input type="file" class="sgFile" accept="'+(publicImage?".zip,":"")+'.jpg,.jpeg"></label>'+
              (publicImage?remote(D.github+"/releases/download/"+graphArchive.release+"/test-images.zip","60枚を取得 "+size(graphArchive.bytes)):
                  remote(D.github+"/raw/"+D.revision+"/"+sourceImages.get(id).path,"原画を取得"))+
              link(credit,"出典一覧"))+'</div><div class="sgSource" role="status"></div><div class="sgPair">'+keys.map(()=>'<div class="sgOne"></div>').join("")+
              '</div>'+note("矢印は予測した関係です。緑は正向き、赤紫は逆向き、紫は選択した別の関係です。両方向を含む場合も元の採点では回収に含みます。")+
              '<div class="sgCredit">'+remote(target.page,target.title+" · "+target.author)+"　"+remote(target.license,"CC BY 2.0")+'</div>'+
              link("catalog/graphs.md","採点方法・入力・集計の手順");
            const draw=[...body.querySelectorAll(".sgOne")].map((el,i)=>graphSide(el,data,keys[i],id,body));
            const status=body.querySelector(".sgSource");
            const redraw=()=>{
                status.textContent=sourcePhotos.has(id)?"元画像を照合済み　"+id:"配置図を表示中。元画像を選ぶと端末内で照合し、図と重ねます。";
                for(const fn of draw)fn();
            };
            if(!embedded)body.querySelector(".sgFile").onchange=async e=>{
                try{
                    const file=e.target.files[0];
                    if(!file)return;
                    status.textContent="照合中…";
                    await readGraphPhotos(file,data,id);redraw();
                }catch(err){status.textContent=err.message}
                finally{e.target.value=""}
            };
            for(const el of body.querySelectorAll('input[type="checkbox"]'))el.onchange=redraw;
            redraw();
        }catch{
            body.innerHTML=note("この表示を利用できません。グラフの表と照合手順を確認してください。")+link("catalog/graphs.md","グラフの表");
        }
    };
    panel.ontoggle=()=>{if(!opened)showCallGraphs=panel.open;load()};
    load();
}
