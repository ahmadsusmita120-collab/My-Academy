"""Local Qt components and vector artwork."""
from PySide6.QtCore import Qt, QSize, QRectF, QLocale
from PySide6.QtGui import (QColor, QIcon, QFont, QFontDatabase, QPixmap, QPen, QPainter,
                           QLinearGradient, QBrush)
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtWidgets import (QApplication, QLabel, QVBoxLayout, QHBoxLayout, QWidget,
                               QComboBox, QProgressBar, QSpinBox)
from academy import BUNDLE, fa
from motion import Glass, SoftButton, Tween, is_dark, ENTRY_COLORS
from illustration import Illustration,object_pixmap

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
    app.setApplicationName('My Academy')
    app.setStyle('Fusion')
    for ttf in (BUNDLE/'assets').glob('*.ttf'):
        QFontDatabase.addApplicationFont(str(ttf))
    QLocale.setDefault(QLocale('fa_IR'))
    app.setFont(QFont('Vazirmatn',11))
    app.setLayoutDirection(Qt.RightToLeft)
    app.setWindowIcon(logo())

def vector(n,color,size=22):
    path=PATHS[n] if isinstance(n,int) else n
    svg = f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24"><path d="{path}" fill="none" stroke="{color}" stroke-width="1.85" stroke-linecap="round" stroke-linejoin="round"/></svg>'
    pix = QPixmap(size*2,size*2)
    pix.fill(Qt.transparent)
    p = QPainter(pix)
    QSvgRenderer(svg.encode()).render(p)
    p.end()
    pix.setDevicePixelRatio(2)
    return pix

NAV_SCENES={0:'home',1:'school',2:'calendar',3:'cup',4:'pin',5:'chart',6:'gear',12:'folder'}
ACTION_SCENES={1:'calendar',10:'clock',12:'idea'}


def _set_icon(b):
    glyph=b.property('academySymbol')
    role=b.objectName()
    scene=glyph if isinstance(glyph,str) else ACTION_SCENES.get(glyph)
    if scene:
        size=28 if role=='nav' else 32 if role in ('quick_sun','quick_moon') else 24
        pix=object_pixmap(scene,size)
    else:
        # Keep small check marks and map controls simple and legible.
        size=21
        if role in ('primary','mint'):
            ink='#252321' if is_dark() else '#ffffff'
        else:
            ink='#e1ecfd' if is_dark() else '#345569'
        pix=vector(glyph,ink,size)
    b.setIcon(QIcon(pix))
    b.setIconSize(QSize(size,size))


def set_symbol(b,name):
    b.setProperty('academySymbol',name)
    _set_icon(b)


def emblem(layout,name,size=48):
    item=Illustration(name,size)
    item.setObjectName('emblem_'+name)
    layout.addWidget(item,0,Qt.AlignCenter)
    return item


def set_theme_icon(b,dark):
    scene='sun' if dark else 'moon'
    b.setObjectName('quick_'+scene)
    title='تغییر به حالت روشن' if dark else 'تغییر به حالت تیره'
    b.setToolTip(title)
    b.setAccessibleName(title)
    set_symbol(b,scene)


def theme_button(layout,dark,action):
    b = button(layout,'',action,'artButton')
    b.setProperty('artButton',True)
    set_theme_icon(b,dark)
    b.setFixedSize(40,40)
    return b


def nav_icon(btn, index):
    set_symbol(btn,NAV_SCENES[index])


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
        set_symbol(b,icon)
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
        dark=is_dark()
        p.setPen(QPen(QColor(216,225,221,49) if dark else QColor('#e4edea'),8))
        p.drawEllipse(rect)
        if dark:
            arc = QLinearGradient(0,0,100,110)
            arc.setColorAt(0,QColor('#4ee8bf'))
            arc.setColorAt(1,QColor('#5daeff'))
            pen=QPen(QBrush(arc),8)
        else:
            pen=QPen(QColor('#087767'),8)
        pen.setCapStyle(Qt.RoundCap)
        p.setPen(pen)
        p.drawArc(rect,90*16,-round(5760*self.arc.value/self.total))
        p.setPen(QColor('#fafbff' if dark else '#16283c'))
        p.setFont(QFont('Vazirmatn',17,QFont.Bold))
        p.drawText(self.rect().adjusted(0,0,0,-14),Qt.AlignCenter,percent(self.done,self.total))
        p.setFont(QFont('Vazirmatn',10))
        p.drawText(self.rect().adjusted(0,49,0,0),Qt.AlignCenter,'پیشرفت کل')
        p.end()

def percent(n,total):
    v = round(n*100/max(total,1),1)
    return fa(f'{v:g}٪')

def dark_actions():
    """Pair each source with a colour and carry turquoise into hero actions."""
    rules=[]
    faces={f'QFrame[entryKind="{mode}"] QPushButton#primary':colors
           for mode,colors in ENTRY_COLORS.items()}
    faces['QPushButton#mint']=ENTRY_COLORS['course']
    for name,(_,lit,base) in faces.items():
        rules.append(f"""
        {name}:enabled {{background:qlineargradient(x1:0,y1:0,x2:.22,y2:1,stop:0 {lit},stop:1 {base});color:#13202c;}}
        {name}:hover {{background:{lit};}}
        {name}:pressed {{background:{base};}}
        """)
    return ''.join(rules)


def theme(dark):
    app=QApplication.instance()
    app.setProperty('academyDark',dark)
    if dark:
        bg,paper,ink,muted='#0d1b32','#172e46','#fafbff','#d6e4f6'
        accent,amber,danger='#87f4dd','#ffda94','#ffada6'
        danger_hover='#663448'
        line='rgba(185,222,255,53)'
        soft,hover='rgba(202,227,255,28)','rgba(198,234,248,51)'
        selected,selection='rgba(34,215,195,46)','#1c545f'
        field,field_hover='rgba(4,14,37,110)','rgba(6,23,48,154)'
        hero_secondary='#e5efff'
        data_bg,header_bg='rgba(8,21,45,144)','#203e59'
        primary='qlineargradient(x1:0,y1:0,x2:.22,y2:1,stop:0 #ffce7e,stop:1 #ffab58)'
        hot,pressed,on_primary='#ffd18b','#f49d47','#241c1c'
        checked='#6de7cf'
        step_bg,step_fg='rgba(255,176,91,44)','#ffda99'
        divider='#365570'
        bar_color='qlineargradient(x1:0,y1:0,x2:1,y2:0,stop:0 #5baeff,stop:1 #47e5bd)'
        border_hover='#85c2cf'
        outline='#8df8e3'
        nav_fg='#e1ecfd'
        focus_bg='rgba(12,39,62,211)'
        scroll_handle='rgba(158,210,239,87)'
        button_line='rgba(198,228,255,42)'
        check_bg='#128576'
    else:
        bg,paper,ink,muted='#f6f7f9','#ffffff','#152436','#526275'
        accent,amber,danger='#08695f','#93540c','#af3039'
        danger_hover='#fcecef'
        line,soft,hover='#dce3e9','#f0f3f6','#e7edf2'
        selected,selection='#e6f4f0','#d8eee9'
        field,field_hover='#fafbfd','#f6f9fa'
        hero_secondary='#42546a'
        data_bg,header_bg='#ffffff','#f2f5f7'
        primary,hot,pressed,on_primary='#087062','#065c52','#064d46','#ffffff'
        checked=primary
        step_bg,step_fg='#e4f4ef','#086558'
        divider,bar_color='#e3e9ee','#0c8171'
        border_hover,outline='#94aaa9','#086e63'
        nav_fg='#41536a'
        focus_bg='#ffffff'
        scroll_handle='#b9c5d0'
        button_line='transparent'
        check_bg=primary
    icons=(BUNDLE/'assets').as_posix()
    from PySide6.QtGui import QPalette
    palette=app.palette()
    for role,colour in ((QPalette.Window,bg),(QPalette.WindowText,ink),(QPalette.Base,paper),
                        (QPalette.Button,paper),(QPalette.ButtonText,ink),(QPalette.Text,ink),
                        (QPalette.PlaceholderText,muted),(QPalette.Highlight,selection),
                        (QPalette.HighlightedText,ink),(QPalette.Link,accent),(QPalette.ToolTipText,ink),
                        (QPalette.ToolTipBase,paper)):
        palette.setColor(role,QColor(colour))
    app.setPalette(palette)
    app.setStyleSheet(f"""
    QWidget {{color:{ink};font:15px 'Vazirmatn';selection-background-color:#09665f;selection-color:white;}}
    QMainWindow,QDialog {{background:{bg};border:0;}}
    QScrollArea,QScrollArea > QWidget > QWidget,QWidget#base,QStackedWidget {{background:transparent;border:0;}}
    QFrame#card {{background:{focus_bg};border:1px solid {line};border-radius:13px;}}
    QLabel,QCheckBox {{background:transparent;border:0;}}
    QLabel#title {{font-size:25px;font-weight:bold;}}
    QLabel#heading,QLabel#brand {{font-size:18px;font-weight:bold;}}
    QLabel#value {{font-size:21px;font-weight:bold;}}
    QLabel#muted {{color:{muted};font-size:14px;}}
    QLabel#tag {{color:{accent};font-size:14px;font-weight:bold;}}
    QLabel#dinner {{font-size:14px;color:{amber};font-weight:bold;}}
    QLabel#heroTitle {{font-size:24px;color:{ink};font-weight:bold;}}
    QLabel#white {{color:{hero_secondary};}}
    QLabel#mint {{color:{accent};font-weight:bold;}}
    QLabel#stepNumber {{background:{step_bg};color:{step_fg};font-size:16px;font-weight:bold;border-radius:13px;
        min-width:26px;max-width:26px;min-height:26px;max-height:26px;qproperty-alignment:AlignCenter;}}
    QPushButton {{border:1px solid {button_line};border-radius:9px;padding:7px 14px;background:{soft};color:{ink};min-height:24px;}}
    QPushButton:hover {{background:{hover};}}
    QPushButton#primary,QPushButton#mint {{background:{primary};color:{on_primary};font-weight:bold;}}
    QPushButton#primary:hover,QPushButton#mint:hover {{background:{hot};}}
    QPushButton#primary:pressed,QPushButton#mint:pressed {{background:{pressed};}}
    QPushButton[artButton="true"] {{padding:0;background:{soft};border-radius:19px;}}
    QPushButton[artButton="true"]:hover {{background:{hover};}}
    QToolButton#subjectTile {{background:{paper};color:{ink};border:1px solid {line};border-radius:11px;padding:4px;}}
    QToolButton#subjectTile:hover {{background:{hover};}}
    QToolButton#subjectTile:focus {{border:2px solid {accent};}}
    QToolButton#subjectTile:checked {{background:{selected};color:{accent};border:2px solid {accent};font-weight:bold;}}
    QPushButton#tab {{background:{soft};color:{ink};border:1px solid {line};}}
    QPushButton#weekday:checked,QPushButton#tab:checked {{background:{checked};color:{on_primary};font-weight:bold;}}
    QPushButton#weekday {{padding:7px 2px;}}
    QPushButton#nav {{text-align:left;background:transparent;color:{nav_fg};padding:7px 12px;font-size:15px;border-radius:10px;border:1px solid transparent;}}
    QPushButton#nav:hover {{background:{soft};color:{ink};}}
    QPushButton#nav:checked {{background:{selected};color:{accent};font-weight:bold;border:1px solid {button_line};}}
    QPushButton#flat {{background:transparent;color:{accent};padding:4px 8px;border-color:transparent;}}
    QPushButton#flat:hover {{background:{soft};}}
    QPushButton#removeAction {{color:{danger};background:transparent;border-color:transparent;padding:5px 7px;font-weight:bold;}}
    QPushButton#removeAction:hover,QPushButton#removeAction:focus {{background:{danger_hover};border:1px solid {danger};}}
    QPushButton:disabled,QPushButton#primary:disabled,QPushButton#flat:disabled {{color:{muted};background:{soft};border:1px dashed {line};}}
    QPushButton:focus,QPushButton#nav:focus,QPushButton#flat:focus,QPushButton#tab:focus,QPushButton#weekday:focus,QPushButton[artButton="true"]:focus {{border:1px solid {outline};}}
    QPushButton#primary:focus,QPushButton#mint:focus {{border:2px solid {ink};padding:6px 13px;}}
    QProgressBar {{background:{divider};border:0;border-radius:4px;}}
    QProgressBar::chunk {{border-radius:4px;background:{bar_color};}}
    QComboBox,QSpinBox,QLineEdit,QPlainTextEdit,QTimeEdit,QTreeWidget,QListWidget {{background:{field};border:1px solid {line};border-radius:9px;padding:6px 9px;min-height:25px;}}
    QComboBox:hover,QSpinBox:hover,QLineEdit:hover,QPlainTextEdit:hover,QTimeEdit:hover {{background:{field_hover};border-color:{border_hover};}}
    QComboBox[progressState="1"] {{color:{amber};border-color:{amber};}}
    QComboBox[progressState="2"] {{color:{accent};border-color:{accent};}}
    QComboBox QAbstractItemView,QMenu {{background:{paper};color:{ink};border:1px solid {line};selection-background-color:{selection};selection-color:{ink};outline:0;}}
    QMenu::item {{padding:7px 17px;}}
    QMenu::item:selected {{background:{selection};}}
    QTreeWidget,QListWidget {{background:{data_bg};color:{ink};selection-color:{ink};selection-background-color:{selection};outline:0;}}
    QTreeWidget::item,QListWidget::item {{padding:7px;}}
    QTreeWidget::item:selected,QListWidget::item:selected {{background:{selection};color:{ink};border-radius:6px;}}
    QHeaderView::section {{background:{header_bg};padding:7px;border:0;color:{ink};font-weight:bold;}}
    QComboBox:focus,QSpinBox:focus,QLineEdit:focus,QPlainTextEdit:focus,QTimeEdit:focus,QTreeWidget:focus,QListWidget:focus {{border:1px solid {outline};}}
    QCheckBox::indicator {{width:18px;height:18px;border:2px solid {border_hover};border-radius:6px;background:{field};}}
    QCheckBox::indicator:hover,QCheckBox::indicator:focus {{border-color:{outline};}}
    QCheckBox::indicator:checked {{background:{check_bg};border-color:{check_bg};image:url("{icons}/check.svg");}}
    QComboBox::drop-down {{width:24px;border:none;}}
    QComboBox::down-arrow,QSpinBox::down-arrow,QTimeEdit::down-arrow {{image:url("{icons}/down.svg");width:15px;height:15px;}}
    QSpinBox::up-arrow,QTimeEdit::up-arrow {{image:url("{icons}/up.svg");width:15px;height:15px;}}
    QSpinBox::up-button,QTimeEdit::up-button,QSpinBox::down-button,QTimeEdit::down-button {{width:20px;border:0;background:transparent;}}
    QSpinBox::up-button:hover,QTimeEdit::up-button:hover,QSpinBox::down-button:hover,QTimeEdit::down-button:hover {{background:{hover};}}
    QScrollBar:vertical {{width:10px;background:transparent;}}
    QScrollBar::handle:vertical {{background:{scroll_handle};min-height:32px;border-radius:5px;}}
    QScrollBar::add-line:vertical,QScrollBar::sub-line:vertical {{height:0;}}
    QToolTip {{background:{paper};color:{ink};border:1px solid {line};padding:5px;}}
    {dark_actions() if dark else ''}
    """)
    # Keep live forms and editing state intact when the palette changes.
    for widget in app.allWidgets():
        if isinstance(widget,SoftButton) and widget.property('academySymbol') is not None:
            _set_icon(widget)
        if isinstance(widget,(Illustration,Glass,Ring)):
            widget.update()
