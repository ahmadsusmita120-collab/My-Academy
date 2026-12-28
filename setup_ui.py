"""Three-step path editor. All work stays in a draft until final confirmation."""
from copy import deepcopy
from datetime import date
from pathlib import Path, PurePosixPath
import jdatetime

from PySide6.QtCore import QThread, Qt, QTime, QSize, Signal
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import (QApplication, QCheckBox, QComboBox, QFileDialog,
    QHeaderView, QLineEdit, QMessageBox, QPlainTextEdit, QScrollArea, QSpinBox,
    QStackedWidget, QTimeEdit, QTreeWidget, QTreeWidgetItem, QWidget, QAbstractItemView)
from academy import fa, jalali, DAYS, calendar, lesson, new_plan, uid
from catalog import MODES, file_title, classify, kind, local_path, manual_lines, scan
from design import box, row, card, label, button, emblem, object_pixmap
from subjects import TITLES
from motion import Sheet,Surface
from help_ui import bind_help, show_guide
from guide_content import EDITOR_TOPICS


def tell(parent,text,title=None,confirm=False):
    m = QMessageBox(parent)
    owner = parent
    while owner is not None and not hasattr(owner,'academy_name'):
        owner = owner.parentWidget()
    m.setWindowTitle(title or getattr(owner,'academy_name','آکادمی من'))
    m.setTextFormat(Qt.PlainText)
    m.setText(str(text))
    if confirm:
        yes = m.addButton(confirm if isinstance(confirm,str) else 'تأیید',QMessageBox.AcceptRole)
        if isinstance(confirm,str) and confirm.startswith('حذف'):
            yes.setObjectName('removeAction')
        no = m.addButton('انصراف',QMessageBox.RejectRole)
        m.setDefaultButton(no)
        m.setEscapeButton(no)
    else:
        m.addButton('متوجه شدم',QMessageBox.AcceptRole)
    m.exec()
    return confirm and m.clickedButton()==yes


def line(lay,hint='',value='',length=250):
    q = QLineEdit()
    q.setPlaceholderText(hint)
    q.setAccessibleName(hint)
    q.setMaxLength(length)
    q.setText(value)
    q.setClearButtonEnabled(True)
    lay.addWidget(q)
    return q


def spin(lay,maximum,value,minimum=0,suffix=''):
    w = QSpinBox()
    w.setRange(minimum,maximum)
    w.setValue(value)
    w.setSuffix(suffix)
    w.setKeyboardTracking(False)
    lay.addWidget(w)
    return w


def timing(lay,value):
    w = QTimeEdit()
    w.setLayoutDirection(Qt.LeftToRight)
    w.setDisplayFormat('HH:mm')
    w.setTime(QTime.fromString(value or '00:00','HH:mm'))
    lay.addWidget(w)
    return w


def gettime(w):
    return w.time().toString('HH:mm')


def checkbox(lay,title,value):
    q = QCheckBox(title)
    q.setChecked(value)
    lay.addWidget(q)
    return q


def badges(lay,value):
    q = QComboBox()
    for k,v in TITLES.items():
        q.addItem(QIcon(object_pixmap('idea' if k=='auto' else k,32)),v,k)
    q.setIconSize(QSize(30,30))
    q.setCurrentIndex(q.findData(value))
    lay.addWidget(q)
    return q


def parse_date(raw):
    try:
        year,month,day = map(int,raw.strip().replace('-','/').split('/'))
        d = date(year,month,day) if year>=1900 else jdatetime.date(year,month,day).togregorian()
        if 1900<=d.year<=2200:
            return d
    except (OverflowError,ValueError):
        pass
    raise ValueError('تاریخ معتبر وارد کن، برای نمونه '+jalali(date.today())+' یا '+date.today().isoformat())


class Reader(QThread):
    result = Signal(object)
    def __init__(self,parent,folder):
        super().__init__(parent)
        self.folder = folder

    def run(self):
        try:
            self.result.emit(scan(self.folder, self.isInterruptionRequested))
        except Exception as e:
            self.result.emit(str(e))


class Editor(Sheet):
    def __init__(self,parent,edit=False,step=0):
        super().__init__(parent)
        self.db = parent.db
        self.edit = edit
        self.p = deepcopy(self.db.cfg) if edit else new_plan()
        self.saved = {t['id'] for t in self.db.tasks} if edit else set()
        self.items = deepcopy(self.db.tasks) if edit else []
        self.worker = None
        self.cancel_scan = False
        self.setWindowTitle('ویرایش مسیر' if edit else 'مسیر تازه')
        self.resize(min(920,parent.width()-40),min(780,parent.screen().availableGeometry().height()-82))
        self.setMinimumSize(700,470)
        outer = box(self,margin=18)
        head = row(outer)
        emblem(head,'pin',50)
        self.title = label(head,'','title',1)
        self.counter = label(head,'','tag')
        self.guide_button = button(head,'راهنما',self.help,'soft',12)
        self.help_key = bind_help(self,self.help)
        self.stack = QStackedWidget()
        outer.addWidget(self.stack,1)
        self.sources(self.panel())
        self.preview(self.panel())
        self.schedule(self.panel())
        foot = row(outer)
        self.prev = button(foot,'بازگشت',lambda:self.goto(self.stack.currentIndex()-1))
        self.info = label(foot,'','muted',1,True)
        self.next = button(foot,'ادامه',self.advance,'primary')
        button(foot,'انصراف',self.reject,'flat')
        for b in self.findChildren(type(self.prev)):
            b.setAutoDefault(False)
        self.goto(step)

    def help(self):
        show_guide(self,EDITOR_TOPICS[self.stack.currentIndex()])

    def panel(self):
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        page = Surface()
        scroll.setWidget(page)
        self.stack.addWidget(scroll)
        return box(page,margin=8)

    def goto(self,step):
        self.stack.setCurrentIndex(step)
        self.stack.currentWidget().verticalScrollBar().setValue(0)
        self.prev.setVisible(step>0)
        self.title.setText(['چه چیزی می‌خواهی یاد بگیری؟','چیدمان درخت مهارت','چه زمانی مطالعه می‌کنی؟'][step])
        self.counter.setText(fa(f'گام {step+1} از ۳'))
        self.next.setText(('ذخیرهٔ تغییرات' if self.edit else 'ساخت مسیر') if step==2 else
                          ('زمان‌بندی' if step==1 else 'پیش‌نمایش درس‌ها'))
        if step==1:
            self.populate()
        if step==2:
            self.update_summary()
        else:
            self.count()

    def sources(self,l):
        c = card(l,margin=14)
        r = row(c)
        self.name = line(r,'نام مسیر، مثلاً طراحی فضا',self.p['name'],100)
        self.name.setAccessibleName('نام مسیر')
        self.badge = badges(r,self.p['badge'])
        self.goal = line(c,'هدف اختیاری • در پایان چه کاری می‌خواهی انجام بدهی؟',self.p['goal'])
        c = card(l,margin=14,spacing=7)
        r = row(c)
        label(r,'پوشه‌های آموزش','heading',1)
        button(r,'درس دستی',self.start_manual,'flat')
        self.mode = QComboBox()
        self.mode.addItems(MODES)
        r.addWidget(self.mode)
        self.pick = button(r,'+  انتخاب پوشه',self.browse,'primary')
        label(c,'در حالت خودکار، اول فیلم و صدا درس می‌شوند. اگر نباشند، متن و سپس فایل تمرین انتخاب می‌شود. بقیه در منابع می‌مانند.','muted',wrap=True)
        r = row(c)
        self.path = line(r,'یا نشانی پوشه را اینجا بچسبان',length=32767)
        self.path.setLayoutDirection(Qt.LeftToRight)
        self.add = button(r,'بررسی نشانی',lambda:self.begin(self.path.text().strip().strip('"')))
        self.path.returnPressed.connect(self.add.click)
        self.roots = QComboBox()
        self.roots.setMinimumContentsLength(16)
        self.roots.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
        r = row(c)
        r.addWidget(self.roots,1)
        self.sync = button(r,'اسکن دوباره',self.rescan)
        self.relink = button(r,'تغییر نشانی',self.relink_root)
        self.remove = button(r,'حذف از پیش‌نویس',self.drop)
        self.roots.currentIndexChanged.connect(self.root_changed)
        self.status = label(c,'فایل‌ها فقط فهرست می‌شوند و در جای خود می‌مانند.','tag',wrap=True)
        self.refresh_roots()
        c = card(l,margin=14,spacing=7)
        label(c,'درس دستی یا تمرین شخصی','heading')
        label(c,'هر خط یک درس است. برای ساخت شاخه از علامت > بین نام فصل و درس استفاده کن.','muted',wrap=True)
        self.raw = QPlainTextEdit()
        self.raw.setAccessibleName('درس دستی، هر خط یک درس')
        self.raw.setPlaceholderText('فصل اول > آشنایی با ابزارها\nفصل اول > تمرین مستقل')
        self.raw.setMinimumHeight(76)
        self.raw.setMaximumHeight(130)
        c.addWidget(self.raw,1)
        l.addStretch()

    def start_manual(self):
        self.stack.currentWidget().ensureWidgetVisible(self.raw)
        self.raw.setFocus()

    def refresh_roots(self):
        self.roots.clear()
        for r in self.p['roots']:
            self.roots.addItem(r['label']+'    ·    '+fa(len(r['files']))+' فایل')
            self.roots.setItemData(self.roots.count()-1,r['path'],Qt.ToolTipRole)
        self.roots.setCurrentIndex(self.roots.count()-1)
        self.root_changed()

    def root_changed(self,*args):
        i = self.roots.currentIndex()
        for q in (self.roots,self.sync,self.relink,self.remove):
            q.setVisible(i>=0)
        if i>=0:
            r = self.p['roots'][i]
            self.roots.setToolTip(r['path'])
            self.remove.setVisible(not self.edit or not any(x['id']==r['id'] for x in self.db.cfg['roots']))
            self.mode.setCurrentIndex(r['mode'])

    def drop(self):
        r = self.p['roots'].pop(self.roots.currentIndex())
        self.items = [x for x in self.items if x['root']!=r['id']]
        self.refresh_roots()
        self.count()
        self.status.setText('پوشه از پیش‌نویس کنار گذاشته شد.')

    def browse(self):
        path = QFileDialog.getExistingDirectory(self,'پوشهٔ آموزش')
        if path:
            self.begin(path)

    def rescan(self):
        r = self.p['roots'][self.roots.currentIndex()]
        self.begin(r['path'],r)

    def relink_root(self):
        r = self.p['roots'][self.roots.currentIndex()]
        path = QFileDialog.getExistingDirectory(self,'نشانی تازهٔ همین پوشه')
        if path:
            self.begin(path,r)

    def begin(self,value,current=None):
        try:
            path = str(local_path(value))
            for r in self.p['roots']:
                if r is not current and (Path(path)==Path(r['path']) or
                    Path(path).is_relative_to(r['path']) or Path(r['path']).is_relative_to(path)):
                    raise ValueError('این پوشه با یکی از پوشه‌های مسیر هم‌پوشانی دارد. برای افزودن فایل تازه، «اسکن دوباره» را بزن.')
        except (ValueError,OSError) as e:
            return tell(self,e)
        self.cancel_scan = False
        self.status.setText('در حال خواندن نام فایل‌ها…')
        self.stack.setEnabled(False)
        self.next.setEnabled(False)
        self.worker = Reader(self,path)
        self.worker.result.connect(lambda result:self.loaded(path,current,result),Qt.QueuedConnection)
        self.worker.start()

    def reject(self):
        if self.worker is not None:
            self.cancel_scan = True
            self.worker.requestInterruption()
            self.status.setText('در حال لغو بررسی…')
            return
        super().reject()

    def loaded(self,path,current,result):
        self.worker.wait()
        self.worker.deleteLater()
        self.worker = None
        if self.cancel_scan:
            result = None
        self.stack.setEnabled(True)
        self.next.setEnabled(True)
        if result is None or isinstance(result,str):
            self.status.setText(result or 'بررسی متوقف شد.')
            return
        files,skipped,errors = result
        mode = self.mode.currentIndex()
        lessons = classify(files,mode)
        if current and errors and not files:
            self.status.setText('امکان خواندن پوشه نیست. فهرست قبلی حفظ شد.')
            return
        if not current and not lessons:
            self.status.setText('در این حالت درسی پیدا نشد. نوع فایل را تغییر بده یا درس دستی بنویس.'+
                                fa(f'   {skipped} رد شده، {errors} خطای دسترسی'))
            return
        name = Path(path).name
        labels = {r['label'].casefold() for r in self.p['roots']} | {'درس‌های دستی'}
        suffix = 1
        while name.casefold() in labels:
            suffix += 1
            name = Path(path).name+' ('+fa(suffix)+')'
        r = current or dict(id=uid(), label=name)
        if current and mode==current['mode']:
            # A file deliberately left in resources is not a new lesson.
            indexed = {x.casefold() for x in current['files']}
            lessons = [x for x in lessons if x.casefold() not in indexed]
        known = {t['path'].casefold() for t in self.items if t['root']==r['id']}
        missing = len(known-set(f.casefold() for f in files))
        if current and path!=current['path'] and missing and not tell(self,
                fa(f'{missing} درس قبلی پیدا نشد. پیوند آن‌ها غیرفعال می‌شود. نشانی را تغییر می‌دهی؟'),confirm=True):
            self.status.setText('نشانی قبلی حفظ شد.')
            return
        if current and errors:
            # Never lose previous resource links on a partially unreadable scan.
            scanned = {x.casefold() for x in files}
            files = files + [x for x in current['files'] if x.casefold() not in scanned]
        lookup = {f.casefold():f for f in files}
        for t in self.items:
            if t['root']==r['id']:
                t['path'] = lookup.get(t['path'].casefold(),t['path'])
        r.update(path=path,files=files,mode=mode)
        if not current:
            self.p['roots'].append(r)
        added = 0
        for rel in lessons:
            if rel.casefold() not in known:
                f = PurePosixPath(rel)
                self.items.append(lesson(f.stem,' / '.join(f.parts[:-1]),r['id'],rel))
                known.add(rel.casefold())
                added += 1
        self.path.clear()
        self.refresh_roots()
        self.roots.setCurrentIndex(self.p['roots'].index(r))
        self.count()
        counts = [f'{added} درس تازه',f'{len(set(lookup)-known)} منبع جانبی']
        counts.extend(f'{value} {name}' for value,name in (
            (skipped,'مورد رد شده'),(errors,'خطای دسترسی'),(missing,'فایل پیدا نشد')) if value)
        self.status.setText(fa('   ·   '.join(counts)))
        if not self.name.text().strip():
            self.name.setText(r['label'])

    def preview(self,l):
        c = card(l,margin=12)
        label(c,'نام پوشه‌ها شاخهٔ درخت می‌شود. با دو کلیک عنوان یا شاخه را ویرایش کن. تیک درس تازه را برداری، فایل در منابع می‌ماند.','muted',wrap=True)
        self.tree = QTreeWidget()
        self.tree.setHeaderLabels(['عنوان درس','شاخه در پوشه','نوع'])
        self.tree.setRootIsDecorated(False)
        self.tree.setUniformRowHeights(True)
        self.tree.setMinimumHeight(245)
        self.tree.header().setStretchLastSection(False)
        self.tree.header().setSectionResizeMode(0,QHeaderView.Stretch)
        self.tree.header().resizeSection(1,245)
        self.tree.header().setSectionResizeMode(2,QHeaderView.ResizeToContents)
        self.tree.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.tree.itemDoubleClicked.connect(lambda item,n:self.tree.editItem(item,n) if n<2 else None)
        self.tree.itemChanged.connect(self.count)
        c.addWidget(self.tree,1)
        r = row(c)
        button(r,'بالاتر',lambda:self.move_item(-1))
        button(r,'پایین‌تر',lambda:self.move_item(1))
        r.addStretch()
        button(r,'انتخاب همه',lambda:self.select_all(True),'flat')
        button(r,'لغو انتخاب تازه‌ها',lambda:self.select_all(False),'flat')
        self.source = label(c,'','muted',wrap=True)
        self.tree.currentItemChanged.connect(lambda a,b:self.source.setText(a.toolTip(0) if a else ''))

    def populate(self):
        self.tree.blockSignals(True)
        self.tree.clear()
        folders = {r['id']:r['label'] for r in self.p['roots']}
        for t in self.items:
            w = QTreeWidgetItem([t['title'],t['section'],kind(t['path'])])
            w.setData(0,Qt.UserRole,t['id'])
            trail = [folders.get(t['root'],'دستی')]
            if t['path']:
                trail.extend(PurePosixPath(t['path']).parts[:-1])
                trail.append(file_title(t['path']))
            w.setToolTip(0,'   /   '.join(trail))
            w.setFlags(w.flags()|Qt.ItemIsEditable)
            if t['id'] in self.saved:
                w.setFlags(w.flags() & ~Qt.ItemIsUserCheckable)
                w.setText(2,'ثبت شده')
            else:
                w.setCheckState(0,Qt.Checked if t.get('include',True) else Qt.Unchecked)
            self.tree.addTopLevelItem(w)
        self.tree.blockSignals(False)
        self.tree.setCurrentItem(self.tree.topLevelItem(0))

    def move_item(self,offset):
        n = self.tree.indexOfTopLevelItem(self.tree.currentItem())
        if n>=0 and 0<=n+offset<self.tree.topLevelItemCount():
            item = self.tree.takeTopLevelItem(n)
            self.tree.insertTopLevelItem(n+offset,item)
            self.tree.setCurrentItem(item)
            self.tree.scrollToItem(item)

    def select_all(self,on):
        self.tree.blockSignals(True)
        for i,t in enumerate(self.items):
            w = self.tree.topLevelItem(i)
            if w.data(0,Qt.UserRole) not in self.saved:
                w.setCheckState(0,Qt.Checked if on else Qt.Unchecked)
        self.tree.blockSignals(False)
        self.count()

    def capture(self):
        by_id = {t['id']:t for t in self.items}
        order = []
        for i in range(self.tree.topLevelItemCount()):
            w = self.tree.topLevelItem(i)
            t = by_id[w.data(0,Qt.UserRole)]
            t.update(title=w.text(0).strip(),section=w.text(1).strip(),
                     include=t['id'] in self.saved or w.checkState(0)==Qt.Checked)
            order.append(t)
        self.items = order

    def included(self):
        return [{k:v for k,v in t.items() if k!='include'} for t in self.items if t.get('include',True)]

    def count(self,*args):
        if self.stack.currentIndex()==1:
            self.capture()
        self.info.setText(fa(f"{sum(t.get('include',True) for t in self.items)} درس   ·   {len(self.p['roots'])} پوشه"))


    def schedule(self,l):
        p = self.p
        c = card(l,spacing=9,margin=15)
        r = row(c)
        label(r,'شروع مسیر','heading')
        self.start = line(r,'شمسی یا میلادی',jalali(date.fromisoformat(p['start'])),10)
        self.start.setLayoutDirection(Qt.LeftToRight)
        self.start.setMaximumWidth(160)
        button(r,'امروز',lambda:self.start.setText(jalali(date.today())),'flat')
        r.addStretch()
        label(r,'درس در روز')
        self.pace = spin(r,50,p['pace'],1)
        r = row(c)
        label(r,'روزهای مطالعه','tag',1)
        button(r,'همهٔ روزها',lambda:[w.setChecked(True) for w in self.days],'flat')
        r = row(c,5)
        self.days = []
        for i,d in enumerate(DAYS):
            w = button(r,d,None,'weekday')
            w.setCheckable(True)
            w.setChecked(i in p['days'])
            w.toggled.connect(self.update_summary)
            self.days.append(w)
        c = card(l,spacing=9,margin=15)
        r = row(c)
        label(r,'مدت هر درس','heading')
        self.duration = spin(r,720,p['duration'],0,' دقیقه')
        self.duration.setSpecialValueText('انتخاب کن')
        for v in [25,45,60,90]:
            button(r,fa(v),lambda x=v:self.duration.setValue(x))
        r = row(c)
        self.fixed = checkbox(r,'شروع در ساعت مشخص',bool(p['time']))
        self.time = timing(r,p['time'])
        r.addStretch()
        label(r,'اگر خاموش باشد، ساعت آزاد است.','muted')
        r = row(c)
        self.dinner = checkbox(r,'وقفهٔ شام',p['dinner'])
        self.out = timing(r,p['out'])
        label(r,'تا')
        self.back = timing(r,p['back'])
        r.addStretch()
        self.summary = label(card(l,'hero',margin=16),'','white',wrap=True)
        for w in (self.start.textChanged,self.duration.valueChanged,self.pace.valueChanged,
                  self.fixed.toggled,self.dinner.toggled,self.time.timeChanged,self.out.timeChanged,
                  self.back.timeChanged):
            w.connect(self.update_summary)
        l.addStretch()

    def schedule_values(self):
        days = [i for i,w in enumerate(self.days) if w.isChecked()]
        if not days:
            raise ValueError('حداقل یک روز برای مطالعه انتخاب کن.')
        if not self.duration.value():
            raise ValueError('مدت مطالعهٔ هر درس را بر حسب دقیقه مشخص کن.')
        if self.duration.value()*self.pace.value()>1440:
            raise ValueError('مجموع مطالعه بیشتر از یک شبانه‌روز است.')
        self.p.update(start=parse_date(self.start.text()).isoformat(),days=days,
                      time=gettime(self.time) if self.fixed.isChecked() else '',
                      duration=self.duration.value(),pace=self.pace.value(),
                      dinner=self.fixed.isChecked() and self.dinner.isChecked(),
                      out=gettime(self.out),back=gettime(self.back))
        if self.p['dinner']:
            from academy import minute
            gap = (minute(self.p['back'])-minute(self.p['out']))%1440
            if not 0<gap<=360:
                raise ValueError('وقفهٔ شام باید بین یک دقیقه و شش ساعت باشد.')
            if (minute(self.p['time'])-minute(self.p['out']))%1440<gap:
                raise ValueError('شروع مطالعه در زمان شام است. ساعت شروع یا وقفه را تغییر بده.')
            if self.p['duration']*self.p['pace']+gap>1440:
                raise ValueError('مطالعه و شام با هم از یک شبانه‌روز بیشتر می‌شوند.')

    def update_summary(self,*args):
        self.time.setEnabled(self.fixed.isChecked())
        self.dinner.setEnabled(self.fixed.isChecked())
        for w in (self.out,self.back):
            w.setEnabled(self.dinner.isEnabled() and self.dinner.isChecked())
        try:
            self.schedule_values()
            n = sum(t.get('include',True) for t in self.items)
            dates = calendar(self.p,n)
            self.summary.setText(fa(f'{n} درس در {len(set(dates))} روز مطالعه   ·   {self.p["duration"]*self.p["pace"]} دقیقه در روز\n'
                                     f'اولین درس {jalali(dates[0])}   ←   پایان برنامه {jalali(dates[-1])}'))
            self.info.setText('تغییر تقویم، پیشرفت درس‌ها را حفظ می‌کند.' if self.edit else 'بعداً هم می‌توانی زمان‌ها را تغییر بدهی.')
        except (ValueError,IndexError) as e:
            self.summary.setText(str(e))
            self.info.setText('')

    def advance(self):
        try:
            step = self.stack.currentIndex()
            if step==0:
                if self.path.text().strip():
                    return self.begin(self.path.text().strip().strip('"'))
                if not self.name.text().strip():
                    self.stack.currentWidget().ensureWidgetVisible(self.name)
                    self.name.setFocus()
                    raise ValueError('نامی برای مسیر انتخاب کن.')
                if any(pid!=self.p['id'] and p['name'].strip().casefold()==self.name.text().strip().casefold()
                       for pid,p in self.db.plans.items()):
                    self.name.setFocus()
                    self.name.selectAll()
                    raise ValueError('این نام را قبلاً انتخاب کرده‌ای. برای مسیر تازه نام دیگری بنویس.')
                self.p.update(name=self.name.text().strip(),goal=self.goal.text().strip(),badge=self.badge.currentData())
                self.items.extend(lesson(t,s) for s,t in manual_lines(self.raw.toPlainText()))
                self.raw.clear()
                if not self.items:
                    raise ValueError('یک پوشهٔ آموزشی انتخاب کن یا یک درس را دستی بنویس.')
                self.goto(1)
            elif step==1:
                self.capture()
                ts = self.included()
                if not ts or any(not t['title'] for t in ts):
                    raise ValueError('حداقل یک درس انتخاب کن و عنوان‌های خالی را کامل کن.')
                self.goto(2)
            else:
                self.schedule_values()
                if self.edit and not tell(self,'تغییرات مسیر ذخیره شود؟ برنامهٔ قبلی پشتیبان‌گیری می‌شود و سوابق درس‌ها می‌ماند.',confirm=True):
                    return
                self.db.apply(self.p,self.included())
                self.accept()
        except (OSError,ValueError) as e:
            tell(self,e)
