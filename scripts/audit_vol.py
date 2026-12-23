"""Offline VOL release audit. Requires only the standard library."""
import hashlib
import json
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LIB = ROOT / 'library'
VOL = LIB / 'vol'


def read(path):
    return json.loads(path.read_text(encoding='utf-8'))


def check_file(folder, url, expected=None):
    prefix = '/library-' + folder + '/'
    assert url.startswith(prefix) and url == prefix + Path(url).name, url
    path = LIB / folder / Path(url).name
    assert path.is_file() and path.stat().st_size, path
    if expected is not None:
        with path.open('rb') as stream:
            assert hashlib.file_digest(stream, 'sha256').hexdigest() == expected, path


def audit():
    total = Counter()
    catalog = read(VOL / 'catalog.json')
    editions = read(VOL / 'editions.json')
    declared = set()
    for skill in ('reading', 'listening'):
        listening = skill == 'listening'
        for book, rows in catalog[skill].items():
            for number, reason in enumerate(rows, 1):
                if reason:
                    continue
                name = f'vol{book}-' + ('listening-' if listening else '') + f'test{number}.json'
                declared.add(name)
                test = read(VOL / 'tests' / name)
                assert test['version'] == '2', name
                encoded = json.dumps(test, ensure_ascii=False, sort_keys=True, separators=(',', ':')).encode()
                assert hashlib.sha256(encoded).hexdigest() == editions[test['id']][1], name
                assert (test['id'] + '.json', test['book'], test['test'], test['skill']) == (name, int(book), number, skill)
                key = read(VOL / 'keys' / name)
                units = test['parts' if listening else 'passages']
                assert len(units) == (4 if listening else 3), name
                numbers = []
                if listening:
                    transcript = read(VOL / 'transcripts' / name)
                    assert set(transcript['parts']) == set('1234')
                    total['transcripts'] += sum(len(s) > 500 for s in transcript['parts'].values())
                for index, unit in enumerate(units, 1):
                    assert unit['number'] == index
                    if listening:
                        audio = unit['audio']
                        assert 0 <= audio['start'] < audio['end'] <= audio['duration']
                        check_file('audio', audio['url'], audio['sha256'])
                        total['audio'] += 1
                    else:
                        assert len(unit['paragraphs']) > 1 and all(p['text'].strip() for p in unit['paragraphs']), name
                        total['passages'] += 1
                    for item in [unit, *unit['groups']]:
                        for image in item.get('sourceImages', []):
                            check_file('assets', image['url'])
                            if 'textLayer' in image:
                                url = image['textLayer']['url']
                                check_file('assets', url)
                                data = (LIB / 'assets' / Path(url).name).read_bytes()
                                assert Path(url).stem == 'vol-lines-' + hashlib.sha256(data).hexdigest()[:24], url
                                lines = json.loads(data)
                                assert lines and all(text and w > 0 and h > 0 for x, y, w, h, text in lines), url
                                total['selectablePages'] += 1
                    for group in unit['groups']:
                        pages = {img['page'] for img in group.get('sourceImages', [])}
                        assert pages and group['type'] != 'sheet' and group.get('renderMode') not in ('source', 'sheet'), name
                        total['groups'] += 1
                        if group.get('figure'):
                            figure = group['figure']
                            assert figure['url'] in {img['url'] for img in group['sourceImages']}, name
                            assert 0 <= figure['top'] < figure['bottom'] <= 100
                            total['figures'] += 1
                        layout = group.get('layout', {})
                        kind = layout.get('kind')
                        if kind:
                            total[kind] += 1
                        if group['type'] == 'completion':
                            assert group.get('figure') or kind in ('flow', 'table'), group['id']
                        if kind in ('flow', 'table'):
                            blocks = layout['blocks'] if kind == 'flow' else [
                                cell for row in layout['rows'] for cell in row['cells']
                            ]
                            blanks = [token['number'] for block in blocks
                                      for token in block['content'] if isinstance(token, dict)]
                            assert blanks == [q['number'] for q in group['questions']], (name, group['id'], blanks)
                            total['inlineFields'] += len(blanks)
                        for question in group['questions']:
                            n = question['number']
                            numbers.append(n)
                            choices = key['answers'][str(n)]
                            assert choices and all(isinstance(v, str) and v.strip() for v in choices), (name, n)
                            options = question.get('options') or group.get('options')
                            if options:
                                assert {v.upper() for v in choices} & {o['value'].upper() for o in options}, (name, n)
                assert numbers == list(range(1, 41)), name
                assert set(key['answers']) == set(map(str, numbers))
                total[skill] += 1
                total['questions'] += len(numbers)
    assert {ident + '.json' for ident in editions} == declared
    for folder in ['tests', 'keys']:
        assert {p.name for p in (VOL / folder).glob('*.json')} == declared, folder
    print(dict(total))
    return total


if __name__ == '__main__':
    audit()
