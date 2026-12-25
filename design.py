"""Local Qt components and vector artwork."""
from PySide6.QtCore import Qt, QSize, QRectF, QPointF, QLocale
from PySide6.QtGui import (QColor, QIcon, QFont, QFontDatabase, QPixmap, QPen, QPainter,
                           QLinearGradient, QPainterPath, QBrush)
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtWidgets import (QApplication, QLabel, QVBoxLayout, QHBoxLayout, QWidget,
                               QFrame, QPushButton, QComboBox, QProgressBar, QSpinBox)
from academy import BUNDLE, fa
from motion import Glass, SoftButton, Tween

PATHS = [
'M3 10 12 3l9 7v10a1 1 0 0 1-1 1h-5v-7H9v7H4a1 1 0 0 1-1-1Z',
'M7 2v4m10-4v4M3 9h18M5 4h14q2 0 2 2v13q0 2-2 2H5q-2 0-2-2V6q0-2 2-2ZM8 15l3 3 5-6',
'M9 5h12M9 12h12M9 19h12M3 4l1 1 2-2M3 11l1 1 2-2M3 18l1 1 2-2',
'M3 3h7v7H3zM14 3h7v7h-7zM3 14h7v7H3zM14 14h7v7h-7z',
'M3 6l6-3 6 3 6-3v15l-6 3-6-3-6 3zM9 3v15M15 6v15',
'M4 20V11m7 9V4m7 16V8m-16 13h20',
'M3 6h4m4 0h10M3 17h10m4 0h4M7 6a2 2 0 1 0 4 0 2 2 0 1 0-4 0M13 17a2 2 0 1 0 4 0 2 2 0 1 0-4 0',
'M2 9l10-5 10 5-10 5zM6 11v6q6 5 12 0v-6M22 9v7',
'M21 14A9 9 0 0 1 10 3a9 9 0 1 0 11 11Z',
'M8 12a4 4 0 1 0 8 0 4 4 0 1 0-8 0M12 2v2m0 16v2M2 12h2m16 0h2M5 5l1 1m12 12 1 1M5 19l1-1M18 6l1-1',
'M3 12a9 9 0 1 0 18 0 9 9 0 1 0-18 0M12 7v5l4 2',
'M4 12a8 8 0 1 0 16 0 8 8 0 1 0-16 0M9 12l2 2 4-4',
'M3 6q5-3 9 0 4-3 9 0v14q-5-3-9 0-4-3-9 0zM12 6v14',
'M5 12l4 4 10-10'
]

def init(app):
    app.setApplicationName('Farzin AI Academy Public')
    app.setStyle('Fusion')
    for ttf in (BUNDLE/'assets').glob('*.ttf'):
        QFontDatabase.addApplicationFont(str(ttf))
    QLocale.setDefault(QLocale('fa_IR'))
    app.setFont(QFont('Vazirmatn',11))
    app.setLayoutDirection(Qt.RightToLeft)
    app.setWindowIcon(logo())

def vector(n,color,size=22):
    svg = f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24"><path d="{PATHS[n]}" fill="none" stroke="{color}" stroke-width="1.85" stroke-linecap="round" stroke-linejoin="round"/></svg>'
    pix = QPixmap(size*2,size*2)
    pix.fill(Qt.transparent)
    p = QPainter(pix)
    QSvgRenderer(svg.encode()).render(p)
    p.end()
    pix.setDevicePixelRatio(2)
    return pix

NAV_SCENES = {0:'home',1:'calendar',2:'target',3:'cup',4:'pin',5:'chart',6:'gear',12:'folder'}


def object_pixmap(name, size):
    source = QPixmap(str(BUNDLE/'assets'/f'{name}.png'))
    if source.isNull():
        return QPixmap()
    pix = source.scaled(size*2,size*2,Qt.KeepAspectRatio,Qt.SmoothTransformation)
    pix.setDevicePixelRatio(2)
    return pix


def emblem(layout, name, size=48):
    item = QLabel()
    item.setObjectName('emblem_'+name)
    item.setAttribute(Qt.WA_TransparentForMouseEvents)
    item.setPixmap(object_pixmap(name,size))
    item.setFixedSize(size,size)
    layout.addWidget(item,0,Qt.AlignVCenter)
    return item


def shortcut_icon(layout, scene, action, title):
    b = button(layout,'',action,'artButton')
    b.setObjectName('quick_'+scene)
    b.setProperty('artButton',True)
    b.setIcon(QIcon(object_pixmap(scene,44)))
    b.setIconSize(QSize(44,44))
    b.setFixedSize(54,54)
    b.setToolTip(title)
    b.setAccessibleName(title)
    return b


def nav_icon(btn, index):
    pix = object_pixmap(NAV_SCENES[index], 30)
    if not pix.isNull():
        btn.setIcon(QIcon(pix))
        btn.setIconSize(QSize(30,30))


def logo():
    pm = QPixmap(256,256)
    pm.fill(Qt.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.Antialiasing)
    g = QLinearGradient(0,0,235,256)
    g.setColorAt(0,QColor('#207876'))
    g.setColorAt(1,QColor('#112c3c'))
    p.setBrush(g)
    p.setPen(Qt.NoPen)
    p.drawRoundedRect(QRectF(0,0,256,256),66,66)
    p.drawPixmap(32,28,vector(7,'#f3dab0',192))
    p.end()
    return QIcon(pm)

def box(parent=None, horizontal=False, margin=0, spacing=12):
    lay = (QHBoxLayout if horizontal else QVBoxLayout)(parent)
    lay.setContentsMargins(margin,margin,margin,margin)
    lay.setSpacing(spacing)
    return lay

def row(layout,space=10):
    r = box(horizontal=True, spacing=space)
    layout.addLayout(r)
    return r

def card(layout,kind='card',stretch=0,margin=19,spacing=11):
    f = Glass(kind)
    layout.addWidget(f,stretch)
    return box(f,margin=margin,spacing=spacing)

class WrappedLabel(QLabel):
    def setText(self,value):
        # Qt otherwise treats an entire filename as the minimum width of a card.
        import re
        display = re.sub(r'(\S{15})(?=\S)',r'\1'+'\u200b',value)
        self.setToolTip(value if value!=display else '')
        super().setText(display)


def label(layout,text,kind='text',stretch=0,wrap=False):
    q = WrappedLabel() if wrap else QLabel()
    q.setTextFormat(Qt.PlainText)
    q.setText(str(text))
    q.setObjectName(kind)
    q.setWordWrap(wrap)
    q.setTextInteractionFlags(Qt.TextSelectableByMouse)
    q.setAlignment(Qt.AlignRight|Qt.AlignAbsolute|Qt.AlignVCenter)
    layout.addWidget(q,stretch)
    return q

def button(layout,text,callback=None,kind='soft',icon=None):
    b = SoftButton(text)
    b.setCursor(Qt.PointingHandCursor)
    b.setObjectName(kind)
    if callback:
        b.clicked.connect(lambda checked=False:callback())
    if icon is not None:
        b.setIcon(QIcon(vector(icon,'white' if kind=='primary' else '#6584a5')))
        b.setIconSize(QSize(21,21))
    layout.addWidget(b)
    return b

def combo(lay,choices,current,fn):
    q = QComboBox()
    q.setMaxVisibleItems(14)
    q.addItems(choices)
    q.setCurrentIndex(current)
    q.currentIndexChanged.connect(fn)
    lay.addWidget(q)
    return q

def spin(lay,lo,hi,val,fn,suffix=''):
    s = QSpinBox()
    s.setRange(lo,hi)
    s.setSuffix(suffix)
    s.setValue(val)
    s.valueChanged.connect(fn)
    lay.addWidget(s)
    return s

class Meter(QProgressBar):
    # Keep the real value accessible while easing just its painted fill.
    def __init__(self):
        super().__init__()
        self.fill = Tween(self,lambda _:self.update())
        self.fill.value = 1.

    def paintEvent(self,event):
        if self.fill.value >= 1:
            return super().paintEvent(event)
        from PySide6.QtWidgets import QStyleOptionProgressBar, QStyle
        style = QStyleOptionProgressBar()
        self.initStyleOption(style)
        style.maximum = 10000
        style.progress = round(self.value()/self.maximum()*self.fill.value*10000)
        with QPainter(self) as painter:
            self.style().drawControl(QStyle.CE_ProgressBar,style,painter,self)


def bar(lay,done,total,animated=False):
    b = Meter() if animated else QProgressBar()
    b.setTextVisible(False)
    b.setRange(0,total)
    b.setValue(done)
    b.setFixedHeight(8)
    lay.addWidget(b)
    return b

def metric(lay,name,value,icon):
    l = card(lay,stretch=1,margin=15,spacing=4)
    r = row(l,6)
    emblem(r,{10:'clock',1:'calendar',3:'books'}[icon],42)
    text = box(spacing=1)
    r.addLayout(text,1)
    label(text,name,'muted')
    return label(text,value,'value')

class Ring(QWidget):
    def __init__(self,done,total):
        self.total = max(1,total)
        super().__init__()
        self.setFixedSize(122,122)
        self.setAccessibleName("پیشرفت کل " + percent(done,self.total))
        self.done = done
        self.arc = Tween(self,lambda _: self.update())
        self.arc.value = float(done)

    def animate_from(self, previous):
        self.arc.to(float(self.done),380,float(previous))

    def paintEvent(self,event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        rect = QRectF(8,8,106,106)
        p.setPen(QPen(QColor('#112634'),12))
        p.drawEllipse(rect.translated(0, 2))
        edge = QLinearGradient(0, 0, 60, 122)
        edge.setColorAt(0, QColor('#65928e'))
        edge.setColorAt(.46, QColor('#427073'))
        edge.setColorAt(1, QColor('#2b525a'))
        p.setPen(QPen(QBrush(edge),10))
        p.drawEllipse(rect)
        arc = QLinearGradient(0, 0, 100, 110)
        arc.setColorAt(0, QColor('#f8e6bd'))
        arc.setColorAt(1, QColor('#d9ad64'))
        pen = QPen(QBrush(arc),10)
        pen.setCapStyle(Qt.RoundCap)
        p.setPen(pen)
        p.drawArc(rect,90*16,-round(5760*self.arc.value/self.total))
        p.setPen(QColor('white'))
        p.setFont(QFont('Vazirmatn',17,QFont.Bold))
        p.drawText(self.rect().adjusted(0,0,0,-14),Qt.AlignCenter,percent(self.done,self.total))
        p.setFont(QFont('Vazirmatn',10))
        p.drawText(self.rect().adjusted(0,49,0,0),Qt.AlignCenter,'پیشرفت کل')
        p.end()

def percent(n,total):
    v = round(n*100/max(total,1),1)
    return fa(f'{v:g}٪')

def theme(dark):
    bg,paper,ink,muted,line,soft,accent,hover = (
        ('#0e161e','#16232e','#f0f6fe','#a9bcc9','#2a3c48','#213646','#74d7c6','#2b4860')
        if dark else
        ('#f3f6f7','#ffffff','#1c313d','#52687a','#dce4e7','#e9f0f3','#086b61','#daebfa'))
    icons = (BUNDLE/'assets').as_posix()
    amber = '#ffcb80' if dark else '#a65912'
    selected = '#1c393d' if dark else '#e0f1ed'
    QApplication.instance().setProperty('academyDark',dark)
    QApplication.instance().setStyleSheet(f"""
    QWidget {{color:{ink};font: 15px 'Vazirmatn';selection-background-color:#0b827a;selection-color:white;}}
    QMainWindow,QDialog,QScrollArea,QWidget#page,QWidget#base {{background:{bg};border:0;}}
    QFrame#card {{background:{paper};border:1px solid {line};border-radius:13px;}}
    QLabel,QCheckBox {{background:transparent;border:0;}}
    QLabel#dinner {{font-size:14px;color:{amber};font-weight:bold;}}
    QPushButton[artButton="true"] {{padding:0;background:transparent;}}
    QPushButton[artButton="true"]:hover {{background:{soft};}}
    QToolButton#subjectTile {{background:{paper};color:{ink};border:1px solid {line};border-radius:11px;padding:4px;}}
    QToolButton#subjectTile:hover {{background:{hover};}}
    QToolButton#subjectTile:focus {{border:2px solid {accent};}}
    QToolButton#subjectTile:checked {{background:{selected};color:{accent};border:2px solid {accent};font-weight:bold;}}
    QPushButton#tab {{background:{paper};color:{muted};border:1px solid {line};}}
    QPushButton#weekday:checked,QPushButton#tab:checked {{background:#0b7167;color:white;font-weight:bold;}}
    QPushButton#weekday {{padding:7px 2px;}}
    QComboBox[progressState="1"] {{color:{amber};border-color:{amber};}}
    QComboBox[progressState="2"] {{color:{accent};border-color:{accent};}}
    QLabel#title {{font-size:26px;font-weight:bold;}}
    QLabel#heading,QLabel#brand {{font-size:18px;font-weight:bold;}}
    QLabel#value {{font-size:21px;font-weight:bold;}}
    QLabel#muted {{color:{muted};font-size:14px;}}
    QLabel#tag {{color:{accent};font-size:14px;font-weight:bold;}}
    QLabel#heroTitle {{font-size:24px;color:white;font-weight:bold;}}
    QLabel#white {{color:#dae9ff;}}
    QLabel#mint {{color:#eed29a;font-weight:bold;}}
    QPushButton {{border:1px solid transparent;border-radius:8px;padding:7px 14px;background:{soft};color:{ink};min-height:24px;}}
    QPushButton:hover {{background:{hover};}}
    QPushButton:focus,QComboBox:focus,QSpinBox:focus,QLineEdit:focus,QPlainTextEdit:focus,QTimeEdit:focus,QTreeWidget:focus {{border:1px solid #12ab99;}}
    QPushButton:disabled {{color:{muted};background:{bg};}}
    QPushButton#primary {{background:#086e64;color:white;font-weight:bold;}}
    QPushButton#primary:hover {{background:#00675e;}}
    QPushButton#mint {{background:#ead09a;color:#13354c;font-weight:bold;}}
    QPushButton#mint:hover {{background:#f7dfb3;}}
    QPushButton#nav {{text-align:left;background:transparent;color:{ink};padding:9px 10px;font-size:15px;border-radius:9px;}}
    QPushButton#nav:hover {{color:{accent};}}
    QPushButton#nav:checked {{background:{selected};color:{accent};font-weight:bold;border:1px solid {line};}}
    QPushButton#nav:checked:focus {{border:1px solid {accent};}}
    QPushButton#flat {{background:transparent;color:{accent};padding:4px 8px;}}
    QPushButton#flat:hover {{background:{soft};}}
    QProgressBar {{background:{line};border:0;border-radius:4px;}}
    QProgressBar::chunk {{border-radius:4px;background:qlineargradient(x1:0,y1:0,x2:1,y2:0,stop:0 #46bbaf,stop:1 #128a7b);}}
    QComboBox,QSpinBox,QLineEdit,QPlainTextEdit,QTimeEdit,QTreeWidget,QListWidget {{background:{bg};border:1px solid {line};border-radius:9px;padding:6px 9px;min-height:25px;}}
    QComboBox QAbstractItemView,QTreeWidget,QListWidget {{background:{paper};color:{ink};selection-color:{ink};selection-background-color:{hover};outline:0;}}
    QTreeWidget::item,QListWidget::item {{padding:7px;}}
    QHeaderView::section {{background:{soft};padding:7px;border:0;color:{ink};}}
    QCheckBox::indicator {{width:18px;height:18px;border:2px solid #86a0bb;border-radius:6px;background:{paper};}}
    QCheckBox::indicator:hover {{border-color:#16af96;}}
    QCheckBox::indicator:checked {{background:#0b9183;border-color:#0b9183;image:url("{icons}/check.svg");}}
    QComboBox::drop-down {{width:24px;border:none;}}
    QComboBox::down-arrow,QSpinBox::down-arrow,QTimeEdit::down-arrow {{image:url("{icons}/down.svg");width:15px;height:15px;}}
    QSpinBox::up-arrow,QTimeEdit::up-arrow {{image:url("{icons}/up.svg");width:15px;height:15px;}}
    QSpinBox::up-button,QTimeEdit::up-button,QSpinBox::down-button,QTimeEdit::down-button {{width:20px;border:0;background:transparent;}}
    QSpinBox::up-button:hover,QTimeEdit::up-button:hover,QSpinBox::down-button:hover,QTimeEdit::down-button:hover {{background:{hover};}}
    QScrollBar:vertical {{width:10px;background:transparent;}}
    QScrollBar::handle:vertical {{background:{line};min-height:32px;border-radius:5px;}}
    QScrollBar::add-line:vertical,QScrollBar::sub-line:vertical {{height:0;}}
    QToolTip {{background:{paper};color:{ink};border:1px solid {line};}}
    """)
