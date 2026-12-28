"""V2 migrations and daily allocation, using disposable profiles only."""
from copy import deepcopy
from datetime import date,timedelta
from pathlib import Path
import json
import sqlite3
import tempfile
import unittest
from unittest.mock import patch
from academy import Store,lesson,new_plan,validate,read_backup,LEGACY_SCHEMA,SCHEMA
from study import (empty_study,forecast,new_item,rating,set_progress,length,study_days,
                   check_source,validate_study,span)

DAY=timedelta(days=1)
START=date(2026,12,26)


def course(name='ریاضی',days=None):
    p=new_plan()
    p.update(name=name,start=START.isoformat(),duration=30,days=days or list(range(7)))
    t=lesson('مبحث '+name)
    return dict(config=p,lessons=[t])


class Planning(unittest.TestCase):
    def setUp(self):
        self.a=course()
        self.lid=self.a['lessons'][0]['id']
        self.s=empty_study()
        self.s['managed']=[self.lid]
        self.data=dict(plans=[self.a],study=self.s)
        self.book=new_item(self.lid,'book','کتاب',first=21,last=60,due=(START+5*DAY).isoformat())
        self.s['items']=[self.book]

    def test_paper_review_and_checkpoint(self):
        first=forecast(self.data,START,5)
        self.assertEqual([x.work[0].target for x in first[:4]],[10,20,30,40])
        self.assertEqual(first[4].work[0].kind,'review')
        self.s['items']=[set_progress(self.book,6,START)]
        plans=forecast(self.data,START,5)
        self.assertFalse(plans[0].work)
        self.assertEqual(plans[0].used,12)
        self.assertEqual(plans[1].work[0].detail,span(27,38))
        self.assertEqual(plans[3].work[0].target,40)
        self.assertEqual(plans[4].work[0].kind,'review')
        self.assertEqual(forecast(self.data,START+DAY)[0].work[0].detail,span(27,38))

    def test_deadlines_reflow_without_gaps(self):
        for days in range(3,10):
            for finished in range(41):
                item=dict(self.book,due=(START+days*DAY).isoformat())
                self.s['items']=[set_progress(item,finished,START)]
                pending=finished
                for a in forecast(self.data,START+DAY,days-1):
                    for w in a.work:
                        if w.kind=='book':
                            self.assertEqual(w.detail,span(21+pending,20+w.target))
                            self.assertGreater(w.target,pending)
                            pending=w.target
                self.assertEqual(pending,40)

    def test_previous_day_skipped_and_rest_days(self):
        self.a['config']['days']=[0,2,4]
        self.assertEqual(study_days(START,START+5*DAY,[0,2,4]),3)
        plans=forecast(self.data,START+DAY,4)
        self.assertFalse(plans[0].work)
        self.assertEqual(plans[1].work[0].target,40)
        self.assertFalse(plans[2].work)
        self.assertEqual(plans[3].work[0].kind,'review')

    def test_nearest_exam_and_shared_budget(self):
        b=course('فیزیک')
        self.data['plans'].append(b)
        other=b['lessons'][0]['id']
        self.s['managed'].append(other)
        self.s['items'] += [new_item(other,'exam','فیزیک',due=(START+2*DAY).isoformat()),
                            new_item(other,'task','تمرین',minutes=15)]
        self.s['budget']=20
        a=forecast(self.data,START)[0]
        self.assertEqual(a.work[0].lid,other)
        self.assertEqual(a.work[1].target,2)
        self.assertEqual(a.minutes,19)
        self.assertEqual(a.deferred,16)
        self.assertLessEqual(a.used+a.minutes,20)

    def test_optional_video_preserves_records(self):
        vid=new_item(self.lid,'video','فیلم',source=r'D:\v.mp4',minutes=12)
        self.s['items'].append(vid)
        self.assertEqual(forecast(self.data,START)[0].minutes,32)
        self.s['items'][1]=dict(set_progress(vid,5,START),enabled=False)
        today=forecast(self.data,START)[0]
        self.assertEqual(today.minutes,20)
        self.assertEqual(today.used,5)
        self.s['items'][1]['enabled']=True
        self.assertEqual(forecast(self.data,START)[0].minutes,27)

    def test_weakness_and_review_cadence(self):
        b=course('فیزیک')
        self.data['plans'].append(b)
        other=b['lessons'][0]['id']
        self.s['managed'].append(other)
        self.s['items'].append(new_item(other,'notes','جزوه',last=20,due=self.book['due']))
        self.s['grades'][other]=rating(1,'توضیح بده',START)
        self.s['budget']=10
        a=forecast(self.data,START,5)
        self.assertEqual(a[0].work[0].lid,other)
        self.assertEqual(a[1].work[0].kind,'review')
        self.assertEqual(a[1].work[0].detail,'توضیح بده')
        self.assertIn('review',[w.kind for w in a[4].work])
        self.assertEqual(rating(2,'',START)['next'],(START+2*DAY).isoformat())
        self.assertFalse(rating(3,'',START)['next'])

    def test_budget_not_double_charged(self):
        self.s['budget']=35
        self.s['items']=[set_progress(self.book,10,START),new_item(self.lid,'project','کار',minutes=45)]
        self.a['lessons'][0]['logged']={START.isoformat():1200}
        a=forecast(self.data,START)[0]
        self.assertEqual(a.used,20)
        self.assertEqual(a.minutes,15)
        self.assertEqual(a.deferred,30)

    def test_missed_deadline_and_tiny_budget(self):
        self.s['budget']=1
        a=forecast(self.data,START+6*DAY)[0]
        self.assertEqual(a.minutes,0)
        self.assertEqual(a.shortfall,80)
        self.assertEqual(len(a.events),1)

    def test_legacy_and_book_in_same_day(self):
        c=course('مهارت')
        self.data['plans'].append(c)
        before=deepcopy(self.data)
        a=forecast(self.data,START)[0]
        self.assertEqual([w.kind for w in a.work],['book','lesson'])
        self.assertEqual(self.data,before)
        c['lessons'][0]['status']=2
        self.assertEqual(len(forecast(self.data,START)[0].work),1)

    def test_invalid_source_and_scope(self):
        for k,path in [('link','javascript:alert(1)'),('link','file:///D:/a.mp4'),('video',r'D:\a.exe'),
                       ('link','https://user:pass@example.org/'),('pdf',r'\\server\doc\x.pdf'),
                       ('pdf',r'C:\a.pdf.exe'),('book',r'C:\a.txt')]:
            with self.assertRaises(ValueError):
                check_source(k,path)
        check_source('link','https://example.org/class')
        for change in (dict(lesson='x'),dict(first=4,last=3),dict(value=41),dict(due='bad'),
                       dict(minutes=0),dict(enabled=False),dict(kind='pdf',source='https://invalid')):
            with self.assertRaises(ValueError):
                validate_study(dict(self.s,items=[dict(self.book,**change)]),{self.lid})


class Migration(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.root=Path(self.tmp.name)
        self.record=course()
        self.p=self.record['config']
        self.t=self.record['lessons'][0]
        self.t.update(note='قدیمی',status=2,manual={'2026-12-19':17},logged={'2026-12-20':55})
        self.old=dict(format=LEGACY_SCHEMA,plans=[self.record],active=self.p['id'])
        (self.root/'old.json').write_text(json.dumps(self.old),encoding='utf8')
        self.db=Store(self.root)
        self.db.restore(self.old,confirmed=True)

    def tearDown(self):
        self.db.close()
        self.tmp.cleanup()

    def legacy(self):
        self.db.conn.execute('DROP TABLE study_state')
        self.db.close()

    def test_upgrade_v1_database_once(self):
        self.legacy()
        for i in range(2):
            self.db=Store(self.root)
            self.assertEqual(self.db.snapshot()['plans'],self.old['plans'])
            self.assertEqual(self.db.seconds(0),1075)
            self.db.close()
        files=list((self.root/'backups').glob('before-v2-*.sqlite3'))
        self.assertEqual(len(files),1)
        backup=sqlite3.connect(files[0])
        try:
            self.assertEqual(backup.execute('PRAGMA integrity_check').fetchone(),('ok',))
            self.assertEqual(backup.execute("SELECT COUNT(*) FROM sqlite_master WHERE name='study_state'").fetchone(),(0,))
        finally:
            backup.close()

    def test_restore_v1_and_v2(self):
        db=self.db
        x=new_item(self.t['id'],'notes','درس',first=3,last=15)
        db.update_study(items=[set_progress(x,4)],budget=35,grades={self.t['id']:rating(2)},marks={x['id']:5})
        v2=read_backup(db.backup())
        self.assertEqual(v2['format'],SCHEMA)
        db.restore(read_backup(self.root/'old.json'),confirmed=True)
        self.assertEqual(db.study,empty_study())
        self.assertEqual(db.tasks,[self.t])
        self.assertEqual(read_backup(next(db.backups.glob('before-restore-*.json'))),v2)
        db.restore(v2,confirmed=True)
        self.assertEqual(db.snapshot(),v2)

    def test_cannot_restore_dangling_study(self):
        current=self.db.snapshot()
        bad=deepcopy(current)
        bad['study']['items'].append(new_item('a'*32,'book','یک'))
        with self.assertRaises(ValueError):
            self.db.restore(bad,confirmed=True)
        self.assertEqual(self.db.snapshot(),current)

    def test_failed_upgrade_write_rolls_back(self):
        old=self.db.snapshot()
        with patch.object(self.db,'_write_study',side_effect=sqlite3.OperationalError('test')):
            with self.assertRaises(sqlite3.OperationalError):
                r=course('تازه')
                self.db.apply(r['config'],r['lessons'],study=empty_study())
        self.db.reload()
        self.assertEqual(self.db.snapshot(),old)

    def test_reschedule_and_reorder_keep_resources(self):
        x=new_item(self.t['id'],'book','کتاب',last=100)
        self.db.update_study(items=[set_progress(x,17)])
        self.db.apply(dict(self.p,days=[5]),[lesson('اضافی'),self.t])
        self.assertEqual(self.db.study['items'][0]['lesson'],self.db.tasks[1]['id'])
        self.assertEqual(self.db.study['items'][0]['value'],17)
        self.assertTrue(validate(self.db.snapshot()))
