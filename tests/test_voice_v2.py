"""Tests for audio sample alignment and articulator motion in the portable build."""
import hashlib
import io
import math
from pathlib import Path
import struct
import sys
import unittest
import wave

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import articulation
import guide
import speech
from voice import mandarin
import numpy as np


class ArticulationTest(unittest.TestCase):
    def verify(self, raw, text):
        self.assertEqual(struct.unpack_from("<I",raw,4)[0]+8, len(raw))
        with wave.open(io.BytesIO(raw),"rb") as wav:
            self.assertIn(wav.getframerate(),(44100,24000))
            duration=wav.getnframes()/wav.getframerate()
        spans=articulation.read_spans(raw,text)
        self.assertTrue(spans)
        self.assertEqual(sorted(spans),spans)
        self.assertLessEqual(spans[-1][1],duration*44100+1)
        expected=set(j for j,c in enumerate(text) if "一"<=c<="龥" or c.isdigit())
        self.assertTrue(expected.issubset({s[2] for s in spans}))
        info=articulation.analyze(raw,text)
        poses=np.array(info["frames"])
        self.assertEqual(poses.shape,(math.ceil(duration*50),3))
        self.assertTrue((poses>=[0,-1,-.3]).all() and (poses<=[1.4,1.4,.5]).all())
        self.assertEqual(poses[0].tolist(),[0,0,0])
        self.assertEqual(poses[-1].tolist(),[0,0,0])
        self.assertGreater(poses[:,0].max(),.4)
        subs=info["segments"]
        self.assertEqual("".join(s["text"] for s in subs),text)
        self.assertTrue(all(s["until"]<t["until"] for s,t in zip(subs,subs[1:])))
        self.assertAlmostEqual(subs[-1]["until"],duration,places=4)
        return spans,poses

    def test_all_cached(self):
        n_phones=n_poses=n_seals=0
        duration=0
        for card in guide.cards():
            with self.subTest(card=card["id"]):
                text=card["text"]
                path=ROOT/"narration"/(hashlib.sha256(text.encode()).hexdigest()[:20]+".wav")
                raw=path.read_bytes()
                spans,poses=self.verify(raw,text)
                n_phones+=len(spans)
                n_poses+=len(poses)
                with wave.open(io.BytesIO(raw),"rb") as wav:
                    duration+=wav.getnframes()/wav.getframerate()
                for a,b,_,p in spans:
                    if p in {"b","p","m"}:
                        self.assertLess(poses[int(a/882):math.ceil(b/882),0].min(),.04)
                        n_seals+=1
        print(f"{len(guide.cards())} cached answers, {duration:.3f} s, "
              f"{n_phones} phone and pause spans, {n_poses} poses, {n_seals} bilabial closures")

    def test_dynamic_articulation(self):
        text="妈妈带我去爬百步梯。一起看五山的图书馆！"
        spans,poses=self.verify(speech.speak(text),text)
        self.assertGreaterEqual(sum(p in {"b","p","m"} for _,_,_,p in spans),4)
        self.assertGreater(poses[:,1].max(),.5)
        self.assertLess(poses[:,1].min(),-.4)
        for a,b,_,p in spans:
            if p in {"b","p","m"}:
                # Every bilabial needs a closure, including when the source has high energy.
                start=int(a/882)
                end=math.ceil(b/882)
                self.assertLess(poses[start:end,0].min(),.04)

    def test_tones(self):
        self.assertEqual(mandarin.pronunciations("番禺")[0][1:],
                         ("p",1))
        self.assertIn((1,"ang",2),mandarin.pronunciations("见长"))
        self.assertIn((0,"i",2),mandarin.pronunciations("你好"))
        self.assertIn((0,"u",2),mandarin.pronunciations("不是"))
        self.assertIn((0,"i",1),mandarin.pronunciations("一九八八年"))

    def test_silence(self):
        raw=articulation.encode(np.zeros(44100),[],"你好",rate=24000)
        info=articulation.analyze(raw,"你好")
        self.assertEqual(info["frames"],[[0,0,0]]*50)


if __name__=="__main__":
    unittest.main()
