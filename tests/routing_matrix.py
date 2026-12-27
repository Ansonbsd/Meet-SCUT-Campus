"""Constructed intent checks, not a held-out estimate of real user accuracy."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import guide


def cases():
    topics = {
        "metro":["怎么坐地铁去{}","去{}图书馆坐什么公交","{}的地铁几号线","从地铁怎么去{}","{}图书馆的交通","怎么坐车去{}图书馆","{}哪里下地铁","{}的图书馆坐几号线"],
        "library":["{}图书馆的样子","带我去{}图书馆","给我介绍一下{}的图书馆","想看看{}图书馆","{}的图书管","{}有图书馆吗","{}图书馆有什么特色","{}怎么借书"],
        "food":["{}饭堂在哪儿","去{}吃点什么","{}食堂","{}有什么好吃的","想在{}吃午饭","{}哪里吃饭","{}吃早餐","{}的餐厅在哪"],
        "address":["{}的地址是什么","{}属于哪个区","{}校址在哪","{}的具体位置","{}在哪个城市","{}在广州什么地方","{}多少号路","{}坐落在哪里"],
    }
    for campus,prefix in [('五山','w'),('大学城','t'),('广州国际','i')]:
        for subject,patterns in topics.items():
            for phrase in patterns:
                for suffix in ('','校区'):
                    yield phrase.format(campus+suffix),'unknown' if '怎么借书' in phrase else prefix+'_'+subject
    for subject,qs in {
        'chemical':['我想学化工','介绍一下化工专业','化学工程与工艺学什么'],
        'stairs':['百步梯的设计者','说说百步提','石梯砺步'],
        'unknown':['图书馆现在还有多少座位','今天大学城校区的天气','五山的学费多少','今年寒假放假时间','华工校长邮箱'],
        'visit':['游客怎么预约','校外人员进校需要预约吗','华园出行通怎么用'],
        'building':['十二号楼有哪些故事','12号楼在哪','十二号楼哪年建的'],
        'history':['追溯华工的办学源头','华工的历史','华南理工什么时候建校'],
        'access':['游客可以进图书馆吗','参观范围','图书馆能进吗'],
        'compare':['对比三座图书馆','三个校区的图书馆有什么区别'],
    }.items():
        for q in qs:
            yield q,subject


if __name__=='__main__':
    rows=dict(cases())
    errors=[]
    for q,expect in rows.items():
        got=guide.answer(q)['id']
        if expect!=got:
            errors.append((q,expect,got))
    for row in errors:print(*row)
    print('Matches:',len(rows)-len(errors),'/',len(rows))
    sys.exit(bool(errors))
