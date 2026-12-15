// Offline logic test. No navigation or fetching.
const fs=require('node:fs'), path=require('node:path'), vm=require('node:vm');
const assert=require('node:assert/strict');
const dir=path.join(__dirname,'.local','rack-window-view-v1');
const html=fs.readFileSync(path.join(dir,'index.html'),'utf8');
const script=html.split('<script>')[1].split('</script>')[0];
class Mock {
  constructor(kind){this.kind=kind;this.children=[];this.style={};this.on={};this.attrs={};}
  append(...args){this.children.push(...args)}
  replaceChildren(...args){this.children=args}
  add(o){this.append(o)}
  addEventListener(k,fn){this.on[k]=fn}
  setAttribute(k,v){this.attrs[k]=v}
  getAttribute(k){return this.attrs[k]}
}
const els=Object.fromEntries([...html.matchAll(/ id="(\w+)"/g)].map(m=>[m[1],new Mock(m[1])]));
els.ref.setAttribute("aria-pressed","true");els.zoom.setAttribute("aria-pressed","false");
const state=vm.createContext({
 document:{createElementNS:(ns,k)=>new Mock(k),getElementById:k=>els[k]},
 Option:class{constructor(t,k){this.value=k;this.text=t}},URLSearchParams,
 history:{replaceState(a,b,h){state.location.hash=h}},location:{hash:"#source=bad"},
 window:{addEventListener(k,fn){this[k]=fn}}
});
vm.runInContext(script,state,{timeout:30000});
const d=vm.runInContext("data",state);
assert.equal(els.photo.value,"rack05");
assert.equal(els.source.value,"all");
assert.ok(els.foot0.textContent.includes("対象が異なります"));
assert.equal(Object.keys(d.tests).length,126);
assert.equal(Object.keys(d.photos).length,6);
let tested=0,boxes=0;
for(const [id,p] of Object.entries(d.photos)){
  els.photo.value=id;
  assert.ok(fs.existsSync(path.resolve(dir,p.path)));
  for(const [key,cfg] of Object.entries(d.tests)){
    for(const k of ["group","level","source","rule"])els[k].value=cfg[k];
    for(const mode of ["standard","expanded"])for(const task of ["all","count","lowest"]){
      els.task.value=task;els.profile.value=mode;
      els.task.on.change();
      assert.equal(els.img0.src,p.path); assert.equal(els.img1.src,p.path);
      for(const [side,name] of [[0,cfg.baseline],[1,key]]){
        const r=d.results[name][id],s=r[mode],q=s.q;
        const groups=task==="count"?[q.predicted,q.expected,q.correct]:
            task==="lowest"?[Number(Boolean(q.lowest)),1,Number(q.lowest_ok)]:
            [Object.keys(r.nodes).length,Object.keys(p.labels).length,Object.keys(s.pairs).length];
        const [n,m,k]=groups;
        const rects=els["svg"+side].children.filter(i=>i.kind==="rect");
        assert.equal(rects.length,n+m-k);
        assert.equal(rects.filter(i=>i.attrs.stroke==="#3bffce").length,k);
        assert.equal(rects.filter(i=>i.attrs.stroke==="#ff8cce").length,m-k);
        for(const b of rects)assert.ok(b.attrs.width>0&&b.attrs.height>0&&b.children[0].textContent);
        boxes+=rects.length;
      }
      tested++;
    }
  }
}
els.ref.on.click();
for(const k of ["svg0","svg1"])assert.ok(els[k].children.every(e=>e.attrs.stroke==="#74e9ff"));
assert.equal(els.shift.textContent,"");
els.zoom.on.click();
assert.equal(els.art0.style.width,"200%");
els.pane0.scrollLeft=30;els.pane0.scrollTop=20;els.pane0.on.scroll();
assert.equal(els.pane1.scrollLeft,30);assert.equal(els.pane1.scrollTop,20);
state.window.hashchange();
assert.equal(els.photo.value,"rack06");
assert.equal(tested,4536);
console.log({tested,boxes});
