"""Reading layout and corrections checked against the supplied Cambridge 21 scan."""
import re

VERSION = '2026-12-22.1'

# First PDF page -> (top of title, number of body paragraphs, subtitle, footnotes).
# The scan is rotated 90 degrees. Text block x is vertical distance on the page.
PAGES = {
    17: (310, 10, True, 3), 21: (268, 9, False, 0), 26: (262, 8, False, 0),
    39: (318, 10, False, 0), 43: (270, 7, True, 1), 47: (263, 13, False, 0),
    61: (324, 9, False, 0), 65: (273, 10, False, 0), 69: (270, 9, False, 0),
    82: (317, 11, False, 0), 86: (268, 10, False, 1), 90: (267, 8, True, 2),
}

CORRECTIONS = {
    '·while': 'While', 'Jean- Baptiste': 'Jean-Baptiste',
    'lmow': 'know', 'contemporaiy': 'contemporary', 'Cezanne': 'Cézanne',
    'Provenc;al': 'Provençal', 'Franc;ois': 'François', 'I-hour': '1-hour',
    'Tai Dotan': 'Tal Dotan', 'Eric pfeifer': 'Eric Pfeifer', 'UlbeBosma': 'Ulbe Bosma',
    '11 th': '11th', 'Pasteure//a': 'Pasteurella', 'Dares Salaam': 'Dar es Salaam',
    'II and Ill': 'II and III', 'artwork- on': 'artwork – on',
    'lnternational': 'International', 'lanthi Tsimpli': 'Ianthi Tsimpli',
    'Belferby': 'Bellerby', 'Coronel Ii': 'Coronelli', 'Mall us': 'Mallus',
    'ofthe world': 'of the world', ' - ': ' – ',
}


def correct(text):
    for original, replacement in CORRECTIONS.items():
        text = text.replace(original, replacement)
    return re.sub(r'\bAl\b', 'AI', text)


def page_blocks(page, top):
    """Join wrapped lines, retaining print order, including the two-column article."""
    blocks, notes = [], []
    bottom = None
    for x, _, end, _, raw, *_ in page.get_text('blocks'):
        line = ' '.join(raw.split())
        if x < top or (x > 800 and line.isdigit()):
            continue
        if line.startswith(('*', '•')):
            notes.extend(re.split(r' (?=\*+ )', line.replace('•', '*')))
            continue
        # On p. 47 the fourth paragraph runs across columns. On p. 48 a
        # separate paragraph starts at the top of the right column.
        if bottom is None or x - bottom > 5 or (x < bottom - 30 and page.number + 1 == 48):
            blocks.append(line)
        else:
            compound = blocks[-1].endswith('-') and not blocks[-1].endswith(' -')
            blocks[-1] += ('' if compound else ' ') + line
        bottom = end
    return blocks, notes


def passage(doc, first, number):
    top, expected, subtitle, expected_notes = PAGES[first]
    left, notes = page_blocks(doc[first - 1], top)
    right, more_notes = page_blocks(doc[first], 190)
    title = correct(left.pop(0))
    if first in (43, 47, 69):  # paragraph continues over the page turn
        left[-1] += ' ' + right.pop(0)
    body = left + right
    notes.extend(more_notes)
    if len(body) != expected + subtitle or len(notes) != expected_notes:
        raise ValueError(f'Check the Cambridge 21 page breaks on PDF pages {first}–{first+1}')
    result = []
    for i, text in enumerate(body + notes):
        par = {'id': f'p{number}-para{i+1}', 'text': correct(text)}
        if subtitle and i == 0:
            par['kind'] = 'subtitle'
        elif i >= len(body):
            par['kind'] = 'footnote'
        elif first in (21, 43) and re.match(r'^[A-G] ', text):
            par['label'], par['text'] = par['text'].split(' ', 1)
        result.append(par)
    labels = ''.join(p.get('label', '') for p in result)
    if first in (21, 43) and labels != 'ABCDEFG':
        raise ValueError(f'Check Cambridge 21 section labels on PDF page {first}')
    return title, result


# Paragraph and list starts lost from the question pages' embedded text.
SECTIONS = ('Family and early life', 'The sisters as art collectors',
            'Impact of First World War', 'Opinions about the sisters as art collectors',
            'Adaptations', 'Reasons for population decline', 'Features', 'Problems',
            'Benefits for the women in the village', 'Drawbacks of changing')
SUBITEMS = ('keep {1}', 'lower the temperature', 'warm the air entering',
            'reduction in the size', 'loss of access to')
BREAKS = ('Feinstein and his colleagues', 'In another experiment', 'Sugar production has',
          'To support the interests', 'Most public sector', 'The medical profession',
          'A team of researchers', 'He soon learnt', 'Leave the mixture', 'Capture the gas',
          'Then use the gas')


def format_flow(group, rich):
    layout = group['layout']
    if len(layout['blocks']) > 1:
        return
    text = ''.join(x if isinstance(x, str) else '{%s}' % x['number']
                   for x in layout['blocks'][0]['content'])
    directions, body = text.split('answer sheet.', 1)
    if group['type'] == 'completion':
        group['instructions'] += '\n' + directions.strip() + ' answer sheet.'
    title, body = body.strip().split('\n', 1)
    body = correct(' '.join(body.split()))
    body = re.sub(r'\}(?=\w)', '} ', body)
    summary = 'summary' in group['instructions']
    if summary:
        # The dotted answer lines also swallowed sentence-final periods.
        body = re.sub(r'\} (?=[A-Z])|\}$', '}. ', body)
    for start in (*SECTIONS, *SUBITEMS, *BREAKS, '•'):
        body = body.replace(start, '\n' + start)
    blocks = [{'tag': 'h3', 'role': 'title', 'content': [correct(title.strip())]}]
    for line in body.splitlines():
        line = line.strip()
        if not line:
            continue
        block = {'tag': 'p', 'content': rich(line.removeprefix('•').strip())}
        if line.startswith(SECTIONS):
            block['role'] = 'section'
        elif line.startswith(SUBITEMS):
            block.update(marker='dash', depth=1)
        elif line.startswith('•'):
            block['marker'] = 'bullet'
        blocks.append(block)
    layout.update(blocks=blocks, variant='summary' if summary else 'notes',
                  frame='box' if title.strip() == 'Gwendoline and Margaret Davies' else 'none')
    if group['type'] == 'matching':
        layout['optionsPosition'] = 'after'
        for q in group['questions']:
            q['text'] = ''


def review_group(group, rich):
    for q in group['questions']:
        q['text'] = correct(q['text']).split(' A Homo sapiens emerged')[0]
        for option in q.get('options', []):
            option['label'] = correct(option['label'])
    for option in group.get('options', []):
        option['label'] = correct(option['label'])
    if group['id'] == 'cam21-t1-p2-q22-26' and 'NB' not in group['instructions']:
        group['instructions'] += '\nNB  You may use any letter more than once.'
    if group['type'] == 'multi':
        group['body'] = ' '.join(group['body'].split('answer sheet.')[-1].split())
    if group['type'] in ('tfng', 'ynng'):
        intro, tail = group['instructions'].split('sheet, write', 1)
        labels = ['TRUE', 'FALSE', 'NOT GIVEN'] if group['type'] == 'tfng' else ['YES', 'NO', 'NOT GIVEN']
        meanings = re.split(r'(?=\bif )', ' '.join(re.sub(r'TRUE|FALSE|YES|NOT GIVEN|NO', '', tail).split()))[1:]
        group['instructions'] = intro + 'sheet, write\n' + '\n'.join(
            label + '  ' + meaning.strip() for label, meaning in zip(labels, meanings, strict=True))
    if group.get('layout', {}).get('kind') == 'flow':
        format_flow(group, rich)
    if group['id'] == 'cam21-t2-p3-q40-40':
        group['heading'] = 'Question 40'
    if group['id'] == 'cam21-t2-p1-q1-5':
        # Leave room for the question number and flag in the narrow first column.
        group['layout'].update(minWidthCh=67, answerWidths={'1': 7, '5': 9})
        group['instructions'] = group['instructions'].split('for each answer.')[0] + (
            'for each answer.\nWrite your answers in boxes 1-5 on your answer sheet.')
    group['instructions'] = group['instructions'].replace('following \ninformation', 'following information')
