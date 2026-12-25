"""Read-only, context-sensitive help. No external links or database access."""
from PySide6.QtCore import Qt,QSize
from PySide6.QtGui import QShortcut,QKeySequence,QIcon
from PySide6.QtWidgets import QDialog,QLineEdit,QListWidget,QListWidgetItem,QScrollArea,QPushButton
from academy import fa
from design import box,row,card,label,button,emblem,object_pixmap
from guide_content import TOPICS
from motion import Surface
from subjects import normalized


def key(text):
    return normalized(fa(text.translate(str.maketrans('٠١٢٣٤٥٦٧٨٩','0123456789')))).replace(' ','')


def bind_help(owner,action):
    shortcut = QShortcut(QKeySequence('F1'),owner)
    shortcut.activated.connect(action)
    return shortcut


def show_guide(parent,topic):
    guide = Guide(parent,topic)
    guide.exec()
    guide.deleteLater()


class Guide(QDialog):
    def __init__(self,parent,topic='start'):
        super().__init__(parent)
        owner = parent
        while owner is not None and not hasattr(owner,'academy_name'):
            owner = owner.parentWidget()
        self.setWindowTitle('راهنمای استفاده • '+getattr(owner,'academy_name','آکادمی من'))
        self.setLayoutDirection(Qt.RightToLeft)
        self.motion_enabled = False
        self.setMinimumSize(700,440)
        space = parent.screen().availableGeometry()
        self.resize(min(space.width()-40,940),min(space.height()-70,680))
        layout = box(self,margin=17,spacing=10)
        head = row(layout)
        emblem(head,'books',44)
        label(head,'راهنمای استفاده','title',1)
        self.query = QLineEdit()
        self.query.setPlaceholderText('جست‌وجو، مثلاً فیلم یا پشتیبان')
        self.query.setAccessibleName('جست‌وجو در راهنما')
        self.query.setClearButtonEnabled(True)
        self.query.setMinimumWidth(255)
        head.addWidget(self.query)
        body = row(layout)
        self.menu = QListWidget()
        self.menu.setFixedWidth(218)
        self.menu.setIconSize(QSize(24,24))
        self.menu.setAccessibleName('موضوع‌های راهنما')
        self.menu.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.menu.setVerticalScrollMode(QListWidget.ScrollPerPixel)
        body.addWidget(self.menu)
        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setAccessibleName('مراحل راهنما')
        body.addWidget(self.scroll,1)
        layout.setStretch(1,1)
        foot = row(layout)
        self.prev = button(foot,'قبلی',lambda:self.step(-1))
        self.next = button(foot,'بعدی',lambda:self.step(1))
        self.position = label(foot,'','muted',1)
        self.close_btn = button(foot,'بستن راهنما',self.accept,'primary')
        for btn in self.findChildren(QPushButton):
            btn.setAutoDefault(False)
        self.topic = topic
        self.context = topic
        self.menu.currentRowChanged.connect(self.display)
        self.query.textChanged.connect(self.filter_topics)
        self.query.returnPressed.connect(self.menu.setFocus)
        self.index = {k:key(' '.join((v.name,v.question,*v.steps,v.tip,v.aliases))) for k,v in TOPICS.items()}
        self.filter_topics('')
        self.query.setFocus()

    def filter_topics(self,text):
        words = [key(word) for word in text.split() if key(word)]
        self.keys = [k for k in TOPICS if all(w in self.index[k] for w in words)]
        self.keys.sort(key=lambda k: -sum(w in key(TOPICS[k].name) for w in words))
        self.menu.blockSignals(True)
        self.menu.clear()
        for k in self.keys:
            t = TOPICS[k]
            item = QListWidgetItem(QIcon(object_pixmap(t.icon,24)),t.name)
            item.setToolTip(t.question)
            self.menu.addItem(item)
        i = self.keys.index(self.context) if not words and self.context in self.keys else (0 if self.keys else -1)
        self.menu.setCurrentRow(i)
        self.menu.blockSignals(False)
        self.display(i)

    def step(self,offset):
        i = self.menu.currentRow()+offset
        if 0<=i<len(self.keys):
            self.menu.setCurrentRow(i)

    def display(self,i):
        self.prev.setEnabled(i>0)
        self.next.setEnabled(0<=i<len(self.keys)-1)
        page = Surface()
        layout = box(page,margin=10,spacing=10)
        self.topic = self.keys[i] if i>=0 else None
        if self.topic:
            t = TOPICS[self.topic]
            self.position.setText(fa(f'موضوع {i+1} از {len(self.keys)}'))
            head = row(card(layout,'hero',margin=15))
            emblem(head,t.icon,50)
            label(head,t.question,'heroTitle',1,True)
            steps = card(layout,margin=16,spacing=13)
            for number,text in enumerate(t.steps,1):
                r = row(steps)
                label(r,fa(number),'tag').setFixedWidth(18)
                label(r,text,'text',1,True)
            hint = card(layout,margin=14,spacing=4)
            label(hint,'پیش از تأیید' if self.topic=='backup' else 'نکته','dinner' if self.topic=='backup' else 'tag')
            label(hint,t.tip,'text',wrap=True)
        else:
            self.position.setText('نتیجه‌ای پیدا نشد')
            panel = card(layout)
            label(panel,'کلمهٔ کوتاه‌تری بنویس','heading')
            label(panel,'مثلاً «زمان»، «فیلم» یا «پوشه» را امتحان کن.','muted',wrap=True)
            button(panel,'نمایش همهٔ موضوع‌ها',self.query.clear).setAutoDefault(False)
        layout.addStretch()
        old = self.scroll.takeWidget()
        if old:
            old.deleteLater()
        self.scroll.setWidget(page)
        page.show()
        self.scroll.verticalScrollBar().setValue(0)
