"""Regression journeys for the visible management controls. Never open a live profile."""
import os
os.environ['QT_QPA_PLATFORM']='offscreen'
from pathlib import Path
import tempfile,unittest,sqlite3
from datetime import date,timedelta
from unittest.mock import patch
from PySide6.QtCore import Qt,QTimer
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication,QPushButton,QMessageBox,QLabel,QLineEdit,QListWidget
from academy import Store,lesson,new_plan,uid,jalali,read_backup,validate
from design import init
from study import new_item,rating,set_progress,forecast
from removal import history,remove,recover
from study_forms import StudyEditor,ProgressDialog
from window import Window

APP=QApplication.instance() or QApplication([])
init(APP)


def course(db,name,count=1):
    p=new_plan()
    p.update(name=name,days=list(range(7)),duration=30)
    tasks=[lesson(name+' '+str(i)) for i in range(count)]
    db.apply(p,tasks)
    return p['id']


def subject(db,n='ریاضی هفتم',total=2):
    pid=course(db,n,total)
    lid=db.tasks[0]['id']
    item=set_progress(new_item(lid,'book','کتاب '+n,first=21,last=60),6)
    s=db.study
    db.update_study(budget=60,managed=s['managed']+[t['id'] for t in db.tasks],
                    items=s['items']+[item], grades={**s['grades'],lid:rating(1,'آزمون')},
                    marks={**s['marks'],item['id']:27})
    db.save(0,'note','فرمول')
    db.save(0,'status',1)
    db.log_manual(0,7)
    return pid,lid,item


class Fixture(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.root=Path(self.temp.name)
        self.db=Store(self.root)
    def tearDown(self):
        self.db.close()
        self.temp.cleanup()


class Recovery(Fixture):
    def test_last_path_reopen_and_undo(self):
        d=self.db
        pid,lid,x=subject(d)
        before=d.snapshot()
        token=remove(d,pid,confirmed=True)
        self.assertFalse(d.pid or d.plans or d.cfg or d.tasks or d.dates)
        self.assertFalse(any(d.study[k] for k in ['grades','marks','items','managed']))
        self.assertEqual(d.study['budget'],60)
        self.assertEqual(read_backup(next(d.backups.glob('before-delete-*.json'))),before)
        validate(d.snapshot())
        d.close()
        self.db=Store(self.root)
        self.assertEqual(history(self.db)[0][0],token)
        recover(self.db,token,confirmed=True)
        self.assertEqual(self.db.snapshot(),before)
        self.assertFalse(history(self.db))
        with self.assertRaises(ValueError):
            recover(self.db,token,confirmed=True)

    def test_restore_one_preserves_newer_edits(self):
        d=self.db
        a,ka,xa=subject(d,'زیست')
        b,kb,xb=subject(d,'ریاضی')
        token=remove(d,b,confirmed=True)
        self.assertEqual(d.pid,a)
        self.assertEqual(d.study['items'],[xa])
        self.assertNotIn(kb,d.study['grades'])
        d.save(0,'note','یادداشت جدید')
        d.update_study(budget=48)
        added=course(d,'فیزیک')
        recover(d,token,confirmed=True)
        self.assertEqual(d.pid,b)
        self.assertEqual(d.study['budget'],48)
        self.assertIn(added,d.plans)
        self.assertEqual(d._tasks(a)[0]['note'],'یادداشت جدید')
        self.assertIn(xb,d.study['items'])
        self.assertEqual(d.study['marks'],{xa['id']:27,xb['id']:27})
        validate(d.snapshot())
        forecast(d.snapshot())

    def test_separate_topic_and_item(self):
        d=self.db
        pid,lid,x=subject(d,total=3)
        initial=d.snapshot()
        resource=remove(d,pid,lid=lid,item_id=x['id'],confirmed=True)
        self.assertEqual(len(d.tasks),3)
        self.assertNotIn(x['id'],d.study['marks'])
        self.assertIn(lid,d.study['grades'])
        topic=remove(d,pid,lid=lid,confirmed=True)
        self.assertEqual(len(d.tasks),2)
        self.assertNotIn(lid,d.study['managed'])
        self.assertNotIn(lid,d.study['grades'])
        d.save(0,'note','بماند')
        with self.assertRaises(ValueError):
            recover(d,resource,confirmed=True)
        recover(d,topic,confirmed=True)
        self.assertEqual(d.tasks[0],initial['plans'][0]['lessons'][0])
        self.assertEqual(d.tasks[1]['note'],'بماند')
        recover(d,resource,confirmed=True)
        self.assertEqual(d.study['items'],[x])
        self.assertEqual(d.study['marks'][x['id']],27)
        validate(d.snapshot())

    def test_source_file_survives(self):
        d=self.db
        p=new_plan()
        rid=uid()
        folder=self.root/'پوشه'
        folder.mkdir()
        pdf=folder/'1.pdf'
        pdf.write_bytes(b'local sample')
        p.update(name='پایتون',days=[0],duration=20,
                 roots=[dict(id=rid,path=str(folder),label='فایل',files=['1.pdf'],mode=0)])
        d.apply(p,[lesson('تست',root=rid,path='1.pdf')])
        d.update_study(marks={rid+'/1.pdf':8})
        before=d.snapshot()
        token=remove(d,d.pid,confirmed=True)
        self.assertEqual(d.study['marks'],{})
        self.assertEqual(pdf.read_bytes(),b'local sample')
        recover(d,token,confirmed=True)
        self.assertEqual(d.snapshot(),before)

    def test_reject_stale_target_and_no_confirmation(self):
        d=self.db
        pid,lid,x=subject(d,total=1)
        initial=d.snapshot()
        with self.assertRaises(PermissionError):
            remove(d,pid)
        for args in [dict(pid=uid()),dict(pid=pid,lid=uid()),dict(pid=pid,lid=lid),
                     dict(pid=pid,lid=uid(),item_id=x['id'])]:
            with self.assertRaises(ValueError):
                remove(d,**args,confirmed=True)
        self.assertEqual(d.snapshot(),initial)
        self.assertFalse(history(d))

    def test_failed_backup_and_failed_transaction_keep_data(self):
        d=self.db
        pid,lid,x=subject(d)
        initial=d.snapshot()
        with patch.object(d,'backup',side_effect=OSError('full')),self.assertRaises(OSError):
            remove(d,pid,confirmed=True)
        with patch.object(d,'_write_study',side_effect=sqlite3.OperationalError()),self.assertRaises(sqlite3.Error):
            remove(d,pid,confirmed=True)
        d.reload()
        self.assertEqual(d.snapshot(),initial)
        self.assertFalse(history(d))
        token=remove(d,pid,confirmed=True)
        after=d.snapshot()
        target=d.conn.execute('SELECT filename FROM removed WHERE id=?',(token,)).fetchone()[0]
        (d.backups/target).write_text('{}')
        with self.assertRaises(ValueError):
            recover(d,token,confirmed=True)
        self.assertEqual(d.snapshot(),after)
        self.assertEqual(history(d)[0][0],token)

    def test_duplicate_name_never_overwrites(self):
        d=self.db
        pid=course(d,'Python')
        token=remove(d,pid,confirmed=True)
        other=course(d,'python')
        with self.assertRaises(ValueError):
            recover(d,token,confirmed=True)
        self.assertEqual(d.pid,other)
        self.assertEqual(len(d.plans),1)
        d.rename_entry('تمرین دوم')
        recover(d,token,confirmed=True)
        self.assertEqual(len(d.plans),2)


class Actions(Fixture):
    def setUp(self):
        super().setUp()
        self.pid,self.lid,self.x=subject(self.db)
        self.w=Window(self.db)
        self.w.motion_enabled=False
        self.w.resize(890,540)
        self.w.show()
        QTest.qWait(20)
    def tearDown(self):
        self.w.focus.shutdown()
        self.w.close()
        self.w.deleteLater()
        APP.processEvents()
        super().tearDown()

    def btn(self,text,scope=None):
        APP.processEvents()
        return next(b for b in (scope or self.w.centralWidget()).findChildren(QPushButton)
                    if b.isVisible() and b.text()==text)

    def modal(self,trigger,act):
        result=[]
        def inspect():
            d=APP.activeModalWidget()
            try:
                result.append(act(d))
            except Exception as e:
                result.append(e)
            finally:
                if d and d.isVisible():
                    d.reject()
        QTimer.singleShot(50,inspect)
        trigger()
        QTest.qWait(35)
        self.assertTrue(result)
        if isinstance(result[0],Exception):
            raise result[0]
        return result[0]

    def test_actual_confirm_cancel_delete_undo(self):
        before=self.db.snapshot()
        def cancel(d):
            self.assertIsInstance(d,QMessageBox)
            self.assertIn('ریاضی هفتم',d.text())
            self.assertEqual(d.defaultButton().text(),'انصراف')
            QTest.keyClick(d,Qt.Key_Escape)
        self.modal(self.w.delete_button.click,cancel)
        self.assertEqual(self.db.snapshot(),before)
        self.modal(self.w.delete_button.click,lambda d:self.btn('حذف مسیر',d).click())
        self.assertFalse(self.db.plans)
        self.btn('برگرداندن').click()
        QTest.qWait(30)
        self.assertEqual(self.db.snapshot(),before)
        self.assertTrue(self.w.selector.isVisible())

    def test_topic_and_deleted_list(self):
        self.w.go(1)
        self.modal(self.btn('حذف مبحث').click,lambda d:self.btn('حذف مبحث',d).click())
        self.assertEqual(len(self.db.tasks),1)
        self.w.go(6)
        self.modal(self.btn('حذف‌شده‌ها').click,lambda d:self.btn('برگرداندن مورد انتخابی',d).click())
        self.assertEqual(self.db.tasks[self.w.index]['id'],self.lid)

    def test_timer_prevents_delete(self):
        self.w.focus.start(0)
        before=self.db.snapshot()
        with patch('window.tell') as msg:
            self.w.delete_button.click()
            msg.assert_called_once()
        self.assertEqual(self.db.snapshot(),before)
        self.assertFalse(history(self.db))

    def test_search_across_paths_then_rename(self):
        p=course(self.db,'دورهٔ زبان')
        self.w.build()
        def search(d):
            f=d.findChild(QLineEdit)
            f.setText('ناموجود')
            self.assertFalse(self.btn('باز کردن مبحث',d).isEnabled())
            f.setText('كتاب رياضي')
            self.assertEqual(d.findChild(QListWidget).count(),1)
            QTest.keyClick(f,Qt.Key_Return)
        self.modal(self.w.search_button.click,search)
        self.assertEqual((self.db.pid,self.w.index),(self.pid,0))
        def rename(d):
            d.findChild(QLineEdit).setText('حسابان')
            self.btn('ذخیره',d).click()
        self.modal(self.btn('تغییر نام').click,rename)
        self.assertEqual(self.db.cfg['name'],'حسابان')
        self.assertEqual(self.db.tasks[0]['id'],self.lid)
        self.assertEqual(self.db.study['items'][0],self.x)
        self.assertIn(p,self.db.plans)

    def test_scope_and_actual_checkpoint(self):
        course(self.db,'پایتون')
        self.w.build()
        self.w.switch(0)
        QTest.qWait(30)
        def labels():
            return [x.text() for x in self.w.scroll.widget().findChildren(QLabel)]
        self.assertNotIn('پایتون 0',labels())
        self.assertTrue(any('تا صفحهٔ ۲۶' in t for t in labels()))
        self.btn('همهٔ درس‌ها').click()
        self.assertIn('پایتون 0',labels())
        def edit(d):
            self.assertIsInstance(d,ProgressDialog)
            self.assertEqual(d.value.value(),26)
            d.value.setValue(28)
            d.submit.click()
        self.modal(self.btn('اصلاح ثبت').click,edit)
        self.assertEqual(self.db.study['items'][0]['value'],8)
        self.assertTrue(any('تا صفحهٔ ۲۸' in t for t in labels()))

    def test_next_day_and_quick_manual_entry(self):
        d=StudyEditor(self.w,'school',kind='task')
        d.resize(600,440)
        d.show()
        QTest.qWait(20)
        self.btn('فردا',d).click()
        self.assertEqual(d.due.text(),jalali(date.today()+timedelta(days=1)))
        self.assertEqual(d.scroll.horizontalScrollBar().maximum(),0)
        d.reject()
        from setup_ui import Editor
        e=Editor(self.w)
        e.resize(700,470)
        e.show()
        QTest.qWait(20)
        self.btn('درس دستی',e).click()
        self.assertTrue(e.raw.hasFocus())
        e.reject()

    def test_enter_on_delete_does_not_remove(self):
        before=self.db.snapshot()
        self.modal(self.w.delete_button.click,lambda d:QTest.keyClick(d,Qt.Key_Return))
        self.assertEqual(self.db.snapshot(),before)
        self.assertFalse(history(self.db))

    def test_last_path_after_dismissing_undo(self):
        self.modal(self.w.delete_button.click,lambda d:self.btn('حذف مسیر',d).click())
        self.btn('بستن').click()
        self.modal(self.btn('حذف‌شده‌ها').click,lambda d:self.btn('برگرداندن مورد انتخابی',d).click())
        self.assertEqual(self.db.pid,self.pid)
        self.assertEqual(self.db.study['items'][0],self.x)

    def test_only_resource_from_managed_topic(self):
        self.w.go(1,0)
        self.btn('رفتن به مطالعه و تمرین').click()
        self.assertGreater(self.w.scroll.verticalScrollBar().value(),0)
        self.modal(self.btn('حذف مورد').click,lambda d:self.btn('حذف این مورد',d).click())
        self.assertEqual(self.db.pid,self.pid)
        self.assertEqual(len(self.db.tasks),2)
        self.assertFalse(self.db.study['items'])
        self.btn('برگرداندن').click()
        self.assertIn(self.x,self.db.study['items'])

    def test_proposed_page_requires_explicit_choice(self):
        x=self.db.study['items'][0]
        d=ProgressDialog(self.w,x,10)
        d.show()
        self.assertEqual(d.value.value(),26)
        pick=next(b for b in d.findChildren(QPushButton) if b.text().startswith('انتخاب پیشنهاد'))
        pick.click()
        self.assertEqual(d.value.value(),30)
        self.assertEqual(self.db.study['items'][0]['value'],6)
        d.reject()

    def test_delete_guide_and_keyboard_search(self):
        from help_ui import Guide
        g=Guide(self.w)
        for term,topic in [('پاک کردن ریاضی','delete'),('حذف درس','delete'),('تغییر نام','find')]:
            g.query.setText(term)
            self.assertEqual(g.topic,topic)
        g.reject()
        self.w.activateWindow()
        APP.processEvents()
        self.modal(lambda:QTest.keyClick(self.w,Qt.Key_K,Qt.ControlModifier),
                   lambda d:self.assertEqual(d.windowTitle(),'جست‌وجو در همهٔ درس‌ها'))
