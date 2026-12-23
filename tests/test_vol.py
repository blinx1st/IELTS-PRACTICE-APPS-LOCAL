"""Exercises the same library, attempt and scoring paths for Cambridge and VOL."""
import json
import hashlib
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

import backend.app as server
from backend.presentation import layout_signature
from backend.scoring import grade, question_map

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture
def client(monkeypatch, tmp_path):
    monkeypatch.setattr(server, 'DB', tmp_path / 'attempts.sqlite3')
    monkeypatch.setattr(server, 'LIBRARY', ROOT / 'library')
    with TestClient(server.app) as c:
        yield c


@pytest.mark.parametrize('skill', ['reading', 'listening'])
def test_catalog_and_scoring(client, skill):
    base = '/api/library?skill=' + skill
    cam = client.get(base).json()
    assert all(b['number'] >= 13 for b in cam['books'])
    catalog = client.get(base + '&collection=vol').json()
    assert [b['number'] for b in catalog['books']] == list(range(1, 10))
    assert not catalog['books'][2]['available']
    index = json.loads((server.LIBRARY / 'vol/catalog.json').read_text(encoding='utf8'))
    assert catalog['readyCount'] == sum(row.count(None) for row in index[skill].values()) > 0
    for b in catalog['books']:
        for card in b['tests']:
            if not card['ready']:
                assert card['verification']['note']
                continue
            test, key = server.load_test(card['id'])
            assert test['version'] == '2'
            for unit in test.get('parts', test.get('passages')):
                if skill == 'reading':
                    assert len(unit['paragraphs']) > 1
                for group in unit['groups']:
                    assert group.get('renderMode') not in ('source', 'sheet')
                    assert group['type'] != 'sheet'
                    if group['type'] == 'completion' and not group.get('figure'):
                        assert group['layout']['kind'] in ('flow', 'table')
                    if group.get('figure'):
                        figure = group['figure']
                        assert 0 <= figure['top'] < figure['bottom'] <= 100
                        assert figure['url'] in [image['url'] for image in group['sourceImages']]
            assert test['skill'] == skill
            assert test['book'] == b['number'] and test['test'] == card['test']
            assert list(map(int, question_map(test))) == list(range(1, 41))
            assert 'answers' not in test and 'transcript' not in test
            for n, (_, g, q) in question_map(test).items():
                if q.get('options'):
                    assert set(key['answers'][n]) & {o['value'] for o in q['options']}
                kind = g.get('layout', {}).get('kind')
                if kind in ('table', 'flow'):
                    blocks = g['layout']['blocks'] if kind == 'flow' else [
                        cell for row in g['layout']['rows'] for cell in row['cells']]
                    blanks = [token['number'] for block in blocks
                              for token in block['content'] if isinstance(token, dict)]
                    assert blanks == [item['number'] for item in g['questions']]
            answers = {n: choices[0] for n, choices in key['answers'].items()}
            for group in key['multi']:
                for n, value in zip(group['numbers'], reversed(group['answers'])):
                    answers[str(n)] = value
            result = grade(test, key, answers, range(1, 41))
            assert result['score'] == 40, test['id']
            assert result['band'] == 9
            for part in test.get('parts', []):
                audio = part['audio']
                assert 0 <= audio['start'] < audio['end'] <= audio['duration']
                response = client.get(audio['url'], headers={'Range': 'bytes=0-63'})
                assert response.status_code == 206 and len(response.content) == 64


@pytest.mark.parametrize('skill,tid,unit', [
    ('reading', 'vol1-test1', 'passage'), ('listening', 'vol7-listening-test1', 'part')])
def test_save_reopen_and_grade(client, skill, tid, unit):
    test, key = server.load_test(tid)
    a = client.post('/api/attempts', json={'testId': tid, 'mode': 'practice',
                                          'skill': skill, unit: 2}).json()
    path = '/api/attempts/' + a['id']
    assert 'keySnapshot' not in a and 'transcriptSnapshot' not in a
    assert len(a['numbers']) == (10 if unit == 'part' else 13)
    n = str(a['numbers'][0])
    draft = dict(revision=0, answers={n: key['answers'][n][0]}, currentPassage=2, flags=[int(n)])
    assert client.patch(path, json=draft).status_code == 200
    assert client.get(path).json()['answers'] == draft['answers']
    assert client.post(path + '/grade').status_code == 409
    assert client.post(path + '/submit').json()['result'] is None
    assert client.get(path + '/transcript').status_code == 409
    result = client.post(path + '/grade').json()['result']
    assert result['score'] == 1 and result['band'] is None
    assert client.patch(path, json=draft).status_code == 409
    assert client.get(path).json()['result'] == result
    if skill == 'listening':
        assert set(client.get(path + '/transcript').json()['parts']) == set('1234')


def test_vol_open_ended_audio_range(client):
    test, _ = server.load_test('vol7-listening-test1')
    for part in test['parts']:
        audio = part['audio']
        response = client.get(audio['url'] + '?delivery=2', headers={'Range': 'bytes=0-'})
        assert response.status_code == 206
        assert hashlib.sha256(response.content).hexdigest() == audio['sha256']


def test_backup_includes_native_text_source_and_answer(client, monkeypatch, tmp_path):
    a = client.post('/api/attempts', json={'testId': 'vol1-test2', 'mode': 'practice',
                                           'skill': 'reading', 'passage': 1}).json()
    path = '/api/attempts/' + a['id']
    page = a['test']['passages'][0]['sourceImages'][0]
    paragraphs = a['test']['passages'][0]['paragraphs']
    assert 'India Company' in paragraphs[0]['text']
    assert a['test']['passages'][0]['groups'][1]['layout']['kind'] == 'flow'
    draft = dict(revision=0, answers={'9': 'trial'}, currentPassage=1, flags=[9])
    assert client.patch(path, json=draft).status_code == 200
    archive = client.get('/api/backup')
    assert archive.status_code == 200
    monkeypatch.setattr(server, 'DB', tmp_path / 'restored.sqlite3')
    monkeypatch.setattr(server, 'LIBRARY', tmp_path / 'restored-library')
    response = client.post('/api/restore', files={'file': ('study.zip', archive.content, 'application/zip')})
    assert response.status_code == 200
    restored = client.get(path).json()
    assert restored['answers'] == draft['answers'] and restored['flags'] == [9]
    saved = server.LIBRARY / 'assets' / Path(page['url']).name
    assert saved.stat().st_size > 0
    assert restored['test']['passages'][0]['paragraphs'] == paragraphs


def test_legacy_vol_display_preserves_snapshot_and_grading_key(monkeypatch, tmp_path):
    monkeypatch.setattr(server, 'LIBRARY', tmp_path)
    folder = tmp_path / 'vol'
    old = dict(id='vol1-test1', version='1')
    new = dict(id=old['id'], version='2')
    key = dict(answers={'1': ['example']}, multi=[])
    for name, data in [('tests', new), ('keys', key)]:
        (folder / name).mkdir(parents=True)
        (folder / name / 'vol1-test1.json').write_text(json.dumps(data), encoding='utf8')
    pair = [layout_signature(old), layout_signature(new)]
    (folder / 'editions.json').write_text(json.dumps({old['id']: pair}), encoding='utf8')
    attempt = dict(mode='practice', testSnapshot=old, keySnapshot=key, answers={'1': 'trial'}, flags=[1])
    visible = server.public(attempt)
    assert visible['test'] == new and old['version'] == '1'
    assert visible['answers'] == attempt['answers'] and visible['flags'] == [1]
    assert 'keySnapshot' not in visible
    assert server.public({**attempt, 'keySnapshot': {}})['test'] == old
    (folder / 'tests/vol1-test1.json').write_text(json.dumps({**new, 'title': 'changed'}), encoding='utf8')
    assert server.public(attempt)['test'] == old
