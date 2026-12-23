"""Locate printed dotted blanks where an OCR number and a row of dots agree."""
import argparse
import json
from pathlib import Path
import re
from concurrent.futures import ProcessPoolExecutor
import numpy as np
from PIL import Image, ImageFont

ROOT = Path(__file__).resolve().parents[1]
ASSETS = ROOT / 'library/assets'
TESTS = ROOT / 'library/vol/tests'
CACHE = ROOT / 'tmp/vol-lines'


def horizontal_runs(line):
    # A period covers only a few pixels in both directions. Reject underlines,
    # text strokes, and rows where the spaces between marks are inconsistent.
    occupied = line.any(axis=0)
    edges = np.flatnonzero(np.diff(np.r_[False, occupied, False])).reshape(-1, 2)
    last = -100
    run = []
    for left, right in edges:
        if right-left > 8:
            continue
        top, *_, bottom = np.flatnonzero(line[:, left:right].any(axis=1)).repeat(2)
        if bottom-top > 7:
            continue
        if left-last > 15 or (run and abs(bottom-run[-1][2]) > 3):
            if len(run) >= 7:
                yield run
            run = []
        run.append((left, right, bottom))
        last = right
    if len(run) >= 7:
        yield run


def locate(img, numbers, font):
    name = Path(img['url']).name
    path = CACHE / (name+'.json')
    if not path.exists():
        return
    lines = json.loads(path.read_text(encoding='utf8'))
    image = None
    for index, (x, y, width, height, text) in enumerate(lines):
        hits = [(int(m[1]), m.end(1)) for m in re.finditer(r'(?<!\d)(\d{1,2})\s*[.·…]{2,}', text)
                if int(m[1]) in numbers]
        # A marker can be the last token of a separate OCR fragment or
        # of the preceding wrapped line. Require a dot run at the new left edge.
        if not hits and index:
            px, py, pw, ph, previous = lines[index-1]
            marker = re.search(r'(?<!\d)(\d{1,2})$', previous)
            adjacent = abs(y-py) < 35 and -30 <= x-(px+pw) <= 360
            wrapped = ph*.8 <= y-py <= ph*1.9 and abs(x-px) < 160 and pw > 3600
            if marker and int(marker[1]) in numbers and (adjacent or wrapped):
                hits.append((int(marker[1]), 0))
        if not hits or height < 58 or height > 260:
            continue
        if image is None:
            with Image.open(ASSETS / name) as src:
                image = np.asarray(src.convert('L')) < 137
        h, w = image.shape
        left, right = round(w*x/10000), round(w*(x+width)/10000)
        top, bottom = round(h*y/10000), round(h*(y+height)/10000)
        if not (0 <= left < right <= w and 0 <= top < bottom <= h):
            continue
        seen = []
        for run in horizontal_runs(image[top:bottom+1,left:right]):
            l, r = run[0][0], run[-1][1]
            if r-l < 70 or r-l > 450 or run[0][2] < (bottom-top)*0.45:
                continue
            seen.append((l,r))
        if len(hits) != len(seen):
            continue
        for (number, offset), (l,r) in zip(hits,seen):
            expected = (right-left)*font.getlength(text[:offset])/font.getlength(text)
            if abs(expected-l) > (max(35,(right-left)*.075) if offset else 12):
                continue
            box = [round(10000*(left+l)/w),y,round(10000*(r-l)/w),height]
            yield number, img['page'], box


def process(job):
    file, fontfile, publish = job
    font = ImageFont.truetype(fontfile, 30)
    test = json.loads(file.read_text(encoding='utf8'))
    count = 0
    for unit in test.get('passages',test.get('parts')):
        for g in unit['groups']:
            if g.get('renderMode') != 'sheet':
                continue
            qs = {q['number']:q for q in g['questions'] if not q.get('options')}
            found = {}
            for img in g['sourceImages']:
                for n,page,box in locate(img, qs, font):
                    found.setdefault(n,[]).append((page,box))
            for n,q in qs.items():
                q.pop('sourceBox',None)
                if len(found.get(n,[])) != 1:
                    continue
                q['sourcePage'],q['sourceBox']=found[n][0]
                count += 1
    if publish:
        file.write_text(json.dumps(test,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
    return count


if __name__ == '__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--font',default='arial.ttf')
    parser.add_argument('--publish',action='store_true')
    args=parser.parse_args()
    files=sorted(TESTS.glob('vol*.json'))
    with ProcessPoolExecutor(max_workers=4) as pool:
        print(sum(pool.map(process,[(p,args.font,args.publish) for p in files])), 'inline fields')
