"""Exercise actual Qt dialogs and PDF bytes in an isolated offline workspace."""
import os
os.environ['QT_QPA_PLATFORM']='offscreen'
import tempfile
import unittest
from unittest.mock import patch
from datetime import date,timedelta
from pathlib import Path
from PySide6.QtWidgets import QApplication,QPushButton,QLabel
from PySide6.QtTest import QTest
from PySide6.QtGui import QPdfWriter,QPainter
from PySide6.QtCore import QTimer,Qt

from academy import Store,lesson,new_plan,jalali,read_backup
from design import init
from study import forecast,span
from study_forms import StudyEditor,GradeDialog,ProgressDialog
from study_ui import CalendarDialog
from reader import ReaderDialog,page_count,open_pdf
from window import Window

APP=QApplication.instance() or QApplication([])
init(APP)


def make_pdf(path):
    w=QPdfWriter(str(path))
    w.setResolution(100)
    painter=QPainter(w)
    for i in range(3):
        if i:
            w.newPage()
        painter.drawText(100,125,str(i+1))
    painter.end()


class StudentJourneys(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.root=Path(self.temp.name)
        self.db=Store(self.root/'profile')
        self.w=Window(self.db)
        self.w.motion_enabled=False
        self.w.resize(890,540)
        self.w.show()
        APP.processEvents()

    def tearDown(self):
        self.w.focus.shutdown()
        self.w.close()
        self.w.deleteLater()
        APP.processEvents()
        self.db.close()
        self.temp.cleanup()

    def create_subject(self,name='آمار'):
        d=StudyEditor(self.w,'book')
        d.name.setText(name)
        d.topic.setText('فصل اول')
        d.name_item.setText('کتاب')
        d.first.setValue(21)
        d.last.setValue(60)
        d.budget.setValue(70)
        d.due.setText(jalali(date.today()+timedelta(days=5)))
        d.submit.click()
        self.assertTrue(d.result())
        self.w.build()
        APP.processEvents()
        return d.lid

    def add(self,lid,k,name,source='',due=''):
        d=StudyEditor(self.w,'attach',lid,kind=k)
        d.name_item.setText(name)
        d.source.setText(source)
        d.due.setText(due)
        if k=='pdf':
            d.last.setValue(3)
        with patch('study_forms.tell',side_effect=lambda dialog,msg:self.fail(str(msg))):
            d.save()
        self.assertTrue(d.result())
        return self.db.study['items'][-1]

    def test_book_button_end_to_end(self):
        def fill():
            d=APP.activeModalWidget()
            d.name.setText('علوم')
            d.topic.setText('حرکت')
            d.name_item.setText('جزوه')
            d.last.setValue(24)
            d.submit.click()
        QTimer.singleShot(25,fill)
        next(b for b in self.w.scroll.widget().findChildren(QPushButton) if b.text()=='شروع مطالعه').click()
        self.assertEqual(self.db.cfg['name'],'علوم')
        self.assertEqual(self.db.study['items'][0]['last'],24)
        self.assertFalse(self.db.cfg['roots'])
        self.assertTrue(any(x.text()=='جزوه' for x in self.w.scroll.widget().findChildren(QLabel)))

    def test_paper_catchup_self_assessment(self):
        lid=self.create_subject()
        p=ProgressDialog(self.w,self.db.study['items'][0],10)
        p.value.setValue(26)
        p.submit.click()
        grade=GradeDialog(self.w,lid,'فصل اول')
        grade.question.setText('مثال بزن')
        grade.level.setCurrentIndex(1)
        grade.submit.click()
        today,tomorrow=forecast(self.db.snapshot(),count=2)
        self.assertFalse(today.work)
        self.assertIn(span(27,38),[w.detail for w in tomorrow.work])
        self.assertIn('مثال بزن',[w.detail for w in tomorrow.work])
        self.assertEqual(self.db.seconds(0),0)
        self.assertEqual(self.db.tasks[0]['status'],0)
        self.assertEqual(read_backup(self.db.backup()),self.db.snapshot())

    def test_link_does_not_open_network(self):
        with patch('socket.socket.connect') as connect,patch('study_ui.QDesktopServices.openUrl') as launch:
            lid=self.create_subject()
            x=self.add(lid,'link','مکمل','https://example.org/class')
            with patch('study_ui.QApplication.clipboard') as cb,patch('study_ui.tell'):
                self.w.read_resource(x)
                cb.return_value.setText.assert_called_once_with(x['source'])
            self.w.toggle_extra(x)
            self.assertFalse(self.db.study['items'][1]['enabled'])
            self.w.toggle_extra(self.db.study['items'][1])
            self.w.go(1)
            connect.assert_not_called()
            launch.assert_not_called()

    def test_pdf_read_and_restore(self):
        path=self.root/'سند آزمایشی.pdf'
        make_pdf(path)
        original=path.read_bytes()
        self.assertEqual(page_count(path),3)
        lid=self.create_subject()
        x=self.add(lid,'pdf','کتاب مکمل',str(path))
        observed=[]
        def browse():
            d=APP.activeModalWidget()
            d.number.setValue(2)
            observed.append((not d.picture.pixmap().isNull(),self.db.study['items'][1]['value']))
            d.read()
            d.move(1)
            d.accept()
        QTimer.singleShot(50,browse)
        self.w.read_resource(x)
        self.assertEqual(observed,[(True,0)])
        self.assertEqual(self.db.study['items'][1]['value'],2)
        self.assertEqual(self.db.study['marks'][x['id']],3)
        self.db.close()
        self.db=Store(self.root/'profile')
        self.w.db=self.db
        d=ReaderDialog(self.w,self.db,path,x['id'])
        self.assertEqual(d.number.value(),3)
        d.reject()
        self.assertEqual(original,path.read_bytes())

    def test_corrupt_pdf(self):
        path=self.root/'خراب.pdf'
        path.write_bytes(b'wrong')
        with patch('reader.tell') as msg:
            open_pdf(self.w,self.db,path,'broken')
            msg.assert_called_once()
        self.assertFalse(self.db.study['marks'])

    def test_calendar_and_open_other_path(self):
        a=self.create_subject()
        pid=self.db.pid
        self.add(a,'exam','میان‌ترم',due=jalali(date.today()+timedelta(days=2)))
        self.create_subject('فارسی')
        cal=CalendarDialog(self.w)
        self.assertEqual(cal.tree.topLevelItemCount(),3)
        cal.open_selected()
        self.w.goto_topic(*cal.pick)
        self.assertEqual(self.db.pid,pid)
        self.assertEqual(self.w.page,1)
        cal.show_table(True)
        self.assertGreaterEqual(cal.tree.topLevelItemCount(),7)
        cal.move(7)
        self.assertEqual(cal.offset,7)

    def test_mixed_classic_resources(self):
        p=new_plan()
        p.update(name='مسیر قدیمی',days=list(range(7)),duration=15)
        t=lesson('درس قبلی')
        self.db.apply(p,[t])
        self.db.save(0,'note','ماندگار')
        self.w.build()
        movie=self.root/'فیلم.mp4'
        movie.touch()
        x=self.add(t['id'],'video','فیلم مکمل',str(movie))
        self.add(t['id'],'past','نمونه‌سؤال')
        with patch('study_ui.QDesktopServices.openUrl',return_value=True) as launch:
            with patch('study_ui.tell',side_effect=lambda dialog,msg:self.fail(str(msg))):
                self.w.read_resource(x)
            self.assertEqual(Path(launch.call_args.args[0].toLocalFile()),movie)
        self.assertEqual(self.db.tasks[0]['note'],'ماندگار')
        self.assertEqual(len(forecast(self.db.snapshot())[0].work),3)
        with patch('study_ui.tell',return_value=True):
            self.w.detach(x)
        self.assertTrue(movie.exists())
        self.assertTrue(list(self.db.backups.glob('before-detach-*.json')))

    def test_all_kinds_small_screen_and_themes(self):
        lid=self.create_subject('نام بلند'*10)
        for k in ('notebook','task','project','notes','past','link','exam'):
            self.add(lid,k,'فعالیت طولانی'*14,'https://example.org/x' if k=='link' else '',
                     date.today().isoformat())
        for dark in (False,True):
            if self.w.dark!=dark:
                self.w.appearance()
            for page in (0,1,5,6,7):
                self.w.go(page)
                APP.processEvents()
                self.assertEqual(self.w.scroll.horizontalScrollBar().maximum(),0,(dark,page))
        d=StudyEditor(self.w,'school',kind='task')
        d.resize(660,500)
        d.show()
        for i in range(d.kind.count()):
            d.kind.setCurrentIndex(i)
            APP.processEvents()
            self.assertEqual(d.scroll.horizontalScrollBar().maximum(),0,d.kind.currentData())
        d.reject()

    def test_validation_and_cancel(self):
        d=StudyEditor(self.w,'book')
        d.name.setText('درس')
        d.first.setValue(25)
        d.last.setValue(12)
        with patch('study_forms.tell') as msg:
            d.save()
            msg.assert_called_once()
        d.reject()
        self.assertFalse(self.db.pid)

    def test_old_pdf_still_supports_external_open(self):
        path=self.root/'قدیم.pdf'
        make_pdf(path)
        p=new_plan()
        p.update(name='قدیم',days=list(range(7)),duration=15)
        rid='c'*32
        p['roots']=[dict(id=rid,mode=2,path=str(self.root),label='فایل',files=[path.name])]
        self.db.apply(p,[lesson('سند',root=rid,path=path.name)])
        self.w.build()
        with patch('window.open_pdf') as reader,patch('window.QDesktopServices.openUrl',return_value=True) as launch:
            self.w.open_lesson(0)
            reader.assert_called_once()
            launch.assert_not_called()
            self.w.open_file(rid,path.name,external=True)
            launch.assert_called_once()
