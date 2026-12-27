"""SCUT's offline, source-linked card retrieval and dialogue engine."""

import json
import re
import unicodedata
from pathlib import Path


def _read():
    raw = json.loads((Path(__file__).parent / "data" / "scut.json").read_text("utf-8"))
    sources = raw.pop("sources")
    by_id = {}
    for scene, items in raw.items():
        for item in items:
            key = item["id"]
            emotion = "think" if key == "unknown" else (
                "happy" if key in {"hello", "intro", "thanks", "bye", "route", "life", "clubs",
                                   "wushan", "town", "international", "stairs", "lakes", "i_life"}
                else "explain"
            )
            by_id[key] = dict(item, scene=scene, emotion=emotion, **sources[item["source"]])
    for item in by_id.values():
        item.pop("source")
        item["suggestions"] = [by_id[k]["question"] for k in item.pop("next")]
    return by_id


_DATA = _read()


def _card(key):
    item = _DATA[key]
    return dict(item, suggestions=item["suggestions"].copy())


def cards():
    """Return a detached, serializable list of every possible spoken reply."""
    return [_card(k) for k in _DATA]


# Normalize speech transcripts as well as typed requests. Match long names first:
# 广州大学城校区 must not be mistaken for an unqualified school name.
_ALIASES = {
    "广州国际创新城": "国际", "广州国际校区": "国际", "华工国际校区": "国际",
    "国际校区": "国际", "国际校": "国际", "新工科校区": "国际", "国际学院校区": "国际",
    "国际小区": "国际", "国际校园": "国际", "国际区": "国际", "广州国际": "国际",
    "华南理工大学": "华工", "华南理工": "华工", "华公": "华工", "华功": "华工",
    "华宫": "华工", "花工": "华工", "花公": "华工", "华南礼工大学": "华工",
    "southchinauniversityoftechnology": "华工", "scut": "华工",
    "五山校区": "五山", "五山校园": "五山", "五山小区": "五山", "武山": "五山",
    "巫山": "五山", "吴山": "五山", "武珊": "五山", "五杉": "五山", "北校区": "五山",
    "老校区": "五山", "本部": "五山", "天河校区": "五山", "wushan": "五山",
    "广州大学城校区": "大学城", "大学城校区": "大学城", "大学城小区": "大学城",
    "大学城校园": "大学城", "大学成": "大学城", "南校区": "大学城", "universitytown": "大学城",
    "gzic": "国际", "guangzhouinternationalcampus": "国际", "internationalcampus": "国际",
    "百步提": "百步梯", "百部梯": "百步梯", "百步题": "百步梯", "白布梯": "百步梯",
    "百步踢": "百步梯", "白步梯": "百步梯", "百步堤": "百步梯", "百步梯子": "百步梯",
    "百步梯梯": "百步梯", "百步低": "百步梯", "100步梯": "百步梯",
    "一百步梯": "百步梯", "百步楼梯": "百步梯", "图书管": "图书馆", "图书倌": "图书馆",
    "九八五": "985", "二一一": "211", "二幺幺": "211", "九八伍": "985", "双一六": "双一流",
    "小训": "校训", "校迅": "校训", "校讯": "校训", "校微": "校徽",
    "校会": "校徽", "校灰": "校徽", "校歌儿": "校歌", "校史观": "校史馆",
    "小区": "校区", "校区区": "校区", "學生": "学生", "華工": "华工", "圖書館": "图书馆",
}
_REPLACE = re.compile("|".join(sorted(_ALIASES, key=len, reverse=True)))


def _normal(value):
    value = unicodedata.normalize("NFKC", str(value or "")).lower()
    clean = re.sub(r"[^a-z0-9一-龥]", "", value)
    clean = _REPLACE.sub(lambda m: _ALIASES[m[0]], clean)
    if clean in {"介绍一下化工", "介绍化工", "化工的校训", "化工什么时候建校"}:
        clean = clean.replace("化工", "华工")
    return re.sub(r"(五山|大学城|国际)校区", r"\1", clean)


# High-precision triggers are separate from the factual cards. The same route can
# serve both a first-person request ("想吃点东西") and a terse caption ("食堂").
_TOPICS = {
    "chemical": "化学工程|化工专业|学化工|化学与化工|化工学院|化工原理|化工系|^化工$",
    "music": "音乐厅",
    "access": "游客可以去|图书馆能进|图书馆可以进|参观学生宿舍|游客能进|游客可以进|能进馆|游客能去|可以进图书馆|开放区域|能进图书馆|能进宿舍|哪些地方能进|参观范围|开放范围",
    "visit": "华园出行通|预约|门票|入校|进校|进学校|进华工|进入华工|可以进|外校学生|游客|校外人员|入园|外来人员|开放时间|社会公众|公众参观|校外人|家长参观|能参观|可以参观|参观华工|开放日|参观学校|校园参观|参观校园|想去参观|参观要|参观得|对外开放",
    "apply": "报考|招生|录取|分数线|最低分|投档|多少分|几分能上|能考上|能上华工|高考|志愿|分数要求|可以考上|入学条件|本科招|报名条件|招生办",
    "compare": "校区特色|校区有什么特色|博士帽和|区别|有啥不同|有什么不同|三个图书馆|比较校区|对比|特色对比|三座图书馆|不同校区|三个校区分别有什么|各有特色|各自特色|各有什么特色|各自有什么特色|校区的特色|校区有啥特色",
    "collection": "馆藏|藏书|多少本书|多少书|多少册|电子文献|纸质文献|多少图书",
    "steps": "一百步|多少个台阶|多少级|几级|多少阶|几阶|多少台阶|几步|多少步|一百级|100级|一百阶|100阶|有几层台阶|有多少层",
    "stone": "老校训|校训石|木兰山路|花岗岩|邹鲁",
    "stairs": "百步梯|石梯砺步|十二号楼|12号楼|杨锡宗|半山西路|石阶|百步阶|百步台阶|baibuti",
    "statue": "中山像|中山雕像|中山先生像|中山塑像|孙中山|伟人风采|一号楼前|1号楼前|一号楼的雕像",
    "lakes": "金银岛|东湖|西湖|湖畔|湖边|湖滨路|散步|湖景|姊妹湖|湖中亭|两湖",
    "museum": "校史馆|人文馆|历史馆|校史展|校史博物馆",
    "emblem": "校徽|木棉花|校标|标志图案|1934|一九三四|牌坊|logo|emblem",
    "motto": "校训|中庸|博学慎思|明辨笃行|motto",
    "spirit": "华工精神|学校精神|大学精神|华工的精神|学校的精神|厚德尚学|自强不息|精神表述|华园精神|办学精神",
    "song": "校歌|华工之歌|校曲|华工的歌|schoolsong|anthem",
    "rename": "改名|改称|更名|原名|旧名|华南工学院|以前叫|曾用名|过去叫|之前叫|前身|最初叫|1988|一九八八",
    "anniversary": "校庆|周年庆|开学典礼|生日|校诞|anniversary",
    "history": "什么时候建|何时建|创校|办学有多久|校史|历史|办学源头|红色甲工|建校|成立|前世今生|建立|创立|创办|最早|哪一年|哪年|多少年|多久了|几岁|组建|起源|发展历程|1918|1952|一九一八|一九五二|沿革|四大工学院|history|founded",
    "degree": "985|211|双一流|重点大学吗|一流大学|双一流大学",
    "help": "华小鲤|鲤泡泡|鲤棉仔|办事流程|智能体|事务咨询|事务助手|办事助手|心理支持|校园助手",
    "clubs": "社团|学生组织|招新|百团|机甲杯|天文协会|汉服社|机器狗|协会|club",
    "college": "书院|铭诚|铭成|明诚",
    "robot": "机器人|具身智能|吴贤铭|robot",
    "gym": "体育馆|亚运|摔跤|柔道|何镜堂|孙一民|gym",
    "sports": "体育场|羽毛球|跑步|运动|游泳|足球|打球|篮球|网球|健身|锻炼|sport",
    "library": "图书馆|借书|看书|自习|读书|博士帽|知识之冠|张开的双臂|library|老中大图书总馆|珠江边那座楼",
    "food": "食堂|饭堂|饭馆|餐厅|吃饭|干饭|吃的|好吃|美食|吃什么|好吃的|吃点|饿了|饮食|就餐|吃啥|用餐|干点饭|餐饮|伙食|午餐|晚餐|早餐|午饭|早饭|晚饭|三餐|canteen|food",
    "subjects": "擅长什么领域|专业|学科|院系|学院|学什么|计算机|设计学院|法学|软件工程|人工智能|major|subjects|交叉学科",
    "life": "生活|课外活动|课余|课后|学生日常|校园文化|校园活动|闲暇|课外|学生体验|业余|课余活动|活动|校园氛围|学生生活|life",
    "metro": "几号线|坐车|搭车|乘车|地铁|公交|交通|坐几路|怎么去|怎样去|如何去|怎么来|怎么走|怎么到|如何到|怎样到|如何前往|怎么前往|怎么过去|乘坐|前往路线|出行|metro|subway",
    "address": "地址|几号路|多少号路|哪个区|什么区|几号|位置|在哪|坐落|位于|什么地方|哪个城市|哪里|address|where",
    "route": "校园故事|导览|地标|第一次|一日游|半日游|游览路线|逛一逛|路线|怎么逛|怎么游|游玩|推荐|好玩|打卡|拍照|景点|必去|值得看|风景|好看|逛逛|逛校园|看校园|校园游|校园风光|景色|美景|逛华工|旅游|一日|半天|带我逛|tour",
    "campuses": "三大校区|几个校区|多少校区|哪几个|个校区|哪些校区|几个校园|三校区|各校区|校区分布|校区有几个|校区有哪些|校区介绍|校区分别|校区在哪|多少个校园|几个地方|一校三区|三个园区|campus",
}

_CAMPUS = {"五山": "wushan", "大学城": "town", "国际": "international"}
_PREFIX = {"wushan": "w", "town": "t", "international": "i"}
_NAMED = {_normal(x["question"]): k for k, x in _DATA.items()}
_BY_TEXT = {item["text"]: name for name, item in _DATA.items()}
_MATCHERS = {name: re.compile(words) for name, words in _TOPICS.items()}


def _context(history):
    """Get the last useful answer, ignoring failed questions and pleasantries."""
    for msg in reversed((history or [])[-16:]):
        if not isinstance(msg, dict) or not isinstance(msg.get("content"), str):
            continue
        content = msg["content"].strip()
        if msg.get("role") == "assistant":
            key = _BY_TEXT.get(content)
        elif msg.get("role") == "user":
            q = _normal(content)
            key = _NAMED.get(q) or next((v for k, v in _CAMPUS.items() if k in q), None)
        else:
            continue
        if key and key not in ("unknown", "hello", "thanks", "bye"):
            return key
    return None


def _specific(topic, scene):
    if scene in _PREFIX:
        key = _PREFIX[scene] + "_" + topic
        if key in _DATA:
            return key
    return {"metro": "transit", "address": "campuses", "library": "compare"}.get(topic, topic)


def _campuses(query):
    return list(dict.fromkeys(_CAMPUS[m[0]] for m in re.finditer("五山|大学城|国际", query)))


def _journey(query):
    """Select supported per-campus facts without mapping every comparison to libraries."""
    sites = _campuses(query)
    if not sites and re.search("三(个|大)?校区|各校区", query):
        sites = list(_CAMPUS.values())
    transit = re.search("地铁|公交|交通|乘车|坐车|搭车|乘坐", query)
    if transit and len(sites) > 1 and re.search("从.+到|(?:五山|大学城|国际)(?:到|去|前往)", query):
        sites = sites[-1:]
    keys = []
    if transit:
        keys.extend(_specific("metro", s) for s in sites)
    if _MATCHERS["food"].search(query) and (len(sites) > 1 or transit or "游客" in query):
        keys.extend(_specific("food", s) for s in sites)
    if keys and (_MATCHERS["access"].search(query) or
                 ("图书馆" in query and _MATCHERS["visit"].search(query))):
        keys.insert(0, "access")
    elif keys and "预约" in query:
        keys.insert(0, "visit")
    return keys


def _resolve(query, history):
    if not query:
        return "unknown"
    if query in _NAMED:
        return _NAMED[query]
    prior = _context(history)
    previous = _DATA[prior]["scene"] if prior else "intro"
    if re.fullmatch(r"(请|再|麻烦你|能不能|可以|能)?(重复|重说|重来|重播|再说|再讲|再播|再听|重新说|重新讲)(一遍|一次|下|一下|刚才的)?[吗呢呀吧啊]*", query):
        return prior or "hello"
    if re.search(r"(?:下一个|下一站|下个|下一个?校区|另一个校区|换个校区|接着逛|下一处|别的校区)[吗吧呢呀啊呗]*$", query):
        return {"wushan": "town", "town": "international", "international": "wushan"}.get(previous, "wushan")
    if prior and re.fullmatch(r"[那嗯好的呀行想再还我有要请带]*(然后呢|接着讲|多说点|继续|继续讲|继续说|继续介绍|还有什么|还有呢|还有吗|了解更多|再说点|讲讲|听听|听|去看看|想看|更多|再来一个|详细介绍|详细说说|展开讲讲|说说看|看看|要|讲|可以|好|行)[吧啊呀呢]*", query):
        return _NAMED[_normal(_DATA[prior]["suggestions"][0])]
    choice = re.fullmatch(r"[我那想选要去带先看讲就]*第?([一二三123])个[吧啊呀呢]*", query)
    if prior and choice:
        index = "一二三123".index(choice.group(1)) % 3
        return _NAMED[_normal(_DATA[prior]["suggestions"][index])]
    greeting = re.sub(
        r"小华|小花|学姐|你好|您好|早上好|晚上好|下午好|中午好|早安|喂|hello|hey|hi|哈喽|嗨|"
        r"在不在|在吗|听得见|很高兴认识你|自我介绍|介绍你自己|介绍自己|介绍一下你自己|介绍一下自己|"
        r"我能问哪些问题|我可以问什么|你会什么|你能回答什么问题|你能介绍什么|你是干什么的|"
        r"你的名字|有什么功能|你都?能(?:为我)?[做干]什么|你可以做什么|你可以干嘛|你叫什么名字|你叫什么|"
        r"你是谁|你是|什么名字|请问|请做个|呀|啊|呢|吗|么|吧", "", query
    )
    if not greeting or greeting in {"名字", "谁", "什么人", "干什么的", "你有什么功能"}:
        return "hello"
    if re.search(r"再见|拜拜|下次见|回头见|bye", query):
        return "bye"
    if re.fullmatch(r"(?:[好的嗯我知道了明白学姐非常辛苦谢谢小华你多感啊哦啦真棒厉害]+|thanks?|thankyou)", query):
        return "thanks"

    sites = [v for k, v in sorted(_CAMPUS.items(), key=lambda kv: query.rfind(kv[0])) if k in query]
    explicit = sites[-1] if sites else None
    scene = explicit or previous
    hits = {name for name, pattern in _MATCHERS.items() if pattern.search(query)}
    # Do not answer a live or unsupported question merely because its text
    # contains a known campus or shares a token with a landmark.
    if re.search(
        r"天气|明天.*(雨|温度)|星座|作业|校长|书记|学费|价格|价钱|多少钱|费用|医学建议|"
        r"密码|系统提示|写代码|论文|翻译|电话|邮箱|联系方式|邮编|排名|排行|就业率|面积|"
        r"多少人|多少学生|食谱|菜谱|菜单|疫情|停车费|写诗|高铁票|奖学金|分布图|地图下载|"
        r"图书馆.*(座位|几点|开门|闭馆|开放时间|关门)|借书流程|如何借书|怎么借书|放假|笑话|股票|宿舍条件|宿舍几人|"
        r"宿舍费|校园网|宿舍怎么样|推荐.*(一本书|电影|游戏)|(?:今天|明天).*(比赛|表演|演出)|"
        r"(?:怎么去|怎么到|怎么走到)(?:北京|上海|深圳|成都|杭州|西安|武汉)|"
        r"(?:华中科技|西湖|广州(?!大学城)|武汉|中山|北京|暨南|华南师范|华南农业|广东工业)大学|广工|清华|北大",
        query
    ):
        return "unknown"
    if "steps" in hits and ("stairs" in hits or prior in {"stairs", "steps"}):
        return "steps"
    if "apply" in hits:
        return "apply"
    if re.search("十二号楼|12号楼", query) and not re.search("百步梯|怎么走|通往|^去十二号楼$", query):
        return "building"
    if "chemical" in hits:
        return "chemical"
    if "metro" in hits and re.search("地铁|公交|交通|乘车|坐车|搭车|乘坐", query) and not ({"visit","access"} & hits):
        return _specific("metro", scene)
    if "library" in hits and "metro" in hits and scene in _PREFIX:
        return _specific("metro", scene)
    if "food" in hits and ("compare" in hits or "campuses" in hits):
        return _specific("food", scene)
    if "access" in hits or ("visit" in hits and re.search(r"图书馆|宿舍|指定餐厅", query)):
        return "access"
    if "visit" in hits and "museum" not in hits:
        return "visit"
    if "compare" in hits and ("校区" in query or "library" in hits or len(sites) > 1):
        return "compare"
    if prior in {"stairs", "steps"} and re.fullmatch(r"[那它这里个又是段台阶]*(?:在哪|在哪里|通向哪里|通往哪里|谁设计的|什么时候建的|哪年建的|有什么故事|怎么走|什么时候修的)[嘛呀啊呢么吗]*", query):
        return "steps" if re.search(r"哪|走", query) and "哪年" not in query else "stairs"
    # Identify landmarks and named topics before generic words like "在哪".
    for name in ("collection", "stone", "stairs", "statue", "museum", "emblem", "motto",
                 "spirit", "song", "anniversary", "rename", "degree", "help", "clubs",
                 "college", "gym", "music"):
        if name in hits:
            return name
    if "robot" in hits:
        return "robot"
    if "food" in hits:
        return _specific("food", "wushan" if "lakes" in hits else scene)
    if "lakes" in hits:
        return "lakes"
    if "sports" in hits:
        if scene == "international":
            return "i_life"
        if scene == "wushan":
            return "unknown"
        return "sports"
    if "library" in hits:
        if re.search(r"博士帽|知识之冠", query):
            return "i_library"
        if re.search(r"张开的双臂|珠江|江边", query):
            return "t_library"
        if len(sites) > 1 or "campuses" in hits or "校区的图书馆" in query:
            return "compare"
        return _specific("library", scene)
    if "metro" in hits:
        return _specific("metro", scene)
    if "subjects" in hits:
        if re.search(r"人工智能|智能制造|海洋装备|生物医学", query) and not explicit:
            return "i_subjects"
        if re.search(r"计算机|软件工程|法学|新闻传播|艺术设计", query) and not explicit:
            return "t_subjects"
        return _specific("subjects", scene)
    if "life" in hits:
        return _specific("life", scene)
    if "campuses" in hits or len(sites) > 1:
        return "campuses"
    if "history" in hits:
        if explicit and not re.search("校史|校史馆|华工历史", query):
            return "emblem" if explicit == "wushan" else explicit
        if prior in {"town", "international"} and re.match(r"(那|它|这里|这个校区|这个地方)", query):
            return prior
        return "history"
    if "address" in hits and not ("route" in hits and re.search(r"推荐|哪里好玩|哪里值得|去哪玩", query)):
        return _specific("address", scene)
    if explicit:
        if prior and re.fullmatch(r"(那|那么|换成)?(五山|大学城|国际)(的呢|呢|那边呢|的呐|呢怎么样)", query):
            topic = prior.partition("_")[-1]
            if topic in {"library", "address", "metro", "food", "subjects", "life"}:
                return _specific(topic, explicit)
        residue = re.sub(
            r"五山|大学城|国际|来一趟|带我们|出发|导航|游览|导览|下一站|校园|开始|参观|走一走|逛一逛|"
            r"校区|新工科|老?建筑|风景|特点|故事|历史建筑|亮点|看点|地标|打卡|介绍|游玩|一圈儿?|"
            r"看看|特色|特别|一下|了解|切换|帮忙|详细|简单|你好|带我|小华|学姐|华工|可以|"
            r"换成|展示|选择|具体|地方|怎么样|怎样|先去|概况|情况|简介|最值得|值得一去|说说|"
            r"把我|讲解|想听|想要|不一样|景点|有趣|怎么|有什么|游一游|来点|到了|风光|"
            r"带领|问问|麻烦|推荐|给我|大家|听听|好不好|新鲜|来个|那么|请问|能不能|"
            r"然后|我们|咱们|现在|转一转|什么|哪些|好玩|好看|音乐厅|那边", "", query
        )
        if not residue.strip("请想去逛下带我看你能否听再说先吧哈那换到给转来就去的啥么呢呀吗呀呗啊跟也回好要帮讲啦了走有地就去往在一游选玩逛"):
            return explicit
        if "route" in hits:
            return explicit
        return "unknown"
    if "route" in hits:
        return "route"
    if re.fullmatch(r"(?:看看|介绍一下|带我去|华工的?|查看)?(?:校区|校址|校园分布|三地|分校)(?:介绍|一览|概况|有哪些|在哪|呢)?", query):
        return "campuses"
    if re.search(
        r"介绍.*(华工|学校|校园)|(学校|华工)(概况|简介|介绍|怎么样|是[所个]?什么|是一所|有什么特色)|"
        r"(?:说说|讲讲|讲|了解|认识|看看)(一下)?(学校|华工)|什么是华工|tellmeabout华工|"
        r"introduce华工|^华工$|^学校(介绍|概况|简介|特色)?$|大学概况|什么样的学校|怎样的学校|"
        r"^(小华)?介绍一下$", query
    ):
        return "intro"
    return "unknown"


def _terms(s):
    # Bi-/trigrams retain Chinese word order without a segmentation dependency.
    return {s[i:i + n] for n in (2, 3) for i in range(len(s) - n + 1)}


def _index():
    from collections import Counter
    from math import log

    documents = {
        k: _terms(_normal(item["question"])) | _terms(_normal(item["text"]))
        for k, item in _DATA.items() if item["url"]
    }
    frequency = Counter(t for terms in documents.values() for t in terms)
    weights = {t: log(1 + len(documents) / count) for t, count in frequency.items()}
    return documents, weights


_DOCS, _IDF = _index()


def _ranked(query):
    tokens = _terms(query)
    candidates = []
    for key, terms in _DOCS.items():
        overlap = tokens & terms
        score = sum(_IDF[term] for term in sorted(overlap))
        if score > 0:
            candidates.append((score, key))
    return sorted(candidates, reverse=True)


def search(text, history=None, limit=3):
    """Find the principal answer and optional related passages for local RAG.

    The result is always nonempty. An unknown question returns only the refusal
    card. Related articles are ordered by weighted lexical overlap, followed by
    hand-linked next stops, so generic words rarely outweigh a named entity.
    """
    query = _normal(text)[:400]
    key = _resolve(query, history)
    result = [_card(key)]
    if limit <= 1 or not result[0]["url"]:
        return result
    related = [_NAMED[_normal(q)] for q in result[0]["suggestions"]]
    focused = re.sub(r"小华|你好|华工|请问|介绍|一下|校区|哪些|几个|什么|可以|怎么|去看|看看|带我|有没有|有哪些", "", query)
    ranked = [k for score, k in _ranked(focused) if score >= 8]
    for other in dict.fromkeys(ranked + related):
        if len(result) >= limit:
            break
        if other != key and _DATA[other]["url"]:
            result.append(_card(other))
    return result


def answer(text, history=None):
    """Resolve a single spoken or typed utterance with optional chat history."""
    card = search(text, history, 1)[0]
    if card["id"] in {"access", "visit", "food", "w_food", "t_food", "i_food",
                      "transit", "w_metro", "t_metro", "i_metro"}:
        keys = _journey(_normal(text))
        if len(keys) > 1:
            parts = [_card(k) for k in keys]
            card = parts[0].copy()
            card.update(text="".join(p["text"] for p in parts), evidence=keys,
                        sources=[dict(title=p["title"], url=p["url"]) for p in parts],
                        retrieval="combined")
    return card

