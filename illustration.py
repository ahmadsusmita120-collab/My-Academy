"""Static local renders. Repaint only with the card, never on a timer."""
from PySide6.QtCore import Qt, QEvent, QRectF, QPointF
from PySide6.QtGui import QColor, QPainter, QPainterPath, QPixmap, QRadialGradient, QPen
from PySide6.QtWidgets import QWidget
from academy import BUNDLE
from motion import Tween


class Illustration(QWidget):
    def __init__(self, scene, size, responsive_card=None, *, completed=False, choose=None):
        super().__init__()
        self.scene = scene
        self.completed = completed or scene == "celebrate"
        self.choose = choose
        self.pulse = Tween(self,lambda _:self.update())
        self.pulse.value = 1.
        self.setObjectName('art_' + scene)
        self.art = QPixmap(str(BUNDLE / 'assets' / (scene + '.png')))
        self.setAttribute(Qt.WA_TransparentForMouseEvents, choose is None)
        if choose:
            self.setCursor(Qt.PointingHandCursor)
            self.setToolTip('انتخاب نشان درس')
        self.setFixedSize(size, size)
        if responsive_card is not None:
            # Measure the actual card after the scrollbar and sidebar take space.
            responsive_card.installEventFilter(self)
            self.hide()

    def mouseReleaseEvent(self, event):
        if self.choose and event.button()==Qt.LeftButton and self.rect().contains(event.position().toPoint()):
            event.accept()
            self.choose()
            return
        super().mouseReleaseEvent(event)

    def acknowledge(self):
        self.pulse.to(1.,420,0.)

    def eventFilter(self, obj, event):
        if event.type() == QEvent.Resize:
            self.setVisible(event.size().width() >= 720 and not self.art.isNull())
        return False

    @staticmethod
    def sparkle(p, x, y, radius, color):
        path = QPainterPath()
        path.moveTo(0, -1)
        for x1,y1 in ((1,0),(0,1),(-1,0),(0,-1)):
            path.quadTo(0, 0, x1, y1)
        p.save()
        p.translate(x, y)
        p.scale(radius, radius)
        p.fillPath(path, QColor(color))
        p.restore()

    def paintEvent(self, event):
        if self.art.isNull():
            return
        with QPainter(self) as p:
            p.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform)
            p.setPen(Qt.NoPen)
            p.scale(self.width()/160, self.height()/160)
            processor = self.choose is not None or self.scene in ('study', 'celebrate')
            if processor:
                halo = QRadialGradient(QPointF(78, 82), 78)
                halo.setColorAt(0, QColor(84, 191, 176, 76))
                halo.setColorAt(1, QColor(24, 126, 118, 0))
                p.fillRect(QRectF(0, 0, 160, 160), halo)
            p.save()
            p.translate(80, 146 if processor else 144)
            p.scale(1, .155)
            shadow = QRadialGradient(QPointF(0,0), 67)
            shadow.setColorAt(0, QColor(4, 17, 47, 150 if processor else 86))
            shadow.setColorAt(1, QColor(4, 17, 47, 0))
            p.setBrush(shadow)
            p.drawEllipse(QPointF(0, 0), 67, 67)
            p.restore()
            source = self.art
            if processor or self.scene in ('cup','books'):
                # Area-average fine gold edges at the display's physical pixel size.
                pixels = round(self.width() * self.devicePixelRatioF())
                source = source.scaledToWidth(pixels, Qt.SmoothTransformation)
            if self.completed and self.pulse.value < 1:
                t = self.pulse.value
                scale = 1 + .055*4*t*(1-t) - .10*(1-t)**3
                p.translate(80,80)
                p.scale(scale,scale)
                p.translate(-80,-80)
            p.drawPixmap(QRectF(0,0,160,160), source, QRectF(source.rect()))
            if self.completed and self.scene!='celebrate':
                p.setBrush(QColor('#086e64'))
                p.setPen(QPen(QColor('#f0d7a1'),2))
                p.drawEllipse(QPointF(132,128),18,18)
                p.setPen(QPen(QColor('#ffffff'),3.6,Qt.SolidLine,Qt.RoundCap,Qt.RoundJoin))
                p.drawLine(124,128,130,134)
                p.drawLine(130,134,141,122)
            if self.scene == 'cup':
                self.sparkle(p, 19, 17, 10, '#f4b73e')
                self.sparkle(p, 148, 88, 8, '#2ebbaa')
