"""Build cached 24 kHz narration with the decoder timing chunk intact."""
from pathlib import Path
import sys,hashlib,io,wave
base=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(base))
import guide,speech,articulation
dest=base/'narration'
dest.mkdir(exist_ok=True)
for i in guide.cards():
    path=dest/(hashlib.sha256(i["text"].encode()).hexdigest()[:20]+".wav")
    if path.exists() and '--force' not in sys.argv and articulation.read_spans(path.read_bytes(),i['text']):
        continue
    audio=speech.speak(i['text'],rate=24000)
    with wave.open(io.BytesIO(audio)) as raw:
        duration=raw.getnframes()/raw.getframerate()
    if not articulation.read_spans(audio,i['text']):
        raise ValueError(i['id'])
    path.with_suffix('.tmp').write_bytes(audio)
    path.with_suffix('.tmp').replace(path)
    print(i['id'],round(duration,3),flush=True)

