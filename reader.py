"""Local raster PDF reader. Page navigation is distinct from completing a reading assignment."""
from math import isfinite
from pathlib import Path
from motion import Sheet
from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QImage, QPixmap, QShortcut, QKeySequence
from PySide6.QtWidgets import QLabel, QScrollArea
import pypdfium2 as pdf
from pypdfium2 import raw

from academy import fa
from catalog import local_path, resolve_file
from design import box, row, label, button
from setup_ui import spin, tell
from help_ui import bind_help, show_guide


def local_file(source):
    path = local_path(str(source))
    return resolve_file(str(path.parent),path.name)


def page_count(source):
    with pdf.PdfDocument(local_file(source)) as doc:
        if not 1<=len(doc)<=1000000:
            raise ValueError('تعداد صفحه‌های فایل معتبر نیست.')
        return len(doc)


def raster(doc, number, width):
    page = doc[number-1]
    try:
        w,h=page.get_size()
        if not all(isfinite(x) and 0<x<100000 for x in (w,h)):
            raise ValueError('ابعاد صفحه معتبر نیست.')
        scale=min(width/w,5200/max(w,h),(12_000_000/(w*h))**0.5)
        bmp=page.render(scale=scale,force_bitmap_format=raw.FPDFBitmap_BGR)
        try:
            return QImage(bytes(bmp.buffer),bmp.width,bmp.height,bmp.stride,QImage.Format_BGR888).copy()
        finally:
            bmp.close()
    finally:
        page.close()


class ReaderDialog(Sheet):
    def __init__(self,parent,db,path,key,first=1,checkpoint=None):
        super().__init__(parent)
        self.db,self.key,self.checkpoint=db,key,checkpoint
        self.setWindowTitle('مطالعهٔ PDF   ·   '+Path(path).name)
        self.setMinimumSize(680,450)
        size=parent.screen().availableGeometry()
        self.resize(min(1080,size.width()-60),min(875,size.height()-70))
        self.doc=pdf.PdfDocument(local_file(path))
        if not 1<=len(self.doc)<=1000000:
            self.doc.close()
            raise ValueError('فایل خواندنی نیست.')
        outer=box(self,margin=14,spacing=8)
        nav=row(outer)
        self.prev=button(nav,'قبلی',lambda:self.move(-1))
        self.number=spin(nav,len(self.doc),min(len(self.doc),db.study['marks'].get(key,first)),1)
        self.number.setAccessibleName('صفحهٔ PDF')
        label(nav,'از '+fa(len(self.doc)),'tag')
        self.next=button(nav,'بعدی',lambda:self.move(1))
        nav.addStretch()
        self.zoom=spin(nav,250,100,40,' ٪')
        self.zoom.setSingleStep(10)
        self.zoom.setAccessibleName('بزرگ‌نمایی')
        button(nav,'عرض صفحه',lambda:self.zoom.setValue(100),'flat')
        self.area=QScrollArea()
        self.area.setLayoutDirection(Qt.LeftToRight)
        self.area.setAlignment(Qt.AlignHCenter|Qt.AlignTop)
        self.picture=QLabel()
        self.area.setWidget(self.picture)
        outer.addWidget(self.area,1)
        foot=row(outer)
        help_action=lambda:show_guide(self,'reader')
        self.help_key=bind_help(self,help_action)
        button(foot,'راهنما',help_action,'flat')
        self.caption=label(foot,'','muted',1,True)
        if checkpoint:
            button(foot,'تا این صفحه خواندم',self.read,'primary')
        button(foot,'بستن',self.accept)
        self.debounce=QTimer(self)
        self.debounce.setSingleShot(True)
        self.debounce.timeout.connect(self.draw)
        self.number.valueChanged.connect(self.draw)
        self.zoom.valueChanged.connect(self.draw)
        for keycode,step in [('PgDown',1),('PgUp',-1)]:
            shortcut=QShortcut(QKeySequence(keycode),self)
            shortcut.activated.connect(lambda s=step:self.move(s))
        self.finished.connect(self.release)

    def release(self,*args):
        self.debounce.stop()
        if self.doc is not None:
            self.doc.close()
            self.doc=None

    def resizeEvent(self,event):
        super().resizeEvent(event)
        if hasattr(self,'debounce'):
            self.debounce.start(120)

    def showEvent(self,event):
        super().showEvent(event)
        self.draw()

    def move(self,step):
        self.number.setValue(self.number.value()+step)

    def draw(self,*args):
        if self.doc is None:
            return
        n=self.number.value()
        self.prev.setEnabled(n>1)
        self.next.setEnabled(n<len(self.doc))
        width=max(250,self.area.width()-26)*self.zoom.value()/100
        try:
            image=raster(self.doc,n,width)
            if image.isNull():
                raise ValueError()
        except (ValueError,RuntimeError,OverflowError,OSError,pdf.PdfiumError):
            self.picture.clear()
            self.caption.setText('این صفحه نمایش داده نشد. صفحهٔ دیگری را امتحان کن.')
            return
        self.picture.setPixmap(QPixmap.fromImage(image))
        self.picture.adjustSize()
        self.area.verticalScrollBar().setValue(0)
        if self.db.study['marks'].get(self.key)!=n:
            self.db.update_study(marks={**self.db.study['marks'],self.key:n})
        self.caption.setText(fa(f'نشانگر روی صفحهٔ {n} ذخیره شد.'))

    def read(self):
        if self.picture.pixmap().isNull():
            return
        if self.checkpoint(self.number.value()):
            self.caption.setText('مطالعه تا صفحهٔ '+fa(self.number.value())+' ثبت شد.')


def open_pdf(parent, db, path, key, first=1, checkpoint=None):
    try:
        dialog=ReaderDialog(parent,db,path,key,first,checkpoint)
    except (OSError,ValueError,RuntimeError,pdf.PdfiumError):
        tell(parent,'این PDF باز نشد. محل فایل، سالم بودن و نداشتن رمز را بررسی کن.')
        return
    try:
        dialog.exec()
    finally:
        dialog.release()
        dialog.deleteLater()
