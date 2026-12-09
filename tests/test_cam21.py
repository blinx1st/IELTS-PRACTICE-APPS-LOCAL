import json
from pathlib import Path
from fastapi.testclient import TestClient
import backend.app as server
from backend.scoring import grade

ROOT=Path(__file__).resolve().parents[1]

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
