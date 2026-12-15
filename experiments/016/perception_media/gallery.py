"""Build a local-only visual index of selected Perception Test train clips."""
import argparse
import hashlib
import html
import json
from pathlib import Path
from urllib.parse import quote

HERE=Path(__file__).resolve().parent
REFERENCE=HERE/'.local/reference.jsonl'
INPUTS=HERE/'inputs.jsonl'
OUTPUT=HERE/'gallery.html'
SELECTED=HERE/'selected_ids.txt'
FAMILIES={'book-bag-changes':'本・バッグの動作', 'book-box':'本・箱の動作',
          'bottle-box':'ボトル・箱の動作', 'pen-box':'ペン・箱の動作',
          'bag-bag':'バッグ同士の動作'}
LABELS={38:'入れるふり',46:'何かを何かに入れる',53:'何かから何かを取り出す'}

def read_jsonl(path):
    return [json.loads(line) for line in path.read_text(encoding='utf8').splitlines()]

def esc(value): return html.escape(str(value),quote=True)
def clock(us):
    sec=us/1_000_000
    return f'{int(sec//60):02d}:{sec%60:05.2f}'
def url(path): return quote(path,safe='/._-')

def build():
    ids=SELECTED.read_text(encoding='utf8').splitlines()
    references={x['video']:x for x in read_jsonl(REFERENCE)}
    frames={v:[] for v in ids}
    for row in read_jsonl(INPUTS):
        if row['clip'] not in frames: raise ValueError('unexpected frame clip')
        p=(HERE/row['path']).resolve()
        if not p.is_relative_to((HERE/'.local/frames').resolve()) or not p.is_file():
            raise ValueError('missing or unsafe manifest frame')
        frames[row['clip']].append(row)
    if len(ids)!=25 or len(set(ids))!=25 or set(ids)!=set(references):
        raise ValueError('selected/reference video mismatch')
    sections=[]
    for vid in ids:
        ref=references[vid]; rows=sorted(frames[vid],key=lambda r:r['t_us'])
        if not rows or ref['family'] not in FAMILIES: raise ValueError('missing frames or family')
        relevant=[a for a in ref['action_localisation'] if a['label_id'] in LABELS]
        if not relevant: raise ValueError('missing target action for '+vid)
        video='../../../.local/data/perception016/videos/'+vid+'.mp4'
        if not (HERE/video).is_file(): raise ValueError('missing local video '+vid)
        event=min(relevant,key=lambda a:a['timestamps'][0])
        start,end=event['timestamps']
        desired=[max(0,start-1_000_000),start,(start+end)//2,end,end+1_000_000]
        selected=[]
        for t in desired:
            row=min(rows,key=lambda r:(abs(r['t_us']-t),r['t_us']))
            if row not in selected:selected.append(row)
        thumbs=[]
        for row in selected:
            if hashlib.sha256((HERE/row['path']).read_bytes()).hexdigest()!=row['sha256']:
                raise ValueError('frame SHA-256 mismatch '+row['id'])
            seconds=row['t_us']/1_000_000
            thumbs.append(f'<a class="thumb" href="{url(video)}#t={seconds:.6f}" '
                          f'onclick="return seek(event,this,{seconds:.6f})">'
                          f'<img loading="lazy" src="{url(row["path"])}" alt="{esc(vid)} {clock(row["t_us"])} のコマ">'
                          f'<span>{clock(row["t_us"])}</span></a>')
        actions=[]
        for a in relevant:
            a0,a1=a['timestamps'];sec=a0/1_000_000
            actions.append(f'<li><a href="{url(video)}#t={sec:.6f}" onclick="return seek(event,this,{sec:.6f})">'
                           f'{clock(a0)}–{clock(a1)}</a> {esc(LABELS[a["label_id"]])} '
                           f'<span class="muted">({esc(a["label"])})</span></li>')
        sections.append(f'''<article id="{esc(vid)}"><header><div><div class="tag">{esc(FAMILIES[ref["family"]])}</div>
<h2>{esc(vid)}</h2></div><a class="source" href="{url(video)}">動画を直接開く ↗</a></header>
<video controls preload="none" src="{url(video)}"></video>
<div class="images">{''.join(thumbs)}</div>
<p class="hint">最初の対象動作の前・開始・途中・終了・後に近い保存済みコマ。選択コマを押すと動画の該当時刻に移動します。</p>
<details><summary>公開注釈の動作と時刻（{len(actions)}件）</summary><ul>{''.join(actions)}</ul></details></article>''')
    return '''<!doctype html>
<html lang="ja"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Perception Test | 25動画の閲覧</title>
<style>
:root{color-scheme:light;--ink:#172929;--muted:#566e69;--green:#126557;--line:#d5e3df}
*{box-sizing:border-box}body{margin:0;background:#f3f7f5;color:var(--ink);font:16px/1.6 "Segoe UI",Meiryo,sans-serif}
.hero{background:#183f39;color:#fff;padding:38px max(24px,calc((100vw - 1260px)/2));}
.hero small{letter-spacing:.14em;color:#a9dccc}.hero h1{font-size:clamp(27px,4vw,42px);margin:6px 0 8px;line-height:1.25}
.hero p{max-width:840px;color:#d7e9e3;margin:0}main{max-width:1308px;margin:auto;padding:24px}
.notice{background:#e5f1ed;border:1px solid #bbd8cd;border-radius:12px;padding:15px 19px;margin-bottom:24px}
.notice a{color:#085647}.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,530px),1fr));gap:20px}
article{background:#fff;border:1px solid var(--line);border-radius:16px;padding:20px;box-shadow:0 6px 22px #133d2c0a}
header{display:flex;justify-content:space-between;align-items:center;gap:12px;margin-bottom:12px}
h2{font-size:23px;margin:1px 0;line-height:1.2}.tag{color:var(--green);font-size:13px;font-weight:700}
.source{color:var(--green);font-weight:600;white-space:nowrap;font-size:14px}
video{display:block;width:100%;max-height:360px;background:#172929;border-radius:9px;aspect-ratio:16/9}
.images{display:grid;grid-template-columns:repeat(5,1fr);gap:7px;margin-top:12px}
.thumb{position:relative;display:block;color:white}.thumb img{display:block;width:100%;aspect-ratio:16/9;object-fit:cover;border-radius:5px;background:#e5edeb}
.thumb span{position:absolute;right:3px;bottom:3px;background:#10231fdb;padding:0 4px;border-radius:3px;font-size:11px}
.hint,.muted{font-size:13px;color:var(--muted)}.hint{margin:8px 0}details{border-top:1px solid var(--line);padding-top:9px}
summary{cursor:pointer;color:var(--green);font-weight:700}li a{color:#075c4e;font-variant-numeric:tabular-nums}ul{padding-left:22px}
footer{max-width:1308px;margin:auto;padding:10px 24px 45px;color:var(--muted);font-size:13px}
</style></head><body><div class="hero"><small>PERCEPTION TEST · TRAIN · LOCAL REVIEW</small>
<h1>動作と映像の確認</h1><p>25本の公開動画を、保存済みのコマと動作の時刻から確認します。</p></div>
<main><div class="notice"><strong>開発・照合用の閲覧ページです。</strong> 動画と画像はこのPCのGit管理外にあります。時刻は公開注釈です。
動作に参加する物体の並びから、親子関係や収納先を確定したものではありません。
<a href="CREDITS.md">出典・利用条件</a></div><div class="grid">''' + '\n'.join(sections) + '''</div></main>
<footer>Perception Test · Copyright 2022 DeepMind Technologies Limited · CC BY 4.0。画像は動画から抽出・JPEG変換したものです。</footer>
<script>
function seek(event,link,seconds){const card=link.closest('article'),player=card.querySelector('video');
if(!player)return true;event.preventDefault();player.currentTime=seconds;player.play().catch(()=>{});return false;}
</script></body></html>
'''

def main():
    p=argparse.ArgumentParser();p.add_argument('--check',action='store_true');args=p.parse_args()
    value=build()
    if args.check:
        if OUTPUT.read_text(encoding='utf8')!=value:raise ValueError('gallery differs from inputs')
        print('verified 25 clips and manifest images')
    else:
        OUTPUT.write_text(value,encoding='utf8',newline='\n')
        print('wrote gallery for 25 clips')
if __name__=='__main__':main()
