"""Public 1.0.1 regressions, with the same Windows path shape as a local course."""
import os
os.environ['QT_QPA_PLATFORM']='offscreen'
import tempfile,unittest
from datetime import date
from pathlib import Path
from unittest.mock import patch
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication,QComboBox,QSpinBox,QLineEdit,QTreeWidget,QPushButton
from PySide6.QtTest import QTest
from academy import Store,new_plan,lesson
from setup_ui import Editor
from design import init
from catalog import classify
from window import Window,hours

APP = QApplication.instance() or QApplication([])
init(APP)


class Journeys(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.db = Store(self.root/'profile')
        self.w = Window(self.db)
        self.w.resize(990,625)
        self.w.motion_enabled = False
        self.w.show()
        APP.processEvents()

    def tearDown(self):
        self.w.focus.shutdown()
        self.w.close()
        self.w.deleteLater()
        APP.processEvents()
        self.db.close()
        self.tmp.cleanup()

    def scan(self,e,path):
        e.path.setText(str(path))
        QTest.keyClick(e.path,Qt.Key_Return)
        self.wait_for(e)

    def wait_for(self,e):
        for _ in range(200):
            if e.stack.isEnabled():
                return
            QTest.qWait(15)
        self.fail('scan did not finish')

    def course(self,name='Python'):
        directory=self.root/name
        for section in ('01 - تمرین','02 - مثال'):
            d=directory/section
            d.mkdir(parents=True)
            for filename in ('1. Intro.mp4','2. Test.mp4','10. End.mp4','1. Intro.srt','Task.py','جزوه.pdf'):
                (d/filename).touch()
        e=Editor(self.w)
        e.show()
        self.scan(e,directory)
        e.name.setText('یادگیری '+str(len(self.db.plans)+1))
        e.next.click()
        e.next.click()
        e.days[0].click()
        e.duration.setValue(45)
        e.next.click()
        self.w.build()
        APP.processEvents()
        return directory

    def test_two_courses_via_enter(self):
        self.course('معماری')
        self.assertEqual(self.db.badge(0),'home')
        self.assertEqual(len(self.db.tasks),6)
        self.db.save(0,'note','تمرین پلان')
        self.db.save(0,'status',2)
        self.course()
        self.assertEqual(self.db.badge(0),'code')
        self.assertEqual(self.db.done(),0)
        self.w.switch(0)
        self.assertEqual(self.db.done(),1)
        self.assertEqual(self.db.tasks[0]['note'],'تمرین پلان')

    def test_chapter_resources(self):
        root=self.course()
        self.w.go(1,0)
        q=next(q for q in self.w.scroll.widget().findChildren(QComboBox)
               if q.accessibleName()=='انتخاب فایل جانبی')
        self.assertEqual(q.count(),3)
        self.assertTrue(q.toolTip().endswith('1. Intro.srt'))
        ix=next(i for i in range(q.count()) if 'Task' in q.itemText(i))
        q.setCurrentIndex(ix)
        self.assertEqual(q.toolTip(),'01 - تمرین/Task.py')
        with patch('window.subprocess.Popen') as show,patch('window.QDesktopServices.openUrl') as run:
            self.w.open_file(next(iter(self.db.roots)),q.toolTip())
            self.assertEqual(Path(show.call_args.args[0][-1]),root/'01 - تمرین'/'Task.py')
            run.assert_not_called()

    def test_empty_rescan_and_case_change(self):
        root=self.course()
        e=Editor(self.w,True)
        r=e.p['roots'][0]
        before=e.items[0]['id']
        e.begin(str(root),r)
        self.wait_for(e)
        # Simulate the scan result without renaming or removing any real course files.
        with patch('setup_ui.scan',return_value=(['01 - تمرین/1. INTRO.MP4'],0,0)):
            e.rescan()
            self.wait_for(e)
        self.assertEqual(e.items[0]['path'],'01 - تمرین/1. INTRO.MP4')
        with patch('setup_ui.scan',return_value=([],0,0)):
            e.rescan()
            self.wait_for(e)
        self.assertEqual(e.items[0]['id'],before)
        self.assertEqual(len(e.items),6)
        self.assertEqual(e.p['roots'][0]['files'],[])
        self.assertIn('پیدا نشد',e.status.text())

    def test_manual_time_preserves_form(self):
        self.course()
        self.w.go(1)
        view=self.w.scroll.widget()
        manual,custom=view.findChildren(QSpinBox)
        custom.setValue(42)
        manual.setValue(7)
        manual.setValue(12)
        self.assertEqual(self.w.scroll.widget(),view)
        self.assertEqual(custom.value(),42)
        self.assertEqual(self.db.seconds(0),720)
        self.assertIn('۱۲',self.w.lesson_total.text())

    def test_search_across_persian_variants(self):
        self.course()
        self.w.go(4)
        tree=self.w.scroll.widget().findChild(QTreeWidget)
        query=self.w.scroll.widget().findChild(QLineEdit)
        query.setText('تمرین ۱۰')
        self.assertIn('End',tree.currentItem().text(0))
        query.setText('تمرين ۲')
        self.assertIn('Test',tree.currentItem().text(0))
        query.setText('هیچ مطلبی')
        self.assertIsNone(tree.currentItem())
        query.clear()
        self.assertIn('Intro',tree.currentItem().text(0))

    def test_timer_live_and_complete(self):
        self.course()
        self.w.focus.start(0)
        self.w.go(0)
        self.w.focus.clock.pending[date.today()]=3
        self.w.focus.render()
        self.assertEqual(self.w.home_time.text(),hours(3))
        self.w.status(1,2)
        self.assertEqual(self.w.focus.clock.idx,0)
        self.w.status(0,2)
        self.assertEqual(self.w.focus.clock.mode,'idle')
        self.assertGreaterEqual(self.db.seconds(0),3)
        self.assertEqual(hours(3),'۳ ثانیه')

    def test_override_and_dinner(self):
        self.course()
        self.db.config(pace=3,time='18:00',duration=30,dinner=True,out='20:30',back='21:30')
        self.db.set_slot(0,'19:45',45)
        self.assertEqual(self.db.session(1)['time'],'21:30')
        self.assertEqual(self.db.session(2)['time'],'22:00')

    def test_subtitles_are_not_courses(self):
        self.assertEqual(classify(['01.srt'],0),[])
        self.assertEqual(classify(['01.srt','02.dxf'],0),['02.dxf'])
