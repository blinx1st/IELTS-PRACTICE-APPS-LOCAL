"""Read-only presentation upgrades for immutable historical content snapshots."""
import copy
import hashlib
import json


def signature(group):
    base = {k: v for k, v in group.items() if k != 'layout'}
    return hashlib.sha256(json.dumps(base, ensure_ascii=False, sort_keys=True, separators=(',', ':')).encode('utf-8')).hexdigest()


def layout_signature(layout):
    return hashlib.sha256(json.dumps(layout, ensure_ascii=False, sort_keys=True, separators=(',', ':')).encode('utf-8')).hexdigest()


def reviewed_reading(test, library, revisions, annotations):
    """Only overlay an explicitly reviewed pair of editions, never a later edit."""
    ident = test.get('id')
    revision = revisions.get(ident)
    if not revision or layout_signature(test) != revision['previousSha256']:
        return test
    path = library / 'tests' / f'{ident}.json'
    if not path.is_file():
        return test
    reviewed = json.loads(path.read_text(encoding='utf-8'))
    if layout_signature(reviewed) != revision['reviewedSha256']:
        return test

    # Annotations refer to character positions in the original snapshot. Give
    # the new blocks their own anchors so adding a note can't revert the layout.
    anchors = {a['anchor'] for a in annotations if isinstance(a.get('anchor'), str)}
    for old, new in zip(test['passages'], reviewed['passages'], strict=True):
        if any(p['id'] in anchors for p in old['paragraphs']):
            new['title'], new['paragraphs'] = old['title'], old['paragraphs']
        else:
            for paragraph in new['paragraphs']:
                paragraph['id'] += '-print'
        for index, group in enumerate(new['groups']):
            original = old['groups'][index]
            if original == group:
                continue
            prefix = original['id'] + '-'
            if any(a.startswith(prefix) for a in anchors):
                new['groups'][index] = original
            else:
                group['id'] = 'print-' + group['id']
                # Let the renderer derive anchors from the revised group id.
                layout = group.get('layout', {})
                for block in layout.get('blocks', []):
                    block.pop('anchors', None)
                for row in layout.get('rows', []):
                    for cell in row.get('cells', []):
                        for block in cell.get('blocks', []):
                            block['anchors'] = ['print-' + a if a else '' for a in block['anchors']]
    return {**test, 'passages': reviewed['passages']}


def present(test, library, annotations=(), *, key_snapshot=None):
    if test.get('id', '').startswith('vol'):
        # Never replace the database snapshot. Only a known pair of complete
        # editions may share the text view, including the same source and audio.
        editions = library / 'vol' / 'editions.json'
        if test.get('version') == '1' and editions.is_file():
            pair = json.loads(editions.read_text(encoding='utf8')).get(test['id'])
            if pair and layout_signature(test) == pair[0]:
                # Some imports also fixed mismatched answer sheets. Do not
                # display different questions against the old grading key.
                if key_snapshot is not None:
                    key_file = library / 'vol' / 'keys' / (test['id'] + '.json')
                    if not key_file.is_file() or json.loads(key_file.read_text(encoding='utf8')) != key_snapshot:
                        return copy.deepcopy(test)
                file = library / 'vol' / 'tests' / (test['id'] + '.json')
                if file.is_file():
                    printed = json.loads(file.read_text(encoding='utf8'))
                    if layout_signature(printed) == pair[1]:
                        return printed
        return copy.deepcopy(test)
    registry = library / 'presentation.json'
    if not registry.is_file():
        return copy.deepcopy(test)
    data = json.loads(registry.read_text(encoding='utf-8'))
    layouts = data.get('groups', {})
    result = copy.deepcopy(reviewed_reading(test, library, data.get('readingRevisions', {}), annotations))
    for p in result.get('parts', result.get('passages', [])):
        for g in p['groups']:
            entry = layouts.get(g['id'])
            known_layout = not g.get('layout') or (entry and layout_signature(g['layout']) in entry.get('previousLayoutSha256', []))
            if entry and known_layout and signature(g) == entry['baseSha256']:
                g['layout'] = entry['layout']
    return result


def part_counts(test):
    refs = {}
    def collect(value):
        if isinstance(value, dict):
            if 'number' in value and 'part' in value:
                n = str(value['number'])
                refs[n] = max(refs.get(n, 0), value['part'] + 1)
            for v in value.values(): collect(v)
        elif isinstance(value, list):
            for v in value: collect(v)
    for p in test.get('parts', test.get('passages', [])):
        for g in p['groups']:
            layout = g.get('layout', {})
            collect(layout)
            if layout.get('kind') != 'table':
                continue
            for row in layout['rows']:
                for cell in row['cells']:
                    for item in cell['content']:
                        if isinstance(item, dict):
                            n = str(item['number'])
                            refs[n] = max(refs.get(n, 0), item.get('part', 0) + 1)
    return {n: count for n, count in refs.items() if count > 1}
