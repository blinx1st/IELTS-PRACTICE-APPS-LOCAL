import json
from pathlib import Path
from fastapi.testclient import TestClient
import backend.app as server
from backend.scoring import grade
from backend.presentation import layout_signature, present

ROOT=Path(__file__).resolve().parents[1]


def test_cam21_printed_paragraphs_and_page_continuations():
    library = ROOT / 'library'
    revisions = json.loads((library/'presentation.json').read_text(encoding='utf8'))['readingRevisions']
    counts = [[10, 9, 8], [10, 7, 13], [9, 10, 9], [11, 10, 8]]
    for number, expected in enumerate(counts, 1):
        path = library/'tests'/f'cam21-test{number}.json'
        test = json.loads(path.read_text(encoding='utf8'))
        assert test == json.loads((library/'preparation/overrides'/path.name).read_text(encoding='utf8'))
        assert layout_signature(test) == revisions[test['id']]['reviewedSha256']
        for p, count in zip(test['passages'], expected, strict=True):
            body = [row for row in p['paragraphs'] if not row.get('kind')]
            assert len(body) == count
            assert len({row['id'] for row in p['paragraphs']}) == len(p['paragraphs'])
            assert ''.join(row.get('label', '') for row in body) == (
                'ABCDEFG' if p['number'] == 2 and number in (1, 2) else '')
            if p['id'] == 'cam21-t2-p2':
                assert 'plateau, which are located' in body[2]['text']
            if p['id'] == 'cam21-t2-p3':
                assert 'proclaim the transformative effects' in body[3]['text']
                assert 'instead of the hypothetical takeover' in body[6]['text']
            if p['id'] == 'cam21-t3-p3':
                assert 'non-traditional journal' in body[4]['text']
                assert 'mobile phones' in body[5]['text']
                assert p['groups'][1]['questions'][-1]['text'].endswith('indicates that')
            for group in p['groups']:
                layout = group.get('layout', {})
                if layout.get('kind') == 'flow':
                    assert layout['blocks'][0]['role'] == 'title'
                    assert 'answer sheet' not in str(layout['blocks'])
                    assert 'youranswer' not in group['instructions']


def test_reviewed_reading_preserves_history_and_protects_old_anchors(tmp_path):
    old = {'id': 'sample', 'passages': [{'title': 'A', 'paragraphs': [
        {'id': 'p1', 'text': 'One. Two.'}], 'groups': []}]}
    new = {'id': 'sample', 'passages': [{'title': 'A', 'paragraphs': [
        {'id': 'p1', 'text': 'One.'}, {'id': 'p2', 'text': 'Two.'}], 'groups': []}]}
    revisions = {'sample': {'previousSha256': layout_signature(old), 'reviewedSha256': layout_signature(new)}}
    (tmp_path/'tests').mkdir()
    (tmp_path/'tests/sample.json').write_text(json.dumps(new))
    (tmp_path/'presentation.json').write_text(json.dumps({'readingRevisions': revisions}))
    view = present(old, tmp_path)
    assert [p['text'] for p in view['passages'][0]['paragraphs']] == ['One.', 'Two.']
    assert present(old, tmp_path, [{'anchor': 'p1'}]) == old
    assert present(old, tmp_path, [{'anchor': 'p2-print'}]) == view
    assert old['passages'][0]['paragraphs'][0]['text'] == 'One. Two.'
    (tmp_path/'tests/sample.json').write_text(json.dumps({**new, 'version': 'later'}))
    assert present(old, tmp_path) == old

def test_cam21_both_skills_are_available_and_snapshots_remain_private(tmp_path,monkeypatch):
    monkeypatch.setattr(server,'LIBRARY',ROOT/'library')
    monkeypatch.setattr(server,'DB',tmp_path/'attempts.sqlite3')
    with TestClient(server.app) as client:
        for skill in ('reading','listening'):
            library=client.get('/api/library',params={'skill':skill}).json()
            book=next(b for b in library['books'] if b['number']==21)
            assert len(book['tests'])==4 and all(t['ready'] for t in book['tests'])
            for card in book['tests']:
                a=client.post('/api/attempts',json={'testId':card['id'],'skill':skill,'mode':'exam'}).json()
                assert a['numbers']==list(range(1,41))
                assert not any(k in a for k in ('keySnapshot','transcriptSnapshot'))
                if skill=='listening':
                    parts=a['test'].get('parts',a['test'].get('passages'))
                    assert len(parts)==4 and all(p['audio']['start']<p['audio']['end'] for p in parts)
                    assert client.get('/api/attempts/'+a['id']+'/transcript').status_code==409

def test_cam21_unordered_groups_and_all_source_references():
    for skill in ('reading','listening'):
        base=ROOT/'library'/('listening' if skill=='listening' else '')
        for f in (base/'tests').glob('cam21*.json'):
            t=json.loads(f.read_text(encoding='utf8'));k=json.loads((base/'keys'/f.name).read_text(encoding='utf8'))
            answers={n:v[0] for n,v in k['answers'].items()}
            for group in k['multi']:answers.update(zip(map(str,group['numbers']),reversed(group['answers'])))
            assert grade(t,k,answers,list(range(1,41)))['score']==40
            for p in t.get('parts',t.get('passages',[])):
                for g in p['groups']:
                    assert g['sourceImages']
                    for image in g['sourceImages']:assert (ROOT/'library/assets'/Path(image['url']).name).exists()
