"""Blind, CPU-only photo overlap check. Never read 015 labels or predictions."""
import argparse
import csv
import hashlib
import importlib.util
import io
import json
import math
from collections import defaultdict
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo
import numpy as np
from PIL import Image

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[2]
DATASET=ROOT/'experiments/015/dataset'
EXP=ROOT/'experiments/016'
OUT=HERE/'reports'
REUSE=EXP/'objects_replica/media/duplicates/audit.py'
spec=importlib.util.spec_from_file_location('source_overlap_fingerprints',REUSE)
fp=importlib.util.module_from_spec(spec);spec.loader.exec_module(fp)
GROUPS=['dev40','old001','objects56','replica60','public31','books8']

def digest(b):return hashlib.sha256(b).hexdigest()
def sha(p):return digest(p.read_bytes())
def rows(p):return [json.loads(s) for s in p.read_text(encoding='utf8').splitlines()]
def pack(r):return b''.join((json.dumps(x,ensure_ascii=False,sort_keys=True)+'\n').encode('utf8') for x in r)
def private_hash(namespace,value):return digest((namespace+':'+value).encode()) if value else None

def catalog():
    source_files=[]
    def load(path):
        source_files.append(path)
        return rows(path)
    # Only image identity manifests and source metadata; no evaluation, review,
    # category, bounding-box, question, scoring, prompt or prediction files.
    test=load(DATASET/'images.jsonl')
    dev=load(DATASET/'dev40.jsonl')
    test_sources={r['id']:r['metadata'] for r in load(DATASET/'sources.jsonl')}
    if len(test)!=60 or len(dev)!=40 or set(test_sources)!={r['id'] for r in test}:
        raise ValueError('unexpected 015 image coverage')
    validation={}
    source_files.append(ROOT/'.local/data/openimages/images.csv')
    with (ROOT/'.local/data/openimages/images.csv').open(encoding='utf8',newline='') as f:
        for r in csv.DictReader(f):
            # Read only the ID and the author's profile/display for cross-cohort matching.
            validation[r['ImageID']]={'profile':r['AuthorProfileURL'],'author':r['Author']}
    def metadata(m,profile='AuthorProfileURL',name='Author'):
        return m.get(profile,''),m.get(name,'')
    records=[]
    def add(group,id,path,sha256,profile,author):
        path=path.resolve()
        if not path.is_relative_to(ROOT) or not path.is_file():raise ValueError('missing or unsafe image')
        records.append(dict(group=group,id=str(id),path=path,sha256=sha256,
                            profile=profile,author=author))
    for x in test:
        profile,author=metadata(test_sources[x['id']])
        add('eval60',x['id'],DATASET/x['path'],x['sha256'],profile,author)
    for x in dev:
        m=validation.get(x['id'],{})
        add('dev40',x['id'],DATASET/x['path'],x['sha256'],m.get('profile',''),m.get('author',''))
    for name,base,group in [('objects_media',EXP/'objects_media','objects56'),
                            ('objects_replica',EXP/'objects_replica/media','replica60')]:
        ims=load(base/'images.jsonl'); credits={r['id']:r for r in load(base/'credits.jsonl')}
        if len(ims)!=(56 if name=='objects_media' else 60) or set(credits)!={r['id'] for r in ims}:
            raise ValueError('image or credit coverage')
        for x in ims:
            c=credits[x['id']]
            if x['sha256']!=c['sha256']:raise ValueError('image/credit SHA mismatch')
            add(group,x['id'],base/x['path'],x['sha256'],c['author_url'],c['author'])
    public=load(EXP/'public_media/assets.jsonl')
    for x in public:
        if x['collection']=='Open Images V6 validation':
            add('public31',x['id'],ROOT/'.local/data/scene016'/x['file'],x['sha256'],x.get('author_url',''),x.get('author',''))
    books=load(EXP/'books_media/inputs.jsonl')
    credits={r['id']:r for r in load(EXP/'books_media/credits.jsonl')}
    if len(books)!=8 or set(credits)!={r['id'] for r in books}:raise ValueError('book source coverage')
    for x in books:
        c=credits[x['id']]
        add('books8',c['openimages_id'],EXP/'books_media'/x['path'],x['sha256'],c.get('author_page',''),c.get('author',''))
    for filename in ('core_real_manifest.json','extra_real_manifest.json'):
        path=ROOT/'experiments/001'/filename;source_files.append(path)
        data=json.loads(path.read_text(encoding='utf8'))
        for x in data['records']:
            if x['dataset']!='openimages-v6-validation':continue
            m=validation.get(str(x['id']),{})
            primary=ROOT/x['path'];alternate=ROOT/'.local/data/openimages'/(str(x['id'])+'.jpg')
            add('old001',x['id'],primary if primary.is_file() else alternate,x['sha256'],m.get('profile',''),m.get('author',''))
    sizes={g:sum(r['group']==g for r in records) for g in ['eval60',*GROUPS]}
    if sizes!={'eval60':60,'dev40':40,'old001':8,'objects56':56,'replica60':60,'public31':31,'books8':8}:
        raise ValueError('source counts changed '+str(sizes))
    return records,{str(p.relative_to(ROOT).as_posix()):sha(p) for p in source_files},sizes

def fingerprint(record):
    data=record['path'].read_bytes()
    if digest(data)!=record['sha256']:raise ValueError('source image SHA mismatch: '+record['id'])
    with Image.open(io.BytesIO(data)) as src:
        if src.getexif().get(274,1)!=1:raise ValueError('unhandled orientation')
        im=src.convert('RGB');gray=im.convert('L')
        thumbnail=np.asarray(im.resize((32,32),Image.Resampling.LANCZOS),dtype=np.int16)
        out={'group':record['group'],'id':record['id'],'jpeg_sha256':record['sha256'],
             'rgb_sha256':digest(im.tobytes()),'width':im.width,'height':im.height,
             'phash':f'{fp.phash(gray):016x}','dhash':f'{fp.dhash(gray):016x}',
             'author_profile_sha256':private_hash('flickr-profile',fp.author_key(record['profile'])),
             'author_display_sha256':private_hash('author-display',fp.normal(record['author']))}
        return out,thumbnail

def compare(a,b,ta,tb):
    ph=(int(a['phash'],16)^int(b['phash'],16)).bit_count()
    dh=(int(a['dhash'],16)^int(b['dhash'],16)).bit_count()
    ratio=abs((a['width']/a['height'])/(b['width']/b['height'])-1)
    mae=float(np.mean(np.abs(ta-tb))/255)
    profile=bool(a['author_profile_sha256']) and a['author_profile_sha256']==b['author_profile_sha256']
    display=bool(a['author_display_sha256']) and a['author_display_sha256']==b['author_display_sha256']
    return dict(same_image_id=a['id']==b['id'],same_jpeg=a['jpeg_sha256']==b['jpeg_sha256'],
        same_rgb=(a['width'],a['height'],a['rgb_sha256'])==(b['width'],b['height'],b['rgb_sha256']),
        near_candidate=ratio<=fp.RATIO and ((ph<=fp.DISTANCE and dh<=fp.DHASH_DISTANCE) or mae<=fp.MAE),
        same_author_profile=profile,same_author_display=display,
        phash_distance=ph,dhash_distance=dh,thumbnail_mae=round(mae,8),aspect_ratio_difference=round(ratio,8))

def build():
    records,sources,sizes=catalog()
    entries=[fingerprint(x) for x in records]
    evaluation=[v for v in entries if v[0]['group']=='eval60']
    other=[v for v in entries if v[0]['group']!='eval60']
    pairs=[]; nearest=defaultdict(list)
    for a,ta in evaluation:
        for b,tb in other:
            result=compare(a,b,ta,tb)
            row={'evaluation_id':a['id'],'comparison_group':b['group'],'comparison_id':b['id'],**result}
            nearest[a['id']].append(row)
            if any(result[k] for k in ('same_image_id','same_jpeg','same_rgb','near_candidate','same_author_profile','same_author_display')):
                pairs.append(row)
    counts={}
    for g in GROUPS:
        subset=[x for x in pairs if x['comparison_group']==g]
        counts[g]={k:sum(x[k] for x in subset) for k in ('same_image_id','same_jpeg','same_rgb','near_candidate',
                                                           'same_author_profile','same_author_display')}
        counts[g]['pairs_compared']=60*sizes[g]
        counts[g]['same_profile_distinct_eval_ids']=len({x['evaluation_id'] for x in subset if x['same_author_profile']})
        counts[g]['same_profile_distinct_comparison_ids']=len({x['comparison_id'] for x in subset if x['same_author_profile']})
    nearest_rows=[]
    for i,vals in sorted(nearest.items()):
        vals.sort(key=lambda r:(r['phash_distance'],r['dhash_distance'],r['thumbnail_mae'],r['comparison_group'],r['comparison_id']))
        for rank,r in enumerate(vals[:3],1):nearest_rows.append({'evaluation_id':i,'rank':rank,**{k:v for k,v in r.items() if k!='evaluation_id'}})
    coverage={g:{k:sum(bool(x[0][k]) for x in entries if x[0]['group']==g) for k in ('author_profile_sha256','author_display_sha256')}
              for g in ['eval60',*GROUPS]}
    summary={'cohort_counts':sizes,'source_sha256':sources,'author_field_coverage':coverage,'comparisons':counts,
             'method':{'ratio_relative_max':fp.RATIO,'phash_hamming_max':fp.DISTANCE,'dhash_hamming_max':fp.DHASH_DISTANCE,
                       'thumbnail_rgb_mae_max':fp.MAE,'rule':'ratio AND ((phash AND dhash) OR thumbnail_mae)',
                       'privacy':'IDs, hashes and numeric pair evidence only; no titles, categories, thumbnails, paths or image data'}}
    pairs.sort(key=lambda x:(x['comparison_group'],x['evaluation_id'],x['comparison_id']))
    keep=('group','id','jpeg_sha256','rgb_sha256','phash','dhash','author_profile_sha256','author_display_sha256')
    return [{k:x[0][k] for k in keep} for x in entries],pairs,nearest_rows,summary

def report(summary,stamp):
    counts=summary['comparisons']
    lines=['# 015評価画像と既存画像の重複診断','',
           f'診断時刻：{stamp}。015評価60枚について、比較先の画像・出典だけを利用した。'
           '015の正解・予測を読まず、画像や題名・カテゴリ・サムネイルを出力しない。','',
           '| 比較先 | 組数 | 画像ID一致 | ファイル一致 | RGB完全一致 | 近似候補 | 作者プロフィール一致 | 作者表示名一致 |',
           '|---|---:|---:|---:|---:|---:|---:|---:|']
    for g in GROUPS:
        x=counts[g];lines.append(f"| {g} | {x['pairs_compared']} | {x['same_image_id']} | {x['same_jpeg']} | {x['same_rgb']} | {x['near_candidate']} | {x['same_author_profile']} | {x['same_author_display']} |")
    common=counts['replica60']
    lines+=['',f"作者プロフィールの一致は、評価側{common['same_profile_distinct_eval_ids']}画像と"
            f"第2セット側{common['same_profile_distinct_comparison_ids']}画像の組合せ。"
            '作者の一致は写真の一致や、異なる時間・場所で撮影されたことの証明ではない。','',
            '[作者一致のIDとハッシュ根拠](author_matches.jsonl) ｜ [一致または候補のID・数値のみ](pairs.jsonl) ｜ [各評価画像の近傍3件](nearest.jsonl) ｜ '
            '[画像と作者のハッシュ](fingerprints.jsonl) ｜ [入力ハッシュと集計](summary.json)','',
            'RGBはJPEGをメモリ上でRGBに展開し、寸法と画素SHA-256を比較。画像ファイルは新たに書き出さない。'
            '近似候補は縦横比差5%以下、かつpHash距離10以下・dHash距離12以下、または32×32縮小RGB平均絶対差0.05以下。'
            '切抜き・回転・別視点・照明変更で見逃し得る探索的指標で、同一写真と自動認定しない。','',
            '作者はFlickrプロフィールIDと表示名を別々に正規化して照合。報告には元文字列を記載せず、識別子をハッシュ化した。'
            '空欄や取得できない作者は不明であって異なる作者ではない。別アカウント、改名、同一場所の別撮影、'
            'モデルの学習時データとの重複は判定できない。ID・写真・作者の非一致は独立性の保証にならない。','',
            '既存の015選定時のID・JPEGハッシュ照合とpretestの入力SHA確認に、RGB・近似・作者を追加した。'
            '対象は記載した媒体に限定し、未調査の他ソースは含まない。各種の入力台帳と画像バイトのSHAを再確認した。','',
            'audit.py --checkで計算結果・画像ハッシュ・入力台帳を再照合。元画像とGT・予測はこの出力に含めない。','']
    return '\n'.join(lines).encode('utf8')

def generated(stamp):
    fingerprints,pairs,nearest,summary=build()
    lookup={(x['group'],x['id']):x for x in fingerprints}
    authors=[]
    for r in pairs:
        if r['same_author_profile'] or r['same_author_display']:
            a=lookup['eval60',r['evaluation_id']]
            b=lookup[r['comparison_group'],r['comparison_id']]
            authors.append({'evaluation_id':r['evaluation_id'],'comparison_group':r['comparison_group'],
                'comparison_id':r['comparison_id'],'same_author_profile':r['same_author_profile'],
                'same_author_display':r['same_author_display'],
                'evaluation_author_profile_sha256':a['author_profile_sha256'],
                'comparison_author_profile_sha256':b['author_profile_sha256'],
                'evaluation_author_display_sha256':a['author_display_sha256'],
                'comparison_author_display_sha256':b['author_display_sha256']})
    return {'fingerprints.jsonl':pack(fingerprints),'pairs.jsonl':pack(pairs),'nearest.jsonl':pack(nearest),
            'author_matches.jsonl':pack(authors),
            'summary.json':(json.dumps(summary,ensure_ascii=False,indent=2)+'\n').encode(),
            'REPORT.md':report(summary,stamp)}

def main():
    p=argparse.ArgumentParser();p.add_argument('--save',action='store_true');p.add_argument('--check',action='store_true');a=p.parse_args()
    if a.save==a.check:raise ValueError('choose --save or --check')
    if a.save:
        if OUT.exists():raise ValueError('refuse existing report')
        stamp=datetime.now(ZoneInfo('Asia/Tokyo')).isoformat(timespec='seconds')
        output=generated(stamp);OUT.mkdir()
        for name,data in output.items():(OUT/name).write_bytes(data)
        receipt={'as_of_jst':stamp,'script_sha256':sha(Path(__file__)),'method_sha256':sha(REUSE),
                 'outputs':{k:digest(v) for k,v in output.items()}}
        (OUT/'receipt.json').write_text(json.dumps(receipt,ensure_ascii=False,indent=2)+'\n',encoding='utf8',newline='\n')
    else:
        rec=json.loads((OUT/'receipt.json').read_text(encoding='utf8'))
        if rec['script_sha256']!=sha(Path(__file__)) or rec['method_sha256']!=sha(REUSE):raise ValueError('code changed')
        output=generated(rec['as_of_jst'])
        if rec['outputs']!={k:digest(v) for k,v in output.items()} or any((OUT/k).read_bytes()!=v for k,v in output.items()):
            raise ValueError('report differs')
    print('verified',len(output),'blind outputs')
if __name__=='__main__':main()
