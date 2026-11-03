import importlib.util
import hashlib
import json
import shutil
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location('check_library',ROOT/'scripts/check_library.py')
checker=importlib.util.module_from_spec(spec);spec.loader.exec_module(checker)

def test_runtime_library_needs_no_source_pdf_or_preparation_cache():
    assert checker.missing_resources()==[]

def test_missing_audio_is_reported_without_touching_original_library(tmp_path):
    # Only metadata is needed to check that absent resources are named correctly.
    (tmp_path/'library/listening/tests').mkdir(parents=True)
    sample=ROOT/'library/listening/tests/cam20-listening-test1.json'
    shutil.copyfile(sample,tmp_path/'library/listening/tests'/sample.name)
    missing=checker.missing_resources(tmp_path)
    assert any('audio' in p and (p.endswith('.mp3') or p.endswith('.m4a')) for p in missing)
    assert any('cam13-test1.json' in p for p in missing)


def test_explanation_assets_survive_windows_line_endings_and_missing_files_are_reported(tmp_path):
    folder=tmp_path/'library/explanations';folder.mkdir(parents=True)
    payload=b'{\n  "version": "1"\n}\n'
    name='cam13-test4.json';(folder/name).write_bytes(payload.replace(b'\n',b'\r\n'))
    manifest={'schemaVersion':1,'files':[{'name':name,'sha256':hashlib.sha256(payload).hexdigest()},{'name':'cam13-test1.json','sha256':'missing'}]}
    (folder/'index.json').write_text(json.dumps(manifest),encoding='utf-8')
    missing=checker.missing_resources(tmp_path)
    assert str(Path('library/explanations')/name) not in missing
    assert str(Path('library/explanations/cam13-test1.json')) in missing
