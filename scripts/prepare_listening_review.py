"""Build Vietnamese study packs on this machine from the local transcripts.

Requires CTranslate2, SentencePiece and a local VinAI En–Vi CTranslate2 model.
The generated packs are sufficient at runtime. No learner data is used.
"""
import argparse
import json
from pathlib import Path
import re
import sys
import unicodedata

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from backend.listening_review import fingerprint, question_fingerprint
from backend.scoring import question_map

LIBRARY = ROOT / 'library/listening'
PREPARATION = ROOT / 'library/preparation/listening'
SPEAKER = r'[A-Z][A-Z .-]{1,20}:'
STOP = set('about above also another because been being both could does doing from have here into like made make many more most much must need only other over same should some such than that their them then there these they thing this those time very want were what when where which while will with would your first second last'.split())


def load(path):
    return json.loads(path.read_text(encoding='utf-8'))


def segments(source):
    # OCR often puts page numbers, speaker names and answer markers on their own lines.
    source = re.sub(r'(?m)^\s*(?:[QO]?\d{1,3}(?:[/&]\d{1,2})?|Audioscripts|Test\s+\d)\s*$', '', source, flags=re.I)
    source = re.sub(rf'(?m)^(?:\s*{SPEAKER}\s*\n){{2,}}', '\n', source)
    chunks = []
    for chunk in re.split(rf'(?m)\n\s*\n|\n(?=\s*{SPEAKER})', source):
        chunk = ' '.join(chunk.split())
        if not chunk:
            continue
        if chunks and not re.search(r'[.!?][”"’\']?$', chunks[-1]) and chunk[0].islower():
            chunks[-1] += ' ' + chunk
        else:
            chunks.append(chunk)
    output = []
    for chunk in chunks:
        for sentence in re.split(r'(?<=[.!?])\s+(?=[A-Z“‘])', chunk):
            if re.search(r'[a-zA-Z]{2}', sentence) and not re.fullmatch(SPEAKER, sentence):
                words = sentence.split()
                output.extend(' '.join(words[i:i+85]) for i in range(0, len(words), 85))
    return output


def normalized(value):
    return ''.join(c for c in unicodedata.normalize('NFKD', value.casefold()) if not unicodedata.combining(c))


def terms(value):
    return {word for word in re.findall(r'[a-z]{4,}', normalized(value)) if word not in STOP}


def matched_phrases(keywords, lines, label):
    indexes = []
    for phrase in keywords:
        matches = [i for i, line in enumerate(lines) if normalized(phrase) in normalized(line)]
        if not matches:
            raise ValueError(f'{label}: missing keyword {phrase!r}')
        indexes.append(matches[0])
    return sorted(set(indexes))


def note_entries(test, key, parts, editorial, reference=None):
    entries = {}
    for number, (part, group, question) in question_map(test).items():
        answers = key['answers'][number]
        options = {option['value']: option['label'] for option in (question.get('options') or group.get('options', []))}
        correct = next((m['answers'] for m in key.get('multi', []) if int(number) in m['numbers']), answers)
        meanings = [options.get(answer) or answer for answer in correct]
        entry = {'meaningSource': meanings}
        lines = parts[str(part['number'])]
        if number in editorial:
            authored = editorial[number]
            label = f'{test["id"]} Q{number}'
            entry.update(note=authored['note'], evidence=matched_phrases(authored['keywords'], lines, label),
                         keywords=authored['keywords'], kind='explained')
            if authored.get('reference'):
                entry['reference'] = authored['reference']
            if authored.get('glossary'):
                entry['glossary'] = [{'en': phrase, 'vi': meaning} for phrase, meaning in authored['glossary'].items()]
        elif reference and number in reference['anchors']:
            anchor = reference['anchors'][number]
            if sorted(anchor['answers']) != sorted(correct):
                raise ValueError(f'{test["id"]} Q{number}: reference answer changed')
            evidence = []
            keywords = []
            for cue in anchor['cues']:
                if cue['line'] not in lines or cue['phrase'] not in cue['line']:
                    raise ValueError(f'{test["id"]} Q{number}: reference text changed')
                evidence.append(lines.index(cue['line']))
                keywords.append(cue['phrase'])
            entry.update(kind='referenced', evidence=sorted(set(evidence)), keywords=list(dict.fromkeys(keywords)),
                         reference=f'{reference["source"]}#why-{number}', questionType=group['type'])
        elif not options and group['type'] in ('completion', 'short'):
            matches = []
            for i, line in enumerate(lines):
                found = [answer for answer in correct if re.search(r'(?<!\w)' + re.escape(normalized(answer)) + r'(?!\w)', normalized(line))]
                if found:
                    matches.append((i, found))
            if 0 < len(matches) <= 3:
                entry.update(evidence=[i for i, _ in matches], keywords=list(dict.fromkeys(w for _, words in matches for w in words)), kind='exact')
                entry['note'] = f'Chỗ trống nhận đáp án {", ".join(correct)}. Đoạn đánh dấu chứa cách nói trùng với đáp án. Nghe từ đứng trước và sau để xác nhận chi tiết mà đề hỏi.'
        elif options:
            words = set().union(*(terms(options.get(answer, '')) for answer in correct))
            matches = [(len(words & terms(line)), i, words & terms(line)) for i, line in enumerate(lines)]
            matches.sort(key=lambda m: (-m[0], m[1]))
            if matches and matches[0][0] >= 2:
                score, _, keywords = matches[0]
                if sum(m[0] == score for m in matches) <= 2:
                    entry.update(evidence=[i for n, i, _ in matches if n == score], keywords=sorted(keywords), kind='suggested')
        entries[number] = entry
    return entries


def comparison_note(entry):
    cues = [meaning['vi'] for meaning in entry.get('glossary', []) if meaning['vi']]
    choices = [meaning['vi'] or meaning['en'] for meaning in entry['meanings']]
    clue = ' / '.join(cues)
    answer = ' / '.join(choices)
    if not clue:
        clue = 'đoạn lời thoại được đánh dấu'
    if entry['questionType'] in ('completion', 'short'):
        written = ' / '.join(meaning['en'] for meaning in entry['meanings'])
        return f'Trong đoạn này, cụm cần nghe là “{clue}”. Đối chiếu chi tiết đó với chỗ trống để điền {written}.'
    if all(re.fullmatch('[A-Z]', meaning['en']) for meaning in entry['meanings']):
        return f'Dựa vào thông tin “{clue}”, đối chiếu với sơ đồ hoặc danh sách để chọn vị trí {answer}.'
    return f'Lời thoại mô tả “{clue}”. So với các lựa chọn, chi tiết này tương ứng với ý “{answer}”.'


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('model', type=Path)
    parser.add_argument('tests', nargs='*')
    parser.add_argument('--device', choices=['cpu', 'cuda'], default='cpu')
    args = parser.parse_args()
    import ctranslate2
    import sentencepiece
    compute = 'int8_float16' if args.device == 'cuda' else 'int8'
    translator = ctranslate2.Translator(str(args.model), device=args.device, compute_type=compute, intra_threads=8)
    sp = sentencepiece.SentencePieceProcessor(model_file=str(args.model / 'sentencepiece.bpe.model'))
    cache = {}

    def translate(texts):
        pending = list(dict.fromkeys(t for t in texts if t and t not in cache))
        if pending:
            sentences = [text if text[-1] in '.?!' else text + '.' for text in pending]
            tokens = [sp.encode(text, out_type=str) + ['</s>', 'en_XX'] for text in sentences]
            results = translator.translate_batch(
                tokens, target_prefix=[['vi_VN']] * len(tokens), beam_size=2,
                max_batch_size=40, max_input_length=256, max_decoding_length=180, no_repeat_ngram_size=4,
            )
            for text, result in zip(pending, results):
                output = sp.decode([token for token in result.hypotheses[0] if token not in {'vi_VN', '<s>', '</s>'}]).strip()
                if not re.search(r'\w', output) or len(output) > max(35, 3 * len(text)):
                    output = ''
                cache[text] = output
        return [cache.get(t, '') for t in texts]

    folder = LIBRARY / 'review'
    folder.mkdir(exist_ok=True)
    for path in sorted((LIBRARY / 'transcripts').glob('*.json')):
        if args.tests and path.stem not in args.tests:
            continue
        destination = folder / path.name
        if destination.exists():
            previous = load(destination)
            for lines in previous['parts'].values():
                cache.update((segment['en'], segment['vi']) for segment in lines if segment['vi'])
            for entry in previous['entries'].values():
                cache.update((row['en'], row['vi']) for row in entry['meanings'] if row['vi'])
        script = load(path)
        transcript = script['parts']
        test = load(LIBRARY / 'tests' / path.name)
        key = load(LIBRARY / 'keys' / path.name)
        source_notes = PREPARATION / 'review-notes' / path.name
        reference = PREPARATION / 'review-references' / path.name
        parts = {number: segments(value) for number, value in transcript.items()}
        editorial = load(source_notes) if source_notes.exists() else {}
        translated = {en: vi for entry in editorial.values() for en, vi in entry.get('translations', {}).items()}
        if translated.keys() - {line for lines in parts.values() for line in lines}:
            raise ValueError(f'{test["id"]}: a reviewed translation no longer matches the transcript')
        entries = note_entries(test, key, parts, editorial,
                               load(reference) if reference.exists() else None)
        pack = {
            'version': 1, 'source': fingerprint(transcript), 'questions': question_fingerprint(test, key),
            'parts': {n: [{'en': en, 'vi': translated.get(en, vi)} for en, vi in zip(lines, translate(lines))]
                      for n, lines in parts.items()},
            'entries': entries,
        }
        if script.get('legacySources'):
            pack['legacySources'] = script['legacySources']
        add_glossary = [entry for entry in entries.values()
                        if entry.get('kind') in ('explained', 'referenced') and not entry.get('glossary')]
        translate([word for entry in add_glossary for word in entry['keywords']])
        for entry in add_glossary:
            entry['glossary'] = [{'en': en, 'vi': vi.rstrip('.')} for en, vi in zip(entry['keywords'], translate(entry['keywords'])) if vi]
        for entry in entries.values():
            original = list(dict.fromkeys(entry.pop('meaningSource')))
            glossary = {word['en'].casefold(): word['vi'] for word in entry.get('glossary', [])}
            entry['meanings'] = [{'en': en, 'vi': glossary.get(en.casefold(), vi.rstrip('.'))} for en, vi in zip(original, translate(original))]
            if entry.get('kind') == 'referenced':
                entry['note'] = comparison_note(entry)
                del entry['questionType']
        partial = destination.with_suffix('.tmp')
        partial.write_text(json.dumps(pack, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
        partial.replace(destination)
        print(path.stem, sum(map(len, parts.values())), 'segments', flush=True)


if __name__ == '__main__':
    main()
