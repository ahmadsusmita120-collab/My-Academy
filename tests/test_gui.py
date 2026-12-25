import os
os.environ['QT_QPA_PLATFORM']='offscreen'
from pathlib import Path
import tempfile,unittest
from unittest.mock import patch
from datetime import date
from PySide6.QtCore import Qt, QTime
from PySide6.QtGui import QFontDatabase
from PySide6.QtWidgets import QApplication,QScrollArea,QTreeWidget,QPlainTextEdit,QLineEdit,QPushButton
from PySide6.QtTest import QTest
from academy import Store,lesson,new_plan,jalali
from design import init
from setup_ui import Editor,parse_date,gettime
from window import Window
from main import verify

APP = QApplication.instance() or QApplication([])
init(APP)


class Gui(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.db = Store(self.root)
        self.w = Window(self.db)
        self.w.motion_enabled = False
        self.w.resize(900,560)
        self.w.show()
        APP.processEvents()

    def tearDown(self):
        self.w.focus.shutdown()
        self.w.close()
        self.w.deleteLater()
        APP.processEvents()
        self.db.close()
        self.temp.cleanup()

    def make(self):
        editor = Editor(self.w)
        editor.name.setText('سفال و سرامیک')
        editor.raw.setPlainText('آشنایی > ترکیب خاک\nساخت > کاسه\nلعاب')
        editor.next.click()
        editor.next.click()
        editor.days[1].click()
        editor.duration.setValue(30)
        editor.next.click()
        self.w.build()
        APP.processEvents()

    def test_empty_start(self):
        self.assertFalse(self.db.cfg)
        self.assertEqual(self.w.layoutDirection(),Qt.RightToLeft)
        self.assertIn('Vazirmatn',QFontDatabase.families())
        self.assertTrue(any('اولین مسیر' in b.text() for b in self.w.findChildren(QPushButton)))

    def test_clock(self):
        editor = Editor(self.w)
        editor.out.setTime(QTime(20,30))
        self.assertEqual(editor.out.displayFormat(),'HH:mm')
        self.assertEqual(gettime(editor.out),'20:30')
        self.assertEqual(parse_date(jalali(date.today())),date.today())
        self.assertEqual(parse_date('2026-12-25'),date(2026,12,25))

    def wait_for(self,editor):
        for i in range(100):
            QTest.qWait(20)
            if editor.stack.isEnabled():
                break
        self.assertTrue(editor.stack.isEnabled())

    def test_architecture_flow(self):
        base = self.root/'معماری'
        d = base/'01 پلان'/'تمرین'
        d.mkdir(parents=True)
        for name in ['10.mkv','02.mp4','پروژه.dwg','منبع.pdf','skip.bat']:
            (d/name).touch()
        editor = Editor(self.w)
        editor.show()
        editor.begin(str(base))
        self.wait_for(editor)
        self.assertEqual(len(editor.items),2)
        other = self.root/'نورپردازی'
        other.mkdir()
        (other/'جلسه.mp4').touch()
        editor.begin(str(other))
        self.wait_for(editor)
        editor.next.click()
        editor.move_item(1)
        editor.next.click()
        editor.days[4].click()
        editor.duration.setValue(40)
        editor.next.click()
        self.w.build()
        self.assertEqual(self.db.badge(0),'home')
        self.assertEqual(self.db.tasks[0]['title'],'10')
        self.assertEqual(len(self.db.tasks),3)
        self.assertEqual(len(self.db.resources(0)),2)
        self.assertEqual(self.db.branches(0),['معماری','01 پلان','تمرین'])
        self.assertTrue((d/'skip.bat').exists())
        self.w.go(4)
        tree = self.w.scroll.widget().findChild(QTreeWidget)
        self.assertEqual(tree.topLevelItemCount(),2)
        self.w.map_toggle()
        self.w.flow.draw(['معماری','01 پلان'])
        self.w.flow.zoom(1.16)
        self.assertGreater(self.w.flow.transform().m11(),1)
        with patch('window.QDesktopServices.openUrl',return_value=True) as handler:
            self.w.open_lesson(0)
            self.assertEqual(Path(handler.call_args[0][0].toLocalFile()),d/'10.mkv')
        self.db.save(0,'status',2)
        orig = self.db.tasks[0]['id']
        (d/'20.mp4').touch()
        (d/'10.mkv').unlink()
        update = Editor(self.w,True)
        update.roots.setCurrentIndex(0)
        update.rescan()
        self.wait_for(update)
        self.assertEqual(len(update.items),4)
        update.advance()
        update.advance()
        with patch('setup_ui.tell',return_value=True):
            update.advance()
        self.assertEqual(self.db.tasks[0]['id'],orig)
        self.assertEqual(self.db.done(),1)
        with patch('window.tell') as warning:
            self.w.open_lesson(0)
            warning.assert_called_once()

    def test_uncheck_and_manual(self):
        editor = Editor(self.w)
        editor.name.setText('طراحی')
        editor.raw.setPlainText('اول\nدوم\nسوم')
        editor.advance()
        editor.tree.topLevelItem(0).setCheckState(0,Qt.Unchecked)
        editor.tree.topLevelItem(1).setText(1,'شاخه / بخش')
        editor.advance()
        editor.days[0].click()
        editor.duration.setValue(15)
        editor.advance()
        self.assertEqual(len(self.db.tasks),2)
        self.assertEqual(self.db.branches(0),['درس‌های دستی','شاخه','بخش'])

    def test_all_pages_and_themes(self):
        self.make()
        for mode in range(2):
            self.w.appearance()
            for page in range(8):
                self.w.go(page)
                APP.processEvents()
                self.assertEqual(self.w.page,page)
                self.assertFalse(self.w.grab().isNull())
                self.assertEqual(self.w.scroll.horizontalScrollBar().maximum(),0,(page,mode))

    def test_notes_and_timer_guard(self):
        self.make()
        self.w.go(1)
        self.w.scroll.widget().findChild(QPlainTextEdit).setPlainText('ادامه فردا')
        self.w.status(0,2)
        self.assertEqual(self.db.tasks[0]['note'],'ادامه فردا')
        self.w.focus.start(1)
        with patch('window.tell') as warning:
            self.assertFalse(self.w.unlocked())
            warning.assert_called_once()
        self.w.focus.finish()
        self.assertEqual(self.db.tasks[1]['status'],1)

    def test_calendar_edit(self):
        self.make()
        self.db.save(1,'status',2)
        self.db.save(2,'note','یادداشت')
        editor = Editor(self.w,True,2)
        editor.start.setText('2028-12-24')
        editor.duration.setValue(60)
        editor.fixed.click()
        editor.time.setTime(QTime(16,30))
        with patch('setup_ui.tell',return_value=True):
            editor.advance()
        self.assertEqual(self.db.cfg['start'],'2028-12-24')
        self.assertEqual(self.db.session(0)['time'],'16:30')
        self.assertEqual(self.db.tasks[1]['status'],2)
        self.assertEqual(self.db.tasks[2]['note'],'یادداشت')

    def test_offline(self):
        with patch('socket.socket.connect',side_effect=AssertionError('network')) as connect:
            verify(APP,self.root/'standalone')
            connect.assert_not_called()


    def test_really_long_names(self):
        p = new_plan()
        p.update(name='abc'*33,days=[0,2,3],duration=90,goal='a'*248)
        self.db.apply(p,[lesson('درس'+'longname'*27,'فصل'+'z'*100) for i in range(5)])
        self.w.build()
        for page in [0,1,2,3,4,5,6,7]:
            self.w.go(page)
            APP.processEvents()
            self.assertEqual(self.w.scroll.horizontalScrollBar().maximum(),0,page)

    def test_diagram_drill(self):
        self.make()
        self.w.go(4)
        self.w.map_toggle()
        APP.processEvents()
        flow = self.w.flow
        point = flow.mapFromScene(110,35)
        QTest.mouseClick(flow.viewport(),Qt.LeftButton,Qt.NoModifier,point)
        QTest.qWait(50)
        self.assertEqual(flow.path,['درس‌های دستی','آشنایی'])
        QTest.mouseClick(flow.viewport(),Qt.LeftButton,Qt.NoModifier,flow.mapFromScene(110,35))
        QTest.qWait(50)
        self.assertEqual((self.w.page,self.w.index),(1,0))

    def test_ignore_known_resources(self):
        p = self.root/'course'
        p.mkdir()
        for f in ('1.mp4','2.mkv'):
            (p/f).touch()
        editor = Editor(self.w)
        editor.begin(str(p))
        self.wait_for(editor)
        editor.advance()
        editor.tree.topLevelItem(0).setCheckState(0,Qt.Unchecked)
        editor.advance()
        editor.duration.setValue(35)
        editor.days[0].click()
        editor.advance()
        self.assertEqual(self.db.resources(0),['1.mp4'])
        update = Editor(self.w,True)
        update.rescan()
        self.wait_for(update)
        self.assertEqual(len(update.items),1)
