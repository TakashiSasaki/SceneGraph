"""Create a reproducible human-readable report from sealed CPU-scored results."""
import argparse
import hashlib
import json
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

HERE=Path(__file__).resolve().parent
REPORT=HERE/'reports/bin-wisdom-direct-v1'
OUT=HERE/'RESULTS.md'
RECEIPT=HERE/'review_receipt.json'
ORDER=['R2-D/original','R2-D/full','C-Q','C-G']

def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()
def jsonlines(path):return [json.loads(x) for x in path.read_text(encoding='utf8').splitlines()]
def matrix():
    rows=jsonlines(REPORT/'scores.jsonl')
    d={(r['id'],r['condition']):r for r in rows}
    ids=sorted({r['id'] for r in rows})
    if len(rows)!=160 or len(d)!=160 or len(ids)!=40 or set(d)!={(i,c) for i in ids for c in ORDER}:
        raise ValueError('incomplete scoring matrix')
    return ids,d
def row(i,d):
    vals=[d[i,c] for c in ORDER]; x=vals[0]
    if any((r['expected'],r['scene'],r['view'])!=(x['expected'],x['scene'],x['view']) for r in vals):
        raise ValueError('image truth mismatch')
    counts=[str(r['count']) if r['count'] is not None else '欠測' for r in vals]
    return '| '+' | '.join([str(x['scene']),x['view'],f'[{i}](../reports-v1/compare.html#{i})',str(x['expected']),*counts])+' |'
def render(stamp):
    ids,d=matrix()
    summary=json.loads((REPORT/'summary.json').read_text(encoding='utf8'))
    groups=summary['groups'];pairs=summary['comparisons']
    if set(groups)!=set(ORDER):raise ValueError('missing condition')
    out=['# 別20配置40枚での直接個数とDINO','',
         f'採点記録の照合・報告時刻：{stamp}。WISDOM-Real trainの別20配置・2視点。'
         '初回に全trainのマスク統計を調査済みで、初回結果を見た後の追加比較。独立した別環境の評価ではない。','',
         f"直接回答の個数一致はQwen {groups['C-Q']['exact']}/40、Gemma {groups['C-G']['exact']}/40、"
         f"DINO full {groups['R2-D/full']['exact']}/40。平均絶対誤差は各"
         f"{groups['C-Q']['mae']:.2f}、{groups['C-G']['mae']:.2f}、{groups['R2-D/full']['mae']:.2f}個。"
         "どちらの直接回答も今回の写真では誤差が小さかったが、個々の位置や隠れた実物を正しく把握したかは分からない。",'',
         '[公開可視マスクと画像](../reports-v1/compare.html) ｜ [画像別スコア](reports/bin-wisdom-direct-v1/scores.jsonl) ｜ '
         '[応答の根拠](reports/bin-wisdom-direct-v1/observations.jsonl) ｜ [集計](reports/bin-wisdom-direct-v1/summary.json)','',
         '## 全40画像の個数','',
         '| 条件 | 回答 | 個数一致 | MAE（回答済み） | 両視点とも回答 | 両視点とも一致 |',
         '|---|---:|---:|---:|---:|---:|']
    for c in ORDER:
        g=groups[c];rows=[d[i,c] for i in ids];valid=[r for r in rows if r['returned']]
        if (len(valid),sum(x['exact'] for x in rows))!=(g['returned'],g['exact']):raise ValueError('summary mismatch')
        if (sum(x['absolute_error'] for x in valid)/len(valid) if valid else None)!=g['mae']:raise ValueError('MAE mismatch')
        mae='—' if g['mae'] is None else f"{g['mae']:.3f}"
        out.append(f"| {c} | {g['returned']}/40 | {g['exact']}/40 | {mae} | {g['both_returned']}/20 | {g['both_exact']}/20 |")
    out+=['','直接回答は個数のみで位置の根拠を伴わない。欠測は一致なしに数え、MAEは回答できた画像だけで計算。'
          '両視点はそれぞれの公開可視マスクと比較する。','',
          '## DINO fullとの差（両方式が回答した画像）','',
          '| 比較 | 対応画像 | 絶対誤差が減少 | 同じ | 増加 | 一致を獲得 | 一致を喪失 | MAE差 |',
          '|---|---:|---:|---:|---:|---:|---:|---:|']
    for c in ('C-Q','C-G'):
        x=pairs['R2-D/full -> '+c];same=x['compared']-x['better']-x['worse']
        delta='—' if x['mae_change'] is None else f"{x['mae_change']:+.3f}"
        out.append(f"| full → {c} | {x['compared']} | {x['better']} | {same} | {x['worse']} | {x['exact_gained']} | {x['exact_lost']} | {delta} |")
    out+=['','MAE差は直接回答の絶対誤差からfullの絶対誤差を引いた平均。負なら誤差の減少。','']
    eq=lambda i,c:d[i,c]['exact']
    both=sum(eq(i,'C-Q') and eq(i,'C-G') for i in ids)
    q=sum(eq(i,'C-Q') and not eq(i,'C-G') for i in ids)
    g=sum(not eq(i,'C-Q') and eq(i,'C-G') for i in ids)
    out+=['## QwenとGemmaの重なり','',
          f'40画像で両方一致{both}、Qwenのみ一致{q}、Gemmaのみ一致{g}、どちらも一致しない{40-both-q-g}。不一致には失敗・欠測を含む。','',
          '## 画像別の例','',
          '公開可視個体数に対する回答数。リンク先は既存の公開マスクとDINO枠。個数が一致しても誤りが相殺され得る。','']
    cases=[('両モデル一致・DINO full不一致',[i for i in ids if eq(i,'C-Q') and eq(i,'C-G') and not eq(i,'R2-D/full')]),
           ('Qwenのみ一致',[i for i in ids if eq(i,'C-Q') and not eq(i,'C-G')]),
           ('Gemmaのみ一致',[i for i in ids if eq(i,'C-G') and not eq(i,'C-Q')]),
           ('DINO fullのみ一致',[i for i in ids if eq(i,'R2-D/full') and not eq(i,'C-Q') and not eq(i,'C-G')])]
    head=['| 配置 | 視点 | 画像 | 正解数 | DINO original | DINO full | Qwen | Gemma |',
          '|---:|---|---|---:|---:|---:|---:|---:|']
    for name,chosen in cases:
        out += [f'### {name}（{len(chosen)}枚）','']
        if chosen:out+=head+[row(i,d) for i in chosen[:3]]+['']
        else:out+=['該当なし。','']
    out+=['## 40画像の内訳','']+head
    out += [row(i,d) for i in sorted(ids,key=lambda k:(d[k,'C-Q']['scene'],d[k,'C-Q']['view']))]
    out+=['','正解は公開マスクの可視個体に限る。直接回答では位置の正しさ、隠れた実物の総数や親容器は採点できない。','',
          '## 再照合','',
          '固定済みscore.pyを引数なしで実行し、画像・要求・送信ハッシュ・選択試行・生応答・サーバー・公開画像とマスク、'
          '既存DINO集計から保存済み結果を再生成して照合した。review.py --checkは採点ファイルと報告を再照合する。'
          '再現にはGit外の画像・元アーカイブ・実行台帳が必要。','']
    return '\n'.join(out)
def main():
    p=argparse.ArgumentParser();p.add_argument('--save',action='store_true');p.add_argument('--check',action='store_true')
    a=p.parse_args()
    if a.save==a.check:raise ValueError('choose --save or --check')
    sources=['scores.jsonl','observations.jsonl','summary.json']
    if a.save:
        if OUT.exists() or RECEIPT.exists():raise ValueError('report already exists')
        stamp=datetime.now(ZoneInfo('Asia/Tokyo')).isoformat(timespec='seconds');text=render(stamp)
        receipt={'as_of_jst':stamp,'inputs':{n:sha(REPORT/n) for n in sources},'report_sha256':hashlib.sha256(text.encode('utf8')).hexdigest()}
        OUT.write_text(text,encoding='utf8',newline='\n')
        RECEIPT.write_text(json.dumps(receipt,ensure_ascii=False,indent=2)+'\n',encoding='utf8',newline='\n')
    else:
        receipt=json.loads(RECEIPT.read_text(encoding='utf8'))
        if receipt['inputs']!={n:sha(REPORT/n) for n in sources}:raise ValueError('changed scoring source')
        text=render(receipt['as_of_jst'])
        if OUT.read_text(encoding='utf8')!=text or hashlib.sha256(text.encode('utf8')).hexdigest()!=receipt['report_sha256']:
            raise ValueError('report differs')
    print('review verified',len(matrix()[0]),'photos')
if __name__=='__main__':main()
