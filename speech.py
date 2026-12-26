"""Local Mandarin recognition and speech synthesis, with no microphone or HTTP I/O."""
from functools import lru_cache
from io import BytesIO
from pathlib import Path
import re
import sys
import threading
import wave

_BASE = Path(__file__).resolve().parent / "voice"
sys.path.insert(0, str(_BASE / "lib"))
import numpy as np
import sherpa_onnx as sherpa

_decode_lock = threading.Lock()
_encode_lock = threading.Lock()


@lru_cache(maxsize=1)
def _recognizer():
    base = _BASE / "asr"
    return sherpa.OfflineRecognizer.from_zipformer_ctc(
        model=str(base / "model.int8.onnx"), tokens=str(base / "tokens.txt"),
        num_threads=3,
    )


def preload():
    """Optional worker warmup. Usually called after the UI is available."""
    with _decode_lock:
        _recognizer()
    with _encode_lock:
        from voice import mandarin
        mandarin.dictionary()
        mandarin.session()


def listen(wav_bytes: bytes) -> str:
    """Decode one 16 kHz mono PCM16 utterance of up to 60 seconds."""
    try:
        with wave.open(BytesIO(wav_bytes), "rb") as wav:
            if (wav.getframerate(), wav.getnchannels(), wav.getsampwidth()) != (16000, 1, 2):
                raise ValueError("请发送单声道、16 kHz 的 PCM16 WAV 录音")
            n = wav.getnframes()
            if n > 16000 * 60:
                raise ValueError("单次录音最长 60 秒")
            samples = np.frombuffer(wav.readframes(n), "<i2").astype(np.float32)
            if len(samples) != n:
                raise ValueError("录音文件不完整")
    except (EOFError, wave.Error) as exc:
        raise ValueError("录音格式不正确") from exc
    if n < 1600 or np.max(np.abs(samples)) < 64:
        return ""
    with _decode_lock:
        model = _recognizer()
        stream = model.create_stream()
        stream.accept_waveform(16000, samples / 32768)
        model.decode_stream(stream)
        text = stream.result.text.strip()
    return _campus_terms(text)


def _campus_terms(text):
    """Resolve frequent Mandarin homophones only in the context of a campus tour."""
    terms = [
        (r"[午武舞无巫吴]山(?=校|站|区|路|怎么|在哪|$)", "五山"),
        (r"[那达大]学[城成程传诚](?=校区)", "大学城"),
        (r"广[州周中]国(?:际|技)?校[区去曲]", "广州国际校区"),
        (r"[国郭][际技记]校[区去曲]", "国际校区"),
        (r"校[趣去曲屈](?=怎么|在哪|有|的|吗|呢|吧|$)", "校区"),
        (r"[白百摆把柏][步部布][踯踢梯提题体替蹄厅听停]", "百步梯"),
        (r"百不[停听踢提]|百步(?=有多少|在哪|的故事)", "百步梯"),
        (r"多少[集急计](?=台阶|$)", "多少级"),
        (r"校[绪序迅讯训勋]|校庭(?=是什么|怎么读)", "校训"),
        (r"(介绍一下|说说|聊聊|讲讲|听听)小事(?=馆|$)", r"\1校史"),
        (r"[校笑][事史使室](?=馆|是什么|介绍|$)", "校史"),
        (r"(?:[雨预玉育]|^你?)约(?=参观|入校|进校)", "预约"),
        (r"(时候|年|哪天)见效", r"\1建校"),
        (r"(?:化工|花工|华公|华宫|王宫|老公)(?=的校|什么时候建校)", "华工"),
        (r"^房(?=什么时候建校)", "华工"),
    ]
    for pattern, replacement in terms:
        text = re.sub(pattern, replacement, text)
    return text


def speak(text: str, rate: int = 44100) -> bytes:
    """Return a mono PCM16 WAV including a skippable phoneme timing RIFF chunk."""
    import articulation
    from voice import mandarin
    with _encode_lock:
        samples, spans = mandarin.synthesize(text)
    return articulation.encode(samples, spans, text, rate)
