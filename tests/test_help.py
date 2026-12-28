import os
os.environ['QT_QPA_PLATFORM']='offscreen'
from pathlib import Path
from base64 import b64decode
import re
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from PySide6.QtCore import Qt,QTimer
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication,QLineEdit,QPushButton,QLabel

from academy import Store,new_plan,lesson
from design import init,theme
from guide_content import TOPICS,PAGE_TOPICS,EDITOR_TOPICS,PICTURES,QUICK,RELATED,STARTS
from help_ui import Guide,Picture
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

    def test_examples_can_launch_without_seeding(self):
        state=self.db.snapshot()
        for mode,_,name,_,action,key in STARTS:
            target=next(b for b in self.window.scroll.widget().findChildren(QPushButton)
                        if b.accessibleName()=='مثال '+name)
            seen=[]
            def choose():
                d=app.activeModalWidget()
                if isinstance(d,Guide):
                    image=d.scroll.widget().findChild(QLabel,'guidePicture')
                    seen.append((d.topic,d.action.text(),image.isVisible()))
                    d.action.click()
            QTimer.singleShot(60,choose)
            with patch.object(self.window,'start_path') as launch:
                target.click()
                self.assertEqual(seen,[(key,action,True)])
                launch.assert_called_once_with(mode)
        self.assertEqual(state,self.db.snapshot())

    def test_examples_and_zoom_at_minimum_size(self):
        g=Guide(self.window,'start')
        g.resize(700,440)
        g.show()
        for k in PICTURES:
            g.jump(k)
            view=g.scroll.widget()
            next(b for b in view.findChildren(QPushButton) if b.text()=='مثال تصویری').click()
            QTest.qWait(20)
            image=view.findChild(QLabel,'guidePicture')
            self.assertTrue(image.isVisible() and not image.pixmap().isNull(),k)
            self.assertLessEqual(image.pixmap().width(),image.width(),k)
            self.assertEqual(g.scroll.horizontalScrollBar().maximum(),0,k)
            zoom=Picture(g,k)
            zoom.show()
            zoom.full.click()
            app.processEvents()
            self.assertEqual(zoom.image.size(),zoom.pix.size())
            zoom.close()
        g.close()

    def test_search_words_and_related(self):
        g=Guide(self.window,'review')
        for q,topic in [('عقب افتادم','catchup'),('ثبت صفحه','progress'),('كتاب کاغذی','paper'),
                        ('تکلیف','school'),('pdf','reader'),('نشان درس','settings'),('سه بعدی','settings')]:
            g.query.setText(q)
            self.assertEqual(g.topic,topic,q)
        g.jump('start')
        next(b for b in g.scroll.widget().findChildren(QPushButton) if b.text()=='کتاب کاغذی').click()
        self.assertEqual(g.topic,'paper')
        self.assertEqual(g.query.text(),'')
        g.close()

    def test_quick_hint_dismissal_does_not_change_profile(self):
        plan=new_plan()
        plan.update(name='ریاضی',days=[0],duration=25)
        self.db.apply(plan,[lesson('تمرین')])
        self.window.build()
        before=self.db.snapshot()
        def find_hint():
            return [b for b in self.window.scroll.widget().findChildren(QPushButton) if b.text()=='متوجه شدم']
        find_hint()[0].click()
        self.window.go(0)
        self.assertFalse(find_hint())
        self.assertEqual(self.db.snapshot(),before)
        self.inspect_modal('today',self.window.guide_button.click)

    def test_study_context_keeps_unsaved_inputs(self):
        from study_forms import StudyEditor
        d=StudyEditor(self.window,'school',kind='task')
        d.name.setText('علوم')
        d.show()
        for kind,expected in [('task','school'),('book','paper'),('video','lesson'),('pdf','reader')]:
            d.kind.setCurrentIndex(d.kind.findData(kind))
            seen=[]
            def close():
                modal=app.activeModalWidget()
                if isinstance(modal,Guide):
                    seen.append(modal.topic)
                    modal.reject()
            QTimer.singleShot(60,close)
            next(b for b in d.findChildren(QPushButton) if b.text()=='راهنما').click()
            self.assertEqual(seen,[expected])
            self.assertEqual(d.name.text(),'علوم')
        d.reject()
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
        self.assertEqual(len(images),len(TOPICS)+len(PICTURES))
        root=Path(__file__).resolve().parents[1]
        originals=[root/'docs/welcome.png']
        for key,t in TOPICS.items():
            originals.append(root/'assets'/(t.icon+'.png'))
            if key in PICTURES and key!='start':
                originals.append(root/'assets'/'guide'/(PICTURES[key]+'.png'))
            self.assertIn(QUICK[key],output)
            self.assertTrue(set(RELATED[key]).issubset(TOPICS))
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
