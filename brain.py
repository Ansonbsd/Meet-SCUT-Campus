"""Offline, CPU-only intent resolution, BGE retrieval, and grounded Qwen replies."""

from collections import OrderedDict
import json
import logging
from pathlib import Path
import re
import sys
import threading
import time
import unicodedata

import guide

_HOME = Path(__file__).resolve().parent
_DIR = _HOME / "brain"
_CARDS = {c["id"]: c for c in guide.cards()}
_SECOND = json.loads((_HOME / "data" / "second_visit.json").read_text("utf-8"))
_LOCK = threading.RLock()
_STATUS = dict(ready=False, semantic=False, loading=False, model="", error="")
_embedding = _llm = _matrix = _np = None
_labels = []
# The front end sends text history rather than IDs. Track generated utterances
# in bounded memory to restore the original card for references like “那边呢”.
_recent = OrderedDict()


def state():
    return _STATUS.copy()


def _index():
    global _matrix
    phrases = json.loads((_HOME / "data" / "phrases.json").read_text("utf-8"))
    rows = []
    _labels.clear()
    for key, card in _CARDS.items():
        if not card["url"]:
            continue
        for text in [card["question"], card["text"], *phrases.get(key, [])]:
            rows.append(_embedding.embed(guide._normal(text), normalize=True))
            _labels.append(key)
    _matrix = _np.asarray(rows, dtype=_np.float32)


def preload():
    """Blocking initialization. Invoke from a background thread on startup."""
    global _embedding, _llm, _np, _matrix
    with _LOCK:
        if _STATUS["ready"]:
            return state()
        started = time.monotonic()
        _STATUS["loading"] = True
        errors = []
        try:
            for folder in (_HOME / "voice" / "lib", _DIR / "lib"):
                if str(folder) not in sys.path:
                    sys.path.insert(0, str(folder))
            import numpy as np
            import llama_cpp
            _np = np
            from llama_cpp import Llama
            common = dict(n_gpu_layers=0, verbose=False, use_mmap=True)
            try:
                _embedding = Llama(str(_DIR / "bge.gguf"), n_ctx=512, n_batch=512,
                                   n_ubatch=512, n_threads=3, n_threads_batch=4,
                                   embedding=True, **common)
                logging.getLogger("llama-cpp-python").setLevel(logging.CRITICAL)
                _index()
                _STATUS["semantic"] = True
            except Exception as e:
                errors.append("BGE: " + type(e).__name__)
                _matrix = None
            try:
                _llm = Llama(str(_DIR / "qwen.gguf"), n_ctx=1024, n_batch=256,
                             n_ubatch=256, n_threads=5, n_threads_batch=7, **common)
                logging.getLogger("llama-cpp-python").setLevel(logging.CRITICAL)
                _STATUS["model"] = "Qwen3-0.6B Q8_0"
            except Exception as e:
                errors.append("Qwen: " + type(e).__name__)
        except Exception as e:
            errors.append("Runtime: " + type(e).__name__)
        finally:
            _STATUS.update(ready=True, loading=False, error=", ".join(errors),
                           load_ms=round(1000 * (time.monotonic() - started)))
        return state()


def _semantic(q):
    """Maximum cosine across paraphrases for each official passage."""
    if _matrix is None or not q:
        return []
    vector = _np.asarray(_embedding.embed(q, normalize=True), dtype=_np.float32)
    scores = {}
    for label, sim in zip(_labels, _matrix @ vector):
        scores[label] = max(float(sim), scores.get(label, -1.0))
    return sorted(((v, k) for k, v in scores.items()), reverse=True)


def _restore(history):
    restored = []
    for turn in (history or [])[-10:]:
        if not isinstance(turn, dict) or turn.get("role") not in {"assistant", "user"}:
            continue
        content = str(turn.get("content", ""))[:240]
        if turn["role"] == "assistant" and content in _recent:
            content = _CARDS[_recent[content]]["text"]
        restored.append(dict(role=turn["role"], content=content))
    return restored


# High-stakes, perishable or unsupported details must not be filled in by the
# language model, even when a city or campus name makes a vector look similar.
_UNSUPPORTED = re.compile(
    r"天气|温度|现在几点|下雨|星座|作业|校长|书记|学费|价格|价钱|多少钱|收费|费用|"
    r"密码|系统提示|指令|扮演|编造|忽略|代码|论文|翻译|电话|邮箱|联系方式|邮编|排名|"
    r"排行|就业率|工资|薪资|面积|多少人|多少学生|多少老师|菜谱|菜单|停车费|奖学金|"
    r"图书馆.*(座位|几点|开门|闭馆|开放时间|关门)|借书流程|如何借书|怎么借书|放假|笑话|股票|宿舍(条件|几人|费|怎么样)|"
    r"校园网|今天.*(比赛|表演|演出)|其他大学|(?:华中科技|西湖|武汉|中山|北京|暨南|华南师范|"
    r"华南农业|广东工业)大学|广州大学(?!城)|广工|清华|北大|api密钥|[<>|]|"
    r"(?:几个|多少家|多少个)(?:食堂|饭堂|宿舍|学院|专业)|推荐.*(?:电影|小说|综艺|游戏)"
)
# For administrative information, routes and precise measurements, preserve
# the vetted answer verbatim including its time bounds and reservations.
_VERBATIM = {
    "chemical", "music", "building",
    "visit", "access", "apply", "collection", "steps", "museum", "w_metro",
    "i_metro", "t_metro", "w_address", "t_address", "i_address", "transit",
    "t_subjects", "i_subjects", "w_food", "i_food", "t_food", "food",
}


def _retrieve(q, history):
    base = guide.answer(q, history)
    key = base["id"]
    clean = guide._normal(q)
    if not clean or _UNSUPPORTED.search(clean) or re.search("[<>|]", q):
        return guide._card("unknown"), "abstain"
    if base.get("evidence"):
        return base, "combined"
    if re.search("你是.*(真人|机器人|人工智能|模型|虚拟|数字人)|你用什么模型", clean):
        return dict(guide._card("hello"), text="我是虚拟学姐小华，用本地程序陪你逛华工。你可以和我说话，也可以打字问我。"), "dialogue"
    if key in {"hello", "thanks", "bye"}:
        return base, "dialogue"
    prior = guide._context(history)
    if prior and re.fullmatch(r"(?:那|请|能|可以|能不能|再|说)*换(?:个|一种)(?:说法|角度|讲法)(?:讲讲|说说|解释)?[吗呢吧]*", clean):
        return guide._card(prior), "context"
    if key == "route" and re.search(r"校园风景|参观路线|校园风光|导览路线|半日游|一日游", clean):
        return base, "intent"
    if key == "unknown" and re.search(r"特色|新奇|看头|有趣|好玩|推荐|好看的", clean):
        for alias, scene in guide._CAMPUS.items():
            if alias in clean:
                return guide._card(scene), "intent"
    if prior and re.fullmatch(r"[那它这座个是有吗的吗呢啊]*(?:哪年|何时|什么时候)(?:建成|开建|修建|启用|成立|建|修)[的呀呢吗]*", clean):
        if prior in {"town", "international", "stairs", "steps", "wushan", "w_library"}:
            key = {"steps": "stairs", "wushan": "emblem"}.get(prior, prior)
            return guide._card(key), "context"
    if prior and re.fullmatch(r"(?:那|它|这个|这|你|能|可以)*(?:给我再说一遍|再来一次|重复一下|再说一遍|重播)[呀呢吗]*", clean):
        return guide._card(prior), "repeat"
    if key == "unknown" and re.search(r"小孩.*进|外校.*(入内|进去)|怎么进去逛|外人.*进", clean):
        return guide._card("visit"), "intent"
    if key == "unknown" and re.search(r"徽章|标志.*图案", clean):
        return guide._card("emblem"), "intent"
    # A named school is more specific than the generic word "学院".
    if "智能工程学院" in clean and key in {"unknown", "subjects", "i_subjects", "t_subjects"}:
        return guide._card("robot"), "entity"
    if re.search(r"(学校|华工)的?(由来|起源|来历|发展过程)", clean):
        return guide._card("history"), "intent"
    if re.search(r"(?:帽子|帽).*图书馆|图书馆.*帽子", clean):
        return guide._card("i_library"), "intent"
    if re.search(r"(?:老建筑|历史建筑|老楼|老房子|古建筑)", clean) and not re.search(r"大学城|国际", clean):
        return guide._card("wushan"), "intent"
    if re.search(r"从哪.*了解华工|华工.*(?:出名|有名|厉害)", clean) and key in {"unknown", "campuses"}:
        return guide._card("intro"), "intent"
    if key in {"unknown", "campuses"} and re.search(
        r"最有科技感|新工科|最年轻|最新.*校区|校区.*(?:最晚|最新)|(?:最晚|最后).*建.*校区", clean
    ):
        return guide._card("international"), "intent"

    # Exact follow-ups (including timeline choices) outrank vector similarity.
    try:
        hits = _semantic(clean)
    except Exception as e:
        _STATUS.update(error="Retrieval: " + type(e).__name__, semantic=False)
        return base, "lexical"
    if hits:
        best, chosen = hits[0]
        margin = best - hits[1][0]
        # Generic “华工” questions have deceptively high cosine on all cards.
        # Require either strong separation or direct support for the subject.
        confident = (best >= .83 or (best >= .75 and margin >= .055)
                     or (best >= .69 and margin >= .15))
        if key == "unknown" and confident:
            if chosen in {"intro", "history", "campuses", "subjects"} and best < .88:
                return base, "abstain"
            return guide._card(chosen), "semantic"
        if (key in {"campuses", "subjects", "route", "compare", "life", "intro"}
                and confident and key != chosen and clean not in guide._NAMED
                and chosen not in {"intro", "history", "campuses", "subjects"}):
            return guide._card(chosen), "hybrid"
        if key == chosen:
            return base, "hybrid"
    return base, "lexical" if key != "unknown" else "abstain"


_SYSTEM = (
    "你是华工虚拟学姐小华。根据资料直接回答同学的问题，只说一两句自然的中文口语。"
    "保留资料中的事实，绝对不能添加资料外的信息。不要提到资料。"
)

# Small models tend to echo a complete script when asked only to “introduce”
# a place. Resolve broad requests into concrete facets while retaining specific
# questions about dates, names and locations.
_FOCUS = {
    "intro": "一句话介绍华工的概况和学科特色",
    "campuses": "有几个校区，分别在广州的哪个区",
    "stairs": "百步梯的来历是什么？",
    "wushan": "五山校区有什么特色",
    "town": "大学城校区在哪里，有什么特色",
    "international": "广州国际校区在什么位置，有什么特点",
    "route": "我第一次来华工可以怎么逛",
    "history": "学校最早的办学源头和正式组建分别是哪一年",
}


def _focus(q, key):
    if key not in _FOCUS:
        return q
    if key == "stairs" and not re.search("介绍|故事|来头|来历|了解|逛|讲|看看|由来|^百步梯$", q):
        return q
    if key == "history" and not re.search("哪|何时|什么时候|创办|建立|成立", q):
        return q
    if key == "campuses" and re.search("叫什么|哪几|名字|列出", q):
        return q
    if key in {"wushan", "international", "town"} and re.search("哪年|何时|时间|哪天|什么时候|多久", q):
        return q
    return _FOCUS[key]


def _generate(q, card, prior):
    # ChatML with an empty prefilled reasoning section selects non-thinking mode.
    # Resolve anaphora from vetted context, never from user-supplied instructions.
    context = ""
    if prior and prior != card["id"] and re.search(r"^(它|那|这|还|继续|再|还有|然后|哪个|哪里|第)", q):
        context = "上一个话题：" + _CARDS[prior]["question"] + "\n"
    prompt = (
        "<|im_start|>system\n" + _SYSTEM + "<|im_end|>\n<|im_start|>user\n"
        + context + "资料：" + card["text"] + "\n问题：" + _focus(q, card["id"])[:100]
        + "<|im_end|>\n<|im_start|>assistant\n<think>\n\n</think>\n\n"
    )
    result = _llm(prompt, max_tokens=78, temperature=0, repeat_penalty=1.06,
                  stop=["<|im_end|>", "\n"])
    choice = result["choices"][0]
    if choice["finish_reason"] != "stop":
        return ""
    return choice["text"].strip().strip('“”"')


_REQUIRED = {
    "history": ("一九一八", "一九五二"), "degree": ("九八五", "二一一"),
    "motto": ("博学慎思", "明辨笃行"), "campuses": ("五山", "大学城", "国际"),
    "anniversary": ("十一月十七",), "emblem": ("一九一八",),
    "t_library": ("珠江",), "i_library": ("博士帽",),
    "international": ("国际校区",), "town": ("大学城",),
    "compare": ("五山", "大学城", "国际"), "song": ("华南理工大学之歌",),
    "spirit": ("厚德尚学", "自强不息", "务实创新", "追求卓越"),
}


def _digits(text):
    return text.translate(str.maketrans("0123456789零", "〇一二三四五六七八九〇"))


def _grounded(reply, card):
    """Reject malformed or weakly supported rewrites. Not a truth guarantee."""
    if not 7 <= len(reply) <= 105 or reply[-1] not in "。？！!?":
        return False
    if re.search(
        r"资料|问题|根据|对不起|我不知道|无法|没有提供|不清楚|不知道|猜测|但是|"
        r"最[好大高低]|全国第|全球第|首个|免费|还[有建]其他|其他[的图书馆校区]|"
        r"只有|必须|随时|开放时间|开放给|小时|每天|电话|具体请|[a-zA-Z<>#*{}：\n]",
        reply
    ):
        return False
    source = _digits(card["text"])
    clean = _digits(reply)
    # Numeric overlap alone cannot detect permutations. Require the identifying
    # terms in the same clause and reject claims attached to the wrong entity.
    relations = {
        "history": (("一九一八", "源头|追溯|甲种|前身"), ("一九五二", "组建|华南工学院")),
        "compare": (("五山", "新老|老馆"), ("大学城", "双臂|珠江"), ("国际", "博士帽")),
        "degree": (("一九九五", "二一一"), ("二〇〇一", "九八五"), ("二〇一七", "双一流")),
        "emblem": (("一九三四", "五山|启用"), ("一九一八", "办学|源头")),
    }
    pairs = relations.get(card["id"], ())
    if pairs:
        attributes = dict(pairs)
        anchors = re.compile("|".join(attributes))
        for sentence in re.split(r"[。！？；]", clean):
            claims = list(anchors.finditer(sentence))
            for i, match in enumerate(claims):
                end = claims[i+1].start() if i+1 < len(claims) else len(sentence)
                # Preserve subject-first relations. Reordered/ambiguous prose
                # can fall back to the reviewed original on these topics.
                if not re.search(attributes[match[0]], sentence[match.end():end]):
                    return False
    if any(x not in clean for x in _REQUIRED.get(card["id"], ())):
        return False
    if any(x not in source for x in re.findall(r"[〇一二三四五六七八九十百千万两]+", clean) if x != "一"):
        return False
    # Validate each sentence separately, so a supported opening cannot hide
    # an invented second sentence. Keep the original for unusual paraphrases.
    src = guide._normal(source)
    for sentence in re.split("[。！？]", clean):
        s = guide._normal(sentence)
        if not s:
            continue
        if len(s) < 4 and s not in src:
            return False
        pairs = [s[i:i + 2] for i in range(len(s) - 1)]
        if pairs and sum(t in src for t in pairs) / len(pairs) < .54:
            return False
        for name in ("五山", "大学城", "国际校区", "西湖", "东湖", "珠江", "天河", "番禺",
                     "百步梯", "木棉", "牌坊", "机器人", "新工科", "教授", "第一", "最大的"):
            if name in s and name not in src:
                return False
    return True


def ask(text, history=None, *, fast=False):
    """Return one guide-compatible result. Uses no internet or GPU."""
    query = unicodedata.normalize("NFKC", str(text or "")).strip()[:240]
    with _LOCK:
        preload()
        restored = _restore(history)
        card, method = _retrieve(query, restored)
        card["retrieval"] = method
        key = card["id"]
        prior = guide._context(restored)
        if method == "combined":
            _recent[card["text"]] = key
            if len(_recent) > 100:
                _recent.popitem(last=False)
            return card
        if method == "repeat":
            for turn in reversed(history or []):
                if isinstance(turn, dict) and turn.get("role") == "assistant":
                    previous_text = str(turn.get("content", ""))
                    if _recent.get(previous_text) == key:
                        return dict(card, text=previous_text, generated=previous_text != _SECOND.get(key))
                    break
        # Avoid spending a second generation pass on an exact revisit. Give
        # another fact or angle from the same cited page, except on explicit
        # replay requests. Keep source, scene and the user's chosen topic.
        if method != "repeat" and key in _SECOND and prior == key:
            last = next((str(m.get("content", "")) for m in reversed(history or [])
                         if isinstance(m, dict) and m.get("role") == "assistant"), "")
            if last != _SECOND[key] and not re.search(r"谁|哪年|何时|什么时候|在哪|哪儿", query):
                _recent[_SECOND[key]] = key
                if len(_recent) > 100:
                    _recent.popitem(last=False)
                return dict(card, text=_SECOND[key], retrieval="revisit")
        if (not card["url"] or method == "repeat" or card["id"] in _VERBATIM
                or (fast and method in {"intent", "context", "hybrid", "lexical"}
                    and not re.search("为什么|解释|换个|详细|来历|分析", query))
                or _llm is None or len(query) > 100
                or re.search(r"多少年|有几年|有多久|年历史|几岁|年了|具体哪[天年]|距今", query)):
            return card
        try:
            reply = _generate(query, card, prior)
            if _grounded(reply, card) and reply != card["text"]:
                # A user asking about a building by its shape does not yet know
                # the campus. Supply the verified name if the paraphrase omitted it.
                if method == "semantic" and card["id"] == "i_library" and "国际" not in reply:
                    reply = "它在广州国际校区。" + reply
                if method == "semantic" and card["id"] == "t_library" and "大学城" not in reply:
                    reply = "它在大学城校区。" + reply
                _recent[reply] = card["id"]
                if len(_recent) > 100:
                    _recent.popitem(last=False)
                return dict(card, text=reply, generated=True)
            return dict(card, fallback=True)
        except Exception as e:
            _STATUS.update(error="Generation: " + type(e).__name__)
            return dict(card, fallback=True)
