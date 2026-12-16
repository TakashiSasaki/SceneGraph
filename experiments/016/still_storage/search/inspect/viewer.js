"use strict"
const selectId = id => document.getElementById(id)
const data = {photos:null,methods:{},hashes:[]}
const families = {all:"基本",transfer:"転用",vocabulary:"語彙診断",subject:"主語先行"}
const edges = {on:"上にある",located_in:"中にある",inside:"中にある",part_of:"一部",left_of:"左にある"}
const outcomes = {ok:"正常",truncated:"打ち切り",invalid:"形式不正",upstream_failed:"前段失敗",incomplete:"一部欠損"}
const statusText = {answered:"経路あり",unknown:"経路不明",ambiguous:"複数の親",cycle:"循環あり"}
const colors = ["#ffda4d","#49e4e7","#ffa4da","#acfc96","#c7b8ff","#ffb88b"]
let active = 0
function register(packet) {
  if (data.photos && JSON.stringify(packet.panel)!==JSON.stringify(data.photos)) throw Error("質問セットが異なります")
  data.photos=packet.panel
  for(const [key,records] of Object.entries(packet.methods)) {
    if(data.methods[key]) throw Error("同じ方式が重複しています")
    data.methods[key]=records
  }
  data.hashes.push(packet.receipt)
}
function text(id,value){selectId(id).textContent=value}
function el(parent,tag,value,cls){
  const n=document.createElement(tag)
  if(cls)n.className=cls
  n.textContent=value
  parent.append(n)
  return n
}
function svg(tag,attrs,caption=""){
  const node=document.createElementNS("http://www.w3.org/2000/svg",tag)
  for(const [k,v] of Object.entries(attrs))node.setAttribute(k,v)
  node.textContent=caption
  selectId("overlay").append(node)
}
function rectangle(box,number,ref,w,h,tags){
  if (!box) return
  const [l,t,r,b]=box, x=l*w,y=t*h, width=(r-l)*w,height=(b-t)*h
  const color=ref?"white":colors[number%colors.length], size=Math.max(w,h)*.036
  const attr={x,y,width,height,fill:"none","vector-effect":"non-scaling-stroke"}
  if(ref)attr["stroke-dasharray"]="8 5"
  svg("rect",{...attr,stroke:"#11232b","stroke-width":ref?3.5:4.5})
  svg("rect",{...attr,stroke:color,"stroke-width":ref?2:2.5})
  if(ref)return
  const options=[]
  for(const cy of [y>size?y-size*.52:y+size*.55,y+size*.55,y+height-size*.55]){
    for(const cx of [x+size*.56,x+width-size*.56,x+width/2]){
      options.push([Math.max(size*.55,Math.min(w-size*.55,cx)),Math.max(size*.55,Math.min(h-size*.55,cy))])
    }
  }
  const [cx,cy]=options.find(([u,v])=>tags.every(t=>Math.hypot(t.cx-u,t.cy-v)>size*1.1))||options[0]
  tags.push({cx,cy,color,size,number})
}
function drawMark({cx,cy,color,size,number}){
  svg("circle",{cx,cy,r:size*.48,fill:color,stroke:"#142530","stroke-width":size*.045})
  svg("text",{x:cx,y:cy+size*.215,"text-anchor":"middle",fill:"#152d37","font-family":"Arial","font-weight":700,"font-size":size*.6},number+1)
}
function label(key){const [s,...name]=key.split("/");return families[s]+"  ·  "+name.join("/")}
function summary(x,policy){
  const cards=x.cards.filter(c=>x.ranks[policy].includes(c.rank))
  const has=k=>cards.some(c=>c.score[k])
  return {cards,has}
}
function describe(c){
  return c.score.full?"一致":c.score.bad_path?"誤経路":c.score.review?"要確認":c.score.target?"対象一致":statusText[c.status]
}
function step(n){
  const q=selectId("question")
  q.selectedIndex=(q.selectedIndex+n+q.length)%q.length
  update()
}
function compare(photo,policy,method) {
  const body=selectId("compare")
  body.replaceChildren()
  let found=0, hit=0
  const real=photo.medium==="real"
  text("matchLabel",real?"区間一致":"全経路一致")
  text("reviewLabel",real?"要確認":"誤経路")
  for(const [key,values] of Object.entries(data.methods)){
    const x=values[photo.id],{cards,has}=summary(x,policy)
    found+=Number(has("target"))
    hit+=Number(has("full"))
    if(selectId("only").checked && !has("target"))continue
    const r=body.insertRow()
    r.setAttribute("aria-current",String(key===method))
    const b=el(r.insertCell(),"button",label(key))
    b.onclick=()=>{selectId("method").value=key;update();selectId("title").scrollIntoView()}
    for(const value of [outcomes[x.outcome]||x.outcome,cards.length,has("target")?"有":"—",has("guide")?"有":"—",has("full")?"一致":"—",
        real?cards.filter(v=>v.score.review).length:has("bad_path")?"誤経路":"—"]){
      r.insertCell().textContent=value
    }
  }
  text("desc","対象を含む方式は "+found+" 件、"+(real?"指定区間":"経路全体")+"が合った方式は "+hit+" 件です。")
  selectId("empty").hidden=body.rows.length!==0
}
function update(reset=true){
  if(reset)active=0
  const q=selectId("question").value,method=selectId("method").value,policy=selectId("policy").value
  const photo=data.photos[q], x=data.methods[method][q],real=photo.medium==="real"
  const {cards,has}=summary(x,policy)
  const card=cards[active]
  const [w,h]=photo.size
  text("title",photo.query.ja)
  text("scene",photo.scene)
  text("photoId",photo.id)
  text("kind",real?"実写":"合成")
  text("path",photo.reference.map(r=>r.name).join(" → "))
  text("caveat",real?"仮注釈を含みます。指定区間の外に続く経路や、別の案内の正誤は未確認です。":"合成台帳と終点まで照合します。同じ物品を別の写真で見つけても、この写真の成功には含みません。")
  const image=selectId("source")
  if(image.getAttribute("src")!==photo.file){
    selectId("error").hidden=true
    image.src=photo.file
  }
  image.alt=photo.query.ja
  image.width=w; image.height=h
  selectId("canvas").style.maxWidth=(h?Math.round(540*w/h):820)+"px"
  selectId("original").href=photo.file
  selectId("credit").href=photo.credits
  const layer=selectId("overlay")
  layer.replaceChildren();layer.setAttribute("viewBox","0 0 "+w+" "+h)
  if(selectId("truth").checked)photo.reference.forEach((n,i)=>rectangle(n.bbox,i,true,w,h))
  const tags=[]
  if(card&&selectId("draw").checked)card.nodes.forEach((n,i)=>rectangle(n.bbox,i,false,w,h,tags))
  tags.forEach(drawMark)
  text("count",cards.length+" 件の表示候補")
  const reason=x.outcome!=="ok"?"処理結果は「"+(outcomes[x.outcome]||x.outcome)+"」です。":
    !x.cards.length?"検索語に合う候補がありません。":"表示条件に合う候補がないため、案内を保留しました。"
  text("summary",cards.length?(has("target")?"対象を含みます。":"対象とは一致しません。")+
    (has("full")?(real?"指定区間":"経路全体")+"に合う候補があります。":"照合できた経路はありません。"):reason)
  const ranks=selectId("ranks"),e=selectId("evidence")
  ranks.replaceChildren();e.replaceChildren()
  cards.forEach((v,i)=>{
    const b=el(ranks,"button",v.rank+"位　"+describe(v),i===active?"active":"")
    b.setAttribute("aria-pressed",String(i===active))
    b.onclick=()=>{active=i;update(false);ranks.children[i].focus()}
  })
  if(card){
    el(e,"h3",statusText[card.status]+"　"+(card.score.full?(real?"指定区間が一致":"全経路が一致"):card.score.review?"判定には確認が必要":card.score.bad_path?"台帳と異なる経路":"経路の一致なし"),card.score.full?"result":"warn")
    card.nodes.forEach((n,i)=>{
      if(i)el(e,"div",i+" は "+(i+1)+" の"+(edges[card.links[i-1]]||card.links[i-1])+"　·　"+card.links[i-1],"link")
      const row=el(e,"div","","route")
      el(row,"span",i+1,"mark").style.background=colors[i%colors.length]
      const node=el(row,"div",n.label,"node")
      el(node,"small",n.id+"　"+(n.text?"文字「"+n.text+"」":"文字出力なし")+(n.color?"　"+n.color:""))
    })
    if(photo.query.code && !card.nodes[0].text)el(e,"p","指定された文字や巻号の読み取りは確認できません。")
  }
  text("ids","画像 SHA-256  "+photo.sha256+"\nグラフ SHA-256  "+x.graph+"\n方式  "+method+"\n元の採点記録  "+data.hashes.join("\n"))
  compare(photo,policy,method)
  const params=new URLSearchParams({q,m:method,p:policy,r:String(active)})
  try{history.replaceState(null,"","#"+params.toString())}catch{}
}
function start(){
  const q=selectId("question"),m=selectId("method"),p=selectId("policy")
  const ps=new URLSearchParams(location.hash.slice(1))
  for(const photo of Object.values(data.photos))q.add(new Option(photo.id+"　"+photo.scene+"　"+photo.query.ja,photo.id))
  for(const key of Object.keys(data.methods))m.add(new Option(label(key),key))
  q.value=Object.hasOwn(data.photos,ps.get("q"))?ps.get("q"):"p11"
  m.value=Object.hasOwn(data.methods,ps.get("m"))?ps.get("m"):"vocabulary/fixed-30-relations"
  if([...p.options].some(o=>o.value===ps.get("p")))p.value=ps.get("p")
  text("meta","実験016　24問 × "+m.length+"方式")
  selectId("prev").onclick=()=>step(-1)
  selectId("next").onclick=()=>step(1)
  for(const n of [q,m,p])n.onchange=()=>update()
  for(const id of ["only","truth","draw"])selectId(id).onchange=()=>update(false)
  selectId("source").onerror=()=>{text("error","元画像が見つかりません。実験を実行した端末で開いてください。");selectId("error").hidden=false}
  const r=Number(ps.get("r"))
  active=Number.isInteger(r)&&r>=0&&r<data.methods[m.value][q.value].ranks[p.value].length?r:0
  update(false)
}
