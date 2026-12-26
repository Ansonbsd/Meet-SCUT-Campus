"""MeloTTS Mandarin frontend and phoneme timings from the decoder's own durations."""
from functools import lru_cache
from pathlib import Path
import re
import numpy as np

BASE = Path(__file__).resolve().parent / "tts"
RATE = 44100
PUNCT = {"！":"!", "？":"?", "。":".", "，":",", "、":",", "：":",",
         "；":",", "…":"…", ",":",", ":":",", ";":",", ".":".", "?":"?", "!":"!"}


@lru_cache(maxsize=1)
def session():
    import onnxruntime as ort
    opt = ort.SessionOptions()
    opt.intra_op_num_threads = 4
    opt.inter_op_num_threads = 1
    opt.add_session_config_entry("session.intra_op.allow_spinning", "0")
    return ort.InferenceSession(str(BASE / "model.onnx"), opt, providers=["CPUExecutionProvider"])


@lru_cache(maxsize=1)
def dictionary():
    tokens = {p:int(n) for p,n in (line.split() for line in
              (BASE / "tokens.txt").read_text(encoding="utf-8").splitlines())}
    lex = {}
    with (BASE / "lexicon.txt").open(encoding="utf-8") as source:
        for line in source:
            if not ("一" <= line[0] <= "龥" or line[1] == " "):
                continue
            word,*values = line.split()
            half = len(values)//2
            if half == len(word)*2 or len(word) == 1:
                lex[word] = tuple(zip(values[:half], map(int,values[half:])))
    for mark,ph in PUNCT.items():
        lex[mark] = ((ph,0),)
    lex["嗯"] = lex["恩"]
    # Override dictionary defaults where they would change the meaning of a campus name.
    corrections = {"见长":"见常", "番禺":"潘禺", "番八十七":"潘八十七", "更名":"庚名",
                   "音乐厅":"音悦厅", "音乐":"音悦", "数数":"鼠鼠", "约为":"约唯",
                   "为准":"唯准", "鲤棉仔":"鲤棉崽", "校区":"校区", "新造":"新造"}
    for word,reading in corrections.items():
        lex[word] = sum((lex[c] for c in reading), ())
    return tokens,lex


def pronunciations(text):
    """Return (source character index, phoneme, tone) preserving subtitle offsets."""
    _,lex = dictionary()
    digits = str.maketrans("0123456789〇", "零一二三四五六七八九零")
    line = text.translate(digits).lower()
    i = 0
    phones = []
    while i < len(line):
        for n in range(min(5,len(line)-i),0,-1):
            word = line[i:i+n]
            if word in lex:
                phones.extend((i+(j//2 if n>1 else 0),ph,tone)
                              for j,(ph,tone) in enumerate(lex[word]))
                break
        i += n
    tones = {i:t for i,ph,t in phones}
    result = []
    for i,ph,t in phones:
        following = tones.get(i+1)
        if i and line[i-1:i+1] in ("故事","喜欢","名字","逛逛","看看","听听","聊聊","多少"):
            t = 5
        elif t == 3 and following == 3:
            t = 2
        elif line[i] == "不" and following == 4:
            t = 2
        elif (line[i] == "一" and following and following <= 4
              and not (i and line[i-1] in "第零一二三四五六七八九十")
              and line[i+1] not in "零一二三四五六七八九十年月日号"):
            t = 2 if following == 4 else 4
        result.append((i,ph,t))
    return result


def _clauses(text):
    # Feed full sentences to preserve anticipation and question intonation.
    start = 0
    while start < len(text):
        limit = min(start + 60, len(text))
        stop = re.search(r"[。！？!?；;]+[”’」]*", text[start:limit])
        if stop:
            limit = start + stop.end()
        elif limit < len(text):
            breaks = list(re.finditer(r"[,，、：]",text[start+20:limit]))
            if breaks:
                limit = start+20+breaks[-1].end()
        yield start, text[start:limit]
        start = limit


def synthesize(text):
    """Return audio and exact spans [start, end, text index, symbol] in 44.1 kHz samples."""
    if not text or len(text)>600:
        raise ValueError("需要提供不超过 600 字的讲解文本")
    tokens,_ = dictionary()
    parts,spans = [],[]
    cursor = 0
    for offset,line in _clauses(text):
        units = pronunciations(line)
        if not any(t for _,_,t in units):
            continue
        if units[-1][2]:
            units.append((len(line)-1,".",0))
        ids = np.zeros((1,len(units)*2+1),dtype=np.int64)
        tones = np.zeros_like(ids)
        ids[0,1::2] = [tokens[p] for i,p,t in units]
        tones[0,1::2] = [t for i,p,t in units]
        # A measured delivery for dates, lighter question endings and a short breath.
        scale = 1.125 if re.search(r"[一二三四五六七八九〇零\d]{3}",line) else 1.075
        if len(line)<13:
            scale += .05
        values = {"x":ids, "tones":tones, "x_lengths":np.array([ids.size],np.int64),
                  "sid":np.array([1],np.int64), "noise_scale":np.array([.44],np.float32),
                  "noise_scale_w":np.array([.52],np.float32),
                  "length_scale":np.array([scale],np.float32)}
        y,duration = session().run(["y","/Ceil_output_0"],values)
        pcm = y.ravel()
        steps = duration.ravel().astype(np.int64) * 512
        if steps.size != ids.size or steps.sum() != len(pcm):
            raise ValueError("合成时长与声学帧不一致")
        at = steps.cumsum()
        for j,(i,ph,tone) in enumerate(units):
            # Divide the model's blank frames halfway between neighboring phonemes.
            k = 2*j+1
            a,b = int(at[k-1]-steps[k-1]//2),int(at[k]+steps[k+1]//2)
            spans.append([cursor+a,cursor+b,offset+i,ph])
        fade = min(len(pcm)//2,240)
        pcm[:fade] *= np.linspace(0,1,fade)
        pcm[-fade:] *= np.linspace(1,0,fade)
        parts.append(pcm)
        cursor += len(pcm)
        if offset+len(line)<len(text):
            pause = int(RATE*(.16 if "？" in line else .12))
            parts.append(np.zeros(pause,np.float32))
            cursor += pause
    if not parts:
        raise ValueError("暂时无法合成这段文本")
    return np.concatenate(parts), spans
