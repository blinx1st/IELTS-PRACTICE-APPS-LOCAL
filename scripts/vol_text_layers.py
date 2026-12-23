"""Prepare optional selectable OCR lines over VOL facsimiles. Never edit the source images."""
import argparse
from concurrent.futures import ProcessPoolExecutor
import hashlib
import json
import os
from pathlib import Path
import re

os.environ.setdefault('OMP_THREAD_LIMIT', '1')
ROOT = Path(__file__).resolve().parents[1]
ASSETS = ROOT / 'library/assets'
TESTS = ROOT / 'library/vol/tests'
CACHE = ROOT / 'tmp/vol-lines'


def extract(job):
    import pymupdf as pdf
    from PIL import Image
    name, tessdata = job
    cached = CACHE / (name + '.json')
    if cached.exists():
        return
    with Image.open(ASSETS / name) as img:
        img = img.convert('RGB')
        pix = pdf.Pixmap(pdf.csRGB, img.width, img.height, img.tobytes(), False)
    raw = pix.pdfocr_tobytes(tessdata=tessdata, language='eng')
    with pdf.open(stream=raw, filetype='pdf') as doc:
        page = doc[0]
        w, h = page.rect.width, page.rect.height
        rows = []
        for block in page.get_text('dict', flags=0)['blocks']:
            for line in block.get('lines', []):
                text = ''.join(span['text'] for span in line['spans']).strip()
                x, y, right, bottom = line['bbox']
                if not text or right <= x or bottom <= y:
                    continue
                coords = [x / w, y / h, (right - x) / w, (bottom - y) / h]
                rows.append([*(round(c * 10000) for c in coords), text])
        cached.write_text(json.dumps(rows, ensure_ascii=False, separators=(',', ':')), encoding='utf8')


def pages(test):
    for unit in test.get('parts', test.get('passages', [])):
        if not unit['paragraphs']:
            yield from unit.get('sourceImages', [])
        for group in unit['groups']:
            if group.get('renderMode') == 'sheet':
                yield from group['sourceImages']


def publish(files):
    layers = {}
    for file in files:
        test = json.loads(file.read_text(encoding='utf8'))
        for img in pages(test):
            name = Path(img['url']).name
            if name not in layers:
                data = (CACHE / (name + '.json')).read_bytes()
                if not json.loads(data):
                    continue
                digest = hashlib.sha256(data).hexdigest()[:24]
                target = ASSETS / ('vol-lines-' + digest + '.json')
                if not target.exists():
                    target.write_bytes(data)
                layers[name] = {'url': '/library-assets/' + target.name}
            img['textLayer'] = layers[name]
        file.write_text(json.dumps(test, ensure_ascii=False, indent=2) + '\n', encoding='utf8')
    print('Published', len(layers), 'selectable pages')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--tessdata', default='library/preparation/tessdata')
    parser.add_argument('--jobs', type=int, default=6)
    parser.add_argument('--publish', action='store_true')
    args = parser.parse_args()
    CACHE.mkdir(parents=True, exist_ok=True)
    files = sorted(TESTS.glob('vol*.json'))
    names = list(dict.fromkeys(Path(img['url']).name for file in files
                               for img in pages(json.loads(file.read_text(encoding='utf8')))))
    assert all(re.fullmatch(r'vol-[0-9a-f]+\.webp', name) for name in names)
    print(len(names), 'pages', flush=True)
    with ProcessPoolExecutor(max_workers=args.jobs) as workers:
        for idx, _ in enumerate(workers.map(extract, [(name, args.tessdata) for name in names]), 1):
            if idx % 100 == 0:
                print(idx, flush=True)
    if args.publish:
        publish(files)


if __name__ == '__main__':
    main()
