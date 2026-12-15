"""Range-fetch only the frozen validation videos using the existing downloader."""
import argparse
import hashlib
import importlib.util
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
URL = 'https://storage.googleapis.com/dm-perception-test/zip_data/valid_videos.zip'

def main(check=False):
    ids = HERE/'selected_ids.txt'
    summary = json.loads((HERE/'sampling.json').read_text(encoding='utf8'))
    if hashlib.sha256(ids.read_bytes()).hexdigest() != summary['video_ids']:
        raise ValueError('selected IDs differ from frozen sampling record')
    spec = importlib.util.spec_from_file_location('perception_train_fetch', ROOT/'experiments/016/perception_media/fetch.py')
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    module.fetch(ids_path=ids, videos=ROOT/'.local/data/perception_valid016/videos',
                 receipt=HERE/'fetch_receipt.json', url=URL, check=check)

if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--check', action='store_true')
    main(parser.parse_args().check)
