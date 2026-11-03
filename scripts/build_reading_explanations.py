"""Compile editorial notes into range-checked, offline explanation packs.

The authored `why` and paragraph references are never inferred from a key or a
keyword search. Sentence anchors only locate the editor's chosen evidence.
"""
import argparse
import hashlib
import json
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from backend.reviews import content_fingerprint, validate_pack
from backend.scoring import question_map

AUTHOR = ROOT / 'library/preparation/reading-explanations'
OUTPUT = ROOT / 'library/explanations'


def evidence_range(passage, paragraph, needle, kind):
    par = passage['paragraphs'][paragraph - 1]
    text = par['text']
    if needle:
        index = text.casefold().find(needle.casefold())
        if index < 0: raise ValueError(f'Missing editorial anchor {needle!r} in {passage["id"]}, paragraph {paragraph}')
        boundaries = [0] + [m.end() for m in re.finditer(r'(?<=[.!?])\s+(?=[A-Z‘“\(])', text)] + [len(text)]
        start = max(x for x in boundaries if x <= index)
        end = next(x for x in boundaries if x >= index + len(needle))
        while end > start and text[end-1].isspace(): end -= 1
    else:
        start, end = 0, len(text)
    return {'passageId': passage['id'], 'paragraphId': par['id'],
            'start': len(text[:start].encode('utf-16-le')) // 2,
            'end': len(text[:end].encode('utf-16-le')) // 2,
            'quote': text[start:end], 'kind': kind}


def compile_pack(test, key, authored):
    lookup = question_map(test)
    entries = {}
    for item in authored['questions']:
        number = str(item['n']); p, g, q = lookup[number]
        if number in entries: raise ValueError('Duplicate editorial entry ' + number)
        expected = key['answers'][number]
        expected = next((m['answers'] for m in key.get('multi', []) if int(number) in m['numbers']), expected)
        ng = 'NOT GIVEN' in expected
        options = q.get('options') or g.get('options', [])
        analysis = dict(item.get('options', {}))
        if item.get('warning') and g['type'] in ('tfng','ynng'):
            values = ('TRUE','FALSE','NOT GIVEN') if g['type']=='tfng' else ('YES','NO','NOT GIVEN')
            analysis.update({v: item['why'] for v in values})
        elif g['type'] in ('tfng','ynng'):
            yes,no=('TRUE','FALSE') if g['type']=='tfng' else ('YES','NO')
            correct=expected[0]
            analysis.setdefault(correct,item['why'])
            if correct=='NOT GIVEN':
                analysis.setdefault(yes,'Chưa đủ thông tin để khẳng định nhận định. '+item['why'])
                analysis.setdefault(no,'Thiếu thông tin không phải bằng chứng phủ định. '+item['why'])
            else:
                opposite=no if correct==yes else yes
                analysis.setdefault(opposite,('Nhận định thực ra phù hợp với bài, không có mâu thuẫn ở điểm được hỏi. ' if correct==yes else 'Nhận định mâu thuẫn với chi tiết bài cung cấp. ')+item['why'])
                analysis.setdefault('NOT GIVEN','Bài có thông tin để quyết định nhận định này, nên không chọn NOT GIVEN. '+item['why'])
        # Matching lists can have many reusable headings/paragraph labels. The
        # comparison explicitly retains the editor's question-specific rationale.
        # Choice questions require bespoke distractor analysis from the editor.
        if g['type'] != 'choice':
            for o in options:
                if o['value'] not in analysis:
                    analysis[o['value']] = item['why'] if o['value'] in expected else (
                        f'Phương án {o["value"]} — {o["label"]} không diễn đạt đúng thông tin cần ghép ở câu này. ' + item['why'])
        entry = {'number': int(number), 'groupId': g['id'], 'explanation': item['why'],
                 'optionExplanations': analysis,
                 'paraphrases': [{'question': a, 'passage': b} for a, b in item.get('pairs', [])],
                 'evidence': [evidence_range(p, ref[0], ref[1] if len(ref)>1 else '', 'context' if ng else 'support')
                              for ref in item.get('refs', [])]}
        if ng: entry['missingInformation'] = item['missing']
        if item.get('warning'): entry['sourceWarning'] = item['warning']
        entries[number] = entry
    pack = {'schemaVersion': 1, 'testId': test['id'], 'version': authored['version'],
            'sourceFingerprint': content_fingerprint(test, key),
            'verification': {'status': authored.get('status', 'draft'),
                             'method': 'editorial-rationale-and-evidence',
                             'note': 'Lời giải do ứng dụng biên soạn từ bài đọc và khóa đáp án; không phải lời giải chính thức của Cambridge.'},
            'entries': entries}
    pack['verification']['sourceConflicts'] = [int(n) for n,e in entries.items() if e.get('sourceWarning')]
    if authored.get('status') == 'verified': validate_pack(pack, test, key)
    return pack


def main():
    parser = argparse.ArgumentParser(); parser.add_argument('test', nargs='?'); parser.add_argument('--check', action='store_true')
    args = parser.parse_args(); OUTPUT.mkdir(exist_ok=True)
    files = [AUTHOR / (args.test+'.json')] if args.test else sorted(AUTHOR.glob('*.json'))
    for path in files:
        authored = json.loads(path.read_text(encoding='utf-8'))
        test = json.loads((ROOT/'library/tests'/path.name).read_text(encoding='utf-8'))
        key = json.loads((ROOT/'library/keys'/path.name).read_text(encoding='utf-8'))
        pack = compile_pack(test, key, authored)
        data = json.dumps(pack, ensure_ascii=False, indent=2) + '\n'
        target = OUTPUT/path.name
        if args.check:
            if not target.exists() or target.read_text(encoding='utf-8') != data: raise SystemExit('Rebuild differs: '+path.name)
        else: target.write_text(data, encoding='utf-8')
        print(path.stem, pack['verification']['status'], len(pack['entries']))
    manifest={'schemaVersion':1,'files':[{ 'name':p.name, 'sha256':hashlib.sha256(p.read_bytes().replace(b'\r\n',b'\n')).hexdigest()}
                                        for p in sorted(OUTPUT.glob('cam*-test*.json'))]}
    manifest_text=json.dumps(manifest,ensure_ascii=False,indent=2)+'\n'
    index=OUTPUT/'index.json'
    if args.check:
        if index.read_text(encoding='utf-8')!=manifest_text:raise SystemExit('Explanation manifest differs')
    else:index.write_text(manifest_text,encoding='utf-8')


if __name__ == '__main__': main()
