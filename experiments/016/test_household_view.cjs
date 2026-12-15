// Unit-test the offline page logic without a browser or network.
const fs=require('node:fs'), path=require('node:path'), vm=require('node:vm');
const assert=require('node:assert/strict');
const file=path.resolve(__dirname,'.local',process.argv[2]||'household-view-d-phrase-v1','index.html');
const html=fs.readFileSync(file,'utf8');
const script=html.split('<script>')[1].split('</script>')[0];
class Node {
  constructor(kind){this.kind=kind; this.children=[]; this.style={}; this.on={};}
  append(...c){this.children.push(...c);}
  add(opt){this.append(opt);}
  replaceChildren(...nodes){this.children=nodes;}
  addEventListener(k,fn){this.on[k]=fn;}
}
const els=Object.fromEntries([...html.matchAll(/ id="(\w+)"/g)].map(m=>[m[1],new Node(m[1])]));
const links=new Set(), counts={toggle:0,ranked:0,latest:0};
const ctx=vm.createContext({
  document:{createElement:k=>new Node(k),getElementById:k=>els[k],
    body:{classList:{toggle(k,state){assert.equal(k,"plain");counts.toggle+=state?1:0;}}}},
  Option:class{constructor(t,v){this.value=v;this.text=t;}},
  location:{hash:""},window:{addEventListener(){}}, URLSearchParams
});
vm.runInContext(script,ctx,{timeout:20000});
const data=vm.runInContext("d",ctx);
const names=new Set(data.methods);
assert.equal(els.method.children.length,names.size);
assert.equal(els.q.children.length,21);
assert.equal(els.mode.children.length,4);
function walk(n) {
  if(n.kind==="a"||n.kind==="img")links.add(n.href||n.src);
  for(const child of n.children)walk(child);
}
for(const [key,r] of Object.entries(data.results)){
  const fields=key.split('/');
  els.method.value=fields.slice(0,2).join('/');
  els.mode.value=fields[2];els.q.value=fields[3];
  els.gt.checked=!els.gt.checked;
  els.q.on.change();
  assert.equal(els.top.children.length,Math.max(1,r.top.length));
  assert.equal(els.last.children.length,3);
  assert.ok(els.status.textContent.includes(data.names[fields[3]-1]));
  counts.ranked+=r.top.length;
  counts.latest+=r.last.filter(z=>z.hit).length;
  walk(els.top);walk(els.last);
}
for(const link of links){
 const [rel,hash]=link.split('#');
 const abs=path.resolve(path.dirname(file),rel);
 assert.ok(fs.statSync(abs).isFile());
 if(hash){
  const [fid,oid]=hash.split('/');
  assert.ok(data.frames[fid].objects.some(o=>o.key===oid));
 }
}
assert.equal(Object.keys(data.results).length,21*4*names.size);
assert.ok(counts.toggle && links.size);
console.log(JSON.stringify({conditions:names.size,queries:Object.keys(data.results).length,links:links.size,...counts}));
