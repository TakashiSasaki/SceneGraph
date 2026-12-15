"""Update the 501-row audit conservatively using frozen supplementary comparisons."""
import csv, hashlib, json, collections
from pathlib import Path
from datetime import datetime
from zoneinfo import ZoneInfo

H=Path(__file__).resolve().parent
E=H.parent
OUT=H/'reports/progress-04'
def tsv(p):
 with p.open(encoding='utf8',newline='') as f:return list(csv.DictReader(f,delimiter='\t'))
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def build():
 old=tsv(H/'reports/progress-03/ledger.tsv'); cond=tsv(E/'conditions.tsv'); k2=tsv(E/'k2_rank/tables/conditions.tsv')
 assert len(old)==len(cond)==501 and len({r['condition_id'] for r in old})==501
 assert [x['condition_id'] for x in old]==[x['condition_id'] for x in cond]
 mapping={r['condition_id']:r for r in k2};assert len(mapping)==104 and set(mapping)<={r['condition_id'] for r in old}
 assert collections.Counter(x['status'] for x in k2)=={'target_only':36,'ranking_only':36,'not_measured':32}
 new=[]
 for row in old:
  row=dict(row); row['前回基準判定']=row['判定']; row['今回追加根拠']=''; row['今回の限界']=''
  evidence=mapping.get(row['condition_id'])
  if evidence:
   typ=evidence['status']
   row['今回追加根拠']='k2_rank/tables/conditions.tsv: '+typ+' '+evidence['evidence']
   if typ=='target_only':row['今回の限界']='I2は対象語のみの診断。最後の所在・時刻の評価ではない。'
   elif typ=='ranking_only':row['今回の限界']='I4は部分資料の順位診断。独立した現物・経路・時刻の正解なし。'
   else:row['今回の限界']='段階方式・R5はこのK2比較では未測定。'
   if typ!='not_measured' and row['判定']=='当該試験未確認':row['判定']='補助試験のみ'
  new.append(row)
 return old,new,k2
def write():
 if OUT.exists(): raise SystemExit('refusing to overwrite existing snapshot')
 start=datetime.now(ZoneInfo('Asia/Tokyo')).isoformat(timespec='seconds')
 old,new,k2=build()
 paths=['coverage_plan/reports/progress-03/ledger.tsv','conditions.tsv','k2_rank/tables/conditions.tsv','k2_rank/RESULTS.md','nested_media/README.md','nested_video/RESULTS.md','nested_ties/RESULTS.md','history_extension/README.md','objects_media/images.jsonl','objects_media/evaluation.jsonl','objects_media/counts.json','objects_transfer/PLAN.md','frame_stage/README.md','book_graphs/README.md','book_graphs/reports/summary.tsv','frame_one/README.md']
 versions={p:sha(E/p) for p in paths}
 imgs=[json.loads(x) for x in (E/'objects_media/images.jsonl').read_text(encoding='utf8').splitlines()]
 ev=[json.loads(x) for x in (E/'objects_media/evaluation.jsonl').read_text(encoding='utf8').splitlines()]
 assert len(imgs)==len(ev)==56 and len({x['sha256'] for x in imgs})==56 and sum(len(x['boxes']) for x in ev)==127
 assert [x['id'] for x in imgs]==[x['id'] for x in ev]
 finish=datetime.now(ZoneInfo('Asia/Tokyo')).isoformat(timespec='seconds')
 stats={s:dict(collections.Counter(x['判定'] for x in new if x['split']==s)) for s in ['development','independent']}
 changes=[x for x in new if x['判定']!=x['前回基準判定']]
 OUT.mkdir(parents=True)
 with (OUT/'ledger.tsv').open('w',encoding='utf8',newline='') as f:
  w=csv.DictWriter(f,fieldnames=new[0].keys(),delimiter='\t',lineterminator='\n');w.writeheader();w.writerows(new)
 snap={'start_jst':start,'finish_jst':finish,'scope':'progress-03 baseline plus frozen k2_rank, named supplementary studies and 56 new object images; no queue or open execution checked','versions':versions,'status':stats,'reclassifications':len(changes),'k2':dict(collections.Counter(x['status'] for x in k2)),'objects_images':len(imgs),'objects_boxes':sum(len(x['boxes']) for x in ev)}
 (OUT/'snapshot.json').write_text(json.dumps(snap,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
 print(json.dumps(snap,ensure_ascii=True,indent=2))
if __name__=='__main__':write()
