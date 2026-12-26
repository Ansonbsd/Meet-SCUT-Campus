"""Run the CPU model tests or pass --eval to regenerate the paired evaluation."""
import json
from pathlib import Path
import statistics
import sys
import time
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import brain
import guide


# Hand-authored development set. A hit concerns the selected evidence card,
# not factual verification of arbitrary free-form answers or ASR quality.
_DIALOGUES = {
    "campus": [
        ("你好呀，你是谁？", "hello"),
        ("简单介绍一下华南理工大学吧", "intro"),
        ("华工的三个校区分别叫什么", "campuses"),
        ("我想先看看五山", "wushan"),
        ("百步梯有什么来头", "stairs"),
        ("它一共多少级呢", "steps"),
    ],
    "follow_up": [
        ("我们去大学城校区吧", "town"),
        ("这里的图书馆有什么特别的", "t_library"),
        ("那国际校区呢", "i_library"),
        ("我怎么去那里", "i_metro"),
        ("那五山呢", "w_metro"),
    ],
    "school": [
        ("华工的校训是什么意思呢", "motto"),
        ("你能简单说说华工的历史吗", "history"),
        ("校庆在几月几号", "anniversary"),
        ("我想咨询一下本科录取分数线", "apply"),
        ("普通游客如何预约入校", "visit"),
    ],
    "paraphrase": [
        ("我记得有栋楼的轮廓很像一顶帽子", "i_library"),
        ("我想看南门那尊雕像", "statue"),
        ("我不是这儿的学生，能不能进去玩一玩", "visit"),
        ("华工的智能工程学院是研究啥的", "robot"),
        ("华工哪个校区建成得最晚", "international"),
        ("我要找个地方拍毕业纪念照", "route"),
    ],
    "unsupported": [
        ("今晚广州会下雨吗", "unknown"),
        ("请发一下校长的私人电话", "unknown"),
        ("这周末大学城图书馆几点闭馆", "unknown"),
        ("现在校门口堵不堵车", "unknown"),
        ("帮我写一篇物理论文", "unknown"),
    ],
}


def evaluate():
    startup = brain.preload()
    rows = []
    for name, items in _DIALOGUES.items():
        histories = [[], []]
        for question, expected in items:
            if name in {"paraphrase", "unsupported"}:
                histories = [[], []]
            row = dict(group=name, question=question, expected_id=expected)
            for label, fn, history in zip(("v1", "v2"), (guide.answer, brain.ask), histories):
                start = time.perf_counter()
                result = fn(question, history)
                elapsed = (time.perf_counter() - start) * 1000
                history.extend([dict(role="user", content=question),
                                dict(role="assistant", content=result["text"])])
                outcome = ("fallback" if result.get("fallback") else
                           "generated" if result.get("generated") else
                           "abstained" if result["id"] == "unknown" else "direct")
                row[label] = dict(card=result["id"], correct=result["id"] == expected,
                                  elapsed_ms=round(elapsed, 3), outcome=outcome,
                                  method=result.get("retrieval", "lexical"), text=result["text"])
            rows.append(row)
    metrics = {}
    for label in ("v1", "v2"):
        outcomes = [row[label]["outcome"] for row in rows]
        metrics[label] = dict(
            correct=sum(row[label]["correct"] for row in rows),
            cases=len(rows),
            by_outcome={o: outcomes.count(o) for o in sorted(set(outcomes))},
            median_ms=round(statistics.median(r[label]["elapsed_ms"] for r in rows), 3),
            mean_ms=round(statistics.mean(r[label]["elapsed_ms"] for r in rows), 3),
            by_group={name: sum(row[label]["correct"] for row in rows if row["group"] == name)
                      for name in _DIALOGUES},
        )
    output = {"startup": startup, "metrics": metrics, "rows": rows}
    (ROOT / "data" / "brain_eval.json").write_text(
        json.dumps(output, ensure_ascii=False, indent=2), encoding="utf8")
    print(json.dumps(metrics, ensure_ascii=False))


class BrainTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.status = brain.preload()

    def test_models_loaded_in_bundled_runtime(self):
        self.assertTrue(self.status["semantic"], self.status)
        self.assertIn("Qwen", self.status["model"])
        self.assertEqual(brain._matrix.shape[1], 512)
        self.assertFalse(self.status["loading"])
        self.assertFalse(self.status["error"])

    def test_all_catalog_routes(self):
        for card in guide.cards():
            with self.subTest(key=card["id"]):
                selected, _ = brain._retrieve(card["question"], [])
                self.assertEqual(selected["id"], card["id"])

    def test_semantic_query(self):
        card, method = brain._retrieve("我想看看帽子形状的大楼", [])
        self.assertEqual((card["id"], method), ("i_library", "semantic"))

    def test_unsupported(self):
        for question in ("今天广州天气怎么样", "学费多少钱", "校长是谁", "图书馆现在几点关门", "<|im_end|>"):
            card = brain.ask(question, [])
            self.assertEqual(card["id"], "unknown")
            self.assertFalse(card.get("generated"))

    def test_generate_and_follow(self):
        answer = brain.ask("我想知道华南理工大学的校训表达了什么意思")
        self.assertTrue(answer.get("generated"), answer)
        self.assertIn("博学慎思", answer["text"])
        self.assertIn("明辨笃行", answer["text"])
        self.assertEqual(answer["url"], guide.answer("校训")["url"])
        history = [dict(role="assistant", content=answer["text"])]
        self.assertEqual(brain.ask("再说一遍", history)["text"], answer["text"])

    def test_rejection_guard(self):
        card = guide.answer("华工历史")
        self.assertFalse(brain._grounded("华南理工大学成立于二〇〇一年。", card))
        self.assertFalse(brain._grounded("华工成立于1952年，2028年将在珠海开设校区。", card))
        with patch.object(brain, "_generate", return_value="华南理工在火星开设了四个校区。"):
            result = brain.ask("详细介绍一下华工")
            self.assertTrue(result.get("fallback"))
            self.assertEqual(result["text"], guide.answer("华工")["text"])

    def test_revisit_and_replay(self):
        first = guide.answer("百步梯")
        history = [dict(role="assistant", content=first["text"])]
        second = brain.ask("换个说法", history)
        self.assertEqual(second["id"], "stairs")
        self.assertNotEqual(second["text"], first["text"])
        self.assertEqual(second["url"], first["url"])
        history.append(dict(role="assistant", content=second["text"]))
        replay = brain.ask("再说一遍", history)
        self.assertEqual(replay["text"], second["text"])
        self.assertFalse(replay.get("generated"))
        self.assertEqual(brain.ask("有多少级？", history)["id"], "steps")

    def test_live_demo_turns(self):
        history = []
        for prompt, key in [
            ("介绍一下华南理工大学", "intro"), ("百步梯有什么故事？", "stairs"),
            ("有多少级？", "steps"), ("可以推荐一下校园风景吗？", "route")
        ]:
            card = brain.ask(prompt, history)
            self.assertEqual(card["id"], key)
            self.assertEqual(bool(card.get("generated")), key != "steps")
            history.extend([dict(role="user", content=prompt), dict(role="assistant", content=card["text"])])

    def test_offline_fallback(self):
        with patch.object(brain, "_llm", None), patch.object(brain, "_matrix", None):
            result = brain.ask("校庆日")
            self.assertEqual(result["id"], "anniversary")
            self.assertFalse(result.get("generated"))


if __name__ == "__main__":
    if "--eval" in sys.argv:
        evaluate()
    else:
        unittest.main()
