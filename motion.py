"""Short, interruptible Qt transitions and locally painted glass surfaces."""
from PySide6.QtCore import (Qt, QEvent, QRectF, QPointF, QVariantAnimation,
                            QEasingCurve, QSettings, QAbstractAnimation)
from PySide6.QtGui import (QColor, QLinearGradient, QRadialGradient, QPainter,
                           QPainterPath, QPen, QBrush, QPixmap)
from PySide6.QtWidgets import QApplication, QWidget, QFrame, QPushButton


def motion_default():
    # Match the user's Windows client-area animation preference on first use.
    if QApplication.platformName() == 'windows':
        import ctypes
        flag = ctypes.c_int()
        if ctypes.windll.user32.SystemParametersInfoW(0x1042, 0, ctypes.byref(flag), 0):
            return bool(flag.value)
    return True


def preferences(root):
    return QSettings(str(root / 'data' / 'appearance.ini'), QSettings.IniFormat)


def movable(widget):
    win = widget.window()
    return (getattr(win, 'motion_enabled', False) and
            win.isVisible() and not win.isMinimized())


class Tween(QVariantAnimation):
    """Retarget from the current frame. No repeating timer or layout polling."""
    def __init__(self, owner, update):
        super().__init__(owner)
        self.value = 0.
        self.update_frame = update
        self.setEasingCurve(QEasingCurve.OutCubic)
        self.valueChanged.connect(self.apply)

    def apply(self, value):
        self.value = float(value)
        self.update_frame(self.value)

    def to(self, target, ms, start=None):
        self.stop()
        origin = self.value if start is None else float(start)
        if not movable(self.parent()) or origin == target:
            self.apply(target)
            return
        self.blockSignals(True)
        self.setCurrentTime(0)
        self.setDuration(ms)
        self.setStartValue(origin)
        self.setEndValue(float(target))
        self.blockSignals(False)
        self.apply(origin)
        self.start()

    def finish(self):
        if self.state() == QAbstractAnimation.Running:
            self.setCurrentTime(self.duration())


class Transition(QWidget):
    """Fade only the outgoing visible area. The new page remains interactive."""
    def __init__(self, viewport):
        super().__init__(viewport)
        self.setAttribute(Qt.WA_TransparentForMouseEvents)
        self.hide()
        self.frame = QPixmap()
        self.tween = Tween(self, self.advance)
        viewport.installEventFilter(self)

    def eventFilter(self, obj, event):
        if event.type() == QEvent.Hide:
            self.clear()
        elif event.type() == QEvent.Resize and not self.frame.isNull():
            # The vertical scrollbar may appear on the incoming page.
            # Keep the outgoing right edge anchored for RTL, never stretch text.
            self.move(obj.width()-self.width(),0)
        return False

    def clear(self):
        self.tween.stop()
        self.hide()
        self.frame = QPixmap()

    def capture(self):
        self.clear()
        if movable(self) and self.parentWidget().isVisible():
            self.frame = self.parentWidget().grab()

    def reveal(self):
        if self.frame.isNull():
            return
        self.resize(self.frame.deviceIndependentSize().toSize())
        self.move(self.parentWidget().width()-self.width(),0)
        self.raise_()
        self.show()
        self.tween.to(1., 190, 0.)

    def advance(self, value):
        if value >= 1:
            self.clear()
        else:
            self.update()

    def paintEvent(self, event):
        if not self.frame.isNull():
            with QPainter(self) as p:
                p.setOpacity(1-self.tween.value)
                p.drawPixmap(0, 0, self.frame)


def glow(p, rect, x, y, radius, rgb, alpha):
    g = QRadialGradient(QPointF(x,y),radius)
    g.setColorAt(0,QColor(*rgb,alpha))
    g.setColorAt(.5,QColor(*rgb,round(alpha*.46)))
    g.setColorAt(1,QColor(*rgb,0))
    p.fillRect(rect,g)


def is_dark():
    return bool(QApplication.instance().property('academyDark'))


class Surface(QWidget):
    def paintEvent(self, event):
        dark = is_dark()
        with QPainter(self) as p:
            r = QRectF(self.rect())
            w = r.width()
            p.fillRect(r,QColor('#0d1822' if dark else '#eff4f7'))
            glow(p,r,.15*w,130,470,(25,153,147),51 if dark else 36)
            glow(p,r,.94*w,335,520,(75,107,177),42 if dark else 30)
            glow(p,r,.29*w,835,440,(67,117,131),28 if dark else 18)


class Glass(QFrame):
    def __init__(self, kind):
        super().__init__()
        self.hero = kind == 'hero'
        self.rail = kind == 'rail'
        self.setObjectName('glass_'+kind)
        self.hover = Tween(self, lambda _: self.update())

    def enterEvent(self,e):
        super().enterEvent(e)
        if not self.rail:
            self.hover.to(1.,240)

    def leaveEvent(self,e):
        super().leaveEvent(e)
        self.hover.to(0.,260)

    def paintEvent(self,event):
        dark = is_dark()
        with QPainter(self) as p:
            p.setRenderHint(QPainter.Antialiasing)
            r = QRectF(self.rect()).adjusted(.7,.7,-.7,-.7)
            w,h = r.width(),r.height()
            if self.rail:
                bg = QLinearGradient(0,0,0,h)
                bg.setColorAt(0,QColor('#19303c' if dark else '#f7ffff'))
                bg.setColorAt(.48,QColor('#11202c' if dark else '#ffffff'))
                bg.setColorAt(1,QColor('#11242e' if dark else '#f0f8f9'))
                p.fillRect(self.rect(),bg)
                p.setPen(QColor(132,179,187,86))
                p.drawLine(0,0,0,self.height())
                return
            a = self.hover.value
            radius = 17 if self.hero else 14
            shape = QPainterPath()
            shape.addRoundedRect(r,radius,radius)
            p.setClipPath(shape)
            fill = QLinearGradient(0,0,w,h*.7)
            if self.hero:
                fill.setColorAt(0,QColor(19,80,86,239))
                fill.setColorAt(.48,QColor(21,54,70,249))
                fill.setColorAt(1,QColor(16,35,53,251))
            elif dark:
                fill.setColorAt(0,QColor(39,61,72,168))
                fill.setColorAt(.52,QColor(22,37,48,202))
                fill.setColorAt(1,QColor(33,52,68,168))
            else:
                fill.setColorAt(0,QColor(255,255,255,208))
                fill.setColorAt(.58,QColor(255,255,255,232))
                fill.setColorAt(1,QColor(246,253,255,190))
            p.fillRect(r,fill)
            if self.hero:
                glow(p,r,w*.17,h*1.22,235,(46,207,179),round(85+28*a))
                glow(p,r,w*.78,-h*.46,260,(103,144,195),62)
                # A pair of gently curved, translucent planes behind the type.
                for dy,alpha in ((0,26),(16,14)):
                    wave = QPainterPath(QPointF(0,h*.27+dy))
                    wave.cubicTo(.26*w,h*1.52+dy,.38*w,-h*.26+dy,.74*w,-8+dy)
                    wave.lineTo(.9*w,-2)
                    wave.lineTo(0,-2)
                    wave.closeSubpath()
                    veil = QLinearGradient(0,0,w*.71,0)
                    veil.setColorAt(0,QColor(203,254,249,alpha))
                    veil.setColorAt(1,QColor(203,254,249,0))
                    p.fillPath(wave,veil)
            gloss = QLinearGradient(0,0,0,min(h,68))
            gloss.setColorAt(0,QColor(255,255,255,24 if self.hero else 12 if dark else 90))
            gloss.setColorAt(1,QColor(255,255,255,0))
            p.fillRect(r,gloss)
            if a:
                glow(p,r,w*.81,0,220,(102,227,209),round(a*(18 if dark or self.hero else 34)))
            p.setClipping(False)
            stroke = QLinearGradient(0,0,w,h)
            stroke.setColorAt(0,QColor(207,255,247,153 if self.hero else 67 if dark else 255))
            stroke.setColorAt(.36,QColor(165,208,223,48 if dark or self.hero else 86))
            stroke.setColorAt(1,QColor(116,203,190,round(56+90*a)))
            p.setPen(QPen(QBrush(stroke),1.2))
            p.drawPath(shape)


class SoftButton(QPushButton):
    def __init__(self, text):
        super().__init__(text)
        self.light = Tween(self,lambda _:self.update())

    def enterEvent(self,e):
        super().enterEvent(e)
        self.light.to(1.,155)

    def leaveEvent(self,e):
        super().leaveEvent(e)
        self.light.to(0.,190)

    def paintEvent(self,e):
        super().paintEvent(e)
        if not self.isEnabled() or (not self.light.value and not self.isDown()):
            return
        with QPainter(self) as p:
            p.setRenderHint(QPainter.Antialiasing)
            a = self.light.value
            rect = QRectF(self.rect()).adjusted(1,1,-1,-1)
            g = QLinearGradient(0,0,self.width(),self.height())
            g.setColorAt(0,QColor(182,251,238,int(39*a)))
            g.setColorAt(1,QColor(88,199,186,int(20*a)))
            p.setBrush(QColor(5,32,55,42) if self.isDown() else QBrush(g))
            p.setPen(QColor(93,200,184,int(114*a)))
            p.drawRoundedRect(rect,8,8)


class Disclosure(QWidget):
    """Clip the laid-out schedule rather than shrinking its individual rows."""
    def __init__(self):
        super().__init__()
        self.body = QWidget(self)
        self.expanded = False
        self.reveal = Tween(self,self.step)
        self.hide()

    def extent(self):
        layout = self.body.layout()
        height = layout.totalHeightForWidth(self.width())
        return max(height,layout.minimumSize().height(),layout.sizeHint().height())

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if self.body.layout():
            self.body.setGeometry(0,0,self.width(),self.extent())
            if self.width() != event.oldSize().width():
                self.step(self.reveal.value)

    def toggle(self):
        self.expanded = not self.expanded
        if self.expanded:
            self.setFixedHeight(round(self.extent()*self.reveal.value))
            self.show()
        self.reveal.to(float(self.expanded),220 if self.expanded else 170)
        return self.expanded

    def step(self, value):
        if value == 0 and not self.expanded:
            self.hide()
        else:
            extent = self.extent()
            self.body.setGeometry(0,0,self.width(),extent)
            self.setFixedHeight(round(extent*value))
