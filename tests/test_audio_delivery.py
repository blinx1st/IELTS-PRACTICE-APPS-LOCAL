import json
from collections import Counter
from pathlib import Path

from fastapi.testclient import TestClient
from mutagen import File

import backend.app as server
from backend.media import audio_media_type

ROOT=Path(__file__).resolve().parents[1]


def test_every_local_recording_is_served_with_its_actual_container_and_range(monkeypatch):
    monkeypatch.setattr(server,'LIBRARY',ROOT/'library')
    tracks=json.loads((ROOT/'library/listening/audio-manifest.json').read_text(encoding='utf-8'))['tracks']
    containers=Counter();misnamed=[]
    with TestClient(server.app) as client:
        for track in tracks:
            path=ROOT/'library/audio'/Path(track['url']).name
            recording=File(path)
            kind=type(recording).__name__;containers[kind]+=1
            expected={'MP4':'audio/mp4','MP3':'audio/mpeg'}[kind]
            response=client.get(track['url']+'?delivery=2',headers={'Range':'bytes=0-63'})
            assert response.status_code==206,track
            assert response.headers['content-type']==expected,track
            assert response.headers['cache-control']=='no-cache'
            assert response.headers['content-range']==f'bytes 0-63/{path.stat().st_size}'
            with path.open('rb') as stream:assert response.content==stream.read(64)
            assert abs(recording.info.length-track['duration'])<.5
            if kind=='MP4' and path.suffix=='.mp3':misnamed.append((track['book'],track['test'],track['part']))
    assert containers=={'MP3':96,'MP4':48}
    assert misnamed==[(14,t,p) for t in range(1,5) for p in range(1,5)]


def test_wav_and_ogg_are_not_mislabeled_as_mpeg(tmp_path):
    for name,payload,expected in [('sound.mp3',b'\x00\x00\x00\x18ftypM4A '+bytes(16),'audio/mp4'),
                                  ('sound.wav',b'RIFF'+bytes(4)+b'WAVE'+bytes(16),'audio/wav'),
                                  ('sound.ogg',b'OggS'+bytes(16),'audio/ogg'),
                                  ('sound2.mp3',b'ID3'+bytes(16),'audio/mpeg')]:
        path=tmp_path/name;path.write_bytes(payload)
        assert audio_media_type(path)==expected
