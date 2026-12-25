import os
os.environ['QT_QPA_PLATFORM']='offscreen'
from pathlib import Path
from base64 import b64decode
import re
from tempfile import TemporaryDirectory
import unittest

from PySide6.QtCore import Qt,QTimer
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication,QLineEdit

from academy import Store,new_plan,lesson
from design import init,theme
from guide_content import TOPICS,PAGE_TOPICS,EDITOR_TOPICS
from help_ui import Guide
from setup_ui import Editor
from window import Window
from tools.make_guide import render

app = QApplication.instance() or QApplication([])
init(app)


class HelpTests(unittest.TestCase):
    def setUp(self):
        self.temp=TemporaryDirectory()
        self.db=Store(Path(self.temp.name))
        self.window=Window(self.db)
        self.window.resize(900,550)
        self.window.show()
        app.processEvents()

    def tearDown(self):
        self.window.close()
        self.window.deleteLater()
        app.processEvents()
        self.db.close()
        self.temp.cleanup()

    def inspect_modal(self,expected,action):
        self.window.activateWindow()
        app.processEvents()
        captured=[]
        def capture():
            dialog=app.activeModalWidget()
            if isinstance(dialog,Guide):
                captured.append(dialog.topic)
                QTest.keyClick(dialog,Qt.Key_Escape)
        QTimer.singleShot(45,capture)
        action()
        QTest.qWait(70)
        self.assertEqual(captured,[expected])

    def test_empty_and_f1(self):
        self.inspect_modal('start',self.window.guide_button.click)
        self.inspect_modal('start',lambda: QTest.keyClick(self.window,Qt.Key_F1))
        self.assertFalse(self.db.plans)

    def test_each_context(self):
        plan=new_plan()
        plan.update(name='معماری',days=[2],duration=45)
        self.db.apply(plan,[lesson('تمرین')])
        snapshot=self.db.snapshot()
        self.window.build()
        for i,topic in enumerate(PAGE_TOPICS):
            self.window.go(i)
            self.inspect_modal(topic,self.window.guide_button.click)
            self.assertEqual(self.window.page,i)
        self.assertEqual(self.db.snapshot(),snapshot)

    def test_wizard_preserves_draft(self):
        e=Editor(self.window)
        e.resize(700,470)
        e.show()
        e.name.setText('پایتون')
        e.raw.setPlainText('مثال اول')
        for i,key in enumerate(EDITOR_TOPICS):
            app.processEvents()
            self.inspect_modal(key,e.guide_button.click)
            self.assertEqual(e.stack.currentIndex(),i)
            self.assertEqual(e.name.text(),'پایتون')
            if i<2:
                e.advance()
        self.assertEqual(e.items[0]['title'],'مثال اول')
        self.assertFalse(self.db.plans)
        e.reject()

    def test_search_and_return(self):
        g=Guide(self.window,'tree')
        g.show()
        for text,expected in [('تايمر','timer'),('پشتيبان','backup'),('فیلم','folders'),('json','backup')]:
            g.query.setText(text)
            self.assertEqual(g.topic,expected)
        g.query.setText('abcd9876543')
        self.assertIsNone(g.topic)
        self.assertFalse(g.prev.isEnabled())
        self.assertFalse(g.next.isEnabled())
        g.query.clear()
        self.assertEqual(g.topic,'tree')
        g.close()

    def test_steps_in_both_themes(self):
        for dark in [False,True]:
            theme(dark)
            g=Guide(self.window)
            g.resize(700,440)
            g.show()
            for k in TOPICS:
                app.processEvents()
                self.assertEqual(g.topic,k)
                self.assertEqual(g.layoutDirection(),Qt.RightToLeft)
                self.assertEqual(g.scroll.horizontalScrollBar().maximum(),0)
                self.assertEqual(g.menu.horizontalScrollBar().maximum(),0)
                g.next.click()
            self.assertFalse(g.next.isEnabled())
            g.prev.click()
            self.assertEqual(g.topic,'backup')
            g.close()

    def test_static_copy_matches(self):
        output=render()
        self.assertEqual((Path(__file__).resolve().parents[1]/'docs'/'START-FA.html').read_text(encoding='utf-8'),output)
        for k,t in TOPICS.items():
            self.assertIn(t.question,output)
            self.assertIn(f'href="#{k}"',output)
            self.assertIn(f'id="{k}"',output)
        images=re.findall(r'src="data:image/png;base64,([^"]+)"',output)
        self.assertEqual(len(images),len(TOPICS)+1)
        root=Path(__file__).resolve().parents[1]
        originals=[root/'docs/welcome.png']+[root/'assets'/(t.icon+'.png') for t in TOPICS.values()]
        for image,original in zip(images,originals):
            self.assertEqual(b64decode(image,validate=True),original.read_bytes())
        self.assertNotIn('src="http',output)
        self.assertNotIn('href="http',output)

    def test_custom_name_and_reset(self):
        editor=self.window.scroll.widget().findChild(QLineEdit,'learnerName')
        self.assertEqual(self.window.academy_name,'آکادمی من')
        editor.setText('  رضا  ')
        self.assertEqual(self.window.heading.text(),'آکادمی رضا')
        self.window.close()
        w=Window(self.db)
        self.assertEqual(w.windowTitle(),'آکادمی رضا')
        plan=new_plan()
        plan.update(name='معماری',days=[0],duration=30)
        self.db.apply(plan,[lesson('تمرین')])
        self.db.save(0,'status',2)
        previous=self.db.snapshot()
        w.build()
        self.assertEqual(w.brand.text(),'آکادمی رضا')
        w.go(6)
        field=w.scroll.widget().findChild(QLineEdit,'learnerName')
        field.setText('مریم')
        self.assertEqual(w.brand.text(),'آکادمی مریم')
        self.assertEqual(w.windowTitle(),'آکادمی مریم')
        self.assertEqual(previous,self.db.snapshot())
        field.clear()
        self.assertEqual(w.brand.text(),'آکادمی من')
        self.assertFalse(w.pref.contains('learner'))
        w.close()
        w.deleteLater()

    def test_legacy_profile(self):
        from main import profile_folder,QStandardPaths
        self.assertEqual(app.applicationName(),'My Academy')
        original=app.applicationName()
        try:
            app.setApplicationName('Farzin AI Academy Public')
            legacy=Path(QStandardPaths.writableLocation(QStandardPaths.AppLocalDataLocation))
        finally:
            app.setApplicationName(original)
        self.assertEqual(profile_folder(),legacy)

    def test_long_and_mixed_names(self):
        field=self.window.scroll.widget().findChild(QLineEdit,'learnerName')
        field.setText('رضا\u202e   محمدی')
        self.assertEqual(self.window.academy_name,'آکادمی رضا محمدی')
        field.setText('م'*32)
        app.processEvents()
        self.assertLessEqual(self.window.minimumSizeHint().width(),900)
        self.assertEqual(self.window.heading.toolTip(),'آکادمی '+'م'*32)
        self.assertEqual(self.window.scroll.horizontalScrollBar().maximum(),0)
