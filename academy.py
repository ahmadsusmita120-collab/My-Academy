"""Local learning paths. A lesson's identity is independent of its place on the calendar."""
import json
import os
import sqlite3
import tempfile
from collections import Counter
from datetime import date, datetime, timedelta
from pathlib import Path, PurePosixPath
from uuid import uuid4
import re

import jdatetime

from catalog import MODES, local_path, safe_relative
from subjects import TITLES, match

BUNDLE = Path(__file__).resolve().parent
DAYS = ['شنبه','یکشنبه','دوشنبه','سه‌شنبه','چهارشنبه','پنجشنبه','جمعه']
STATUS = ['باقی‌مانده','در حال انجام','انجام‌شده']
LEGACY_SCHEMA = 'academy.public/1'
SCHEMA = 'academy.public/2'
MAX_SIZE = 128*1024*1024


def fa(value):
    return str(value).translate(str.maketrans('0123456789','۰۱۲۳۴۵۶۷۸۹'))


def jalali(d):
    return fa(jdatetime.date.fromgregorian(date=d).strftime('%Y/%m/%d'))


def datestr(d):
    return DAYS[(d.weekday()+2)%7]+'   '+jalali(d)+'    ·    \u200e'+d.isoformat()


def minute(s):
    return int(s[:2])*60+int(s[3:])


def clock(m):
    return fa(f'{(m//60)%24:02}:{m%60:02}')


def uid():
    return uuid4().hex


def new_plan():
    return dict(id=uid(), name='',goal='',badge='auto',start=date.today().isoformat(),
                days=[], time='',duration=0, pace=1, dinner=False, out='20:30',back='21:30',
                roots=[], focus=dict(work=90,rest=15,sound=True), reviews={})


def lesson(title, section='', root='', path=''):
    return dict(id=uid(), title=title, section=section, root=root, path=path,
                status=0, note='', manual={}, logged={}, time='', duration=0)


def check(ok):
    if not ok:
        raise ValueError('اطلاعات ناقص است یا با این نسخه سازگار نیست.')


def integer(x,a,b):
    return type(x) is int and a<=x<=b


def valid_time(t):
    return type(t) is str and bool(re.fullmatch(r'(?:[01][0-9]|2[0-3]):[0-5][0-9]',t))


def valid_id(key):
    return type(key) is str and bool(re.fullmatch('[a-f0-9]{32}',key))


def validate_plan(p):
    check(p.keys()==new_plan().keys() and valid_id(p['id']))
    check(isinstance(p['name'],str) and p['name'].strip() and len(p['name'])<=100)
    check(isinstance(p['goal'],str) and p['badge'] in TITLES)
    check(1900<=date.fromisoformat(p['start']).year<=2200)
    check(isinstance(p['days'], list) and p['days'] and all(integer(i,0,6) for i in p['days'])
          and len(set(p['days']))==len(p['days']))
    check(integer(p['pace'],1,50) and integer(p['duration'],1,720) and p['duration']*p['pace']<=1440)
    check(isinstance(p['roots'],list) and isinstance(p['reviews'],dict))
    check(p['time']=='' or valid_time(p['time']))
    check(type(p['dinner']) is bool and valid_time(p['out']) and valid_time(p['back']))
    if p['dinner']:
        check(p['time'] and 0<(minute(p['back'])-minute(p['out']))%1440<=360)
    f = p['focus']
    check(f.keys()=={'work','rest','sound'} and integer(f['work'],1,240)
          and integer(f['rest'],1,90) and type(f['sound']) is bool)
    roots = set()
    paths = set()
    for r in p['roots']:
        check(r.keys()=={'id','path','label','files','mode'} and valid_id(r['id']) and r['id'] not in roots)
        folder = local_path(r['path'])
        check(folder.name and folder not in paths and isinstance(r['label'],str) and r['label'].strip())
        check(integer(r['mode'],0,len(MODES)-1) and type(r['files']) is list)
        roots.add(r['id'])
        paths.add(folder)
        for rel in r['files']:
            safe_relative(rel)
    for key,v in p['reviews'].items():
        check(re.fullmatch(r'[wm]\d{1,7}',key) and v.keys()=={'goal','project','note','score'}
              and all(isinstance(v[x],str) for x in ('goal','project','note'))
              and integer(v['score'],-1,10))


def validate(data):
    from study import validate_study
    fields={'format','active','plans'}
    if data['format']==SCHEMA:
        fields.add('study')
    check(data.keys()==fields and data['format'] in (LEGACY_SCHEMA,SCHEMA) and isinstance(data['plans'],list))
    seen = set()
    names = set()
    plans = set()
    for record in data['plans']:
        check(record.keys()=={'config','lessons'})
        p,ts = record['config'],record['lessons']
        validate_plan(p)
        check(p['id'] not in plans and p['name'].strip().casefold() not in names)
        plans.add(p['id'])
        names.add(p['name'].strip().casefold())
        roots = {x['id'] for x in p['roots']}
        links = set()
        check(isinstance(ts,list) and 0<len(ts)<=100000)
        calendar(p,len(ts))
        for t in ts:
            check(t.keys()==lesson('').keys() and valid_id(t['id']) and t['id'] not in seen)
            seen.add(t['id'])
            check(all(isinstance(t[k],str) for k in ('title','note','section','root','path'))
                  and t['title'].strip() and integer(t['status'],0,2) and isinstance(t['manual'],dict)
                  and integer(t['duration'],0,720) and (t['time']=='' or valid_time(t['time'])))
            if t['root'] or t['path']:
                safe_relative(t['path'])
                key = (t['root'],t['path'].casefold())
                check(t['root'] in roots and key not in links)
                links.add(key)
            for d,v in t['manual'].items():
                check(date.fromisoformat(d).isoformat()==d and integer(v,0,1440))
            for d,v in t['logged'].items():
                check(date.fromisoformat(d).isoformat()==d and integer(v,0,10**10))
    check(data['active'] in plans or (not plans and data['active']==''))
    if data['format']==SCHEMA:
        validate_study(data['study'],seen)
    return data


def calendar(p,count):
    first = date.fromisoformat(p['start'])
    days = p['days']
    offsets = [n for n in range(7) if (first.weekday()+2+n)%7 in days]
    dates = []
    for i in range(count):
        w,d = divmod(i//p['pace'],len(offsets))
        dates.append(first+timedelta(days=7*w+offsets[d]))
    if dates and dates[-1].year>3000:
        raise ValueError('برای این تعداد درس، تعداد درس در روز یا روزهای مطالعه را بیشتر کن.')
    return dates


def encode(obj):
    return json.dumps(obj,ensure_ascii=False,separators=(',',':'))


def read_backup(path):
    try:
        if Path(path).stat().st_size>MAX_SIZE:
            raise ValueError()
        data = json.loads(Path(path).read_text(encoding='utf-8-sig'))
        encode(data).encode('utf-8')
        return validate(data)
    except (LookupError,ValueError,AttributeError,TypeError,RecursionError,OverflowError):
        raise ValueError('فایل نسخهٔ عمومی معتبر نیست یا بیش از حد بزرگ است.') from None


class Store:
    def __init__(self, folder):
        self.folder = Path(folder)
        self.backups = self.folder/'backups'
        self.backups.mkdir(parents=True,exist_ok=True)
        self.path = self.folder/'learning.sqlite3'
        self.conn = sqlite3.connect(self.path)
        self.conn.execute('PRAGMA foreign_keys=ON')
        tables = {r[0] for r in self.conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        if 'plans' in tables and 'study_state' not in tables:
            # Keep a complete restorable v1 database before the first DDL, even if an
            # old daily JSON file already exists. Never rotate this copy as a daily.
            dest = self.backups/('before-v2-'+datetime.now().strftime('%Y%m%d-%H%M%S-%f')+'.sqlite3')
            old = sqlite3.connect(dest)
            try:
                self.conn.backup(old)
                if old.execute('PRAGMA quick_check').fetchall()!=[('ok',)]:
                    raise ValueError('پایگاه قبلی نیاز به بررسی دارد.')
            finally:
                old.close()
        self.conn.executescript("""
            CREATE TABLE IF NOT EXISTS plans (id TEXT PRIMARY KEY, config TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS lessons (id TEXT PRIMARY KEY, plan TEXT NOT NULL
                REFERENCES plans(id) ON DELETE CASCADE, pos INTEGER NOT NULL, content TEXT NOT NULL);
            CREATE INDEX IF NOT EXISTS sequence ON lessons(plan,pos);
            CREATE TABLE IF NOT EXISTS current (singleton INTEGER PRIMARY KEY CHECK(singleton=1), pid TEXT);
            CREATE TABLE IF NOT EXISTS study_state (singleton INTEGER PRIMARY KEY CHECK(singleton=1),
                content TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS removed (id INTEGER PRIMARY KEY AUTOINCREMENT, title TEXT NOT NULL,
                stamp TEXT NOT NULL, pid TEXT NOT NULL, lid TEXT NOT NULL, item TEXT NOT NULL, filename TEXT NOT NULL);
        """)
        self.reload()
        if self.pid:
            self.daily()

    def close(self):
        self.conn.close()

    def reload(self):
        from study import empty_study
        row = self.conn.execute('SELECT content FROM study_state WHERE singleton=1').fetchone()
        self.study = json.loads(row[0]) if row else empty_study()
        self.plans = {k:json.loads(v) for k,v in self.conn.execute('SELECT id,config FROM plans ORDER BY rowid')}
        active = self.conn.execute('SELECT pid FROM current').fetchone()
        self.pid = active[0] if active else ''
        self.cfg = self.plans.get(self.pid)
        self.tasks = self._tasks(self.pid)
        self.refresh()

    def _tasks(self,pid):
        return [json.loads(r[0]) for r in self.conn.execute(
            'SELECT content FROM lessons WHERE plan=? ORDER BY pos',(pid,))]

    def refresh(self):
        self.focus = self.cfg['focus'] if self.cfg else {}
        self.roots = {x['id']:x for x in self.cfg['roots']} if self.cfg else {}
        self.dates = calendar(self.cfg,len(self.tasks)) if self.cfg else []
        self.weeks = {}
        if self.dates:
            for i,d in enumerate(self.dates):
                self.weeks.setdefault((d-self.dates[0]).days//7,[]).append(i)

    def snapshot(self):
        return dict(format=SCHEMA,active=self.pid,study=self.study,plans=[dict(config=p,lessons=self._tasks(k))
                    for k,p in self.plans.items()])

    def _write_study(self,state):
        from study import validate_study
        validate_study(state,{r[0] for r in self.conn.execute('SELECT id FROM lessons')})
        self.conn.execute('INSERT OR REPLACE INTO study_state VALUES (1,?)',(encode(state),))

    def update_study(self,**changes):
        self.daily()
        state = {**self.study,**changes}
        with self.conn:
            self._write_study(state)
        self.study = state

    def export(self,path):
        path = Path(path)
        if path.suffix.lower()!='.json':
            raise ValueError('خروجی باید پسوند JSON داشته باشد.')
        data = encode(self.snapshot()).encode('utf-8')
        if len(data)>MAX_SIZE:
            raise ValueError('اندازهٔ داده از حد پشتیبان بیشتر است.')
        with tempfile.NamedTemporaryFile(dir=path.parent,delete=False) as f:
            tmp = Path(f.name)
            try:
                f.write(data)
                f.flush()
                os.fsync(f.fileno())
                f.close()
                os.replace(tmp,path)
            finally:
                f.close()
                tmp.unlink(missing_ok=True)

    def backup(self,reason='manual'):
        dest = self.backups/(reason+'-'+datetime.now().strftime('%Y%m%d-%H%M%S-%f')+'.json')
        self.export(dest)
        return dest

    def daily(self):
        key = date.today().isoformat()
        if getattr(self,'last_daily','')==key:
            return
        dest = self.backups/('daily-'+key+'.json')
        if not dest.exists():
            self.export(dest)
            for f in sorted(self.backups.glob('daily-????-??-??.json'))[:-14]:
                if re.fullmatch(r'daily-\d{4}-\d\d-\d\d.json',f.name):
                    f.unlink(missing_ok=True)
        self.last_daily = key

    def _select(self,pid):
        self.conn.execute('INSERT OR REPLACE INTO current VALUES (1,?)',(pid,))

    def _write(self,p,ts):
        self.conn.execute('INSERT INTO plans VALUES (?,?) ON CONFLICT(id) DO UPDATE SET config=excluded.config',
                          (p['id'],encode(p)))
        self.conn.executemany('INSERT INTO lessons VALUES (?,?,?,?) ON CONFLICT(id) DO UPDATE SET '
                              'pos=excluded.pos, content=excluded.content WHERE plan=excluded.plan',
                              ((t['id'],p['id'],i,encode(t)) for i,t in enumerate(ts)))

    def restore(self,data,*,confirmed=False):
        from study import empty_study
        if not confirmed:
            raise PermissionError('بازیابی نیاز به تأیید دارد.')
        validate(data)
        if self.pid:
            self.backup('before-restore')
        with self.conn:
            self.conn.execute('DELETE FROM plans')
            for item in data['plans']:
                self._write(item['config'],item['lessons'])
            self._write_study(data.get('study',empty_study()))
            self._select(data['active'])
        self.reload()

    def switch(self,pid):
        check(pid in self.plans)
        with self.conn:
            self._select(pid)
        self.reload()

    def apply(self,p,ts,*,study=None):
        if any(x!=p['id'] and v['name'].casefold()==p['name'].casefold() for x,v in self.plans.items()):
            raise ValueError('این نام را قبلاً انتخاب کرده‌ای. یک نام متمایز بنویس.')
        validate(dict(format=LEGACY_SCHEMA,active=p['id'],plans=[dict(config=p,lessons=ts)]))
        if p['id'] in self.plans:
            check(p['id']==self.pid and {t['id'] for t in self.tasks} <= {t['id'] for t in ts})
            self.backup('before-edit')
        with self.conn:
            self._write(p,ts)
            if study is not None:
                self._write_study(study)
            self._select(p['id'])
        self.reload()
        self.daily()

    def save(self,i,k,v):
        self.update_lesson(i,**{k:v})

    def update_lesson(self,i,**changes):
        self.daily()
        t = {**self.tasks[i],**changes}
        with self.conn:
            self.conn.execute('UPDATE lessons SET content=? WHERE id=?',(encode(t),t['id']))
        self.tasks[i] = t

    def config(self,**kw):
        self.daily()
        p = {**self.cfg,**kw}
        with self.conn:
            self.conn.execute('UPDATE plans SET config=? WHERE id=?',(encode(p),self.pid))
        self.plans[self.pid] = self.cfg = p
        self.focus = p['focus']

    def save_focus(self,**kw):
        self.config(focus={**self.focus,**kw})

    def rename_entry(self,name,lid=''):
        name=name.strip()
        if not name or len(name)>(180 if lid else 100):
            raise ValueError('یک نام کوتاه و غیرخالی انتخاب کن.')
        if lid:
            i=next((i for i,t in enumerate(self.tasks) if t['id']==lid),None)
            if i is None:
                raise ValueError('این مبحث در مسیر انتخابی نیست.')
            self.save(i,'title',name)
        else:
            if any(k!=self.pid and p['name'].strip().casefold()==name.casefold() for k,p in self.plans.items()):
                raise ValueError('این نام را قبلاً انتخاب کرده‌ای. یک نام متمایز بنویس.')
            self.config(name=name)

    def credit(self,i,entries):
        logs = Counter(self.tasks[i]['logged'])
        logs.update({d.isoformat():s for d,s in entries.items()})
        self.save(i,'logged',dict(logs))

    def seconds(self,i,manual=True):
        t = self.tasks[i]
        return sum(t['logged'].values())+int(manual)*sum(t['manual'].values())*60

    def log_manual(self,i,minutes,day=None):
        check(integer(minutes,0,1440))
        key = (day or date.today()).isoformat()
        manual = dict(self.tasks[i]['manual'])
        if minutes:
            manual[key] = minutes
        else:
            manual.pop(key,None)
        self.save(i,'manual',manual)

    def activity(self):
        daily = Counter()
        for t in self.tasks:
            for k,v in t['logged'].items():
                daily[date.fromisoformat(k)] += v
            for k,v in t['manual'].items():
                daily[date.fromisoformat(k)] += 60*v
        return daily

    def set_slot(self,i,time,duration):
        check((not time or valid_time(time)) and integer(duration,0,720))
        self.update_lesson(i,time=time,duration=duration)

    def session(self,i):
        p,t = self.cfg,self.tasks[i]
        start = t['time'] or p['time']
        if start and not t['time']:
            m = minute(start)
            out = minute(p['out'])
            pause = (minute(p['back'])-out)%1440 if p['dinner'] else 0
            def available(at):
                elapsed = (at-out)%1440
                return at + max(0,pause-elapsed)
            m = available(m)
            for prev in self.tasks[i-i%p['pace']:i]:
                if prev['time']:
                    m = minute(prev['time'])
                m = available(m)
                length = prev['duration'] or p['duration']
                if (out-m)%1440<length:
                    m += pause
                m = available(m+length)
            start = f'{m//60%24:02}:{m%60:02}'
        return {**p,'time':start,'duration':t['duration'] or p['duration'],
                'dinner':bool(start and p['dinner'])}

    def badge(self,i):
        if self.cfg['badge']!='auto':
            return self.cfg['badge']
        t = self.tasks[i]
        folder = self.roots.get(t['root'],{}).get('label','')
        return (match(t['title']) or match(t['section']) or match(folder)
                or match(self.cfg['name']) or 'books')

    def next_index(self):
        return next((i for i,t in enumerate(self.tasks) if t['status']!=2),len(self.tasks)-1)

    def done(self,indices=None):
        return sum(self.tasks[i]['status']==2 for i in (range(len(self.tasks)) if indices is None else indices))

    def branches(self,i):
        t = self.tasks[i]
        root = self.roots[t['root']]['label'] if t['root'] else 'درس‌های دستی'
        return [root]+[x for x in t['section'].split(' / ') if x]

    def resources(self,i):
        t = self.tasks[i]
        if not t['root']:
            return []
        assigned = {a['path'] for a in self.tasks if a['root']==t['root']}
        parent = PurePosixPath(t['path']).parent
        stem = PurePosixPath(t['path']).stem.casefold()
        def priority(rel):
            p = PurePosixPath(rel)
            return (p.parent != parent,p.stem.casefold()!=stem)
        return sorted((x for x in self.roots[t['root']]['files'] if x not in assigned),
                      key=priority)
