"""Offline, editorial Reading explanations, pinned independently of exam history."""
import copy
import hashlib
import json

from backend.scoring import normalize, question_map, within_limit


def content_fingerprint(test, key):
    units = []
    for p in test.get('passages', []):
        groups = [{k: v for k, v in g.items() if k not in ('layout', 'sourceImages', 'renderMode')}
                  for g in p['groups']]
        units.append({'id': p['id'], 'number': p['number'], 'title': p['title'],
                      'paragraphs': [{'id': x['id'], 'text': x['text'], 'label': x.get('label')}
                                     for x in p['paragraphs']], 'groups': groups})
    value = [test['id'], units, {k: key.get(k, {} if k != 'multi' else [])
                               for k in ('answers', 'multi', 'limitExceptions')}]
    return hashlib.sha256(json.dumps(value, ensure_ascii=False, sort_keys=True,
                                     separators=(',', ':')).encode('utf-8')).hexdigest()


def utf16_slice(text, start, end):
    return text.encode('utf-16-le')[start * 2:end * 2].decode('utf-16-le')


def validate_pack(pack, test, key):
    if not isinstance(pack, dict): raise ValueError('Invalid explanation pack.')
    if (pack.get('schemaVersion') != 1 or pack.get('testId') != test['id'] or
            pack.get('sourceFingerprint') != content_fingerprint(test, key) or
            not isinstance(pack.get('version'), str) or
            pack.get('verification', {}).get('status') != 'verified'):
        raise ValueError('Explanation version/content has not been verified.')
    lookup = question_map(test)
    if set(pack.get('entries', {})) != set(lookup):
        raise ValueError('An explanation is required for every question.')
    paragraphs = {(p['id'], par['id']): par['text'] for p in test['passages'] for par in p['paragraphs']}
    for number, item in pack['entries'].items():
        p, g, q = lookup[number]
        if item.get('groupId') != g['id'] or item.get('number') != int(number) or not item.get('explanation', '').strip():
            raise ValueError('Invalid explanation/question reference: ' + number)
        options = q.get('options') or g.get('options', [])
        if any(not item.get('optionExplanations', {}).get(o['value'], '').strip() for o in options):
            raise ValueError('Missing option analysis: ' + number)
        accepted = {normalize(v) for v in key['answers'][number]}
        is_ng = 'not given' in accepted
        if not is_ng and not item.get('evidence'):
            raise ValueError('Missing supporting evidence: ' + number)
        if is_ng and not item.get('missingInformation', '').strip():
            raise ValueError('NOT GIVEN requires an explicit missing fact: ' + number)
        for e in item.get('evidence', []):
            text = paragraphs.get((e.get('passageId'), e.get('paragraphId')))
            start, end = e.get('start'), e.get('end')
            if (text is None or e['passageId'] != p['id'] or
                    type(start) is not int or type(end) is not int or not 0 <= start < end or
                    end > len(text.encode('utf-16-le')) // 2 or
                    utf16_slice(text, start, end) != e.get('quote') or
                    e.get('kind') not in ('support', 'context') or (is_ng and e['kind'] != 'context')):
                raise ValueError('Invalid evidence range: ' + number)
    return pack


def pin_review(db, attempt, library):
    """Never update the original attempt, its timestamps, score or revision."""
    if attempt.get('skill', 'reading') != 'reading' or attempt['status'] != 'graded':
        return None
    row = db.execute('SELECT payload FROM attempt_reviews WHERE attempt_id=?', (attempt['id'],)).fetchone()
    if row:
        try:
            return validate_pack(json.loads(row[0]), attempt['testSnapshot'], attempt['keySnapshot'])
        except (ValueError, KeyError, TypeError, UnicodeError, AttributeError):
            return None
    path = library / 'explanations' / (attempt['testId'] + '.json')
    try:
        pack = validate_pack(json.loads(path.read_text(encoding='utf-8')), attempt['testSnapshot'], attempt['keySnapshot'])
    except (OSError, ValueError, KeyError, TypeError, UnicodeError, AttributeError):
        return None
    db.execute('INSERT INTO attempt_reviews(attempt_id,payload) VALUES(?,?)',
               (attempt['id'], json.dumps(pack, ensure_ascii=False)))
    return pack


def has_review(test, key, library):
    if test.get('skill', 'reading') != 'reading': return False
    try:
        validate_pack(json.loads((library/'explanations'/(test['id']+'.json')).read_text(encoding='utf-8')),test,key)
        return True
    except (OSError,ValueError,KeyError,TypeError,UnicodeError,AttributeError):return False


def review_payload(attempt, pack):
    if pack is None:
        return {'available': False, 'message': 'Chưa có lời giải phù hợp với phiên bản đề của lượt làm này.', 'entries': {}}
    lookup = question_map(attempt['testSnapshot'])
    entries = {}
    for row in attempt['result']['rows']:
        n = str(row['number'])
        entry = copy.deepcopy(pack['entries'][n])
        _, g, _ = lookup[n]
        answer = row['answer']
        if row['status'] == 'blank':
            reason = 'Bạn chưa điền đáp án cho câu này.'
        elif row['status'] == 'correct':
            reason = 'Đáp án của bạn được chấp nhận theo khóa chấm của lượt làm này.'
        elif not row.get('groupNumbers') and not within_limit(answer, g) and normalize(answer) not in {
                normalize(x) for x in attempt['keySnapshot'].get('limitExceptions', {}).get(n, [])}:
            reason = f'Câu trả lời vượt giới hạn {g["wordLimit"]} từ' + (' và một số' if g.get('allowNumber') else '') + ' của nhóm câu hỏi.'
        elif normalize(answer) in {normalize(v) for v in entry.get('optionExplanations', {})}:
            reason = next(v for k,v in entry['optionExplanations'].items() if normalize(k)==normalize(answer))
        else:
            reason = 'Câu trả lời của bạn không khớp đáp án được chấp nhận. Đối chiếu ý nghĩa và cách diễn đạt với dẫn chứng bên dưới.'
        entry['answerFeedback'] = reason
        if entry.get('sourceWarning'):
            entry['answerFeedback'] = ('Kết quả vẫn theo khóa chấm đã lưu. Do nguồn có xung đột, '
                                       'không dùng kết quả câu này để kết luận cách hiểu của bạn sai. ' + entry['sourceWarning'])
        if row.get('groupNumbers'):
            numbers = row['groupNumbers']
            values = [attempt['answers'].get(str(i), '') for i in numbers]
            expected = row['accepted']
            correct=[]
            for v in values:
                if normalize(v) in {normalize(x) for x in expected} and normalize(v) not in {normalize(x) for x in correct}:correct.append(v)
            entry['multiFeedback'] = {'numbers': numbers, 'selected': values, 'correct': correct,
                                      'missing': [v for v in expected if normalize(v) not in {normalize(x) for x in values}],
                                      'incorrect': [v for v in values if normalize(v) and normalize(v) not in {normalize(x) for x in expected}],
                                      'duplicate': len([v for v in values if normalize(v)]) != len({normalize(v) for v in values if normalize(v)})}
            if entry['multiFeedback']['duplicate'] and row['status'] == 'incorrect':
                entry['answerFeedback'] = 'Một lựa chọn bị lặp trong nhóm; mỗi đáp án đúng chỉ được tính điểm một lần.'
        entries[n] = entry
    return {'available': True, 'version': pack['version'], 'verification': pack['verification'], 'entries': entries}
