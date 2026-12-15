"""Read-only comparison of frozen 56/60 photo results and 59-photo sensitivity."""
import argparse
import csv
import gzip
import hashlib
import html
import io
import json
from datetime import datetime
from pathlib import Path
from urllib.parse import quote
from zoneinfo import ZoneInfo

HERE=Path(__file__).resolve().parent
EXP=HERE.parents[1]
OLD=EXP/'objects_transfer/batches/consensus/reports/scores'
REFERENCE=HERE.parent/'score/reports/reference'
NEW=HERE.parent/'score/reports/scores'
SENS=HERE.parent/'sensitivity/reports'
OUT=HERE/'reports'
OLDMEDIA=EXP/'objects_media'
NEWMEDIA=HERE.parent/'media'
METHODS=('S','S+T','guard+T','B','F','T','S-any','guard')
LABELS=('box','bottle','book','shelf','bookcase','drawer','table','chair','desk','suitcase')

def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()
def content(path):
    data=path.read_bytes()
    return gzip.decompress(data) if path.suffix=='.gz' else data
def rows(path):
    with io.StringIO(content(path).decode('utf8'),newline='') as f:
        return list(csv.DictReader(f,delimiter='\t'))
def integer(row,key):return int(row[key])
def main_table(path):
    value=rows(path);d={r['method']:r for r in value}
    if len(value)!=8 or set(d)!=set(METHODS):raise ValueError('unexpected methods: '+str(path))
    return d
def validate_main(group,images,boxes,absent):
    for name,r in group.items():
        if (integer(r,'images'),integer(r,'boxes'),integer(r,'absent_pairs'))!=(images,boxes,absent):
            raise ValueError('wrong cohort denominators '+name)
        if integer(r,'matched')>boxes or integer(r,'absent_emitted')>absent:raise ValueError('invalid totals')
    s=group['S']
    for name in METHODS:
        r=group[name]
        if integer(r,'matched')-integer(s,'matched')!=integer(r,'gain')-integer(r,'loss'):
            raise ValueError('invalid individual gain/loss '+name)
        if integer(r,'absent_emitted')-integer(s,'absent_emitted')!=integer(r,'new_absent')-integer(r,'cleared_absent'):
            raise ValueError('invalid absent gains/losses '+name)
def get_classes(path):
    data=[r for r in rows(path) if r['condition'] in ('S','S+T','guard+T') and r['iou']=='0.50' and r['scope']=='all']
    values={(r['condition'],r['label']):r for r in data}
    if len(data)!=30 or set(values)!={(c,l) for c in ('S','S+T','guard+T') for l in LABELS}:
        raise ValueError('wrong class table '+str(path))
    return values
def case_data(path,cohort,main):
    data=rows(path);selected=[]
    for method in ('S+T','guard+T'):
        for change in ('gain','loss'):
            options=sorted((x for x in data if x['method']==method and
                            x['change']==('new' if change=='gain' else 'lost')),
                           key=lambda x:(x['id'],int(x['gt'])))
            if len(options)!=integer(main[method],change):
                raise ValueError('individual change cases disagree with total')
            for x in options[:3]:
                selected.append(dict(cohort=cohort,case='individual_'+change,method=method,id=x['id'],
                    label=x['label'],gt=x['gt'],gold=x['gold'],bbox=x['bbox'],iou=x['iou'],
                    request=x['request'],raw_index=x['raw_index']))
    return selected
def absent_cases(path,cohort,main):
    data=[r for r in rows(path) if r['iou']=='0.50' and r['condition'] in ('S','S+T','guard+T')]
    pairs={(r['id'],r['label'],r['condition']):r for r in data}
    if len(pairs)!=len(data):raise ValueError('duplicate absence rows')
    selected=[]
    for method in ('S+T','guard+T'):
        for outcome in ('new','cleared'):
            found=[]
            for ident,label,cond in pairs:
                if cond!='S':continue
                x=pairs[ident,label,'S']; y=pairs[ident,label,method]
                a,b=integer(x,'emitted'),integer(y,'emitted')
                if (a,b)==((0,1) if outcome=='new' else (1,0)):
                    source=y if outcome=='new' else x
                    boxes=source['coordinates'].split('|')
                    if not boxes or boxes[0]=='-':raise ValueError('missing absent candidate box')
                    found.append(dict(cohort=cohort,case='absent_'+outcome,method=method,id=ident,
                        label=label,gt='-',gold='-',bbox=boxes[0],iou='-',request='-',raw_index='-'))
            if len(found)!=integer(main[method],'new_absent' if outcome=='new' else 'cleared_absent'):
                raise ValueError('absence change cases disagree with total')
            selected+=sorted(found,key=lambda x:(x['id'],x['label']))[:2]
    return selected
def bytes_tsv(items,fields):
    s=io.StringIO(newline='');w=csv.DictWriter(s,fieldnames=fields,delimiter='\t',lineterminator='\n')
    w.writeheader();w.writerows(items);return s.getvalue().encode('utf8')
def esc(x):return html.escape(str(x),quote=True)
def rect(value,css):
    if value=='-':return ''
    a=json.loads(value)
    if len(a)!=4 or not (0<=a[0]<a[2]<=1 and 0<=a[1]<a[3]<=1):raise ValueError('invalid box')
    x,y,r,s=[v*1000 for v in a]
    return f'<rect x="{x:.2f}" y="{y:.2f}" width="{r-x:.2f}" height="{s-y:.2f}" class="{css}"/>'
def gallery(cases,credits):
    chunks=[]
    labels={'individual_gain':'新增一致','individual_loss':'失った一致',
            'absent_new':'新たに不在へ出力','absent_cleared':'不在への出力が消えた'}
    for c in cases:
        old=c['cohort']=='old56'; rel=('../../../objects_media/' if old else '../../media/')+'.local/images/'+c['id']+'.jpg'
        credit=credits[c['cohort']][c['id']]
        overlay=rect(c['gold'],'gt')+rect(c['bbox'],'pred')
        chunks.append(f'<article id="{esc(c["cohort"]+"-"+c["method"]+"-"+c["case"]+"-"+c["id"]+"-"+c["gt"]+"-"+c["label"])}">'
           f'<h2>{esc(c["cohort"])} · {esc(c["method"])} · {esc(labels[c["case"]])} · {esc(c["label"])}</h2>'
           f'<p>{esc(c["id"])} / 公開枠 {esc(c["gt"])} / IoU {esc(c["iou"])}</p>'
           f'<div class="frame"><img src="{quote(rel,safe="/._-")}" alt="公開写真">'
           f'<svg viewBox="0 0 1000 1000" preserveAspectRatio="none">{overlay}</svg></div>'
           f'<p>緑＝公開枠、橙＝対応候補（不在例は出力候補）。作者 {esc(credit["author"])} · '
           f'<a href="{esc(credit["page_url"])}">出典</a> · <a href="{esc(credit["dataset_license"])}">CC BY</a></p></article>')
    return ('''<!doctype html><html lang="ja"><meta charset="utf-8"><title>物体検出の対応例</title>
<style>body{font:16px/1.5 sans-serif;background:#f2f5f3;margin:24px;color:#182b23}main{max-width:980px;margin:auto}
article{background:white;padding:18px;margin:18px 0;border-radius:10px}h2{font-size:18px}.frame{position:relative;display:inline-block;width:min(100%,780px)}
img{display:block;width:100%;height:auto}svg{position:absolute;inset:0;width:100%;height:100%}
rect{fill:none;stroke-width:4}.gt{stroke:#00e26d}.pred{stroke:#ff9a05;stroke-dasharray:12 6}</style>
<main><h1>公開注釈と候補の対応例</h1><p>一対一の自動対応と公開不在に基づく例。画像の正誤や物体の実在を独立した人が審査した結果ではありません。</p>'''
        +''.join(chunks)+'</main></html>\n').encode('utf8')

def credit_index(path):
    items=[json.loads(s) for s in path.read_text(encoding='utf8').splitlines()]
    result={r['id']:r for r in items}
    if len(items)!=len(result):raise ValueError('duplicate photo credits')
    return result
def rates(a,b):return '—' if not b else f'{100*a/b:.1f}%'
def delta(t,s,key):return integer(t,key)-integer(s,key)
def table_row(label,r):
    return (f"| {label} | {r['images']} | {r['matched']}/{r['boxes']} ({rates(integer(r,'matched'),integer(r,'boxes'))}) | "
            f"{r['gain']} / {r['loss']} | {r['absent_emitted']}/{r['absent_pairs']} | {r['absent_boxes']} | "
            f"{r['new_absent']} / {r['cleared_absent']} | {r['complete']}/{r['positive_images']} | "
            f"{r['unknown_emitted']}/{r['unknown_pairs']} |")
def summary_report(old,new,retained,criteria,sensitivity,cases,guard,stamp):
    lines=['# 第1群56枚から第2群60枚への検出方式の追試','',
        f'集計時刻：{stamp}。第1群は方式を選んだ開発画像、第2群はその後に同じ規則で選んだ別画像。'
        'どちらもOpen Images validationを注釈で選んだ小標本であり、独立した人手審査や一般環境での性能ではない。','',
        f"S+Tは旧群で{old['S+T']['gain']}個体、新群で{new['S+T']['gain']}個体を追加し、"
        "両群ともSの一致を失わず、明示不在への出力組数も増えなかった。方向は追試でも再現したが、"
        f"新群の明示不在{new['S+T']['absent_pairs']}組のうち{new['S+T']['absent_emitted']}組に候補が残る。"
        f"guard+Tは新群で{new['guard+T']['gain']}個体を追加する一方、{new['guard+T']['loss']}個体を失い、"
        "旧群の純増を維持できなかった。",'',
        '画像単位では同じ群内のSと各方式を対応づける。群間は同じ写真の対ではないため、件数だけではなく分母と割合を併記する。'
        '個体は同一種類かつIoU 0.50以上で一対一に最大数対応し、明示不在は公開不在の画像×種類に1候補以上を出した組。'
        '未確認は不在に含めず、存在は確認されても個別枠がない物を見逃しとして数えない。','',
        '[公開画像と候補の対応例](cases.html) ｜ [例の出典・候補](cases.tsv) ｜ [クラス別比較](classes.tsv) ｜ '
        '[第1群の元の採点](../../score/reports/reference/main.tsv) ｜ [第2群の原採点](../../score/reports/scores/main.tsv) ｜ '
        '[作者重複を除いた感度分析](../../sensitivity/reports/RESULTS.md)','',
        '## 3方式の比較','',
        '| 群・方式 | 画像 | 個別枠一致 | S比の個体増 / 減 | 明示不在に出力 | 不在への候補枠数 | S比の不在新規 / 解消 | 全個別枠一致の画像 | 未確認への出力 |',
        '|---|---:|---:|---:|---:|---:|---:|---:|---:|']
    for group,label in ((old,'旧56'),(new,'新60'),(retained,'新59（感度）')):
        for method in ('S','S+T','guard+T'):
            lines.append(table_row(label+' '+method,group[method]))
    lines+=['','Sは10種類を一語ずつ10回、Tは同じ10種類を一度に1回問い合わせた候補。'
            'S+TはSを優先してTを補い、guard+Tは別名候補との競合を使ってSの一部を除いてからTを補う。'
            '各画像の上限は24候補で、同じ生応答の再利用を新規推論として重複計上しない。'
            '全個別枠一致は余分な候補があっても成立する。','',
            '## 群内での変化と事前条件','']
    for group,label in ((old,'旧56'),(new,'新60'),(retained,'新59')):
        s=group['S']
        for method in ('S+T','guard+T'):
            r=group[method]
            lines.append(f"- {label} {method}：Sから個体を新たに{r['gain']}件拾い、{r['loss']}件失った。"
                         f"明示不在への出力は新規{r['new_absent']}組、解消{r['cleared_absent']}組。"
                         f"純変化は一致{delta(r,s,'matched'):+d}個体、不在への出力{delta(r,s,'absent_emitted'):+d}組。")
    words={True:'満たす',False:'満たさない',None:'判定不能'}
    names=[('S_plus_T','S+Tの事前条件'),('guard_plus_T','guard+Tの事前条件'),
           ('guard_keeps_every_S_match','guard+TがSの一致を全て保持')]
    lines+=['','新60枚の採点済み基準に従う事前条件と、作者プロフィールが別実験と共通する1枚を除いた感度分析：','']
    for key,name in names:
        lines.append(f"- {name}：全60枚は{words[criteria[key]]}、59枚では{words[sensitivity['retained'][key]]}。")
    veto=sum(1 for r in guard if r['change']=='loss' and r['reason']=='veto')
    lines+=['',f'新60枚でS+Tからguard+Tへ変更した際の[個体別差分](../../score/reports/scores/guard_vs_plus.tsv)では、'
            f'失った{sum(r["change"]=="loss" for r in guard)}個体のうち{veto}個体の対応候補が競合除外された。'
            'これは保存された候補の採否と自動対応に基づく原因分類で、候補の実体を人が確定したものではない。','',
            '条件の成立はこの選定標本での件数の方向を示すもので、統計的な有意差や現場の誤案内率ではない。'
            '別セットの写真間に1対1の対応はなく、語の意味や撮影対象の難度も異なる。','',
            '## 他の比較条件','',
        '| 群・方式 | 画像 | 個別枠一致 | S比の個体増 / 減 | 明示不在に出力 | 不在への候補枠数 | S比の不在新規 / 解消 | 全個別枠一致の画像 | 未確認への出力 |',
        '|---|---:|---:|---:|---:|---:|---:|---:|---:|']
    for group,label in ((old,'旧56'),(new,'新60')):
        for method in ('B','F','T','S-any','guard'):lines.append(table_row(label+' '+method,group[method]))
    lines+=['','Bは2語ずつ5回、Fは5語ずつ2回。S-anyはB/F/Tのいずれかと同名・重なりを持つS候補、'
            'guardは競合除外の後でTを補う直前の状態。','',
            '## 成功例・失敗例','',
            '個別枠の新規一致・喪失と、明示不在への出力の新規・解消を機械的に抽出した。'
            '確認ページの緑は公開枠、橙はその対応候補または不在に出力した候補。'
            '画像・座標・元要求の対応を追えるが、以下を独立した人による正誤審査とは扱わない。','']
    case_names={'individual_gain':'個別枠の新規一致','individual_loss':'個別枠の喪失',
                'absent_new':'不在への新規出力','absent_cleared':'不在への出力解消'}
    for cohort in ('old56','new60'):
        for method in ('S+T','guard+T'):
            for kind in case_names:
                subset=[c for c in cases if c['cohort']==cohort and c['method']==method and c['case']==kind]
                if not subset:continue
                refs=[]
                for c in subset:
                    anchor='-'.join((c['cohort'],c['method'],c['case'],c['id'],c['gt'],c['label']))
                    refs.append(f"[{c['id']} / {c['label']} / 枠{c['gt']}](cases.html#{anchor})")
                lines.append(f"- {cohort} {method} {case_names[kind]}：{', '.join(refs)}。")
    lines+=['','[クラス別表](classes.tsv)には10種類ごとの公開枠、位置一致、不在組とその出力を収録。'
            '新60枚ではS+Tが追加した2個体はいずれも引き出しで、同じ写真由来。'
            f"不在への出力は組数ではSと同じ{new['S']['absent_emitted']}組だが、"
            f"候補枠数は{new['S']['absent_boxes']}から{new['S+T']['absent_boxes']}に増えた。"
            '不在の正解は公式の画像単位ラベルで、注釈の欠落や不確かさを伴う。','',
            '写真と対応枠を追加で確認した例：','',
            '- [fdd6b016045ea8bf](cases.html#new60-S+T-individual_gain-fdd6b016045ea8bf-1-drawer)は'
            '2段の引き出しが見える写真。S+TのT由来の2候補は公開された2枠にIoU 0.552・0.616で新たに対応した。'
            '0.50の閾値では回収だが、領域が完全に一致したわけではない。','',
            '- [1cd9ac0169ec7df0](cases.html#new60-guard+T-individual_loss-1cd9ac0169ec7df0-1-book)は'
            '本の表紙が画面の大部分を占める写真。Sのbook候補は公開枠とIoU 0.978で一致したが、'
            'Tのbookcase候補とIoU 0.996で重なったことによる競合除外で失われた。','',
            '- [a3e30cb3277ae868](cases.html#new60-guard+T-absent_cleared-a3e30cb3277ae868---table)は'
            '椅子が画面の中心にある写真。公開ラベルがtable不在のところSはtableを出し、guard+Tでは出力がなくなった。'
            '画像中の他の種類の注釈状況まではここから結論づけない。','',
            'これらの写真確認はアシスタントによる補助確認であり、独立した人手審査ではない。','',
            '## 再現と制約','',
            '元の両群の採点・全応答および感度分析を別途再検証した後、comparison/compare.py --checkで'
            '元の表のハッシュ、群内得失、クラス別、事例と本報告を再計算する。'
            '画像自体や実行台帳はGit外にあり、画像に含まれる未注釈の物や関係の正確性は採点していない。'
            '同じ作者や未検出の別圧縮・撮影系列、モデルの学習データとの重複も一般には除外できない。','']
    return '\n'.join(lines).encode('utf8')

def sources():
    return {
      'old_reference_main':REFERENCE/'main.tsv',
      'old_reference_criteria':REFERENCE/'criteria.json',
      'old_original_main':OLD/'main.tsv',
      'old_classes':OLD/'classes.tsv.gz',
      'old_changes':OLD/'changes.tsv',
      'old_absent':OLD/'absent.tsv.gz',
      'new_main':NEW/'main.tsv',
      'new_criteria':NEW/'criteria.json',
      'new_classes':NEW/'classes.tsv.gz',
      'new_changes':NEW/'changes.tsv',
      'new_absent':NEW/'absent.tsv.gz',
      'new_guard_vs_plus':NEW/'guard_vs_plus.tsv',
      'new_ledger':HERE.parent/'score/reports/predictions/ledger.jsonl.gz',
      'new_score_receipt':NEW/'receipt.json',
      'retained_main':SENS/'retained_main.tsv',
      'sensitivity_comparison':SENS/'comparison.json',
      'sensitivity_receipt':SENS/'receipt.json',
      'old_images':OLDMEDIA/'images.jsonl','old_credits':OLDMEDIA/'credits.jsonl',
      'new_images':NEWMEDIA/'images.jsonl','new_credits':NEWMEDIA/'credits.jsonl',
    }
def construct(stamp):
    source=sources()
    for name,path in source.items():
        if not path.is_file():raise FileNotFoundError('source not ready: '+name)
    before={name:sha(p) for name,p in source.items()}
    old=main_table(source['old_reference_main']);new=main_table(source['new_main']);retained=main_table(source['retained_main'])
    validate_main(old,56,127,42);validate_main(new,60,180,40)
    old_original={x['method']:x for x in rows(source['old_original_main'])}
    common=('requests_per_image','predictions','matched30','matched','matched70','complete','absent_emitted',
            'absent_boxes','unknown_emitted','gain','loss','new_absent','cleared_absent')
    for method in METHODS:
        if method=='guard':continue
        if any(old[method][k]!=old_original[method][k] for k in common):
            raise ValueError('reference does not reproduce original '+method)
    criteria=json.loads(content(source['new_criteria']))
    sensitivity=json.loads(content(source['sensitivity_comparison']))
    if criteria!=sensitivity['full']:raise ValueError('sensitivity full criteria differs')
    if any(integer(x,'images')!=59 for x in retained.values()):raise ValueError('not 59-image sensitivity')
    guard=rows(source['new_guard_vs_plus'])
    if any(x['change'] not in ('gain','loss') for x in guard):raise ValueError('unknown guard comparison')
    snapshots=[json.loads(s) for s in content(source['new_ledger']).decode('utf8').splitlines()]
    indexed={x['id']:x for x in snapshots}
    if len(indexed)!=60:raise ValueError('new prediction ledger coverage')
    book=indexed['1cd9ac0169ec7df0'];reason=book['guarded_out']['S/n3']
    if (book['bank']['S/n3']['label'],book['bank'][reason['uid']]['label'],reason['uid'])!=('book','bookcase','T/n1'):
        raise ValueError('book conflict case differs')
    if abs(reason['iou']-0.9964227679594481)>1e-9:raise ValueError('book conflict IoU differs')
    klass=[]
    for cohort,table,source_name in [('old56',old,'old_classes'),('new60',new,'new_classes')]:
        values=get_classes(source[source_name])
        for method in ('S','S+T','guard+T'):
            subset=[values[method,label] for label in LABELS]
            for key in ('boxes','matched','absent_pairs','absent_emitted'):
                if sum(integer(r,key) for r in subset)!=integer(table[method],key):
                    raise ValueError('class and total mismatch '+cohort+' '+method+' '+key)
            for label in LABELS:
                x=values[method,label]
                klass.append(dict(cohort=cohort,method=method,label=label,
                    boxes=x['boxes'],matched=x['matched'],absent_pairs=x['absent_pairs'],
                    absent_emitted=x['absent_emitted'],absent_boxes=x['absent_boxes']))
    cases=case_data(source['old_changes'],'old56',old)+case_data(source['new_changes'],'new60',new)
    cases+=absent_cases(source['old_absent'],'old56',old)+absent_cases(source['new_absent'],'new60',new)
    for ident,method,kind,gt in [('fdd6b016045ea8bf','S+T','individual_gain','1'),
                                 ('fdd6b016045ea8bf','S+T','individual_gain','2'),
                                 ('1cd9ac0169ec7df0','guard+T','individual_loss','1'),
                                 ('a3e30cb3277ae868','guard+T','absent_cleared','-')]:
        if not any(c['id']==ident and c['method']==method and c['case']==kind and c['gt']==gt for c in cases):
            raise ValueError('illustrated case differs')
    credits={'old56':credit_index(source['old_credits']),'new60':credit_index(source['new_credits'])}
    images={}
    for cohort,name,base in [('old56','old_images',OLDMEDIA),('new60','new_images',NEWMEDIA)]:
        loaded=[json.loads(s) for s in source[name].read_text(encoding='utf8').splitlines()]
        images[cohort]={r['id']:r for r in loaded}
        if len(loaded)!=(56 if cohort=='old56' else 60) or set(images[cohort])!=set(credits[cohort]):
            raise ValueError('image/credit cohort mismatch')
        for record in loaded:
            path=base/record['path']
            if not path.is_file() or sha(path)!=record['sha256']:raise ValueError('photo SHA mismatch')
    for c in cases:
        if c['id'] not in images[c['cohort']]:raise ValueError('case outside cohort')
    if before!={name:sha(p) for name,p in source.items()}:raise ValueError('upstream changed during analysis')
    fields=['cohort','case','method','id','label','gt','gold','bbox','iou','request','raw_index']
    class_fields=['cohort','method','label','boxes','matched','absent_pairs','absent_emitted','absent_boxes']
    values={'old56':old,'new60':new,'retained59':retained,'criteria':criteria,
            'sensitivity':sensitivity,'source_sha256':before,'case_count':len(cases)}
    return {'REPORT.md':summary_report(old,new,retained,criteria,sensitivity,cases,guard,stamp),
            'cases.tsv':bytes_tsv(cases,fields),'classes.tsv':bytes_tsv(klass,class_fields),
            'cases.html':gallery(cases,credits),
            'summary.json':(json.dumps(values,ensure_ascii=False,indent=2,sort_keys=True)+'\n').encode('utf8')}
def main():
    parser=argparse.ArgumentParser();mode=parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--save',action='store_true');mode.add_argument('--check',action='store_true')
    a=parser.parse_args()
    if a.save:
        if OUT.exists():raise ValueError('existing report: refuse overwrite')
        stamp=datetime.now(ZoneInfo('Asia/Tokyo')).isoformat(timespec='seconds')
        data=construct(stamp);OUT.mkdir()
        for n,b in data.items():(OUT/n).write_bytes(b)
        receipt={'created_jst':stamp,'script_sha256':sha(Path(__file__)),
                 'output_sha256':{n:hashlib.sha256(b).hexdigest() for n,b in data.items()}}
        (OUT/'receipt.json').write_text(json.dumps(receipt,ensure_ascii=False,indent=2)+'\n',encoding='utf8',newline='\n')
    else:
        receipt=json.loads((OUT/'receipt.json').read_text(encoding='utf8'))
        if receipt['script_sha256']!=sha(Path(__file__)):raise ValueError('comparison code changed')
        data=construct(receipt['created_jst'])
        if receipt['output_sha256']!={n:hashlib.sha256(b).hexdigest() for n,b in data.items()} or any((OUT/n).read_bytes()!=b for n,b in data.items()):
            raise ValueError('report does not reproduce')
    print('verified comparison',len(data),'outputs')
if __name__=='__main__':main()
