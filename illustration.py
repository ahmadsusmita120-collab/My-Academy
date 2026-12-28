"""Local 3D illustrations, with their lighting drawn separately for each surface."""
from functools import lru_cache

from PySide6.QtCore import Qt, QEvent, QRectF, QPointF
from PySide6.QtGui import (QColor, QPainter, QPainterPath, QPixmap, QRadialGradient,
                           QLinearGradient, QBrush, QPen)
from PySide6.QtWidgets import QWidget
from academy import BUNDLE
from motion import Tween,is_dark

# Only bundled assets are eligible, including when a lesson came from a backup.
SCENES=frozenset("""
    books calendar campus celebrate chart clock code craft cup english folder gear home
    idea maths moon pin power school stats study sun target thermal video
""".split())


@lru_cache(maxsize=32)
def artwork(name):
    if name not in SCENES:
        return QPixmap()
    return QPixmap(str(BUNDLE/'assets'/(name+'.png')))


@lru_cache(maxsize=96)
def scaled_art(name,pixels):
    art=artwork(name)
    return art.scaledToWidth(pixels,Qt.SmoothTransformation) if not art.isNull() else art


def object_pixmap(name,size):
    # QPixmap's implicit sharing keeps the cached raster independent of the icon's DPR.
    pix=QPixmap(scaled_art(name,2*size))
    pix.setDevicePixelRatio(2)
    return pix


def lighting(p,scene,dark,large):
    """Draw local light and the contact shadow before the transparent object."""
    p.setPen(Qt.NoPen)
    if dark:
        warm=scene in ('cup','idea','sun','power','folder')
        tint=(255,183,71) if warm else (72,218,237)
        halo=QRadialGradient(QPointF(78,75),79)
        halo.setColorAt(0,QColor(*tint,57 if large else 44))
        halo.setColorAt(1,QColor(*tint,0))
        p.fillRect(QRectF(0,0,160,160),halo)
        if large:
            # One subdued edge catches the light from the upper left.
            top=QRectF(16,129,128,22)
            rim=QLinearGradient(16,132,142,146)
            for t,alpha in ((0,130),(.27,24),(.64,50),(.88,12),(1,66)):
                rim.setColorAt(t,QColor(*tint,alpha))
            p.setBrush(QColor(9,20,26,78))
            p.drawEllipse(top.translated(0,3))
            plane=QLinearGradient(20,130,135,154)
            plane.setColorAt(0,QColor(228,248,255,66))
            plane.setColorAt(1,QColor(*tint,34))
            p.setPen(QPen(QBrush(rim),1.2))
            p.setBrush(plane)
            p.drawEllipse(top)
    p.save()
    p.setPen(Qt.NoPen)
    p.translate(80,140 if dark and large else 145)
    p.scale(1,.15)
    shadow=QRadialGradient(QPointF(0,0),66)
    shadow.setColorAt(0,QColor(4,17,47,190 if dark else 57))
    shadow.setColorAt(1,QColor(4,17,47,0))
    p.setBrush(shadow)
    p.drawEllipse(QPointF(0,0),66,66)
    p.restore()


class Illustration(QWidget):
    def __init__(self, scene, size, responsive_card=None, *, completed=False, choose=None):
        super().__init__()
        self.completed=completed
        self.choose=choose
        self.pulse=Tween(self,lambda _:self.update())
        self.pulse.value=1.
        self.set_scene(scene)
        self.setAttribute(Qt.WA_TransparentForMouseEvents,choose is None)
        if choose:
            self.setCursor(Qt.PointingHandCursor)
            self.setToolTip('انتخاب نشان درس')
        self.setFixedSize(size,size)
        if responsive_card is not None:
            responsive_card.installEventFilter(self)
            self.hide()

    def set_scene(self,scene):
        self.scene=scene
        self.art=artwork(scene)
        self.setObjectName('art_'+scene)
        self.update()

    def mouseReleaseEvent(self, event):
        if self.choose and event.button()==Qt.LeftButton and self.rect().contains(event.position().toPoint()):
            event.accept()
            self.choose()
            return
        super().mouseReleaseEvent(event)

    def acknowledge(self):
        self.pulse.to(1.,420,0.)

    def eventFilter(self, obj, event):
        if event.type()==QEvent.Resize:
            # Keep a compact picture even at the minimum window width.
            size=150 if event.size().width()>=720 else 86
            self.setFixedSize(size,size)
            self.setVisible(not self.art.isNull())
        return False

    @staticmethod
    def sparkle(p,x,y,radius,color):
        path=QPainterPath()
        path.moveTo(0,-1)
        for x1,y1 in ((1,0),(0,1),(-1,0),(0,-1)):
            path.quadTo(0,0,x1,y1)
        p.save()
        p.translate(x,y)
        p.scale(radius,radius)
        p.fillPath(path,QColor(color))
        p.restore()

    def paintEvent(self,event):
        if self.art.isNull():
            return
        dark=is_dark()
        large=self.width()>=76
        with QPainter(self) as p:
            p.setRenderHints(QPainter.Antialiasing|QPainter.SmoothPixmapTransform)
            p.scale(self.width()/160,self.height()/160)
            lighting(p,self.scene,dark,large)
            p.setPen(Qt.NoPen)
            if (self.completed or self.scene=='celebrate') and self.pulse.value<1:
                t=self.pulse.value
                scale=1+.055*4*t*(1-t)-.10*(1-t)**3
                p.translate(80,80)
                p.scale(scale,scale)
                p.translate(-80,-80)
            # Keep fine gold edges on the physical pixel grid, including fractional scaling.
            units=self.width()*self.devicePixelRatioF()/160
            pixels=round((148 if dark and large else 160)*units)
            x=round((160*units-pixels)/2)
            y=round(-2*units) if dark and large else 0
            rect=QRectF(x/units,y/units,pixels/units,pixels/units)
            source=scaled_art(self.scene,pixels)
            p.drawPixmap(rect,source,QRectF(source.rect()))
            if self.completed and self.scene!='celebrate':
                p.setBrush(QColor('#086e64'))
                p.setPen(QPen(QColor('#f0d7a1'),2))
                p.drawEllipse(QPointF(132,128),18,18)
                p.setPen(QPen(QColor('#ffffff'),3.6,Qt.SolidLine,Qt.RoundCap,Qt.RoundJoin))
                p.drawLine(124,128,130,134)
                p.drawLine(130,134,141,122)
            if large and self.scene in ('cup','celebrate'):
                self.sparkle(p,19,17,10,'#f4b73e')
                self.sparkle(p,148,88,8,'#2ebbaa')
