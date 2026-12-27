"""No model downloads are needed for these route and evidence checks."""
import json
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import brain
import guide


class TourTests(unittest.TestCase):
    def test_scope(self):
        self.assertEqual(guide._normal("华工的化工专业"), "华工的化工专业")
        for q,topic in [
            ("我想学化工专业","chemical"),("华工的化学工程与工艺专业","chemical"),
            ("五山的十二号楼是谁设计的","building"),("大学城音乐厅呢","music"),
            ("我想去大学城图书馆，怎么坐地铁？","t_metro"),
            ("大学城去国际校区怎么走","i_metro"),("大学城图书馆怎么去","t_metro"),
            ("五山和大学城的图书馆有何区别","compare"),
            ("今天天气怎么样，怎么坐地铁去大学城","unknown")
        ]:
            with self.subTest(q=q):
                self.assertEqual(guide.answer(q)['id'],topic)

    def test_multi(self):
        for q,ids in [
            ("五山和大学城的食堂有什么区别",["w_food","t_food"]),
            ("三个校区的食堂对比",["w_food","t_food","i_food"]),
            ("五山图书馆和大学城图书馆怎么坐地铁去",["w_metro","t_metro"]),
            ("我是游客去大学城图书馆，怎么坐地铁？能进去吗？",["access","t_metro"]),
            ("广州国际校区的公交和餐厅有什么",["i_metro","i_food"])
        ]:
            with self.subTest(q=q):
                r=guide.answer(q)
                self.assertEqual(r["evidence"],ids)
                self.assertEqual(r["text"],"".join(guide._card(k)["text"] for k in ids))
                self.assertEqual(len(r["sources"]),len(ids))
                self.assertEqual(brain._retrieve(q,[])[1],"combined")

    def test_swaps(self):
        for key,a,b in [("history","一九一八","一九五二"),
                        ("compare","大学城","广州国际校区"),
                        ("degree","一九九五","二〇〇一")]:
            card=guide._card(key)
            with self.subTest(key=key):
                original=card['text']
                self.assertTrue(brain._grounded(original,card))
                swapped=original.replace(a,'@').replace(b,a).replace('@',b)
                self.assertFalse(brain._grounded(swapped,card))

    def test_fast_voice(self):
        with patch.object(brain,"preload"), patch.object(brain,"_generate",side_effect=AssertionError), patch.object(brain,"_matrix",None):
            card=brain.ask("带我去大学城校区",fast=True)
            self.assertEqual(card["text"],guide._card("town")["text"])
            self.assertFalse(card.get('fallback'))

    def test_landmarks(self):
        points=json.loads((ROOT/"web/landmarks.json").read_text("utf8"))
        self.assertEqual(len(points),15)
        self.assertEqual(len(set(v['image'] for v in points.values())),15)
        self.assertEqual(sum(v['panorama'] for v in points.values()),6)
        for key,p in points.items():
            self.assertEqual(guide._card(key)["scene"],p['campus'])
            self.assertTrue(p["image"].startswith("https://"))
            if p["panorama"]:
                self.assertTrue((ROOT/"web/panos"/(key+".jpg")).read_bytes().startswith(b'\xff\xd8'))


if __name__=='__main__':
    unittest.main()
