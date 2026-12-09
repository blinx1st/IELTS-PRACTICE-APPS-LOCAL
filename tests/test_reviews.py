import copy
import io
import json
from pathlib import Path
import shutil
import zipfile

import pytest
from fastapi.testclient import TestClient

import backend.app as server
from backend.reviews import content_fingerprint, validate_pack, review_payload
from backend.scoring import grade
from scripts.build_reading_explanations import compile_pack

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture
def review_setup(tmp_path, monkeypatch):
    monkeypatch.setattr(server, 'DB', tmp_path/'history.sqlite3')
    library=tmp_path/'library'
    for folder in ('tests', 'keys', 'explanations'): (library/folder).mkdir(parents=True)
    name='cam13-test4.json'
    for folder in ('tests', 'keys', 'explanations'):
        (library/folder/name).write_bytes((ROOT/'library'/folder/name).read_bytes())
    monkeypatch.setattr(server, 'LIBRARY', library)
    with TestClient(server.app) as client:
        yield client, library


def make_graded(client, answers=None):
    a=client.post('/api/attempts', json={'testId':'cam13-test4','examTiming':'untimed'}).json()
    client.patch('/api/attempts/'+a['id'], json={'revision':a['revision'], 'answers':answers or {'30':'A','31':'B'},'flags':[], 'annotations':[], 'currentPassage':1})
    client.post('/api/attempts/'+a['id']+'/submit')
    return client.post('/api/attempts/'+a['id']+'/grade').json()


def test_explanations_hidden_until_grade(review_setup):
    client,_=review_setup
    a=client.post('/api/attempts', json={'testId':'cam13-test4'}).json()
    url='/api/attempts/'+a['id']
    assert client.get(url+'/review').status_code==409
    client.post(url+'/submit')
    assert client.get(url+'/review').status_code==409
    for path in (url, '/api/attempts', '/api/library'):
        text=client.get(path).text
        assert 'optionExplanations' not in text and 'answerFeedback' not in text
    assert 'explanation' not in client.get('/api/library').text
    client.post(url+'/grade')
    data=client.get(url+'/review').json()
    assert data['available'] and len(data['entries'])==40
    assert 'security' in data['entries']['31']['explanation']


def test_review_does_not_mutate_history_and_pins_version(review_setup):
    client,library=review_setup
    a=make_graded(client)
    with server.connect() as db: original=db.execute('SELECT updated,payload FROM attempts WHERE id=?',(a['id'],)).fetchone()
    url='/api/attempts/'+a['id']+'/review'
    first=client.get(url).json()
    pack=json.loads((library/'explanations/cam13-test4.json').read_text(encoding='utf-8'))
    pack['version']='changed';pack['entries']['31']['explanation']='Changed library text'
    (library/'explanations/cam13-test4.json').write_text(json.dumps(pack),encoding='utf-8')
    assert client.get(url).json()==first
    with server.connect() as db: after=db.execute('SELECT updated,payload FROM attempts WHERE id=?',(a['id'],)).fetchone()
    assert tuple(original)==tuple(after)


def test_old_graded_attempt_is_attached_only_when_matching(review_setup):
    client,_=review_setup
    a=make_graded(client)
    with server.connect() as db:
        db.execute('DELETE FROM attempt_reviews WHERE attempt_id=?',(a['id'],))
        payload=json.loads(db.execute('SELECT payload FROM attempts WHERE id=?',(a['id'],)).fetchone()[0])
        payload['testSnapshot']['passages'][0]['paragraphs'][0]['text']+=' revised'
        db.execute('UPDATE attempts SET payload=? WHERE id=?',(json.dumps(payload),a['id']))
    data=client.get('/api/attempts/'+a['id']+'/review').json()
    assert data['available'] is False and data['entries']=={}


def test_fingerprint_ignores_layout_but_not_content():
    t=json.loads((ROOT/'library/tests/cam13-test4.json').read_text(encoding='utf-8'))
    k=json.loads((ROOT/'library/keys/cam13-test4.json').read_text(encoding='utf-8'))
    base=content_fingerprint(t,k)
    t['version']='presentation only';t['passages'][0]['groups'][0]['layout']={'new':'layout'}
    assert content_fingerprint(t,k)==base
    k['answers']['1']=['TRUE']
    assert content_fingerprint(t,k)!=base


def test_utf16_and_context_validation():
    t={'id':'test','passages':[{'id':'p','number':1,'title':'','paragraphs':[{'id':'a','text':'😀 Evidence.'}], 'groups':[{'id':'g','type':'tfng','questions':[{'number':1,'text':'?'}]}]}]}
    k={'answers':{'1':['NOT GIVEN']},'multi':[]}
    authored={'version':'1','status':'verified','questions':[{'n':1,'why':'No comparison','missing':'The comparison','refs':[[1,'Evidence']]}]}
    pack=compile_pack(t,k,authored)
    e=pack['entries']['1']['evidence'][0]
    assert e['end']==12 and e['kind']=='context'
    validate_pack(pack,t,k)
    e['kind']='support'
    with pytest.raises(ValueError):validate_pack(pack,t,k)
    e['kind']='context';e['end']-=1
    with pytest.raises(ValueError):validate_pack(pack,t,k)


def test_review_backup_v3_and_legacy_v2_restore(review_setup):
    client,library=review_setup
    def assets(value):
        if isinstance(value,dict):
            for v in value.values():assets(v)
        elif isinstance(value,list):
            for v in value:assets(v)
        elif isinstance(value,str) and value.startswith('/library-assets/'):
            folder=library/'assets';folder.mkdir(exist_ok=True)
            shutil.copy2(ROOT/'library/assets'/value.rsplit('/',1)[1],folder/value.rsplit('/',1)[1])
    assets(json.loads((library/'tests/cam13-test4.json').read_text(encoding='utf-8')))
    a=make_graded(client); url='/api/attempts/'+a['id']+'/review'
    original=client.get(url).json()
    archive=client.get('/api/backup').content
    with zipfile.ZipFile(io.BytesIO(archive)) as z:
        manifest=json.loads(z.read('reading-room-backup.json'))
    assert manifest['version']==3 and a['id'] in manifest['reviews']
    with server.connect() as db:
        db.execute('DELETE FROM attempts');db.execute('DELETE FROM attempt_reviews')
    assert client.post('/api/restore',files={'file':('backup.zip',archive,'application/zip')}).status_code==200
    assert client.get(url).json()==original
    manifest['version']=2;manifest.pop('reviews')
    old=io.BytesIO()
    with zipfile.ZipFile(old,'w') as z:
        z.writestr('reading-room-backup.json',json.dumps(manifest))
        with zipfile.ZipFile(io.BytesIO(archive)) as original_zip:
            for name in manifest['files']:z.writestr(name,original_zip.read(name))
    assert client.post('/api/restore',files={'file':('old.zip',old.getvalue(),'application/zip')}).status_code==200
    # Equal history imported with a different pack cannot replace the pinned review.
    manifest['version']=3;manifest['reviews']={a['id']:copy.deepcopy(original)}
    with server.connect() as db:
        pinned=json.loads(db.execute('SELECT payload FROM attempt_reviews WHERE attempt_id=?',(a['id'],)).fetchone()[0])
    pinned['version']='incoming-version';manifest['reviews']={a['id']:pinned}
    modified=io.BytesIO()
    with zipfile.ZipFile(modified,'w') as z:
        z.writestr('reading-room-backup.json',json.dumps(manifest))
        with zipfile.ZipFile(io.BytesIO(archive)) as source:
            for name in manifest['files']:z.writestr(name,source.read(name))
    assert client.post('/api/restore',files={'file':('equal.zip',modified.getvalue(),'application/zip')}).status_code==200
    assert client.get(url).json()==original


def test_feedback_uses_existing_word_limit_and_does_not_guess_spelling(review_setup):
    client,_=review_setup
    a=make_graded(client,{'9':'wool extra','10':'navigater','31':'D'})
    entries=client.get('/api/attempts/'+a['id']+'/review').json()['entries']
    assert '1 từ' in entries['9']['answerFeedback']
    assert 'không khớp' in entries['10']['answerFeedback']
    assert 'chính tả' not in entries['10']['answerFeedback']
    assert 'profits' in entries['31']['answerFeedback']


def test_unordered_groups_duplicate_credit_and_shared_explanations():
    t={'id':'grouped','passages':[{'id':'p','number':1,'title':'','paragraphs':[{'id':'a','text':'Alpha and gamma are supported.'}],
      'groups':[{'id':'g','type':'multi','questions':[{'number':1,'text':''},{'number':2,'text':''}], 'options':[{'value':'A','label':'Alpha'},{'value':'B','label':'Beta'},{'value':'C','label':'Gamma'}]}]}]}
    k={'answers':{'1':['A'],'2':['C']},'multi':[{'numbers':[1,2],'answers':['A','C']}]}
    notes={'version':'1','status':'verified','questions':[{'n':n,'refs':[[1]],'why':'Alpha và gamma được xác nhận.'} for n in (1,2)]}
    pack=compile_pack(t,k,notes)
    assert 'không diễn đạt' not in pack['entries']['1']['optionExplanations']['C']
    answers={'1':'c','2':'A'}
    a={'testSnapshot':t,'keySnapshot':k,'answers':answers,'result':grade(t,k,answers,[1,2])}
    assert a['result']['score']==2
    assert review_payload(a,pack)['entries']['1']['multiFeedback']['missing']==[]
    a['answers']={'1':'A','2':'a'};a['result']=grade(t,k,a['answers'],[1,2])
    entry=review_payload(a,pack)['entries']['2']
    assert a['result']['score']==1 and entry['multiFeedback']['duplicate']
    assert entry['multiFeedback']['missing']==['C'] and entry['multiFeedback']['correct']==['A']
    assert 'lặp' in entry['answerFeedback']


def test_corrupt_pack_never_blocks_grading_or_leaks_as_static(review_setup):
    client,library=review_setup
    (library/'explanations/cam13-test4.json').write_text('[]',encoding='utf-8')
    a=make_graded(client)
    assert a['status']=='graded'
    assert client.get('/api/attempts/'+a['id']+'/review').json()['available'] is False
    assert 'optionExplanations' not in client.get('/library/explanations/cam13-test4.json').text


def test_all_reading_explanations_rebuild_and_report_source_conflict():
    from scripts.audit_reading_explanations import audit
    report=audit(ROOT)
    assert (report['total'],report['verified'],report['sourceConflict'],report['missing'],report['invalid']) == (1440,1279,1,160,0)
    assert len(report['tests'])==36
    for path in sorted((ROOT/'library/preparation/reading-explanations').glob('*.json')):
        t=json.loads((ROOT/'library/tests'/path.name).read_text(encoding='utf-8'))
        k=json.loads((ROOT/'library/keys'/path.name).read_text(encoding='utf-8'))
        rebuilt=compile_pack(t,k,json.loads(path.read_text(encoding='utf-8')))
        assert rebuilt==json.loads((ROOT/'library/explanations'/path.name).read_text(encoding='utf-8'))
    t=json.loads((ROOT/'library/tests/cam20-test2.json').read_text(encoding='utf-8'))
    k=json.loads((ROOT/'library/keys/cam20-test2.json').read_text(encoding='utf-8'))
    pack=json.loads((ROOT/'library/explanations/cam20-test2.json').read_text(encoding='utf-8'))
    a={'testSnapshot':t,'keySnapshot':k,'answers':{'30':'NO'},'result':grade(t,k,{'30':'NO'},[30])}
    entry=review_payload(a,pack)['entries']['30']
    assert k['answers']['30']==['NOT GIVEN'] and a['result']['score']==0
    assert entry['sourceWarning'] and 'không dùng kết quả' in entry['answerFeedback']
    assert 'Thiếu thông tin không phải' not in entry['optionExplanations']['NO']


def test_reading_review_offline_practice_scope_and_reopen(review_setup,monkeypatch):
    import socket
    client,_=review_setup
    original=socket.socket.connect
    def local_only(sock,address):
        if isinstance(address,tuple) and address[0] not in ('127.0.0.1','localhost','::1'):
            raise AssertionError('External network attempted during offline review')
        return original(sock,address)
    monkeypatch.setattr(socket.socket,'connect',local_only)
    a=client.post('/api/attempts',json={'testId':'cam13-test4','mode':'practice','passage':3,'minutes':0}).json()
    url='/api/attempts/'+a['id']
    saved=client.patch(url,json={'revision':a['revision'],'answers':{'31':'B'},'flags':[31],
                                'annotations':[{'id':'note','kind':'note','anchor':'p3-p5','start':0,'end':3,'text':'The','note':'Keep'}],'currentPassage':3}).json()
    assert client.post(url+'/submit').json()['result'] is None
    assert client.get(url+'/review').status_code==409
    graded=client.post(url+'/grade').json()
    review=client.get(url+'/review').json()
    assert set(review['entries'])=={str(n) for n in a['numbers']}
    assert review['entries']['31']['evidence']
    # A fresh client/server lifespan reopens the same disk state without rewriting it.
    with TestClient(server.app) as reopened:
        again=reopened.get(url).json()
        assert again['result']==graded['result'] and again['flags']==saved['flags']
        assert again['annotations']==saved['annotations'] and again['answers']==saved['answers']
        assert reopened.get(url+'/review').json()==review
