import csv,json,collections,sys
from pathlib import Path
H=Path(__file__).resolve().parent;p=Path(sys.argv[1]) if len(sys.argv)>1 else H/'review.csv';groups=[json.loads(s) for s in (H/'groups.jsonl').read_text(encoding='utf8').splitlines()];rows=list(csv.DictReader(p.open(encoding='utf-8-sig',newline='')));assert len(rows)==len(groups);labels={'yes':'yes','y':'yes','はい':'yes','正しい':'yes','no':'no','n':'no','いいえ':'no','誤り':'no','uncertain':'uncertain','不明':'uncertain','判断不能':'uncertain','':'unreviewed'};pergroup=collections.Counter();perimage=collections.defaultdict(list)
for row in rows:
 j=int(row['group_index']);g=groups[j];assert row['image_id']==g['id'] and row['source']==g['source']
 for mode in ('with_count','without_count'):
  x=row[mode+'_objects'].strip().lower();y=row[mode+'_relation'].strip().lower();assert x in labels and y in labels,(j,mode,x,y);x,y=labels[x],labels[y];status='hit' if x==y=='yes' else 'miss' if 'no' in (x,y) else 'pending';pergroup[(g['source'],str(g['count']),mode,status)]+=1;perimage[(g['source'],g['id'],mode)].append(status)
counts=collections.Counter()
for (source,i,mode),v in perimage.items():counts[(source,mode,'hit' if 'hit' in v else 'miss' if all(x=='miss' for x in v) else 'pending')]+=1
out={'review_file':str(p),'per_group':{'/'.join(k):v for k,v in pergroup.items()},'per_image':{'/'.join(k):v for k,v in counts.items()},'notes':'Input human judgments; blank/uncertain are pending; any confirmed group hit per image.'};(H/'human-review-analysis.json').write_text(json.dumps(out,ensure_ascii=False,indent=2),encoding='utf8');print(json.dumps(out,ensure_ascii=False,indent=2))
