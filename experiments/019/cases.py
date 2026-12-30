"""Pin inputs already used in 001 and 016. The worker must not receive the keys."""
from pathlib import Path
import argparse
import hashlib
import json
import shutil

HERE = Path(__file__).resolve().parent
SOURCE = HERE.parent / "001/images"
SYN = HERE.parent / "016/.local/demo-v2"
PAIR = "Is the red square to the LEFT or RIGHT of the blue circle? Reply with just LEFT, RIGHT or UNKNOWN."
SHELF = "「青いケーブル」の置き場所を画像中の「数字＋段＋左右＋区」の表記そのままで答えてください。見えない場合は UNKNOWN。答えだけを出力。"
BOX = "「銀色の留め具」はどこですか。ラックの段、Cから始まる箱番号、内箱、小袋の順に、画像上の名前を / で連結してください。見えない場合は UNKNOWN。答えだけを出力。"
LOCO = ('Describe up to three visible storage relations as a JSON array of triples '
        '[subject, relation, object]. Use only "on", "inside", or "next_to". '
        'Do not guess hidden contents. No explanation.')


def digest(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def make():
    meta = json.loads((SYN / 'sources.json').read_bytes())
    refs = {Path(r['path']).name: r['sha256'] for c in meta['clips'] for r in c['photos']}
    truth = {q['query_id']: q['acceptable'][0]['path']
             for q in map(json.loads, (SYN / 'evaluation/answers.jsonl').read_bytes().splitlines())
             if q['query_id'] in ('s01-q01', 's01-q03', 's08-q01', 's08-q03')}
    (HERE / 'inputs').mkdir(exist_ok=True)
    rows, gold = [], {}

    def add(p, text, target):
        rows.append(dict(case=p.stem, image=p.relative_to(HERE.parent).as_posix(),
                         sha256=digest(p), prompt=text))
        gold[p.stem] = target

    for n, side in ((1, 'LEFT'), (2, 'RIGHT')):
        add(SOURCE / f'synthetic/synthetic_{n:02d}.png', PAIR, side)
    for scene, prompt in ((1, SHELF), (8, BOX)):
        for phase in (0, 2, 1):
            name = f's{scene:02d}_t{phase}_00.png'
            original = SYN / 'media' / name
            assert digest(original) == refs[name]
            image = HERE / 'inputs' / name
            if image.exists():
                assert digest(image) == refs[name]
            else:
                shutil.copyfile(original, image)
            key = 'UNKNOWN'
            if phase != 1:
                enclosing = truth[f's{scene:02d}-q{phase+1:02d}'][1:]
                assert len(enclosing) == (1 if scene == 1 else 4)
                key = '/'.join(enclosing)
            add(image, prompt, key)
    for n in (9600, 9670):
        add(SOURCE / f'extra/loco_{n}.jpg', LOCO, None)
    for name, payload in (('cases', rows), ('gold', gold)):
        raw = json.dumps(payload, ensure_ascii=False, indent=2) + '\n'
        (HERE / f'{name}.json').write_bytes(raw.encode('utf8'))


def check():
    rows = json.loads((HERE / 'cases.json').read_bytes())
    gold = json.loads((HERE / 'gold.json').read_bytes())
    assert len(rows) == len(gold) == 10
    assert set(gold) == {r['case'] for r in rows}
    for row in rows:
        p = HERE.parent / row['image']
        assert p.stem == row['case'] and digest(p) == row['sha256']
    return rows, gold


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('--pin', action='store_true', help='Only for the original 016/demo-v2 producer')
    if ap.parse_args().pin:
        make()
    print(check()[1])
