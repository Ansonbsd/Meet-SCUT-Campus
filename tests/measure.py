import guide, statistics as st,sys,json,pathlib,platform
from time import perf_counter_ns
cards=guide.cards()
indexed={c["id"]:c for c in cards}
para=[
    ('history','这所学校最初是在哪年创立的？'), ('motto','华工人说的校训是哪几个字？'),
    ('emblem','学校徽章上印的年份有什么讲究？'), ('rename','这所大学过去叫什么名字呀？'),
    ('campuses','学校总共有多少个校区呀？'), ('visit','我不是本校学生，要提前预约参观吗？'),
    ('access','作为游客我能进图书馆自习吗？'), ('apply','想报考本科要去哪里查信息？'),
    ('clubs','课余时间能参加哪些社团呀？'), ('food','午饭去哪儿解决比较好？'),
    ('stairs','请给我讲讲百步梯的来历吧。'), ('steps','百步梯到底有多少级台阶？'),
    ('w_library','老校区看书去哪里呢？'), ('w_metro','去华工本部坐哪条地铁方便？'),
    ('w_food','到了五山有地方吃饭吗？'), ('town','想先看看华工南校区。'),
    ('t_library','大学城那座面向珠江的图书馆长什么样？'), ('t_metro','搭地铁到大学城校区应该在哪下车？'),
    ('gym','亚运会时学校体育馆承办了什么项目？'), ('international','小华，带我逛逛国际校区吧。'),
    ('i_library','外形像博士帽的那座楼叫什么？'), ('i_food','在广州国际校区怎么解决三餐？'),
    ('i_subjects','国际校区能学哪些专业呀？'), ('robot','对机器人感兴趣能去哪儿了解？')
]
context=[
    ('wushan','图书馆呢？','w_library'),('town','怎么去？','t_metro'),('international','食堂呢？','i_food'),
    ('stairs','有多少级？','steps'),('w_library','那大学城呢？','t_library'),('t_library','那国际校区呢？','i_library'),
    ('town','下一站','international'),('international','下一站','wushan')
]
negative=['广州今天的天气如何？','今晚大学城有演出吗？','能帮我写一首诗吗？','华工本科一年学费多少钱？','五山图书馆今天有座位吗？','华工领导的电话是多少？','大学城最近的药店几点营业？','学校附近可以租自行车吗？']
sets={'catalog':[(x["id"],x["question"],None) for x in cards if x["url"]], 'paraphrase':[(k,q,None) for k,q in para],'context':[(k,q,h) for h,q,k in context],'unknown':[('unknown',q,None) for q in negative]}
print(sys.version,platform.platform())
print(len(cards),len(set(c['url'] for c in cards if c['url'])))
for name,rows in sets.items():
    times=[]; correct=0
    for target,q,h in rows:
        history=[dict(role="assistant",content=indexed[h]['text'])] if h else []
        t=perf_counter_ns()
        answer=guide.search(q,history,limit=3)[0]['id']
        times.append((perf_counter_ns()-t)/1e6)
        if target==answer: correct+=1
        else: print(q,target,answer)
    print(name,correct,len(rows),st.median(times))
print(indexed['stairs'],indexed['steps'])
