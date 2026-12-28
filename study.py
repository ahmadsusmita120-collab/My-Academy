"""Offline study planner. Extra data is keyed by stable lesson IDs, never by row or day."""
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import date, timedelta
from math import ceil
from urllib.parse import urlsplit

from academy import calendar, check, fa, integer, uid, valid_id
from catalog import VIDEO, AUDIO, ext, local_path, safe_relative

KINDS = {'book':'کتاب کاغذی', 'notes':'جزوهٔ کاغذی', 'pdf':'کتاب یا جزوهٔ PDF',
         'notebook':'تمرین دفتر', 'exam':'امتحان', 'task':'تکلیف', 'project':'پروژه',
         'past':'نمونه‌سؤال', 'video':'فیلم یا صدای محلی', 'link':'آموزش با لینک'}
PAGED = {'book','notes','pdf'}
RATINGS = ['هنوز نسنجیدم','متوجه نشدم','نیاز به تمرین دارم','بلدم']
DAY = timedelta(days=1)


def empty_study():
    return dict(budget=0, items=[], managed=[], grades={}, marks={})


def new_item(lid, kind, title, *, first=1, last=1, minutes=2, due='', source=''):
    # value counts finished pages or minutes. A viewed PDF page is a separate bookmark.
    return dict(id=uid(), lesson=lid, kind=kind, title=title, source=source,
                first=first, last=last, minutes=minutes, due=due,
                value=0, stamp='', effort=0, enabled=True)


def length(item):
    if item['kind'] in PAGED:
        return item['last'] - item['first'] + 1
    return 1 if item['kind']=='exam' else item['minutes']


def rating(level=0, question='', day=None):
    today = day or date.today()
    gap = {1:1, 2:2}.get(level)
    return dict(level=level, question=question,
                next=(today+DAY*gap).isoformat() if gap else '',
                last=today.isoformat() if level else '')


def set_progress(item, value, day=None):
    """Update an explicit checkpoint. Recording progress never inflates timer statistics."""
    check(integer(value,0,length(item)))
    stamp = (day or date.today()).isoformat()
    rate = item['minutes'] if item['kind'] in PAGED else int(item['kind']!='exam')
    spent = item['effort'] if stamp==item['stamp'] else 0
    return dict(item, value=value, stamp=stamp,
                effort=max(0,spent+(value-item['value'])*rate))


def checked_date(value):
    check(type(value) is str)
    if value:
        d = date.fromisoformat(value)
        check(d.isoformat()==value and 1900<=d.year<=2200)


def check_source(kind, source):
    check(isinstance(source,str) and len(source)<=32767)
    if kind=='link':
        parsed = urlsplit(source)
        if (parsed.scheme!='https' or not parsed.hostname or parsed.username is not None
                or parsed.password is not None or '\\' in source or any(c.isspace() or ord(c)<32 for c in source)):
            raise ValueError('لینک کامل با https و بدون نام کاربری یا رمز وارد کن.')
        _ = parsed.port
    elif kind in ('pdf','video') or (kind in ('past','task','project','notebook') and source):
        f = local_path(source)
        safe_relative(f.name)
        if ext(source) not in (VIDEO|AUDIO if kind=='video' else {'pdf','jpg','jpeg','png','webp','txt'}):
            raise ValueError('نوع فایل برای این منبع مناسب نیست.')
    else:
        check(not source)


def validate_study(s, ids):
    check(type(s) is dict and s.keys()==empty_study().keys() and integer(s['budget'],0,1440))
    check(type(s['managed']) is list and all(x in ids for x in s['managed'])
          and len(s['managed'])==len(set(s['managed'])))
    check(type(s['items']) is list and len(s['items'])<=100000)
    seen=set()
    keys = new_item('','','').keys()
    for a in s['items']:
        check(type(a) is dict and a.keys()==keys and valid_id(a['id']) and a['id'] not in seen
              and a['lesson'] in ids and a['kind'] in KINDS)
        seen.add(a['id'])
        check(type(a['title']) is str and a['title'].strip() and len(a['title'])<=250
              and type(a['enabled']) is bool and (a['enabled'] or a['kind'] in ('video','link')))
        check(integer(a['first'],1,1000000) and integer(a['last'],a['first'],1000000)
              and integer(a['minutes'],1,1440) and integer(a['value'],0,length(a))
              and integer(a['effort'],0,1440000000))
        checked_date(a['stamp'])
        checked_date(a['due'])
        check(a['kind']!='exam' or bool(a['due']))
        check_source(a['kind'],a['source'])
    check(type(s['grades']) is dict and type(s['marks']) is dict)
    for k,g in s['grades'].items():
        check(k in ids and type(g) is dict and g.keys()==rating().keys()
              and integer(g['level'],0,3) and type(g['question']) is str and len(g['question'])<=500)
        checked_date(g['last'])
        checked_date(g['next'])
        check(bool(g['next'])==(g['level'] in (1,2)))
    for k,page in s['marks'].items():
        check(type(k) is str and 0<len(k)<=33000 and integer(page,1,1000000))
    return s


def study_days(start, end, days):
    """Number of allowed dates in [start,end), without materializing a long calendar."""
    weeks, rest = divmod(max(0,(end-start).days),7)
    return weeks*len(days) + sum((start.weekday()+2+i)%7 in days for i in range(rest))


def suggestion(remaining, day, exam, days):
    sessions = study_days(day,exam,days) if exam else 1
    # Reserve the last available session when at least two sessions remain.
    return ceil(remaining/max(1,sessions-1))


def span(first,last):
    return fa(f'صفحهٔ {first}' if first==last else f'صفحه‌های {first} تا {last}')


@dataclass
class Work:
    pid: str
    lid: str
    name: str
    title: str
    kind: str
    minutes: int
    due: date | None
    target: int
    detail: str = ''
    item_id: str = ''


@dataclass
class Agenda:
    day: date
    used: int = 0
    work: list = field(default_factory=list)
    events: list = field(default_factory=list)
    deferred: int = 0
    shortfall: int = 0

    @property
    def minutes(self):
        return sum(w.minutes for w in self.work)


def forecast(data, start=None, count=1):
    """Simulate from actual progress. Never reschedule by overwriting a user's calendar."""
    today = start or date.today()
    s = data['study']
    budget = s['budget'] or 1440
    managed = set(s['managed'])
    grades = s['grades']
    by_lesson = defaultdict(list)
    for item in s['items']:
        by_lesson[item['lesson']].append(item)
    courses = []
    remaining = {}
    actual, estimated = defaultdict(int), defaultdict(int)
    key = today.isoformat()
    for rec in data['plans']:
        p, ts = rec['config'],rec['lessons']
        begin = date.fromisoformat(p['start'])
        for t, scheduled in zip(ts,calendar(p,len(ts))):
            lid = t['id']
            logged = t['logged'].get(key,0)//60 + t['manual'].get(key,0)
            actual[lid] += logged
            for item in by_lesson[lid]:
                if item['stamp']==key:
                    estimated[lid] += item['effort']
                remaining[item['id']] = length(item)-item['value']
            native = lid not in managed and t['status']!=2
            if native:
                # Only time logged today counts against today's budget. Previously
                # logged minutes still reduce the remaining work for a long lesson.
                prior = sum(t['logged'].values())//60+sum(t['manual'].values())-logged
                duration=t['duration'] or p['duration']
                remaining[lid] = max(0,(duration-prior if prior<duration else duration)-logged)
            if native or lid in grades or by_lesson[lid]:
                courses.append((p,t,scheduled,begin))
    used = sum(max(actual[k],estimated[k]) for k in actual)
    reviewed=set()
    result=[]
    for offset in range(count):
        day=today+offset*DAY
        a=Agenda(day,0 if offset else used)
        result.append(a)
        options=[]
        offered=defaultdict(int)
        for p,t,scheduled,begin in courses:
            lid=t['id']
            items=by_lesson[lid]
            grade=grades.get(lid,{})
            weak={1:0,2:1}.get(grade.get('level'),2)
            allowed=day>=begin and (day.weekday()+2)%7 in p['days']
            exams=[]
            for item in items:
                if item['due'] and item['enabled']:
                    due=date.fromisoformat(item['due'])
                    if due==day or (not offset and due<day and remaining[item['id']]):
                        a.events.append((due,p['id'],p['name'],item))
                    if (item['kind']=='exam' or item['kind'] in PAGED) and due>day and (
                            item['kind'] in PAGED or remaining[item['id']]):
                        exams.append(due)
            if not allowed:
                continue
            exam=min(exams,default=None)

            def offer(kind, title, units, rate, deadline=None, *, item=None, reserve=False, urgent=False):
                # Ordered by urgency, closest deadline and reported difficulty. Never split a page.
                priority=(0 if urgent or (deadline and deadline<=day) else 1,
                          deadline or date.max, weak, 0 if kind=='review' else 1,
                          scheduled if kind=='lesson' else date.min)
                options.append((priority,p,t,kind,title,units,rate,deadline,item,reserve))

            for item in items:
                k=item['kind']
                left=remaining[item['id']]
                if not left or not item['enabled'] or k=='exam':
                    continue
                due=date.fromisoformat(item['due']) if item['due'] else exam
                if k in PAGED:
                    rate=item['minutes']
                    sessions=study_days(day,due,p['days']) if due else 0
                    if not offset and item['stamp']==key and item['effort']:
                        # After a checkpoint the next offer starts on the next study day.
                        if due and sessions<=1:
                            a.shortfall+=left*rate
                        continue
                    units=(suggestion(left,day,due,p['days']) if due
                           else min(left,max(1,p['duration']//rate)))
                    offer(k,item['title'],units,rate,due,item=item,reserve=bool(due and sessions<=1),
                          urgent=bool(due and sessions<=2))
                else:
                    offer(k,item['title'],left,1,due,item=item,urgent=bool(due and due<=day+DAY))
            final = exam and day<exam and study_days(day,exam,p['days'])==1
            due_review = grade.get('next') and date.fromisoformat(grade['next'])<=day
            if (final or (due_review and lid not in reviewed)) and grade.get('last')!=day.isoformat():
                offer('review',('جمع‌بندی پیش از امتحان' if final else 'مرور دوباره')+' · '+t['title'],
                      1,5,day,urgent=True)
            if lid in remaining and remaining[lid] and scheduled<=day and offered[p['id']]<p['pace']:
                offered[p['id']]+=1
                offer('lesson',t['title'],remaining[lid],1,exam)

        free=max(0,budget-a.used)
        for _,p,t,k,title,units,rate,due,item,risk in sorted(options,key=lambda row:row[0]):
            take=min(units,free//rate)
            if take<units:
                a.deferred+=(units-take)*rate
                if risk or (due and due<=day+DAY):
                    a.shortfall+=(units-take)*rate
            if not take:
                continue
            lid=t['id']
            target=take
            detail=''
            if item:
                iid=item['id']
                previous=length(item)-remaining[iid]
                target=previous+take
                remaining[iid]-=take
                if k in PAGED:
                    detail=span(item['first']+previous,item['first']+target-1)
                elif target<length(item):
                    detail=fa(f'تا دقیقهٔ {target} از {length(item)}')
            elif k=='lesson':
                remaining[lid]-=take
                if remaining[lid]:
                    detail='بخشی از درس'
            else:
                detail=grades.get(lid,{}).get('question','') or 'بدون نگاه به منبع توضیح بده.'
                reviewed.add(lid)
            a.work.append(Work(p['id'],lid,p['name'],title,k,take*rate,due,target,
                               detail,item['id'] if item else ''))
            free-=take*rate
        a.events.sort(key=lambda e:e[0])
    return result
