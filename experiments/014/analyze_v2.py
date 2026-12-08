import json,collections
from pathlib import Path
H=Path(__file__).resolve().parent;R=H.parents[1];B=R/'experiments/003';cfg=json.loads((B/'config.json').read_text());aliases=cfg['class_aliases'];rels=cfg['predicate_aliases'];images=[json.loads(s) for s in (B/'images.jsonl').read_text(encoding='utf8').splitlines()];gt={x['id']:x for x in map(json.loads,(B/'annotations.jsonl').read_text(encoding='utf8').splitlines())};pairs=[json.loads(s) for s in (H/'pairs.jsonl').read_text(encoding='utf8').splitlines()];byimage=collections.defaultdict(list)
for p in pairs:byimage[p['image_id']].append(p)
def norm(s,table):
 s=' '.join(str(s).lower().strip().replace('_',' ').split());s=s[2:] if s.startswith('a ') else s;return table.get(s,s)
def iou(a,b):
 area=lambda z:max(0,z[2]-z[0])*max(0,z[3]-z[1]);inter=max(0,min(a[2],b[2])-max(a[0],b[0]))*max(0,min(a[3],b[3])-max(a[1],b[1]));den=area(a)+area(b)-inter;return inter/den if den else 0
def get(path):
 if not path.exists():return None,'missing'
 r=json.loads(path.read_text(encoding='utf8'));status=r['status']
 if status!='ok':return None,status
 try:
  data=json.loads(json.loads(r['response_text'])['choices'][0]['message']['content']);return data['edges'],'ok'
 except (KeyError,ValueError,TypeError,IndexError):return None,'invalid'
def readgraph(i):
 p=R/'experiments/004/runs/direct1536'/f'{i}-direct.json';return json.loads(p.read_text(encoding='utf8'))['graph']['nodes']
def evaluate(i,nodes,edges):
 target=gt[i]; subjects=[n['id'] for n in nodes if norm(n['label'],aliases)==target['subject']['label'] and iou(n['bbox'],target['subject']['bbox'])>=.5];objects=[n['id'] for n in nodes if norm(n['label'],aliases)==target['object']['label'] and iou(n['bbox'],target['object']['bbox'])>=.5];both=any(a!=b for a in subjects for b in objects);match=any(e.get('subject_id') in subjects and e.get('object_id') in objects and e.get('subject_id')!=e.get('object_id') and norm(e.get('predicate'),rels)==target['predicate'] for e in edges);return both,match,subjects,objects
methods={}
for m in ('qwen','gemma'):
 methods[f'direct_{m}']=('direct',m,None);methods[f'choice_{m}']=('choice',m,None)
 for out in ('qwen','gemma'):
  methods[f'full_{m}_to_{out}']=('extract_full',m,out);methods[f'pair_{m}_to_{out}']=('extract_pair',m,out)
rows=[]
for rec in images:
 i=rec['id'];nodes=readgraph(i); row={'id':i,'group':gt[i]['group'],'methods':{}}
 for name,(mode,m,out) in methods.items():
  if mode=='direct':paths=[H/'runs/full_image_v2'/m/f'{i}-direct.json']
  elif mode=='choice':paths=[H/'runs/pairs_v2/choice'/m/(p['key']+'.json') for p in byimage[i]]
  elif mode=='extract_full':paths=[H/'runs/pairs_v2/extract_full'/f'{m}_to_{out}'/f'{i}.json']
  else:paths=[H/'runs/pairs_v2/extract_pair'/f'{m}_to_{out}'/(p['key']+'.json') for p in byimage[i]]
  outputs=[get(p) for p in paths];edges=[e for x,status in outputs if x is not None for e in x];counts=collections.Counter(status for _,status in outputs);both,hit,subjects,objects=evaluate(i,nodes,edges);row['methods'][name]={'both_nodes':both,'recalled':hit,'subject_ids':subjects,'object_ids':objects,'output_status':dict(counts),'edge_count':len(edges),'reason':'matched' if hit else 'node_missing' if not both else 'outputs_missing_or_failed' if sum(v for k,v in counts.items() if k!='ok') else 'relation_or_direction_mismatch'}
 rows.append(row)
summary={}
for name in methods:
 rs=[r['methods'][name] for r in rows];status=collections.Counter()
 for r in rs:status.update(r['output_status'])
 summary[name]={'images':len(rs),'both_nodes':sum(x['both_nodes'] for x in rs),'recalled':sum(x['recalled'] for x in rs),'conditional_recalled':sum(x['recalled'] and x['both_nodes'] for x in rs),'output_status':dict(status),'reasons':dict(collections.Counter(x['reason'] for x in rs))}
result={'scope':'003: one selected positive edge/image; missing counted as not recalled; unmatched predictions are not negative examples; no precision; 004 Qwen nodes fixed; description correctness requires human review','summary':summary,'per_image':rows}
(H/'analysis_v2.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf8')
lines=['# 実験014：自動集計（人手審査前）','','003と同じ40画像、画像ごとに事前選定した正例1関係のみ。両端のラベルとIoU>=0.5、述語・向きが一致したとき回収。未注釈の予測を負例としないため適合率は計算しない。未完了・失敗を回収なしに含む。自由文が正しいか、曖昧な対象の対応が妥当かは人手未確認。','', '| 方法 | 両端あり | 対象関係回収 | 出力状態 |','|---|---:|---:|---|']
for name,s in summary.items():lines.append(f"| {name} | {s['both_nodes']}/40 | {s['recalled']}/40 | {json.dumps(s['output_status'],ensure_ascii=False)} |")
lines.extend(['','画像別の一致・候補・出力状態・失敗分類は analysis_v2.json を参照。relation_or_direction_mismatch は関係の欠落・別述語・逆方向をまとめた分類であり、原因を断定しない。ペア条件の一部失敗があっても別ペアから回収すれば成功とする。失敗出力や欠測を除外した性能ではない。','', '同一40画像を繰り返し使った探索的試験。候補と切出しに関係対象以外が入る場合、自然文からのID対応は不確か。入力・生応答・設定は runs/full_image_v2、runs/pairs_v2、pairs.jsonl、WORKPLAN.md を参照。'])
(H/'RESULTS_v2.md').write_text('\n'.join(lines)+'\n',encoding='utf8');print(json.dumps(summary,ensure_ascii=False,indent=2))
