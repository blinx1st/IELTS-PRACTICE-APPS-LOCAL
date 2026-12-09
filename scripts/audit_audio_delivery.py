"""Audit containers/hashes; optionally decode every local recording with PyAV.

PyAV is a preparation-only dependency. The app itself never imports it.
This check does not establish that a recording matches the question transcript.
"""
import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from backend.media import audio_media_type


def inspect(track,decode=False):
    path=ROOT/'library/audio'/Path(track['url']).name
    record={k:track[k] for k in ('book','test','part','url','sha256','duration')}
    try:
        digest=hashlib.sha256()
        with path.open('rb') as stream:
            for chunk in iter(lambda:stream.read(1024*1024),b''):digest.update(chunk)
        if digest.hexdigest()!=track['sha256']:raise ValueError('SHA-256 mismatch')
        record['mediaType']=audio_media_type(path)
        record['extensionMismatch']=path.suffix=='.mp3' and record['mediaType']=='audio/mp4'
        if decode:
            import av
            seconds=0;frames=0
            with av.open(str(path)) as container:
                audio=container.streams.audio[0];audio.codec_context.thread_count=1
                record['container']=container.format.name;record['codec']=audio.codec_context.name
                for frame in container.decode(audio):
                    seconds+=frame.samples/frame.sample_rate;frames+=1
            record.update(decodedSeconds=round(seconds,3),frames=frames)
            if not frames or abs(seconds-track['duration'])>2:raise ValueError('Decoded duration differs from manifest')
    except Exception as e:record['error']=str(e)
    return record


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--decode',action='store_true')
    parser.add_argument('--output',type=Path,default=ROOT/'tmp/listening-audio-audit.json')
    args=parser.parse_args()
    if args.decode:
        try:import av
        except ImportError:raise SystemExit('Optional --decode needs PyAV (av); the runtime app does not require this package.')
    tracks=json.loads((ROOT/'library/listening/audio-manifest.json').read_text(encoding='utf-8'))['tracks']
    with ThreadPoolExecutor(max_workers=4) as pool:
        records=list(pool.map(lambda t:inspect(t,args.decode),tracks))
    summary={'tracks':len(records),'mediaTypes':dict(Counter(r.get('mediaType','unknown') for r in records)),
             'extensionMismatches':sum(r.get('extensionMismatch',False) for r in records),'decoded':args.decode,
             'errors':[r for r in records if 'error' in r]}
    args.output.parent.mkdir(parents=True,exist_ok=True)
    args.output.write_text(json.dumps({'summary':summary,'scope':'File hashes, container detection and optional full decode; not semantic audio/transcript alignment.','records':records},ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print(json.dumps(summary,ensure_ascii=False))
    return bool(summary['errors'])


if __name__=='__main__':raise SystemExit(main())
