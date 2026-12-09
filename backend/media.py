"""Detect local audio containers without changing historical asset URLs."""
from pathlib import Path


def audio_media_type(path: Path) -> str:
    with path.open('rb') as stream:
        header = stream.read(64)
    # The supplied Cambridge 14 recordings contain ISO BMFF/AAC, despite .mp3 names.
    if len(header) >= 12 and header[4:8] == b'ftyp':
        return 'audio/mp4'
    if header.startswith(b'RIFF') and header[8:12] == b'WAVE':
        return 'audio/wav'
    if header.startswith(b'OggS'):
        return 'audio/ogg'
    return {'.m4a':'audio/mp4', '.wav':'audio/wav', '.ogg':'audio/ogg'}.get(path.suffix.lower(), 'audio/mpeg')
