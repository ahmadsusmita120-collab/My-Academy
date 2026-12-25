from copy import deepcopy
from datetime import date, datetime, timedelta
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import sqlite3

from academy import Store,uid,lesson,new_plan,calendar,validate,read_backup,datestr
from catalog import scan,resolve_file,classify,local_path,manual_lines,safe_relative
from focus import FocusClock
from subjects import match


class Sandbox(unittest.TestCase):
    def setUp(self):
        self.sandbox = tempfile.TemporaryDirectory()
        self.dir = Path(self.sandbox.name)
        self.db = Store(self.dir)

    def tearDown(self):
        self.db.close()
        self.sandbox.cleanup()

    def plan(self,name='نقشه',n=9,**kwargs):
        p = new_plan()
        p.update(name=name,start='2026-12-26',days=list(range(6)),duration=45)
        p.update(**kwargs)
        ts = [lesson('درس '+str(i),'مقدماتی') for i in range(n)]
        self.db.apply(p,ts)
        return p,ts

    def reopen(self):
        self.db.close()
        self.db = Store(self.dir)


class Tests(Sandbox):
    def test_empty(self):
        self.assertFalse(self.db.tasks)
        self.assertFalse(self.db.plans)
        self.assertEqual(self.db.conn.execute('PRAGMA integrity_check').fetchone(),('ok',))

    def test_312_dynamic(self):
        self.plan(n=312)
        self.assertEqual(len(self.db.weeks),52)
        self.assertEqual((len(self.db.weeks)+3)//4,13)
        self.assertEqual(len(self.db.tasks),312)
        self.assertEqual(len(set(self.db.dates)),312)
        self.assertTrue(all(x.weekday()!=4 for x in self.db.dates))

    def test_independent_paths(self):
        a,_ = self.plan()
        self.db.save(0,'status',2)
        b,_ = self.plan('چرم',1)
        self.assertEqual(self.db.done(),0)
        self.assertNotEqual(a['id'],b['id'])
        self.db.switch(a['id'])
        self.reopen()
        self.assertEqual(self.db.done(),1)
        self.assertEqual(len(self.db.plans),2)

    def test_stable_identity(self):
        self.plan()
        for i in (0,2,5):
            self.db.save(i,'status',2)
        self.db.save(0,'note','پیشرفت')
        self.db.credit(0,{date(2026,12,27):93})
        original = {t['id']:deepcopy(t) for t in self.db.tasks}
        self.reopen()
        p = {**self.db.cfg,'start':'2028-01-31','time':'14:29','duration':37,'days':[1,6],'pace':3}
        self.db.apply(p,self.db.tasks[::-1])
        self.reopen()
        self.assertEqual(self.db.done(),3)
        self.assertEqual(original,{t['id']:t for t in self.db.tasks})
        self.assertEqual(self.db.seconds(8),93)
        self.assertEqual(self.db.activity()[date(2026,12,27)],93)
        self.assertEqual(self.db.dates[0],date(2028,2,4))

    def test_protect_existing(self):
        p,ts = self.plan()
        with self.assertRaises(ValueError):
            self.db.apply(p,ts[:-1])
        with self.assertRaises(ValueError):
            self.plan()
        self.assertEqual(len(self.db.tasks),len(ts))

    def test_schedule(self):
        self.plan(pace=3,time='13:20',days=[0,2])
        self.assertEqual([self.db.session(i)['time'] for i in range(4)],['13:20','14:05','14:50','13:20'])
        self.assertEqual(self.db.dates[3],date(2026,12,28))
        self.db.save(0,'duration',60)
        self.assertEqual(self.db.session(1)['time'],'14:20')
        self.db.save(1,'time','16:22')
        self.assertEqual(self.db.session(1)['time'],'16:22')

    def test_mixed_status(self):
        self.plan()
        self.db.save(0,'status',2)
        self.db.save(1,'status',1)
        self.assertEqual(self.db.next_index(),1)
        self.assertEqual(self.db.done(),1)

    def test_backup(self):
        self.plan()
        self.db.save(4,'note','یادداشت')
        self.plan('دوم')
        data = read_backup(self.db.backup())
        self.db.save(0,'status',2)
        with self.assertRaises(PermissionError):
            self.db.restore(data)
        self.assertEqual(self.db.done(),1)
        self.db.restore(data,confirmed=True)
        self.assertTrue(next(self.db.backups.glob('before-restore*.json')).exists())
        self.reopen()
        self.assertEqual(data,self.db.snapshot())
        self.assertEqual(self.db.done(),0)

    def test_rollback(self):
        self.plan()
        data = self.db.snapshot()
        with patch.object(self.db,'_write',side_effect=sqlite3.IntegrityError()):
            with self.assertRaises(sqlite3.IntegrityError):
                self.db.restore(data,confirmed=True)
        self.reopen()
        self.assertEqual(self.db.snapshot(),data)

    def test_corrupt(self):
        self.plan()
        original = self.db.snapshot()
        for key,value in [('status',99),('time','25:00'),('duration',-1),('path','../demo.exe')]:
            data = deepcopy(original)
            data['plans'][0]['lessons'][0][key] = value
            with self.assertRaises(ValueError):
                self.db.restore(data,confirmed=True)
        for value in ['{}','[]','{','{"format": "foreign"}']:
            f = self.dir/'bad.json'
            f.write_text(value)
            with self.assertRaises(ValueError):
                read_backup(f)
        self.assertEqual(original,self.db.snapshot())

    def test_path_rules(self):
        for bad in ['D:','//server/share/media','../movie','https://example.invalid/']:
            with self.assertRaises(ValueError):
                local_path(bad)
        for bad in ('../../other.mp4','f/../movie.mp4','f/install.exe','C:/outside.mp4',
                    'other.mp4:stream.mp4','NUL.mp4','x.bat','x.lnk'):
            with self.assertRaises(ValueError):
                safe_relative(bad)

    def test_catalog(self):
        p = self.dir/'دوره'/'طرح'
        p.mkdir(parents=True)
        for n in ('10.MKV','۲.mp4','1.mp4','2.dwg','a.pdf','install.EXE','link.lnk','script.cmd'):
            (p/n).touch()
        files,skip,errors = scan(str(p.parent))
        self.assertEqual(skip,3)
        self.assertEqual(errors,0)
        self.assertEqual(classify(files,0),['طرح/1.mp4','طرح/۲.mp4','طرح/10.MKV'])
        self.assertEqual(classify(files,2),['طرح/a.pdf'])
        self.assertEqual(classify(['تمرین.pdf'],0),['تمرین.pdf'])
        self.assertEqual(classify(['idea.rvt'],0),['idea.rvt'])
        self.assertEqual(resolve_file(str(p.parent),'طرح/۲.mp4'),p/'۲.mp4')
        self.assertIsNone(scan(str(p.parent),lambda:True))
        self.assertEqual(len(list(p.iterdir())),8)

    def test_subjects(self):
        for word,icon in [('معماری','home'),('AutoCAD','home'),('thermodynamics','thermal'),
                          ('هوش مصنوعی','study'),('برنامه‌نویسی','code'),('آموزش آواز',None)]:
            self.assertEqual(match(word),icon)
        self.plan('سفال')
        self.assertEqual(self.db.badge(0),'books')
        self.db.config(badge='idea')
        self.assertEqual(self.db.badge(0),'idea')

    def test_manual(self):
        self.assertEqual(manual_lines('الف > ب > ج\n  \n تمرین'),[('الف / ب','ج'),('','تمرین')])

    def test_timer(self):
        self.plan(time='15:00',duration=2)
        self.db.save_focus(work=1,rest=1)
        self.now = datetime(2026,12,25,23,59,30)
        self.tick = 0
        c = FocusClock(self.db,lambda:self.now,lambda:self.tick)
        def advance(s):
            self.tick += s
            self.now += timedelta(seconds=s)
            return c.update()
        c.start(0)
        for j in range(5):
            advance(10)
        self.assertEqual(advance(10),'break')
        self.assertEqual(advance(60),'ready')
        self.assertEqual(self.db.seconds(0),60)
        self.assertEqual(self.db.activity()[date(2026,12,25)],30)
        c.resume()
        self.assertEqual(advance(190),'gap')
        c.resume()
        for _ in range(6):
            advance(10)
        self.assertEqual(c.mode,'complete')
        c.finish()
        self.reopen()
        self.assertEqual(self.db.seconds(0),120)

    def test_meal(self):
        self.plan(time='19:00',duration=150,dinner=True)
        c = FocusClock(self.db,lambda:datetime(2026,12,25,20,45))
        self.assertEqual(c.start(0),'dinner')
        self.assertEqual(c.remaining,45*60)
        self.assertEqual(self.db.seconds(0),0)
        c.resume()
        self.assertEqual(c.mode,'work')
        c.finish()


    def test_manual_by_day(self):
        self.plan()
        day = date(2026,12,24)
        self.db.log_manual(0,15,day)
        self.db.log_manual(0,45,day+timedelta(days=1))
        self.reopen()
        self.assertEqual(self.db.seconds(0),3600)
        self.assertEqual(self.db.activity()[day],900)
        self.db.log_manual(0,0,day)
        self.assertEqual(self.db.seconds(0),2700)
        self.assertEqual(validate(self.db.snapshot()),self.db.snapshot())

    def test_dinner_between_lessons(self):
        self.plan(pace=2,time='19:00',duration=90,dinner=True,out='20:30',back='22:00')
        self.assertEqual(self.db.session(0)['time'],'19:00')
        self.assertEqual(self.db.session(1)['time'],'22:00')
