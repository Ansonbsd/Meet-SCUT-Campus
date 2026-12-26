"""Offline speech smoke tests, including one model-to-model Mandarin round trip."""
import io
from pathlib import Path
import sys
import unittest
import wave

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import speech
import numpy as np


def _as_wav(samples, rate=16000):
    dst = io.BytesIO()
    with wave.open(dst, "wb") as out:
        out.setparams((1, 2, rate, 0, "NONE", ""))
        out.writeframes(samples)
    return dst.getvalue()


class SpeechTest(unittest.TestCase):
    def test_campus_terms(self):
        self.assertEqual(speech._campus_terms("带我去武山校区吧"), "带我去五山校区吧")
        self.assertEqual(speech._campus_terms("百步踢在哪里"), "百步梯在哪里")
        self.assertEqual(speech._campus_terms("化工学院在哪里"), "化工学院在哪里")
        self.assertEqual(speech._campus_terms("华工的校序是什么"), "华工的校训是什么")

    def test_audio_guards(self):
        self.assertEqual(speech.listen(_as_wav(bytes(32000))), "")
        for invalid in (b"", b"not a wave", _as_wav(bytes(32000), 8000),
                        _as_wav(bytes(32000))[:-2], _as_wav(bytes(32000 * 61))):
            with self.assertRaises(ValueError):
                speech.listen(invalid)
        for text in ("", "  。", "超" * 601):
            with self.assertRaises(ValueError):
                speech.speak(text)

    def test_mandarin_round_trip(self):
        data = speech.speak("华南理工大学有哪些校区？")
        with wave.open(io.BytesIO(data), "rb") as wav:
            self.assertEqual(wav.getparams()[:3], (1, 2, 44100))
            samples = np.frombuffer(wav.readframes(wav.getnframes()), dtype="<i2")
        self.assertGreater(len(samples), 44100)
        self.assertGreater(np.max(np.abs(samples)), 2000)
        # Recreate the client's 16 kHz microphone format without a physical microphone.
        new = np.interp(np.arange(0, len(samples), 44100 / 16000), np.arange(len(samples)), samples)
        decoded = speech.listen(_as_wav(new.astype("<i2").tobytes()))
        self.assertIn("华南理工大学", decoded)
        self.assertIn("校区", decoded)


def benchmark():
    """Compare guide intent IDs after a synthetic Mandarin round trip."""
    import guide
    from time import perf_counter as now

    questions = [
        "带我去五山校区吧。", "华工的校训是什么？", "华工的百步梯有多少级？",
        "带我去大学城校区。", "介绍一下百步梯。", "华工什么时候建校的？",
        "华南理工大学的校训是什么？", "带我去广州国际校区。", "我想听一下百步梯的故事。",
        "可以介绍一下五山校区吗？", "华南理工大学有什么特色专业？", "学校有几个校区？",
        "可以介绍一下华工吗？", "预约参观怎么操作？", "介绍一下校史。",
        "你是谁？", "我想了解华南理工大学的历史。", "可以带我去看看大学城校区吗？",
        "学校里面有什么好玩的社团？", "广州国际校区有什么专业？", "华工有什么好吃的？",
        "学校的图书馆在哪？", "我可以参观校园吗？", "大学城校区的图书馆是什么样子的？",
        "介绍一下广州国际校区的图书馆。",
    ]
    t = now()
    speech.preload()
    print(f"Cold model load (s): {now()-t:.3f}")
    rows = []
    print("Question | Transcript | Text route | Voice route | Audio (s) | TTS (s) | ASR (s)")
    for question in questions:
        t = now()
        audio = speech.speak(question)
        synth = now() - t
        with wave.open(io.BytesIO(audio), "rb") as wav:
            data = np.frombuffer(wav.readframes(wav.getnframes()), dtype="<i2")
            sr = wav.getframerate()
        scaled = np.interp(np.arange(0, len(data), sr / 16000), np.arange(len(data)), data)
        clip = _as_wav(scaled.astype("<i2").tobytes())
        t = now()
        result = speech.listen(clip)
        decode = now() - t
        actual = guide.answer(result, [])["id"]
        expected = guide.answer(question, [])["id"]
        rows.append((question, result, expected, actual, len(data) / sr, synth, decode))
        print(" | ".join([*rows[-1][:4], *(f"{x:.3f}" for x in rows[-1][4:])]), flush=True)
    print("Median audio / TTS / ASR (s):", np.median([r[-3:] for r in rows], axis=0).round(3))
    print("Same route:", sum(r[2] == r[3] for r in rows), "/", len(rows))


if __name__ == "__main__":
    if sys.argv[1:] == ["--benchmark"]:
        benchmark()
    else:
        unittest.main()
