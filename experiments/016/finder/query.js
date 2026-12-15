"use strict";

function normalized(s) {
  return String(s).normalize("NFKC").toLowerCase().trim();
}
function searchEvidence(rows, question, opts={}) {
  const cutoff = opts.seconds == null || opts.seconds === "" ? null : Number(opts.seconds)*1000;
  if (cutoff!==null && (!opts.clip || !Number.isFinite(cutoff) || cutoff<0)) {
    throw new Error("時刻を指定するときは、収録を選び、0以上の秒数を入力してください。");
  }
  const text = normalized(question);
  const last = opts.last || /最後|直近/.test(text);
  const count = /何個|いくつ|個数/.test(text);
  const parentOnly = !count && /の中身$|の直下$/.test(text);
  const cleaned = text.replace(/[?。！!]/g,"").replace(/(?:を|の|は)?(?:最後|直近)(?:に見た|に映った)?(?:場所|時刻|の場所|の時刻|の記録)?$/,"")
    .replace(/(?:があった場所|はどこ|がどこ|を探して|を探す|の場所|はいつ|は何個|に何個|何個|はいくつ|の個数)$/,"")
    .replace(/の中身$|の直下$/,"").trim();
  const tokens = cleaned.split(/[\s　]+/).filter(Boolean);
  const bag = [];
  const snapshots = new Map();
  for (const r of rows) {
    if (opts.family && opts.family!==r.family || opts.clip && r.clip!==opts.clip ||
        opts.model && r.model!==opts.model) continue;
    if (!opts.family && r.family==="仮の収納履歴") continue;
    if (count && r.count==null) continue;
    if (cutoff!==null && (r.t==null || (r.at??r.t)>cutoff)) continue;
    if (r.at!=null) {
      const old=snapshots.get(r.entity);
      if (!old || old.at<r.at) snapshots.set(r.entity,r);
    } else bag.push(r);
  }
  bag.push(...snapshots.values());
  const found = [];
  for (const r of bag) {
    const names = (parentOnly ? r.route.slice(-1) : [r.label,...r.words,r.clip,r.frame]).map(normalized);
    if (parentOnly && !names.length) continue;
    let score=0;
    for (const x of tokens) {
      if (names.includes(x)) score+=2;
      else if (x.length>1 && names.some(v=>v.includes(x))) score+=1;
      else {score=-1; break;}
    }
    if (score<0) continue;
    if (last && r.t==null) continue;
    found.push({r,score});
  }
  const latest = new Map();
  if (last) {
    for (const {r} of found) {
      // Do not compare timestamps from different recordings or methods.
      const key=JSON.stringify([r.family,r.clip,r.model,r.label]);
      latest.set(key, Math.max(latest.get(key)??-1,r.t));
    }
  }
  const order=(a,b)=>a<b?-1:a>b?1:0;
  return found.filter(({r})=>!last || r.t===latest.get(JSON.stringify([r.family,r.clip,r.model,r.label])))
    .sort((a,b)=>b.score-a.score || order(a.r.family,b.r.family) || order(a.r.clip,b.r.clip) ||
          (b.r.t??0)-(a.r.t??0) || order(a.r.label,b.r.label) || order(a.r.model,b.r.model))
    .map(a=>a.r);
}

if (typeof module!=="undefined" && module.exports) {
  module.exports={searchEvidence};
  if (require.main===module) {
    const fs=require("node:fs"), path=require("node:path"), crypto=require("node:crypto");
    const buf=fs.readFileSync(path.join(__dirname,".local","catalog.json"));
    const receipt=JSON.parse(fs.readFileSync(path.join(__dirname,"receipt.json")));
    if (crypto.createHash("sha256").update(buf).digest("hex")!==receipt.files["catalog.json"]) throw Error("Catalog hash mismatch");
    const [question="",family="",clip="",seconds="",model=""]=process.argv.slice(2);
    const matches=searchEvidence(JSON.parse(buf),question,{family,clip,seconds,model});
    console.log(JSON.stringify({question,family,clip,seconds,model,scope:"確認用の候補。未検出を不在とみなさない。",matches},null,2));
  }
}
