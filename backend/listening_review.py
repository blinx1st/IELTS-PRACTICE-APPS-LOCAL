"""Study material keyed to the transcript and the questions in an attempt."""
import hashlib
import json
from pathlib import Path

from backend.presentation import present
from backend.scoring import question_map


def fingerprint(value):
    data = json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(',', ':'))
    return hashlib.sha256(data.encode('utf-8')).hexdigest()


def question_fingerprint(test, key):
    return fingerprint([
        [part['groups'] for part in test.get('parts', test.get('passages', []))],
        key['answers'], key.get('multi', []),
    ])


def transcript_review(attempt, library):
    source = attempt['transcriptSnapshot']
    test_id = attempt.get('testId', '')
    if not isinstance(test_id, str) or Path(test_id).name != test_id:
        return {**source, 'studyIssue': 'unavailable'}
    try:
        path = library / 'listening' / 'review' / f'{test_id}.json'
        pack = json.loads(path.read_text(encoding='utf-8'))
        snapshot_hash = fingerprint(source['parts'])
        if pack['version'] != 1:
            return {**source, 'studyIssue': 'unavailable'}
        if pack['source'] != snapshot_hash:
            if snapshot_hash not in pack.get('legacySources', []):
                return {**source, 'studyIssue': 'transcript-version'}
            corrected = json.loads((library / 'listening' / 'transcripts' / path.name).read_text(encoding='utf-8'))
            if pack['source'] != fingerprint(corrected['parts']):
                return {**source, 'studyIssue': 'unavailable'}
            source = corrected
        test, key = attempt['testSnapshot'], attempt['keySnapshot']
        # Only promote layout versions already approved by the presentation registry.
        same_questions = (pack['questions'] == question_fingerprint(test, key)
                          or pack['questions'] == question_fingerprint(present(test, library), key))
        scored = {str(row['number']) for row in attempt['result']['rows']}
        allowed_parts = {str(part['number']) for part, _, q in question_map(test).values()
                         if str(q['number']) in scored}
        parts = {number: value for number, value in pack['parts'].items() if number in allowed_parts}
        entries = {number: value for number, value in pack['entries'].items() if number in scored} if same_questions else {}
        review = {**source, 'study': {'parts': parts, 'entries': entries}}
        if not same_questions:
            review['studyIssue'] = 'question-version'
        return review
    except (OSError, ValueError, KeyError, AttributeError, TypeError):
        return {**source, 'studyIssue': 'unavailable'}
