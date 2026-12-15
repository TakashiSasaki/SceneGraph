"""CPU-only, non-filtering overlap audit of the two frozen photo cohorts."""
import argparse
import hashlib
import html
import json
import math
import unicodedata
from datetime import datetime
from pathlib import Path
from urllib.parse import urlsplit,unquote,quote
from zoneinfo import ZoneInfo

import numpy as np
from PIL import Image

HERE=Path(__file__).resolve().parent
OLD=HERE.parents[2]/'objects_media'
NEW=HERE.parent
OUT=HERE/'reports'
SIZE=32
DISTANCE=10
DHASH_DISTANCE=12
MAE=0.05
RATIO=0.05

def digest(b):return hashlib.sha256(b).hexdigest()
def sha(p):return digest(p.read_bytes())
def jsonlines(p):return [json.loads(x) for x in p.read_text(encoding='utf8').splitlines()]
def pack(rows):return b''.join((json.dumps(r,ensure_ascii=False,sort_keys=True)+'\n').encode('utf8') for r in rows)
def normal(text):return ' '.join(unicodedata.normalize('NFKC',str(text or '')).casefold().split())
def author_key(url):
    parsed=urlsplit(url or '')
    pieces=[unquote(x).casefold() for x in parsed.path.split('/') if x]
    return pieces[1] if parsed.netloc.casefold() in ('flickr.com','www.flickr.com') and len(pieces)>=2 and pieces[0] in ('people','photos') else ''
def dhash(gray):
    a=np.asarray(gray.resize((9,8),Image.Resampling.LANCZOS),dtype=np.int16)
    return sum(int(v)<<i for i,v in enumerate((a[:,1:]>a[:,:-1]).flat))
def phash(gray):
    a=np.asarray(gray.resize((32,32),Image.Resampling.LANCZOS),dtype=np.float64)
    x=np.arange(32,dtype=np.float64);k=np.arange(8,dtype=np.float64)[:,None]
    basis=np.cos(np.pi*(2*x+1)*k/64)
    values=(basis@a@basis.T).reshape(-1)[1:]
    median=float(np.median(values))
    return sum(int(v>median)<<i for i,v in enumerate(values))

def load():
    items=[]
    source_hashes={}
    for group,base,n in [('old56',OLD,56),('new60',NEW,60)]:
        image_file=base/'images.jsonl';credit_file=base/'credits.jsonl'
        source_hashes[group]={'images_jsonl':sha(image_file),'credits_jsonl':sha(credit_file)}
        images=jsonlines(image_file);credits=jsonlines(credit_file)
        if len(images)!=n or len(credits)!=n or [x['id'] for x in images]!=[x['id'] for x in credits]:
            raise ValueError('different cohort or credit order '+group)
        for im,cr in zip(images,credits):
            path=(base/im['path']).resolve()
            if not path.is_relative_to((base/'.local/images').resolve()) or not path.is_file():
                raise ValueError('invalid image path')
            if sha(path)!=im['sha256'] or im['sha256']!=cr['sha256']:raise ValueError('image hash mismatch')
            with Image.open(path) as image:
                if image.size!=(im['width'],im['height']) or image.getexif().get(274,1)!=1:
                    raise ValueError('image size or orientation mismatch')
                rgb=image.convert('RGB'); gray=rgb.convert('L')
                rgb_hash=digest(rgb.tobytes())
                thumb=np.asarray(rgb.resize((SIZE,SIZE),Image.Resampling.LANCZOS),dtype=np.int16)
                dh=dhash(gray);ph=phash(gray)
            items.append({'group':group,'id':im['id'],'jpeg_sha256':im['sha256'],
                'rgb_sha256':rgb_hash,'width':im['width'],'height':im['height'],
                'phash':f'{ph:016x}','dhash':f'{dh:016x}','author':cr['author'],
                'author_url':cr['author_url'],'author_key':author_key(cr['author_url']),
                'title':cr['title'],'title_key':normal(cr['title']),'page_url':cr['page_url'],
                'local_link':('../../../../objects_media/' if group=='old56' else '../../')+im['path'],
                '_thumb':thumb})
    if len({x['id'] for x in items})!=116:raise ValueError('duplicate ID across cohorts')
    return items,source_hashes

def compute(items):
    pairs=[]; nearest={x['id']:[] for x in items}
    for i,a in enumerate(items):
        for b in items[i+1:]:
            ph=(int(a['phash'],16)^int(b['phash'],16)).bit_count()
            dh=(int(a['dhash'],16)^int(b['dhash'],16)).bit_count()
            ratio=abs((a['width']/a['height'])/(b['width']/b['height'])-1)
            mae=float(np.mean(np.abs(a['_thumb']-b['_thumb']))/255)
            exact=(a['width'],a['height'],a['rgb_sha256'])==(b['width'],b['height'],b['rgb_sha256'])
            near=ratio<=RATIO and ((ph<=DISTANCE and dh<=DHASH_DISTANCE) or mae<=MAE)
            same_author=bool(a['author_key']) and a['author_key']==b['author_key']
            same_display=bool(normal(a['author'])) and normal(a['author'])==normal(b['author'])
            same_title=bool(a['title_key']) and a['title_key']==b['title_key']
            scope='cross' if a['group']!=b['group'] else a['group']
            record={'a':a['id'],'b':b['id'],'a_group':a['group'],'b_group':b['group'],'scope':scope,
                'exact_jpeg':a['jpeg_sha256']==b['jpeg_sha256'],'exact_rgb':exact,'near_candidate':near,
                'same_author_profile':same_author,'same_author_display':same_display,'same_title':same_title,
                'phash_hamming':ph,'dhash_hamming':dh,'rgb_thumbnail_mae':round(mae,8),'aspect_ratio_relative_diff':round(ratio,8)}
            if scope=='cross':
                nearest[a['id']].append(record);nearest[b['id']].append(record)
            if exact or near or same_author or same_display or same_title:pairs.append(record)
    pairs.sort(key=lambda x:(not x['exact_rgb'],not x['near_candidate'],x['phash_hamming'],x['rgb_thumbnail_mae'],x['a'],x['b']))
    near_rows=[]
    for ident,records in sorted(nearest.items()):
        records.sort(key=lambda x:(x['phash_hamming'],x['dhash_hamming'],x['rgb_thumbnail_mae'],x['a'],x['b']))
        for rank,rec in enumerate(records[:3],1):
            near_rows.append({'image':ident,'rank':rank,**rec})
    return pairs,near_rows

def results():
    items,sources=load();pairs,near_rows=compute(items)
    counts={}
    for scope in ('old56','new60','cross'):
        rows=[r for r in pairs if r['scope']==scope]
        counts[scope]={'exact_jpeg':sum(r['exact_jpeg'] for r in rows),'exact_rgb':sum(r['exact_rgb'] for r in rows),
                       'near_candidate':sum(r['near_candidate'] for r in rows),
                       'same_author_profile':sum(r['same_author_profile'] for r in rows),
                       'same_author_display':sum(r['same_author_display'] for r in rows),
                       'same_title':sum(r['same_title'] for r in rows),
                       'same_author_and_title':sum(r['same_author_profile'] and r['same_title'] for r in rows)}
    public=[{k:v for k,v in x.items() if k!='_thumb'} for x in items]
    data={'source_sha256':sources,'cohort_sizes':{'old56':56,'new60':60},'pair_count':116*115//2,
          'method':{'phash_hamming_max':DISTANCE,'dhash_hamming_max':DHASH_DISTANCE,'rgb32_lanczos_mae_max':MAE,
                    'relative_aspect_ratio_max':RATIO,'near_rule':'aspect AND ((phash AND dhash) OR thumbnail_mae)',
                    'exact':'RGB bytes after Pillow convert RGB with matching width/height; no image written'},
          'counts':counts,'limitations':'Candidates only. No pair is removed; perceptual thresholds can miss crops or similar images. Author profile/title are metadata, not proof of scene identity.'}
    return public,pairs,near_rows,data

def gallery(items,pairs,summary):
    index={(x['group'],x['id']):x for x in items}
    cards=[]
    for row in pairs:
        a=index[row['a_group'],row['a']];b=index[row['b_group'],row['b']]
        def panel(x):
            return f'<div><img loading="lazy" src="{quote(x["local_link"],safe="/._-")}" alt="{html.escape(x["id"])}"><p>{html.escape(x["group"])} / {html.escape(x["id"])}<br>{html.escape(str(x["author"]))} · {html.escape(str(x["title"]))}</p></div>'
        flags=', '.join(name for name,key in [('RGB一致','exact_rgb'),('近似候補','near_candidate'),('作者URL一致','same_author_profile'),('作者名一致','same_author_display'),('題名一致','same_title')] if row[key])
        cards.append(f'<article><h2>{html.escape(row["scope"])} — {flags} · pHash {row["phash_hamming"]}、縮小RGB差 {row["rgb_thumbnail_mae"]:.4f}</h2><section>{panel(a)}{panel(b)}</section></article>')
    if not cards:cards=['<p>該当する候補はありません。閾値外の類似写真がないことを保証しません。</p>']
    return ('<!doctype html><html lang="ja"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'
        '<title>写真の重複候補</title><style>body{font:16px/1.5 Segoe UI,Meiryo,sans-serif;background:#eff4f2;color:#1a302a;margin:24px}'
        'main{max-width:1000px;margin:auto}article{background:white;border-radius:10px;padding:16px;margin:14px 0}'
        'h2{font-size:16px}section{display:grid;grid-template-columns:1fr 1fr;gap:12px}img{width:100%;height:270px;object-fit:contain;background:#eee}'
        'p{overflow-wrap:anywhere}</style><main><h1>写真の近似候補</h1><p>数値による候補提示です。自動判定で画像を除外していません。'
        '同じ場面かは原画像を確認し、閾値外の重複にも注意してください。</p>'+''.join(cards)+'</main></html>\n').encode('utf8')

def report(summary,stamp):
    counts=summary['counts']
    rows=['# 2つの収納用品画像群の重複診断','',
          '診断時刻：'+stamp+'。旧56枚と第2セット60枚の合計116枚・6,670組。'
          '公開出典と画像だけを使い、画像を削除・選別していない。','',
          '| 対象 | JPEG一致 | RGB完全一致 | 近似画像候補 | 作者プロフィール一致 | 作者表示名一致 | 題名一致 | 作者と題名の両方一致 |',
          '|---|---:|---:|---:|---:|---:|---:|---:|']
    for scope in ('old56','new60','cross'):
        x=counts[scope]
        rows.append(f"| {scope} | {x['exact_jpeg']} | {x['exact_rgb']} | {x['near_candidate']} | {x['same_author_profile']} | {x['same_author_display']} | {x['same_title']} | {x['same_author_and_title']} |")
    rows += ['', '[近似・同作者・同題名の候補を画像で確認](gallery.html) ｜ [該当ペアの全数値と出典](pairs.jsonl) ｜ '
             '[各画像の別集合における近傍3件](nearest.jsonl) ｜ [全画像の指紋と作者・題名](images.jsonl) ｜ [集計](summary.json)','',
             'RGB完全一致は画像をPillowでRGBに展開し、幅・高さとピクセルバイト列のSHA-256を比較した。'
             '画像をPNG等へ保存していない。圧縮違いでも展開画素が同じなら一致する。','',
             '近似候補は縦横比の相対差5%以下で、pHashのHamming距離10以下かつdHash距離12以下、'
             'または32×32縮小RGBの平均絶対差0.05以下を満たす組。回転・トリミング・画角変更、明るさや強い圧縮では見逃し得る。'
             '類似候補は人手確認前で、同一写真と断定しない。基準は診断用で、しきい値外の重複がないことは示さない。','',
             'nearest.jsonlには閾値を満たさない場合を含め、各画像について反対側の集合からpHash距離・dHash距離・RGB差の順に近い3件を記録する。候補順位であり同一性の評価ではない。','',
             '作者一致はFlickrプロフィールの識別子または別集計の表示名、題名一致はUnicode正規化・大小文字と空白を揃えた文字列の完全一致。'
             '一般的な題名や同じ作者の別写真も含まれ、同じ場所・撮影系列という証拠ではない。'
             '作者の改名や別アカウント・異なる題名では一致を検出できない。写真のIDと各数値は全てpairs.jsonlに記録。','',
             '再現は audit.py --check。入力画像、出典台帳、各指紋、全ペア、集計、HTMLと報告を再計算する。'
             'どちらの集合も公開画像・注釈を用いた探索で、独立した人間による評価や未知の撮影環境を保証しない。','']
    return '\n'.join(rows).encode('utf8')

def generated(stamp):
    images,pairs,near_rows,summary=results()
    return {'images.jsonl':pack(images),'pairs.jsonl':pack(pairs),
            'nearest.jsonl':pack(near_rows),
            'summary.json':(json.dumps(summary,ensure_ascii=False,indent=2)+'\n').encode('utf8'),
            'gallery.html':gallery(images,pairs,summary),'REPORT.md':report(summary,stamp)}

def main():
    a=argparse.ArgumentParser();a.add_argument('--save',action='store_true');a.add_argument('--check',action='store_true');args=a.parse_args()
    if args.save==args.check:raise ValueError('choose --save or --check')
    if args.save:
        if OUT.exists():raise ValueError('existing report; refuse overwrite')
        stamp=datetime.now(ZoneInfo('Asia/Tokyo')).isoformat(timespec='seconds')
        output=generated(stamp);OUT.mkdir()
        for name,data in output.items():(OUT/name).write_bytes(data)
        receipt={'created_jst':stamp,'outputs':{k:digest(v) for k,v in output.items()},'script_sha256':sha(Path(__file__))}
        (OUT/'receipt.json').write_text(json.dumps(receipt,ensure_ascii=False,indent=2)+'\n',encoding='utf8',newline='\n')
    else:
        receipt=json.loads((OUT/'receipt.json').read_text(encoding='utf8'))
        if receipt['script_sha256']!=sha(Path(__file__)):raise ValueError('changed audit script')
        output=generated(receipt['created_jst'])
        if receipt['outputs']!={k:digest(v) for k,v in output.items()}:raise ValueError('changed digest')
        for k,v in output.items():
            if (OUT/k).read_bytes()!=v:raise ValueError('changed output '+k)
    print('verified',len(output),'files')
if __name__=='__main__':main()
