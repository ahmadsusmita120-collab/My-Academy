"""Read-only, context-sensitive help. No external links or database access."""
from PySide6.QtCore import Qt,QSize
from PySide6.QtGui import QShortcut,QKeySequence,QIcon,QPixmap
from PySide6.QtWidgets import QLineEdit,QListWidget,QListWidgetItem,QScrollArea,QPushButton,QLabel,QSizePolicy
from academy import fa,BUNDLE
from design import box,row,card,label,button,emblem,object_pixmap
from guide_content import TOPICS,QUICK,PICTURES,RELATED,STARTS
from motion import Sheet,Surface
from subjects import normalized


def key(text):
    return normalized(fa(text.translate(str.maketrans('٠١٢٣٤٥٦٧٨٩','0123456789')))).replace(' ','')


def bind_help(owner,action):
    shortcut = QShortcut(QKeySequence('F1'),owner)
    shortcut.activated.connect(action)
    return shortcut


def show_guide(parent,topic,example=False):
    guide = Guide(parent,topic,example)
    guide.exec()
    route=guide.launch
    guide.deleteLater()
    if route:
        parent.start_path(route)


def illustration(topic):
    return BUNDLE/'assets'/'guide'/(PICTURES[topic]+'.png')


class Thumbnail(QLabel):
    def __init__(self,pix):
        super().__init__()
        self.pix=pix
        self.setAlignment(Qt.AlignCenter)
        self.setSizePolicy(QSizePolicy.Ignored,QSizePolicy.Preferred)
        self.setMinimumWidth(1)

    def resizeEvent(self,event):
        super().resizeEvent(event)
        if self.width()>0:
            im=self.pix.scaled(self.width(),448,Qt.KeepAspectRatio,Qt.SmoothTransformation)
            self.setPixmap(im)
            self.setFixedHeight(im.height())


class Picture(Sheet):
    def __init__(self,parent,topic):
        super().__init__(parent)
        self.setWindowTitle(TOPICS[topic].question)
        size=parent.screen().availableGeometry()
        self.resize(min(1080,size.width()-46),min(830,size.height()-76))
        layout=box(self,margin=12)
        r=row(layout)
        label(r,TOPICS[topic].name,'heading',1,True)
        self.full=button(r,'اندازهٔ اصلی',self.fit,'tab')
        self.full.setCheckable(True)
        self.full.setAutoDefault(False)
        button(r,'بازگشت',self.accept,'primary').setAutoDefault(False)
        self.area=QScrollArea()
        self.area.setAlignment(Qt.AlignCenter)
        self.image=QLabel()
        self.image.setAccessibleName(TOPICS[topic].question)
        self.pix=QPixmap(str(illustration(topic)))
        self.area.setWidget(self.image)
        layout.addWidget(self.area,1)
        label(layout,QUICK[topic],'tag',wrap=True)
        self.fit()

    def resizeEvent(self,event):
        super().resizeEvent(event)
        if hasattr(self,'area'):
            self.fit()

    def fit(self):
        bounds=self.area.size()-QSize(8,8)
        img=self.pix if self.full.isChecked() else self.pix.scaled(bounds,Qt.KeepAspectRatio,Qt.SmoothTransformation)
        self.image.setPixmap(img)
        self.image.resize(img.size())


class Guide(Sheet):
    def __init__(self,parent,topic='start',example=False):
        super().__init__(parent)
        self.launch=None
        self.example=example
        self.can_start=hasattr(parent,'start_path') and not parent.db.pid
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
        button(head,'شروع سریع',lambda:self.jump('start'),'flat')
        self.query = QLineEdit()
        self.query.setPlaceholderText('مثلاً «عقب افتادم» یا «ثبت صفحه»')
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
        self.action = button(foot,'',self.begin,'primary')
        self.close_btn = button(foot,'بستن راهنما',self.accept,'primary')
        for btn in self.findChildren(QPushButton):
            btn.setAutoDefault(False)
        self.topic = topic
        self.context = topic
        self.menu.currentRowChanged.connect(self.display)
        self.query.textChanged.connect(self.filter_topics)
        self.query.returnPressed.connect(self.menu.setFocus)
        self.index = {k:key(' '.join((v.name,v.question,*v.steps,v.tip,v.aliases,QUICK[k]))) for k,v in TOPICS.items()}
        self.filter_topics('')
        self.query.setFocus()

    def begin(self):
        self.launch=next((mode for mode,_,_,_,_,topic in STARTS if topic==self.topic),None)
        if self.launch and self.can_start:
            self.accept()

    def jump(self,topic):
        self.query.clear()
        self.menu.setCurrentRow(self.keys.index(topic))

    def zoom(self):
        dialog=Picture(self,self.topic)
        dialog.exec()
        dialog.deleteLater()

    def filter_topics(self,text):
        words = [key(word) for word in text.split() if key(word)]
        self.keys = [k for k in TOPICS if all(w in self.index[k] for w in words)]
        def rank(k):
            name=key(TOPICS[k].name)
            aliases=key(TOPICS[k].aliases)
            phrase=len(words)>1 and ''.join(words) in aliases
            return -16*phrase-sum(8*(w in name) + 4*name.startswith(w) + 2*(w in aliases) for w in words)
        self.keys.sort(key=rank)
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
        action=next((a for _,_,_,_,a,k in STARTS if k==self.topic),None)
        self.action.setVisible(self.can_start and bool(action))
        if action:
            self.action.setText(action)
        if self.topic:
            t = TOPICS[self.topic]
            self.position.setText(fa(f'موضوع {i+1} از {len(self.keys)}'))
            intro=card(layout,'hero',margin=13,spacing=5)
            head = row(intro)
            emblem(head,t.icon,39)
            label(head,t.question,'heroTitle',1,True)
            label(intro,QUICK[self.topic],'white',wrap=True)
            if self.topic in PICTURES:
                pic=QPixmap(str(illustration(self.topic)))
                if not pic.isNull():
                    tools=row(layout,6)
                    show=button(tools,'مثال تصویری',None,'tab')
                    show.setCheckable(True)
                    show.setAutoDefault(False)
                    zoom=button(tools,'بزرگ‌نمایی',self.zoom,'flat')
                    zoom.setAutoDefault(False)
                    tools.addStretch()
                    thumb=Thumbnail(pic)
                    thumb.setObjectName('guidePicture')
                    thumb.setAccessibleName(t.question)
                    layout.addWidget(thumb)
                    thumb.hide()
                    show.toggled.connect(thumb.setVisible)
                    show.setChecked(self.example and self.topic==self.context)
            if self.topic=='start':
                self.related(layout)
            steps = card(layout,margin=16,spacing=13)
            for number,text in enumerate(t.steps,1):
                r = row(steps)
                label(r,fa(number),'tag').setFixedWidth(18)
                label(r,text,'text',1,True)
            hint = card(layout,margin=14,spacing=4)
            label(hint,'پیش از تأیید' if self.topic=='backup' else 'نکته','dinner' if self.topic=='backup' else 'tag')
            label(hint,t.tip,'text',wrap=True)
            if self.topic!='start':
                self.related(layout)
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

    def related(self,layout):
        links=RELATED[self.topic]
        width=3 if self.topic=='start' else 2
        for i in range(0,len(links),width):
            r=row(layout,5)
            for k in links[i:i+width]:
                b=button(r,TOPICS[k].name,lambda target=k:self.jump(target),'flat')
                b.setAutoDefault(False)
            r.addStretch()
