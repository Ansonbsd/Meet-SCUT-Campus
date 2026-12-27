r"""Evaluate human-recorded speech locally. TSV columns: relative WAV and reference text.
Run runtime\python.exe -X utf8 tests\recordings.py PATH\clips.tsv.
No network calls. WAV must contain mono PCM16 at 16 kHz or above.
"""
from pathlib import Path
import io, json, re, statistics, sys, time, wave

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import speech
import numpy as np


def distance(a,b):
    previous = list(range(len(b)+1))
    for i,x in enumerate(a,1):
        row=[i]
        for j,y in enumerate(b,1):
            row.append(min(row[-1]+1,previous[j]+1,previous[j-1]+(x!=y)))
        previous=row
    return previous[-1]


def convert(path):
    with wave.open(str(path)) as w:
        assert w.getnchannels()==1 and w.getsampwidth()==2 and w.getframerate()>=16000
        sr=w.getframerate()
        x=np.frombuffer(w.readframes(w.getnframes()),dtype='<i2')
    if sr>16000:
        t=np.arange(-48,49)
        fir=np.sinc(t*14700/sr)*np.hamming(len(t))
        raw=np.convolve(x,fir/fir.sum(),mode='same')
        x=np.interp(np.arange(0,len(raw),sr/16000),np.arange(len(raw)),raw).clip(-32768,32767).astype('<i2')
    out=io.BytesIO()
    with wave.open(out,'wb') as w:
        w.setparams((1,2,16000,0,'NONE','NONE'))
        w.writeframes(x.tobytes())
    return out.getvalue()


def main(tsv):
    speech.preload()
    count=errors=characters=exact=0
    times=[]
    for line in tsv.read_text('utf-8-sig').splitlines():
        if not line.strip():continue
        clip,expected=line.split('\t')
        data=convert(tsv.parent/clip)
        start=time.perf_counter()
        result=speech.listen(data)
        times.append(1000*(time.perf_counter()-start))
        norm=lambda t:re.sub(r'[\W_]+','',t.lower())
        cost=distance(norm(expected),norm(result))
        count+=1
        errors+=cost
        characters+=len(norm(expected))
        exact+=int(cost==0)
        print(clip,cost,round(times[-1],1))
    print(json.dumps(dict(clips=count,exact=exact,characters=characters,edits=errors,
                          cer=round(errors/characters,4),asr_median_ms=round(statistics.median(times),1))))


if __name__=='__main__':
    main(Path(sys.argv[1]))
