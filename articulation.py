"""Generate continuous 50 Hz Mandarin lip controls synchronized to MeloTTS frames."""
from io import BytesIO
from pathlib import Path
import json
import math
import re
import struct
import sys
import wave

sys.path.insert(0,str(Path(__file__).resolve().parent / "voice" / "lib"))
import numpy as np
from voice import mandarin

FPS = 50
_CLOCK = mandarin.RATE


def _level_phrases(samples,spans,rate):
    """Match loudness across independently synthesized phrases, preserving internal stress."""
    bounds = [0]
    for left,right in zip(spans,spans[1:]):
        if right[0]-left[1] > _CLOCK*.09:
            bounds.append(round((right[0]+left[1])*.5*rate/_CLOCK))
    bounds.append(len(samples))
    data = np.array(samples,dtype=np.float32,copy=True)
    for a,b in zip(bounds,bounds[1:]):
        chunk = data[a:b]
        if not len(chunk):
            continue
        # A mild soft knee tames peaks without a pumping frame-wise gain change.
        reference = np.percentile(np.abs(chunk),95)
        if reference>1e-5:
            chunk[:] = np.tanh(chunk*(.44/reference))
    return data


def encode(samples, spans, text, rate=44100, source_rate=_CLOCK):
    """Keep the original 44.1 kHz timing clock even in downsampled narration files."""
    if rate not in (24000,44100):
        raise ValueError("无效的采样率")
    samples = np.asarray(samples, dtype=np.float32)
    if rate != source_rate:
        samples = np.interp(np.arange(0,len(samples),source_rate/rate),np.arange(len(samples)),samples)
    samples = _level_phrases(samples,spans,rate)
    level = max(.01,float(np.max(np.abs(samples))))
    pcm = (samples*(30000.0/level)).astype("<i2")
    output = BytesIO()
    with wave.open(output,"wb") as wav:
        wav.setparams((1,2,rate,0,"NONE",""))
        wav.writeframes(pcm.tobytes())
    payload = json.dumps([text,spans],ensure_ascii=False,separators=(",",":")).encode("utf-8")
    chunk = b"scut"+struct.pack("<I",len(payload))+payload+b"\x00"*(len(payload)%2)
    raw = output.getvalue()+chunk
    return b"RIFF"+struct.pack("<I",len(raw)-8)+raw[8:]


def read_spans(raw,text):
    """Return decoder-aligned phonemes, or an empty list for legacy WAVs."""
    at = 12
    while at+8<=len(raw):
        tag,size = struct.unpack_from("<4sI",raw,at)
        at += 8
        if tag == b"scut":
            line,spans = json.loads(raw[at:at+size])
            return spans if line==text else []
        at += size+(size&1)
    return []


def _estimate(text, duration):
    # Approximate only for untagged recordings imported from the first version.
    phones = mandarin.pronunciations(text)
    weights = np.array([1.8 if t==0 else 1 if len(p)==1 else 1.35 for i,p,t in phones])
    if not len(phones):
        return []
    bounds = np.r_[0,np.rint(weights.cumsum()*duration*_CLOCK/weights.sum())].astype(int)
    return [(bounds[j],bounds[j+1],i,p) for j,(i,p,t) in enumerate(phones)]


# Opening, protrusion and lateral smile at a vowel's most expressive point.
_VOWELS = {
    "a":(1.23,-.11,.13), "ai":(1.04,-.40,.22), "an":(1.04,-.25,.18),
    "ang":(1.14,-.12,.14), "ao":(1.06,.39,.03), "aa":(1.10,-.08,.09),
    "e":(.73,-.04,.07), "ei":(.68,-.54,.24), "en":(.61,-.15,.13),
    "eng":(.74,-.10,.15), "er":(.68,.17,.04), "E":(.64,-.37,.16),
    "i":(.41,-.88,.39), "ie":(.71,-.70,.29), "iao":(1.03,.13,.13),
    "ian":(.88,-.50,.21), "iang":(1.05,-.39,.18), "ia":(1.1,-.21,.18),
    "in":(.44,-.64,.26), "ing":(.5,-.61,.24), "i0":(.34,-.45,.16),
    "ir":(.39,.20,.02), "iu":(.49,.83,-.08), "iong":(.68,.74,-.05),
    "o":(.83,1.05,-.10), "ou":(.65,.96,-.07), "ong":(.66,.81,-.08),
    "u":(.4,1.26,-.19), "uo":(.79,1.05,-.10), "ua":(1.03,.34,.06),
    "uai":(.96,.17,.11), "uan":(.84,.4,.05), "uang":(.99,.35,.03),
    "ui":(.56,-.12,.13), "un":(.5,.60,-.04), "v":(.36,1.05,-.16),
    "ve":(.65,.12,.07), "van":(.80,.31,.06), "vn":(.46,.79,-.10),
    "iy":(.4,-.79,.29), "uh":(.57,.33,.06), "ow":(.77,.94,-.09),
}
_CLOSED = {"b","p","m"}
_PAUSES = set(".,?!…-")


def _target(ph,next_ph):
    if ph in _CLOSED or ph in _PAUSES:
        return (0.,0.,0.)
    if ph in _VOWELS:
        return _VOWELS[ph]
    if ph == "f":
        return (.09,-.23,.02)
    if ph == "w":
        return (.30,1.04,-.12)
    if ph in ("zh","ch","sh","r"):
        return (.26,.43,-.03)
    if ph in ("s","z","c"):
        return (.16,-.26,.08)
    # Begin moving toward the following final while producing the onset.
    j,r,s = _VOWELS.get(next_ph,(.6,.05,.11))
    if ph in ("AA","EE","OO"):
        return (.84*j,.83*r,.8*s)
    if ph in ("x","j","q","y") and r<=0:
        return (.26,-.53,.23)
    return (min(.53,.19+.22*j),.58*r,.58*s)


def _subtitles(text,spans,total):
    if not text:
        return []
    at = {}
    for a,b,i,ph in spans:
        at[i] = b/_CLOCK
    chunks = []
    start = 0
    while start<len(text):
        limit = min(start+23,len(text))
        window = text[start:limit]
        first = re.search(r"[。！？!?；;]+[”’」]*",window)
        if first:
            limit = start+first.end()
        elif limit<len(text):
            breaks = list(re.finditer(r"[,，、：]",window[6:]))
            if breaks:
                limit = start+6+breaks[-1].end()
            if limit<len(text) and text[limit] in "。？！；，、”》":
                limit += 1
        end = max((at[j] for j in range(start,limit) if j in at),default=0)
        if not end and chunks:
            chunks[-1]["text"] += text[start:limit]
        else:
            chunks.append({"text":text[start:limit],"until":round(min(end or total,total),4)})
        start = limit
    chunks[-1]["until"] = round(total,5)
    return chunks


def analyze(wav_bytes,text):
    """Map recorded timings to jaw, rounding, smile, with soft coarticulation."""
    with wave.open(BytesIO(wav_bytes),"rb") as source:
        rate = source.getframerate()
        if source.getnchannels()!=1 or source.getsampwidth()!=2 or rate<8000:
            raise ValueError("需要 PCM16 单声道 WAV")
        pcm = np.frombuffer(source.readframes(source.getnframes()),dtype="<i2")
    if not len(pcm):
        return {"frames":[],"segments":[]}
    total = len(pcm)/rate
    spans = read_spans(wav_bytes,text) or _estimate(text,total)
    count = math.ceil(total*FPS)
    time = (np.arange(count)+.5)/FPS
    # Energy supplies emphasis and silence gating, never the vowel identity.
    bins = np.minimum(len(pcm)-1,np.arange(count)*rate//FPS)
    power = np.add.reduceat((pcm.astype(np.float32)/32768)**2,bins)
    rms = np.sqrt(power / np.maximum(1,np.diff(np.r_[bins,len(pcm)])))
    level = np.clip(rms/max(.02,np.percentile(rms,87)),0,1)
    energy = np.convolve(np.pad(level,(2,2)),[.08,.20,.38,.24,.10],mode="valid")
    t,poses = [0.],[(0.,0.,0.)]
    seals = np.ones(count)
    for k,(a,b,pos,ph) in enumerate(spans):
        if b<=a:
            continue
        start,end = a/_CLOCK,b/_CLOCK
        if start-t[-1]>.15:
            t.extend([t[-1]+.055,start-.04])
            poses.extend([(0.,0.,0.)]*2)
        nxt = spans[k+1][3] if k+1<len(spans) else ""
        # A visual closure precedes an audible plosive burst.
        target = _target(ph,nxt)
        center = (start+end)*.5
        if ph in _CLOSED:
            center -= min(.018,(end-start)*.32)
            seals = np.minimum(seals,np.clip((abs(time-center)-.017)/.030,0.,1.))
        t.append(center)
        poses.append(target)
        if ph in ("ao","iao","ou","uai","ai","ui","ei"):
            t.append(end-.12*(end-start))
            poses.append(_VOWELS["u"] if ph in ("ao","iao","ou") else _VOWELS["i"])
    t.append(total)
    poses.append((0.,0.,0.))
    track = np.array([np.interp(time,t,c) for c in np.asarray(poses).T])
    for channel in track:
        channel[:] = np.convolve(np.pad(channel,(2,2)),[.055,.235,.42,.235,.055],mode="valid")
    gate = np.clip((energy-.014)/.108,0,1)
    track *= gate
    track[0] *= (.68+.46*np.sqrt(energy))*seals
    track[1] *= .4+.6*seals
    track[:,0] = 0
    track[:,-1] = 0
    return {"frames":track.T.round(4).tolist(),"segments":_subtitles(text,spans,total)}
