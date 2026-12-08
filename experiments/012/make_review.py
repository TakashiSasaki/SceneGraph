import json,csv,html
from pathlib import Path
H=Path(__file__).resolve().parent;P=H.parent/'011';B=H.parent/'003';before=json.loads((P/'analysis.json').read_text(encoding='utf8'))['rows'];after=json.loads((H/'analysis.json').read_text(encoding='utf8'))['rows'];gs=[json.loads(s) for s in (H/'groups.jsonl').read_text(encoding='utf8').splitlines()];gt={r['id']:r for r in map(json.loads,(B/'annotations.jsonl').read_text(encoding='utf8').splitlines())};esc=html.escape;page=['<!doctype html><html lang="ja"><meta charset="utf-8"><title>012 対応画像の自由文比較</title><style>body{font-family:sans-serif;max-width:1250px;margin:auto}article{border-top:2px solid #888;padding:1em 0}.flex{display:flex;gap:1em;flex-wrap:wrap}.pic{position:relative;width:410px;max-width:100%}.pic img{width:100%;display:block}.box{position:absolute;box-sizing:border-box;border:3px solid}.crop{max-width:410px;max-height:350px}.answer{flex:1;min-width:340px;white-space:pre-wrap;background:#f3f3f3;padding:1em}</style><h1>物体数あり／なしの対応比較</h1><p>左の緑枠はGT主語、赤枠は目的語。枠はモデルに渡していない。実際のcropと2つの全文を確認し、同じ物体・向きか不明なときは不明とする。判定はreview.csvに入力。011のreview.csvは上書きしない。</p>']
with (H/'review.csv').open('w',encoding='utf-8-sig',newline='') as f:
 w=csv.writer(f);w.writerow(['group_index','image_id','source','object_count_for_count_condition','gt_subject','gt_predicate','gt_object','with_count_objects','with_count_relation','without_count_objects','without_count_relation','notes'])
 for a,b,g in zip(before,after,gs):
  assert a['group_index']==b['group_index'];i=a['id'];t=gt[i];w.writerow([a['group_index'],i,g['source'],g['count'],t['subject']['label'],t['predicate'],t['object']['label'],'','','','','']);boxes=[]
  for side,col in [('subject','#00d800'),('object','#e00000')]:
   q=t[side]['bbox'];boxes.append(f'<div class="box" style="left:{q[0]*100:.4f}%;top:{q[1]*100:.4f}%;width:{(q[2]-q[0])*100:.4f}%;height:{(q[3]-q[1])*100:.4f}%;border-color:{col}"></div>')
  title=esc(f"{a['group_index']:04d} {i} {g['source']} | GT {t['subject']['label']} {t['predicate']} {t['object']['label']}")
  original=json.loads((P/'runs'/f"{a['group_index']:04d}.json").read_text(encoding='utf8')).get('content','')
  current=json.loads((H/'runs'/f"{a['group_index']:04d}.json").read_text(encoding='utf8')).get('content','')
  page.append(f'<article><h2>{title}</h2><div class="flex"><div class="pic"><img loading="lazy" src="../003/images/{esc(i)}.jpg">{"".join(boxes)}</div><img class="crop" loading="lazy" src="../011/{esc(g["crop_path"])}"></div><div class="flex"><div class="answer"><b>個数あり</b> ({a["status"]})<br>{esc(original)}</div><div class="answer"><b>個数なし</b> ({b["status"]})<br>{esc(current)}</div></div></article>')
page.append('</html>');(H/'review.html').write_text('\n'.join(page),encoding='utf8');print('review cases',len(gs))
