"""Short, interruptible Qt transitions and locally painted glass surfaces."""
from PySide6.QtCore import (Qt, QEvent, QRectF, QPointF, QVariantAnimation,
                            QEasingCurve, QSettings, QAbstractAnimation)
from PySide6.QtGui import (QColor, QLinearGradient, QRadialGradient, QPainter,
                           QPainterPath, QPen, QBrush, QPixmap)
from PySide6.QtWidgets import QApplication, QWidget, QFrame, QPushButton, QDialog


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


# Reflection, lit face and lower edge for each source at the entrance.
ENTRY_COLORS={
    'course':('#19d8c5','#80ecd5','#54d9c8'),
    'book':('#449dff','#99ceff','#77b4ff'),
    'school':('#ff774f','#ffbe90','#ff927a'),
}


def _window_light(p,x,y,radius,angle,colors):
    """Project a single rosette of colored panes in perspective onto the backdrop."""
    p.save()
    p.translate(x,y)
    p.rotate(angle)
    p.shear(-.31,0)
    p.scale(radius/300,radius/365)
    for swatch in colors:
        # A small band of shadow separates the panes as light spreads out.
        for points,scale in (
            ([(14,0),(111,-43),(199,0),(111,43)],1.0),
            ([(215,0),(266,-53),(404,0),(266,53)],.66),
            ([(123,51),(206,8),(253,61),(219,90),(147,93)],.56)):
            pane=QPainterPath()
            pane.moveTo(*points[0])
            for point in points[1:]:
                pane.lineTo(*point)
            pane.closeSubpath()
            ray=QLinearGradient(0,0,388,0)
            for t,alpha in ((0,51),(.28,147),(.55,100),(1,0)):
                color=QColor(swatch)
                color.setAlpha(round(alpha*scale))
                ray.setColorAt(t,color)
            p.fillPath(pane,ray)
        p.rotate(45)
    p.restore()


def _night_layers():
    """Cache two focus depths of our local artwork. No screen captures or desktop effects."""
    app=QApplication.instance()
    if hasattr(app,'_academy_night'):
        return app._academy_night
    from PySide6.QtWidgets import QGraphicsScene,QGraphicsBlurEffect
    width,height,pad=1320,880,96
    pix=QPixmap(width+pad*2,height+pad*2)
    pix.fill(QColor('#0b152d'))
    with QPainter(pix) as p:
        p.setRenderHint(QPainter.Antialiasing)
        p.translate(pad,pad)
        board=QRectF(-pad,-pad,pix.width(),pix.height())
        # Vary hue along the whole glass surface, keeping the reading area dark.
        base=QLinearGradient(0,0,width,height*.68)
        for t,c in [(0,'#472132'),(.31,'#151c38'),(.55,'#0e203c'),(.78,'#0c303e'),(1,'#0b182c')]:
            base.setColorAt(t,QColor(c))
        p.fillRect(board,base)
        glow(p,board,44,138,548,(244,81,53),125)
        glow(p,board,330,-75,350,(204,42,93),94)
        glow(p,board,126,800,522,(16,116,209),136)
        glow(p,board,875,-32,433,(15,136,188),129)
        glow(p,board,1068,716,524,(1,162,155),157)
        glow(p,board,1280,395,362,(16,85,177),148)
        # Complementary projections from the edges leave the centre quiet.
        _window_light(p,64,78,433,-26,
                      ('#f45558','#ffae3c','#e15561','#f8964b','#c04259','#ea605e','#d95661','#ec8451'))
        _window_light(p,1048,830,530,18,
                      ('#0b65c3','#11b4de','#08bd9f','#0774d4','#18bac0','#1981d9','#00c3a5','#1288d5'))
        _window_light(p,117,935,370,9,
                      ('#0875ba','#0f91cd','#1f78d1','#2958cb','#307ddc','#2187e6','#3c5fc4','#1ab7d7'))
    scene=QGraphicsScene()
    item=scene.addPixmap(pix)
    blur=QGraphicsBlurEffect()
    blur.setBlurHints(QGraphicsBlurEffect.QualityHint)
    item.setGraphicsEffect(blur)
    # A gentle penumbra for the exposed backdrop and deeper diffusion under cards.
    from random import Random
    from PySide6.QtGui import QImage
    grain=Random(204).randbytes(256*256)
    tile=QPixmap.fromImage(QImage(grain,256,256,256,QImage.Format_Grayscale8))
    def layer(radius,shade):
        blur.setBlurRadius(radius)
        result=QPixmap(width,height)
        result.fill(QColor('#0c1b31'))
        with QPainter(result) as p:
            scene.render(p,QRectF(0,0,width,height),QRectF(pad,pad,width,height),Qt.IgnoreAspectRatio)
            p.fillRect(result.rect(),QColor(4,12,30,shade))
            p.setOpacity(.024)
            p.drawTiledPixmap(result.rect(),tile)
        return result
    app._academy_night=(layer(10,96),layer(68,39))
    scene.clear()
    return app._academy_night


def backdrop(p,widget,frosted=False):
    """Align the background at window coordinates, even inside scrolled views."""
    if not is_dark():
        p.fillRect(widget.rect(),QColor('#f6f7f9'))
        return
    root=widget.window()
    point=widget.mapTo(root,widget.rect().topLeft())
    pix=_night_layers()[int(frosted)]
    p.setRenderHint(QPainter.SmoothPixmapTransform)
    p.drawPixmap(QRectF(-point.x(),-point.y(),root.width(),root.height()),pix,QRectF(pix.rect()))


class Sheet(QDialog):
    def paintEvent(self,event):
        with QPainter(self) as p:
            backdrop(p,self)


class Surface(QWidget):
    def paintEvent(self, event):
        with QPainter(self) as p:
            backdrop(p,self)


class Glass(QFrame):
    def __init__(self, kind):
        super().__init__()
        self.hero = kind == 'hero'
        self.rail = kind == 'rail'
        self.setObjectName('glass_'+kind)
        self.hover = Tween(self, lambda _: self.update())

    def enterEvent(self,e):
        super().enterEvent(e)
        if not self.rail and is_dark():
            self.hover.to(1.,220)

    def leaveEvent(self,e):
        super().leaveEvent(e)
        if self.hover.value:
            self.hover.to(0.,245)

    def paintEvent(self,event):
        dark=is_dark()
        with QPainter(self) as p:
            p.setRenderHint(QPainter.Antialiasing)
            r=QRectF(self.rect()).adjusted(.7,.7,-.7,-.7)
            w,h=r.width(),r.height()
            if self.rail:
                if dark:
                    backdrop(p,self,True)
                    p.fillRect(self.rect(),QColor(7,18,42,155))
                    rim=QLinearGradient(0,0,0,h)
                    rim.setColorAt(0,QColor(162,226,255,102))
                    rim.setColorAt(.5,QColor(190,237,251,40))
                    rim.setColorAt(1,QColor(106,245,212,90))
                    p.fillRect(QRectF(0,0,1.2,h+2),rim)
                else:
                    p.fillRect(self.rect(),QColor('#ffffff'))
                    p.fillRect(0,0,1,self.height(),QColor('#e5e9ef'))
                return
            radius=(21 if self.hero else 17) if dark else 12
            shape=QPainterPath()
            shape.addRoundedRect(r,radius,radius)
            if not dark:
                p.fillPath(shape,QColor('#ffffff'))
                p.setPen(QPen(QColor('#dce5e6' if self.hero else '#e4e9ef'),1))
                p.drawPath(shape)
                if self.hero:
                    p.setPen(Qt.NoPen)
                    p.setBrush(QColor('#087666'))
                    p.drawRoundedRect(QRectF(w-3,17,3.5,min(h-32,54)),1.75,1.75)
                return
            a=self.hover.value
            p.save()
            p.setClipPath(shape)
            backdrop(p,self,True)
            tint=QLinearGradient(0,0,w,min(h*1.25,340))
            if self.hero:
                tint.setColorAt(0,QColor(35,34,65,123))
                tint.setColorAt(.59,QColor(17,42,76,114))
                tint.setColorAt(1,QColor(11,70,94,105))
            else:
                tint.setColorAt(0,QColor(28,36,64,139))
                tint.setColorAt(1,QColor(14,32,55,147))
            p.fillRect(r,tint)
            sheen=QLinearGradient(0,0,0,min(h,160))
            sheen.setColorAt(0,QColor(252,248,255,20 if self.hero else 15))
            sheen.setColorAt(.48,QColor(224,242,255,7))
            sheen.setColorAt(1,QColor(202,239,250,3))
            p.fillRect(r,sheen)
            entry=self.property('entryKind')
            if entry in ENTRY_COLORS:
                rgb=QColor(ENTRY_COLORS[entry][0]).getRgb()[:3]
                glow(p,r,w*(.5 if h>=240 else .85),28,min(220,w*.63),rgb,round(56+a*10))
            if a:
                glow(p,r,w*.79,0,280,(198,245,242),round(a*15))
            p.restore()
            rim=QLinearGradient(0,0,w,h)
            for t,alpha,rgb in [(0,138,(255,235,213)),(.30,51,(255,228,223)),(.60,44,(180,221,255)),
                                (.92,74,(156,246,236)),(1,111,(185,248,242))]:
                rim.setColorAt(t,QColor(*rgb,round(alpha*(1 if self.hero else .78)+a*24)))
            p.setPen(QPen(QBrush(rim),1))
            p.drawPath(shape)
            p.setPen(QPen(QColor(241,246,255,32 if self.hero else 21),1))
            p.drawLine(QPointF(radius+1,1.3),QPointF(w-radius,1.3))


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
        if not self.isEnabled() or not is_dark() or (not self.light.value and not self.isDown()):
            return
        with QPainter(self) as p:
            p.setRenderHint(QPainter.Antialiasing)
            a = self.light.value
            rect = QRectF(self.rect()).adjusted(1,1,-1,-1)
            g = QLinearGradient(0,0,self.width(),self.height())
            g.setColorAt(0,QColor(213,241,255,int(22*a)))
            g.setColorAt(1,QColor(167,237,221,int(18*a)))
            p.setBrush(QColor(5,32,55,42) if self.isDown() else QBrush(g))
            p.setPen(QColor(197,236,251,int(84*a)))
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
