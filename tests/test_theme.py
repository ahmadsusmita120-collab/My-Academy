"""Light, glass, and in-place switching. All preferences live in a disposable profile."""
import os
os.environ['QT_QPA_PLATFORM']='offscreen'
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from PySide6.QtCore import Qt
from PySide6.QtGui import QColor,QPalette
from PySide6.QtWidgets import (QApplication,QPlainTextEdit,QLineEdit,QTreeWidget,
                               QStyleOptionViewItem)
from PySide6.QtTest import QTest
from academy import Store,lesson,new_plan
from design import init,theme
from motion import Glass,Surface,_night_layers
from study_forms import StudyEditor
from window import Window

APP=QApplication.instance() or QApplication([])
init(APP)


def luminance(color):
    channels=QColor(color).getRgbF()[:3]
    return sum(w*(v/12.92 if v<=.04045 else ((v+.055)/1.055)**2.4)
               for w,v in zip((.2126,.7152,.0722),channels))


class Themes(unittest.TestCase):
    def setUp(self):
        self.temp=TemporaryDirectory()
        self.db=Store(Path(self.temp.name))
        self.open_window()

    def open_window(self):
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
        theme(False)

    def toggle(self):
        QTest.mouseClick(self.w.toggle_theme,Qt.LeftButton)
        APP.processEvents()

    def course(self):
        p=new_plan()
        p.update(name='ریاضی',days=list(range(7)),duration=30)
        self.db.apply(p,[lesson('جبر'),lesson('هندسه')])
        self.w.build()
        APP.processEvents()

    def test_choice_survives_reopen_in_same_profile(self):
        before=self.db.snapshot()
        self.assertFalse(self.w.dark)
        self.assertIn('تیره',self.w.toggle_theme.accessibleName())
        self.toggle()
        self.w.close()
        self.w.deleteLater()
        self.open_window()
        self.assertTrue(self.w.dark)
        self.assertIn('روشن',self.w.toggle_theme.accessibleName())
        self.toggle()
        self.assertFalse(self.w.dark)
        self.assertEqual(self.db.snapshot(),before)

    def test_artwork_is_local_and_the_rasters_are_reused(self):
        from illustration import SCENES,artwork,scaled_art,object_pixmap
        from subjects import TITLES
        self.assertEqual(len(SCENES),25)
        self.assertTrue(set(TITLES)-{'auto'}<=SCENES)
        for key in SCENES:
            self.assertTrue(artwork(key).hasAlphaChannel(),key)
            pix=scaled_art(key,48)
            self.assertEqual(pix.width(),48)
            self.assertIs(pix,scaled_art(key,48))
            self.assertEqual(object_pixmap(key,24).deviceIndependentSize().width(),24)
            self.assertEqual(pix.devicePixelRatio(),1)
        self.assertTrue(artwork('../other').isNull())

    def test_compact_and_tall_welcome_keep_the_same_controls(self):
        from illustration import Illustration
        field=self.w.findChild(QLineEdit,'learnerName')
        field.setText('سحر')
        for width,height in [(1080,655),(890,540),(1260,810),(890,540)]:
            self.w.resize(width,height)
            self.toggle()
            QTest.qWait(20)
            images=self.w.scroll.widget().findChildren(Illustration)
            self.assertEqual({i.scene for i in images},{'video','campus','books'})
            for art in images:
                self.assertTrue(art.isVisible())
                self.assertEqual(art.width()>=90,height>=648)
            self.assertEqual(self.w.scroll.horizontalScrollBar().maximum(),0)
            self.assertEqual(self.w.scroll.verticalScrollBar().maximum(),0)
            self.assertEqual(field.text(),'سحر')

    def test_badge_preview_and_agenda_follow_the_selected_subject(self):
        from illustration import Illustration
        from PySide6.QtWidgets import QComboBox
        self.course()
        self.w.go(6)
        root=self.w.scroll.widget()
        combo=next(b for b in root.findChildren(QComboBox) if b.accessibleName()=='نشان درس')
        preview=root.findChild(Illustration,'art_maths')
        self.assertIsNotNone(preview)
        for key in ['power','auto','code']:
            i=combo.findData(key)
            self.assertGreaterEqual(i,0)
            combo.setCurrentIndex(i)
            combo.activated.emit(i)
            self.toggle()
            self.assertEqual(preview.scene,'maths' if key=='auto' else key)
            self.assertEqual(self.db.cfg['badge'],key)
        self.w.go(0)
        APP.processEvents()
        self.assertTrue(self.w.scroll.widget().findChild(Illustration,'art_code').isVisible())
        self.assertEqual(self.w.scroll.horizontalScrollBar().maximum(),0)

    def test_dark_only_colors_for_the_three_entry_routes(self):
        from PySide6.QtWidgets import QPushButton
        from motion import ENTRY_COLORS
        cards={c.property('entryKind'):c for c in self.w.scroll.widget().findChildren(Glass)
               if c.property('entryKind')}
        self.assertEqual(set(cards),set(ENTRY_COLORS))
        buttons=[c.findChild(QPushButton,'primary') for c in cards.values()]
        def fills():
            images=[b.grab().toImage() for b in buttons]
            return {im.pixelColor(im.width()//10,im.height()//2).name() for im in images}
        light=fills()
        self.assertEqual(light,{'#087062'})
        self.toggle()
        self.assertEqual(len(fills()),3)
        self.assertTrue(all(b.isVisible() and b.accessibleName() for b in buttons))
        self.toggle()
        self.assertEqual(fills(),light)

    def test_dark_background_and_panel_contrast(self):
        self.toggle()
        def check(image,kind):
            peak=max(luminance(image.pixelColor(x,y)) for x in range(14,image.width()-14,11)
                     for y in range(14,image.height()-14,11))
            for role in (QPalette.WindowText,QPalette.Link,QPalette.PlaceholderText):
                c=APP.palette().color(role)
                self.assertGreaterEqual((luminance(c)+.05)/(peak+.05),4.5,(kind,role))
        check(_night_layers()[0].toImage(),'backdrop')
        for kind in ('hero','card','rail'):
            panel=Glass(kind)
            panel.resize(890,540)
            check(panel.grab().toImage(),kind)
            panel.deleteLater()

    def test_text_on_lit_and_shaded_parts_of_entry_buttons(self):
        from motion import ENTRY_COLORS
        from PySide6.QtWidgets import QPushButton
        self.toggle()
        for panel in self.w.scroll.widget().findChildren(Glass):
            route=panel.property('entryKind')
            if not route:
                continue
            _,top,bottom=ENTRY_COLORS[route]
            ink=panel.findChild(QPushButton,'primary').palette().color(QPalette.ButtonText)
            for fill in (top,bottom):
                self.assertGreaterEqual((luminance(fill)+.05)/(luminance(ink)+.05),4.5,route)

    def test_flat_light_and_frosted_dark(self):
        surface=Surface()
        surface.resize(600,380)
        panel=Glass('card')
        panel.setParent(surface)
        panel.setGeometry(10,20,550,300)
        surface.show()
        try:
            light=panel.grab().toImage()
            self.assertEqual(light.pixelColor(70,80).name(),'#ffffff')
            self.assertEqual(light.pixelColor(400,200).name(),'#ffffff')
            self.toggle()
            sharp,blur=_night_layers()
            self.assertIs(blur,_night_layers()[1])
            self.assertEqual(sharp.size(),blur.size())
            self.assertNotEqual(sharp.toImage(),blur.toImage())
            dark=panel.grab().toImage()
            self.assertNotEqual(dark.pixelColor(70,80),dark.pixelColor(400,200))
            self.toggle()
            self.assertEqual(light,panel.grab().toImage())
        finally:
            surface.close()
            surface.deleteLater()

    def test_note_and_timer_survive_a_switch(self):
        self.course()
        self.w.go(1)
        edit=self.w.scroll.widget().findChild(QPlainTextEdit)
        edit.setPlainText('یک یادداشت در حال نوشتن')
        self.w.focus.start(0)
        clock=self.w.focus.clock
        mode=clock.mode
        self.assertNotEqual(mode,'idle')
        for _ in range(2):
            self.toggle()
            self.assertEqual(self.w.page,1)
            self.assertIs(self.w.focus.clock,clock)
            self.assertEqual(clock.mode,mode)
            self.assertEqual(edit.toPlainText(),'یک یادداشت در حال نوشتن')
            self.assertEqual(self.w.scroll.horizontalScrollBar().maximum(),0)

    def test_filtered_tree_keeps_search_and_recolors(self):
        self.course()
        self.w.go(4)
        root=self.w.scroll.widget()
        tree=root.findChild(QTreeWidget)
        search=root.findChild(QLineEdit)
        search.setText('هندسه')
        current=tree.currentItem()
        index=tree.model().index(0,0)
        def accent():
            opt=QStyleOptionViewItem()
            opt.initFrom(tree)
            tree.itemDelegate().initStyleOption(opt,index)
            return opt.palette.color(QPalette.Text)
        first=accent()
        self.toggle()
        self.assertEqual(search.text(),'هندسه')
        self.assertIs(tree.currentItem(),current)
        self.assertNotEqual(first,accent())
        self.assertEqual(accent(),tree.palette().color(QPalette.Link))
        self.w.map_toggle()
        from PySide6.QtWidgets import QGraphicsSimpleTextItem
        def map_inks():
            return {i.brush().color().name() for i in self.w.flow.canvas.items()
                    if isinstance(i,QGraphicsSimpleTextItem)}
        self.assertIn('#f2fdfa',map_inks())
        self.toggle()
        self.assertTrue(self.w.map_mode)
        self.assertEqual(self.w.flow.backgroundBrush().color().name(),'#f7f9fa')
        self.assertIn('#f3eddf',map_inks())

    def test_book_form_in_both_themes(self):
        for dark in (True,False):
            self.toggle()
            self.assertEqual(self.w.dark,dark)
            dialog=StudyEditor(self.w,'book')
            dialog.resize(600,440)
            dialog.show()
            APP.processEvents()
            self.assertEqual(dialog.scroll.horizontalScrollBar().maximum(),0)
            self.assertFalse(dialog.grab().isNull())
            self.assertEqual(dialog.palette().color(QPalette.Text).lightness()>170,dark)
            dialog.reject()
            dialog.deleteLater()
        self.assertFalse(self.db.plans)
