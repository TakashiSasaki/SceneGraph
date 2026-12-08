import json,html,csv
from pathlib import Path
H=Path(__file__).resolve().parent;B=H.parent/'003';a=json.loads((H/'analysis.json').read_text(encoding='utf8'));gt={x['id']:x for x in map(json.loads,(B/'annotations.jsonl').read_text(encoding='utf8').splitlines())};g=[json.loads(s) for s in (H/'groups.jsonl').read_text(encoding='utf8').splitlines()];esc=html.escape
page=['<!doctype html><html lang="ja"><meta charset="utf-8"><title>011 自由文の審査</title><style>body{font-family:sans-serif;max-width:1200px;margin:auto}article{border-top:2px solid #888;padding:1em 0}.layout{display:flex;gap:1em;flex-wrap:wrap}.pic{position:relative;width:420px;max-width:100%}.pic img{display:block;width:100%}.box{position:absolute;box-sizing:border-box;border:3px solid}.crop{max-width:420px;max-height:350px}pre{white-space:pre-wrap;font:inherit;background:#f5f5f5;padding:1em}</style><h1>011：画像と自由文の審査</h1><p>左は評価用にGTの主語を緑、目的語を赤で表示した元画像。右は実際にモデルに渡した切り出し画像。枠・正解情報はモデルには渡していない。自由文から同じ個体・方向を確認できない場合は不明とし、単語の出現のみで正解としない。画像のクレジットは003/ATTRIBUTION.md。審査の詳細は REVIEW_GUIDE.md を参照。審査表 review.csv の空欄は未確認。</p>']
with (H/'review.csv').open('w',encoding='utf-8-sig',newline='') as f:
 w=csv.writer(f);w.writerow(['group_index','image_id','source','object_count','gt_subject','gt_predicate','gt_object','target_objects_identified_yes_no_uncertain','relationship_correct_yes_no_uncertain','notes'])
 for r in a['rows']:
  i=r['id'];t=gt[i];k=r['group_index'];w.writerow([k,i,r['source'],r['count'],t['subject']['label'],t['predicate'],t['object']['label'],'','','']);boxes=[]
  for side,col in [('subject','#00dd00'),('object','#f00')]:
   x=t[side]['bbox'];boxes.append(f'<div class="box" style="left:{x[0]*100:.4f}%;top:{x[1]*100:.4f}%;width:{(x[2]-x[0])*100:.4f}%;height:{(x[3]-x[1])*100:.4f}%;border-color:{col}"></div>')
  title=esc(f"{k:04d} {i} {r['source']} {r['count']} objects | GT: {t['subject']['label']} {t['predicate']} {t['object']['label']}")
  page.append(f'<article><h2>{title}</h2><div class="layout"><div class="pic"><img loading="lazy" src="../003/images/{esc(i)}.jpg">{"".join(boxes)}</div><img class="crop" loading="lazy" src="{esc(g[k]["crop_path"])}"></div><pre>{esc(r["content"])}</pre></article>')
page.append('</html>');(H/'review.html').write_text('\n'.join(page),encoding='utf8');print('review cases',len(a['rows']))
