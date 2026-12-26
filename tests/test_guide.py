"""Regression tests for the offline guide. No microphone or internet needed."""

import sys
import unittest
from pathlib import Path
from urllib.parse import urlsplit

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import guide


class GuideTests(unittest.TestCase):

    def test_cards_are_linked_and_sourced(self):
        items = guide.cards()
        questions = {item["question"] for item in items}
        self.assertEqual(len(questions), len(items))
        self.assertEqual(len({item["id"] for item in items}), len(items))
        for item in items:
            with self.subTest(card=item["id"]):
                self.assertIn(item["scene"], {"intro", "town", "wushan", "international"})
                self.assertIn(item["emotion"], {"happy", "explain", "think"})
                self.assertTrue(item["title"])
                self.assertTrue(item["text"])
                if item["id"] not in {"hello", "bye", "thanks", "unknown"}:
                    parsed = urlsplit(item["url"])
                    self.assertEqual(parsed.scheme, "https")
                    self.assertTrue(parsed.hostname.endswith(".scut.edu.cn"))
                self.assertEqual(len(set(item["suggestions"])), 3)
                self.assertLessEqual(set(item["suggestions"]), questions)
                self.assertEqual(guide.answer(item["question"]), item)

    def test_cards_are_not_mutable_shared_state(self):
        a = guide.answer("华工校训")
        a["suggestions"].clear()
        b = guide.answer("华工校训")
        self.assertEqual(len(b["suggestions"]), 3)

    def test_context(self):
        for prompts in [
            [("嗨小华", "hello"), ("华工几个校区", "campuses"), ("第二个", "town"),
             ("这里图书馆在哪", "t_library"), ("五山校区呢", "w_library"),
             ("那国际校区呢", "i_library"), ("这里怎么去", "i_metro")],
            [("介绍一下五山校区", "wushan"), ("继续", "stairs"),
             ("那一共多少级呢", "steps"), ("谁设计的", "stairs"), ("再说一遍", "stairs")],
            [("带我去大学城", "town"), ("坐地铁怎么去", "t_metro"),
             ("有没有食堂", "t_food"), ("国际校区呢", "i_food"),
             ("下一站", "wushan"), ("下一个校区", "town")],
            [("广州国际校区有什么特点", "international"), ("现在几点", "unknown"),
             ("这里的图书馆呢", "i_library"), ("大学城的饭堂", "t_food")],
        ]:
            history = []
            for prompt, expected in prompts:
                with self.subTest(prompt=prompt, prior=len(history) // 2):
                    result = guide.answer(prompt, history)
                    self.assertEqual(result["id"], expected)
                    history.extend([{"role": "user", "content": prompt},
                                    {"role": "assistant", "content": result["text"]}])

    def test_spoken_and_typed_variants(self):
        cases = {
            "hello": ["你叫什么名字呀", "学姐你好", "你都能做什么", "你是谁"],
            "intro": ["介绍一下化工", "了解一下华公", "华工是什么学校", "介绍一下华南理工大学"],
            "campuses": ["华工有多少个校区", "华南理工有哪三个校区", "华工的校区分布"],
            "compare": ["三个校区的图书馆有什么不同", "三校区各有什么特色"],
            "history": ["华工成立于什么时候", "华工的历史沿革", "华工是哪年建立的"],
            "rename": ["华工的曾用名", "华南工学院什么时候改名"],
            "emblem": ["校徽上的年份", "华工为什么把1934换成1918"],
            "degree": ["华工是九八五吗", "华工是不是双一流", "是２１１吗"],
            "motto": ["华工校训的含义", "博学慎思"],
            "anniversary": ["校庆几号", "华工的生日"],
            "wushan": ["请带我去武山校区", "我想看看五山的老建筑", "五山的地标有哪些"],
            "stairs": ["百步提有什么故事", "带我去百步梯", "白布梯的历史", "去十二号楼"],
            "steps": ["百步梯多少级", "百步梯真有一百级吗"],
            "lakes": ["东湖和西湖", "我想在湖边散步"],
            "statue": ["中山像在哪里", "伟人风采"],
            "town": ["介绍一下大学城", "看看大学城校区", "大学城校区简介"],
            "t_library": ["大学城的图书管", "我想看看大学城校区的图书馆"],
            "gym": ["大学城体育馆是哪位设计的", "华工办过亚运比赛吗"],
            "international": ["换到广州国际校区", "介绍一下国际校区", "介绍一下广州国际校区的历史"],
            "i_library": ["国际校区图书馆", "哪座图书馆像博士帽"],
            "i_metro": ["怎么坐地铁去广州国际校区", "大学城去国际校区怎么走"],
            "apply": ["广东高考多少分能进华工", "招生办怎么查录取分数线"],
            "clubs": ["华工有啥社团", "机器人协会"],
            "visit": ["游客如何预约", "周末怎么去参观华工", "普通人可以进去吗"],
            "access": ["游客可以进图书馆吗", "可以进学生宿舍参观吗"],
            "route": ["第一次来华工怎么逛", "推荐一条路线", "开始校园导览"],
        }
        for expected, prompts in cases.items():
            for prompt in prompts:
                with self.subTest(prompt=prompt):
                    self.assertEqual(guide.answer(prompt, [])["id"], expected)

    def test_unsupported_and_out_of_scope(self):
        for q in ["", None, "123", "珠穆朗玛峰多高", "现在几点了", "帮我写作业", "今天广州天气",
                  "明天广州国际校区下雨吗", "学校校长是谁", "华工图书馆几点开门",
                  "今年学费多少", "华中科技大学的校史", "武汉大学在哪", "北京大学校训"]:
            with self.subTest(q=q):
                found = guide.search(q)
                self.assertEqual(len(found), 1)
                self.assertEqual(found[0]["id"], "unknown")
                self.assertFalse(found[0]["url"])

    def test_passage_retrieval(self):
        for item in guide.cards():
            with self.subTest(key=item["id"]):
                pages = guide.search(item["question"], [], limit=3)
                self.assertEqual(pages[0], item)
                self.assertEqual(len({p["id"] for p in pages}), len(pages))
                self.assertLessEqual(len(pages), 3)
                self.assertTrue(all(p["url"] for p in pages[1:]))


if __name__ == "__main__":
    unittest.main()
