"""Persian desktop shell with a shared agenda and per-path learning pages."""
import os
import sys
import subprocess
from datetime import date,timedelta
from pathlib import Path, PurePosixPath
from PySide6.QtCore import Qt,QTimer,QUrl
from PySide6.QtGui import QDesktopServices,QColor,QShortcut,QKeySequence
from PySide6.QtWidgets import (QApplication,QMainWindow,QWidget,QScrollArea,QComboBox,QPlainTextEdit,
        QFileDialog,QSizePolicy,QCheckBox)
from academy import (fa, jalali, datestr, clock, minute, STATUS, DAYS, read_backup)
from catalog import resolve_file, kind, ext, VIDEO, AUDIO, DIRECT, file_title
from design import (box,row,card,label,button,nav_icon,bar,metric,percent,Ring,theme,
                    emblem,theme_button,set_theme_icon)
from focus_ui import FocusPanel,settings_block
from focus import duration
from illustration import Illustration
from motion import Glass, Surface, Transition, preferences, motion_default
from roadmap import lesson_tree,Flow
from guide_content import PAGE_TOPICS,QUICK_STEPS,QUICK_CLASSIC,QUICK_RETURN
from help_ui import bind_help, show_guide
from setup_ui import Editor,tell,line,spin,timing,gettime,checkbox,badges
from study_ui import StudyActions,start_choices
from manage_ui import ManageActions
from reader import open_pdf

PAGES = ['امروز','درس‌ها','هفته','ماه آموزشی','درخت مهارت','آمار','تنظیمات','منابع']
ICONS = [0,1,2,3,4,5,6,12]


def col(l,stretch=1,spacing=7):
    c = box(spacing=spacing)
    l.addLayout(c,stretch)
    return c


def select(l,options,idx,callback=None,width=14):
    q = QComboBox()
    q.setMinimumContentsLength(width)
    q.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
    q.addItems(options)
    q.setCurrentIndex(idx)
    q.setMaxVisibleItems(16)
    if callback:
        q.activated.connect(callback)
    l.addWidget(q)
    return q


def memo(l,value,hint,save):
    m = QPlainTextEdit()
    m.setPlainText(value)
    m.setPlaceholderText(hint)
    m.setAccessibleName(hint)
    m.setMinimumHeight(88)
    m.setMaximumHeight(138)
    m.textChanged.connect(lambda:save(m.toPlainText()))
    l.addWidget(m)
    return m


def one_line(w):
    w.setSizePolicy(QSizePolicy.Ignored,QSizePolicy.Preferred)
    w.setToolTip(w.text())
    return w


def hours(seconds):
    if 0<seconds<60:
        return fa(f'{seconds} ثانیه')
    if seconds<3600:
        return fa(f'{seconds//60} دقیقه')
    return fa(f'{seconds//3600}:{seconds//60%60:02d} ساعت')


class Window(ManageActions,StudyActions,QMainWindow):
    def __init__(self,db):
        super().__init__()
        self.db = db
        self.pref = preferences(db.folder)
        self.dark = self.pref.value('dark',False,bool)
        self.motion_enabled = self.pref.value('motion',motion_default(),bool)
        theme(self.dark)
        self.learner = self.pref.value('learner','',str)
        self.setWindowTitle(self.academy_name)
        self.setMinimumSize(890,540)
        screen = self.screen().availableGeometry()
        self.resize(min(screen.width()-36,1270),min(screen.height()-50,855))
        self.page = self.index = 0
        self.tracked = self.refresh_stats = None
        self.map_mode = False
        self.show_course = False
        self.last_checkpoint = None
        self.help_key = bind_help(self,self.help)
        self.focus = FocusPanel(self)
        self.build()
        self.today = date.today()
        self.day_timer = QTimer(self)
        self.day_timer.timeout.connect(self.check_date)
        self.day_timer.start(20000)

    @property
    def academy_name(self):
        return 'آکادمی '+(self.learner or 'من')

    def show_identity(self):
        full = self.academy_name
        self.setWindowTitle(full)
        title = self.brand if self.db.pid else self.heading
        title.setText(title.fontMetrics().elidedText(full,Qt.ElideRight,124 if self.db.pid else 340))
        title.setToolTip(full)
        title.setAccessibleName(full)

    def rename(self,text):
        # Allow ordinary Persian joiners, strip formatting that reverses the surrounding title.
        safe = ''.join(c for c in text if c not in '\u202a\u202b\u202c\u202d\u202e\u2066\u2067\u2068\u2069\u200b')
        self.learner = ' '.join(safe.split())
        if self.learner:
            self.pref.setValue('learner',self.learner)
        else:
            self.pref.remove('learner')
        self.pref.sync()
        self.show_identity()

    def identity_field(self,l):
        c = card(l,margin=13,spacing=5)
        r = row(c)
        label(r,'نام شما','heading')
        field = line(r,'اختیاری، مثلاً رضا',self.learner,32)
        field.setObjectName('learnerName')
        field.setAccessibleName('نام شما، اختیاری')
        field.setAlignment(Qt.AlignRight | Qt.AlignAbsolute)
        field.textChanged.connect(self.rename)
        field.editingFinished.connect(lambda:field.setText(self.learner))
        label(r,'برای «آکادمی من» کادر را خالی بگذار.','muted',wrap=True)

    def check_date(self):
        if self.today!=date.today():
            self.today = date.today()
            self.date_label.setText(datestr(self.today))
            if self.page==0:
                self.go(0)

    def build(self):
        db = self.db
        self.focus.setParent(None)
        self.focus.hide()
        old = self.takeCentralWidget()
        if old:
            old.deleteLater()
        base = Surface()
        base.setObjectName('base')
        self.setCentralWidget(base)
        frame = box(base,horizontal=True,spacing=0)
        self.nav = {}
        if db.pid:
            rail = Glass('rail')
            rail.setFixedWidth(202)
            frame.addWidget(rail)
            l = box(rail,margin=13,spacing=5)
            r = row(l,4)
            emblem(r,'books',41)
            self.brand = one_line(label(r,self.academy_name,'brand',1))
            l.addSpacing(5)
            course=row(l,4)
            self.selector = select(course,[p['name'] for p in db.plans.values()],list(db.plans).index(db.pid),
                                   self.switch,5)
            self.selector.setSizePolicy(QSizePolicy.Ignored,QSizePolicy.Fixed)
            self.selector.setAccessibleName('انتخاب درس یا مسیر')
            self.selector.setToolTip(db.cfg['name'])
            self.delete_button=button(course,'حذف',self.delete_entry,'removeAction')
            course.setStretch(0,1)
            self.delete_button.setFixedWidth(48)
            self.selector.view().setMinimumWidth(245)
            for idx,plan in enumerate(db.plans.values()):
                self.selector.setItemData(idx,plan['name'],Qt.ToolTipRole)
            self.delete_button.setAccessibleName('حذف مسیر '+db.cfg['name'])
            self.delete_button.setToolTip('حذف کل مسیر «'+db.cfg['name']+'»')
            edits=row(l,2)
            button(edits,'+   مسیر تازه',self.choose_path,'flat')
            button(edits,'تغییر نام',self.change_name,'flat').setToolTip('تغییر نام «'+db.cfg['name']+'»')
            l.addSpacing(4)
            for i in [0,1,4,7,2,3,5,6]:
                b = button(l,PAGES[i],lambda k=i:self.go(k),'nav')
                b.setCheckable(True)
                nav_icon(b,ICONS[i])
                self.nav[i] = b
            l.addStretch()
        main = col(frame,1,0)
        top = row(main,14)
        top.setContentsMargins(24,12,24,7)
        self.heading = label(top,'','title',1)
        if db.pid:
            self.search_button=button(top,'جست‌وجو',self.find_lesson,'flat')
            self.search_key=QShortcut(QKeySequence('Ctrl+K'),base)
            self.search_key.activated.connect(self.find_lesson)
            self.search_button.setToolTip('درس، مبحث یا منبع را پیدا کن  •  Ctrl+K')
        self.date_label = label(top,datestr(date.today()),'muted')
        self.guide_button = button(top,'راهنمای استفاده',self.help,'soft',12)
        self.guide_button.setToolTip('راهنمای همین صفحه • F1')
        self.toggle_theme = theme_button(top,self.dark,self.appearance)
        main.addWidget(self.focus)
        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        main.addWidget(self.scroll,1)
        self.transition = Transition(self.scroll.viewport())
        self.go(0)

    def appearance(self):
        self.transition.clear()
        self.dark = not self.dark
        self.pref.setValue('dark',self.dark)
        theme(self.dark)
        if self.page==4 and self.map_mode:
            self.flow.setBackgroundBrush(QColor('#11243c' if self.dark else '#f7f9fa'))
            self.flow.draw(self.flow.path,self.flow.offset)
        set_theme_icon(self.toggle_theme,self.dark)
        self.centralWidget().update()

    def unlocked(self):
        if self.focus.clock.mode!='idle':
            tell(self,'قبل از تغییر مسیر یا داده‌ها، تایمر را با دکمهٔ «پایان» یا «بستن» متوقف کن.')
            return False
        return True

    def switch(self,i):
        if not self.unlocked():
            self.selector.setCurrentIndex(list(self.db.plans).index(self.db.pid))
            return
        self.db.switch(list(self.db.plans)[i])
        self.last_checkpoint=None
        self.show_course = len(self.db.plans)>1
        self.map_mode = False
        self.build()

    def create(self,edit=False,step=0):
        if not self.unlocked():
            return
        dialog = Editor(self,edit,step)
        if dialog.exec():
            self.map_mode = False
            self.show_course = len(self.db.plans)>1
            self.build()
        dialog.deleteLater()

    def go(self,page,index=None,stay=False):
        db = self.db
        if not db.pid:
            page,index = 0,0
        if index is None:
            idx = db.next_index()
            if page in (2,3):
                idx = (db.dates[idx]-db.dates[0]).days//7//(4 if page==3 else 1)
            index = idx if page in (1,2,3) else 0
        old_pos = self.scroll.verticalScrollBar().value()
        if not stay:
            self.transition.capture()
        else:
            self.transition.clear()
        self.tracked = self.refresh_stats = None
        self.page,self.index = page,index
        for n,b in self.nav.items():
            b.setChecked(n==page)
        if db.pid:
            self.heading.setText(PAGES[page])
        self.heading.ensurePolished()
        if db.pid:
            self.brand.ensurePolished()
        self.show_identity()
        widget = Surface()
        l = box(widget,margin=19,spacing=13)
        if page in (0,1):
            self.undo_notice(l)
        if not db.pid:
            self.welcome(l)
        else:
            [self.home,self.detail,self.period,self.period,self.tree,self.stats,self.settings,self.library][page](l)
        if page not in (4,7):
            l.addStretch()
        prev = self.scroll.takeWidget()
        if prev:
            prev.deleteLater()
        self.scroll.setWidget(widget)
        widget.show()
        self.scroll.verticalScrollBar().setValue(old_pos if stay else 0)
        self.transition.reveal()

    def welcome(self,l):
        l.setContentsMargins(19,13,19,13)
        hero = card(l,'hero',margin=16,spacing=8)
        r = row(hero)
        label(r,'شروع در سه قدم','heroTitle',1)
        label(r,'کاملاً آفلاین   ·   بدون حساب کاربری','mint')
        steps=row(hero,12)
        for n,text in enumerate(QUICK_STEPS,1):
            step=row(steps,6)
            label(step,fa(n),'stepNumber')
            label(step,text,'white',1,True)
            steps.setStretch(n-1,1)
        start_choices(l,self.start_path,self,self.example)
        self.identity_field(l)
        r = row(l)
        label(r,'اطلاعات روی همین رایانه می‌ماند. برای راهنمای هر بخش F1 را بزن.','muted',1,True)
        button(r,'بازیابی پشتیبان',self.restore)
        if self.db.conn.execute('SELECT 1 FROM removed LIMIT 1').fetchone() and not self.pending_undo:
            button(r,'حذف‌شده‌ها',self.show_removed)

    def example(self,topic):
        show_guide(self,topic,example=True)

    def help(self):
        show_guide(self,PAGE_TOPICS[self.page] if self.db.pid else 'start')

    def home(self,l):
        db = self.db
        if not self.pending_undo and not self.pref.value('quickGuideSeen',False,bool):
            hint=card(l,margin=10,spacing=4)
            r=row(hint,5)
            label(r,QUICK_RETURN if self.shared_view() else QUICK_CLASSIC,'muted',1,True)
            button(r,'شروع سریع',lambda:show_guide(self,'start'),'flat')
            def dismiss():
                self.pref.setValue('quickGuideSeen',True)
                hint.parentWidget().hide()
            button(r,'متوجه شدم',dismiss,'flat')
        if self.all_today(l):
            return
        today = date.today()
        n,done = len(db.tasks),db.done()
        ix = db.next_index()
        t = db.tasks[ix]
        overdue = [i for i,d in enumerate(db.dates) if d<today and db.tasks[i]['status']!=2]
        due = [i for i,d in enumerate(db.dates) if d==today]
        hero = card(l,'hero',margin=21)
        r = row(hero)
        a = col(r)
        one_line(label(a,db.cfg['name']+'   /   '+('پایان مسیر' if done==n else fa(f'درس {ix+1} از {n}')),'mint'))
        label(a,'مسیر را تمام کردی!' if done==n else t['title'],'heroTitle',wrap=True)
        label(a,db.cfg['goal'] or (' / '.join(db.branches(ix)) if done<n else 'برای مسیر بعدی آماده‌ای.'),'white',wrap=True)
        if done!=n:
            label(a,('درس عقب‌افتاده   ·   ' if db.dates[ix]<today else 'برنامهٔ درس   ·   ')+datestr(db.dates[ix]),'white',wrap=True)
        actions = row(a)
        if done==n:
            button(actions,'دیدن کارنامه',lambda:self.go(5),'mint')
            button(actions,'مسیر تازه',self.choose_path)
        else:
            button(actions,'ادامهٔ درس' if t['status'] else 'شروع درس',lambda:self.go(1,ix),'mint')
            if t['path'] and ext(t['path']) in VIDEO|AUDIO:
                button(actions,'پخش بیرونی',lambda:self.open_lesson(ix))
        actions.addStretch()
        r.addWidget(Illustration('celebrate' if n==done else db.badge(ix),150,hero.parentWidget()))
        r.addWidget(Ring(done,n))
        metrics = row(l)
        self.home_time = metric(metrics,'مطالعهٔ امروز','',10)
        self.elapsed_before = db.activity()[today]
        timer = self.focus.clock
        self.live_day = today
        if timer.idx is not None:
            self.elapsed_before -= db.tasks[timer.idx]['logged'].get(today.isoformat(),0)
        self.update_home_time()
        metric(metrics,'درس‌های مانده',fa(n-done),3)
        metric(metrics,'پایان برنامه',jalali(db.dates[-1]),1)
        c = card(l)
        a = row(c)
        label(a,'برنامهٔ امروز','heading',1)
        if due:
            label(a,fa(f'{db.done(due)} از {len(due)}')+'   ·   '+percent(db.done(due),len(due)),'tag')
            bar(c,db.done(due),len(due))
            for i in due:
                self.task_row(c,i)
        else:
            label(c,'برای امروز درسی تعیین نشده. می‌توانی از بالای صفحه درس بعدی را باز کنی یا زمان‌بندی را تغییر بدهی.','muted',wrap=True)
            button(a,'زمان‌بندی',lambda:self.create(True,2),'flat')
        if overdue:
            c = card(l)
            r = row(c)
            label(r,'درس‌های عقب‌افتاده   ·   '+fa(len(overdue)),'dinner',1)
            if len(overdue)>4:
                button(r,'مشاهدهٔ همه',lambda:self.go(4),'flat')
            for i in overdue[:4]:
                self.task_row(c,i,True)

    def update_home_time(self):
        timer = self.focus.clock
        value = self.elapsed_before
        if timer.idx is not None:
            value += self.db.tasks[timer.idx]['logged'].get(self.live_day.isoformat(),0)
            value += timer.pending.get(self.live_day,0)
        self.home_time.setText(hours(value))

    def task_row(self,c,i,late=False):
        db = self.db
        r = row(c)
        t = db.tasks[i]
        check = checkbox(r,'',t['status']==2)
        check.setAccessibleName(t['title'])
        check.clicked.connect(lambda active:self.status(i,2 if active else 0))
        label(r,t['title'],'text',1,True)
        label(r,jalali(db.dates[i]) if late else self.slot_text(i),'muted')
        button(r,'دیدن درس',lambda:self.go(1,i),'flat')

    def slot_text(self,i):
        cfg = self.db.session(i)
        if not cfg['time']:
            return fa(f"آزاد  ·  {cfg['duration']} دقیقه")
        start = minute(cfg['time'])
        end = start+cfg['duration']
        if cfg['dinner'] and (minute(cfg['out'])-start)%1440<cfg['duration']:
            end += (minute(cfg['back'])-minute(cfg['out']))%1440
        return clock(start)+' تا '+clock(end)

    def status(self,i,status):
        if self.db.tasks[i]['status']==2 and status!=2 and not tell(self,'وضعیت درس انجام‌شده را تغییر می‌دهی؟',confirm=True):
            return self.go(self.page,self.index,True)
        if status==2 and self.focus.clock.idx==i:
            self.focus.shutdown()
        self.db.save(i,'status',status)
        self.go(self.page,self.index,True)

    def open_lesson(self,i):
        t = self.db.tasks[i]
        self.open_file(t['root'],t['path'])
        if self.page!=1:
            self.go(1,i)

    def open_file(self,root,rel,reveal=False,external=False):
        try:
            target = resolve_file(self.db.roots[root]['path'],rel)
            if not reveal and not external and ext(rel)=='pdf':
                open_pdf(self,self.db,target,root+'/'+rel.casefold())
            elif reveal or ext(rel) not in DIRECT:
                subprocess.Popen([str(Path(os.environ['WINDIR'])/'explorer.exe'),'/select,',str(target)])
            elif not QDesktopServices.openUrl(QUrl.fromLocalFile(str(target))):
                tell(self,'برنامه‌ای برای باز کردن این فایل پیدا نشد. از نمایش در پوشه استفاده کن.')
        except (OSError,ValueError):
            tell(self,'فایل پیدا نشد یا در دسترس نیست. در «منابع» نشانی پوشه را بررسی کن.')

    def detail(self,l):
        db,i = self.db,self.index
        t = db.tasks[i]
        r = row(l)
        button(r,'قبلی',lambda:self.go(1,i-1)).setEnabled(i>0)
        q = select(r,[fa(j+1)+'   '+s['title'] for j,s in enumerate(db.tasks)],i,lambda j:self.go(1,j),12)
        q.setSizePolicy(QSizePolicy.Expanding,QSizePolicy.Fixed)
        q.setToolTip(t['title'])
        button(r,'بعدی',lambda:self.go(1,i+1)).setEnabled(i+1<len(db.tasks))
        button(r,'تغییر نام مبحث',lambda:self.change_name(True),'flat')
        if len(db.tasks)>1:
            button(r,'حذف مبحث',lambda:self.delete_entry(True),'removeAction')
        c = card(l,'hero')
        r = row(c)
        a = col(r)
        label(a,' / '.join(db.branches(i)),'mint',wrap=True)
        label(a,t['title'],'heroTitle',wrap=True)
        if t['id'] in db.study['managed']:
            label(a,'صفحه و تکلیف را در «مطالعه و تمرین» ثبت کن.','white',wrap=True)
            button(a,'رفتن به مطالعه و تمرین',self.scroll_to_study,'mint')
        else:
            label(a,datestr(db.dates[i])+'    ·    '+self.slot_text(i),'white',wrap=True)
        r.addWidget(Illustration(db.badge(i),124,completed=t['status']==2))
        h = row(a)
        if t['path']:
            direct = ext(t['path']) in DIRECT
            if direct:
                btn = 'پخش بیرونی' if ext(t['path']) in VIDEO|AUDIO else 'مشاهدهٔ فایل'
                button(h,btn,lambda:self.open_lesson(i),'mint')
                if ext(t['path'])=='pdf':
                    button(h,'برنامهٔ بیرونی',lambda:self.open_file(t['root'],t['path'],external=True))
            button(h,'نمایش در پوشه',lambda:self.open_file(t['root'],t['path'],True),
                   'soft' if direct else 'mint')
        h.addStretch()
        c = card(l,margin=15)
        r = row(c)
        button(r,'شروع تایمر' if self.focus.clock.mode=='idle' else 'رفتن به تایمر',lambda:self.focus.start(i),'primary',10)
        r.addStretch()
        select(r,STATUS,t['status'],lambda value:self.status(i,value),10)
        if t['status']!=2:
            button(r,'اتمام مبحث' if t['id'] in db.study['managed'] else 'انجام شد',lambda:self.status(i,2),icon=11)
        elif db.done()<len(db.tasks):
            button(r,'درس ناتمام',lambda:self.go(1,db.next_index()),'flat')
        if self.focus.clock.idx==i and self.focus.clock.mode not in ('idle','complete'):
            label(c,'با ثبت انجام این درس، تایمرش هم پایان می‌یابد.','muted',wrap=True)
        if t['id'] in db.study['managed']:
            label(c,'اتمام مبحث فقط تیک آن را می‌زند. پیشرفت کتاب و تکلیف را جدا ثبت کن.','muted',wrap=True)
        self.tracked = label(c,'زمان تایمر این درس   ·   \u200e'+duration(db.seconds(i,manual=False)),'tag',wrap=True)
        r = row(c)
        label(r,'امروز، خارج از تایمر')
        manual = spin(r,1440,t['manual'].get(date.today().isoformat(),0),suffix=' دقیقه')
        r.addStretch()
        self.lesson_total = label(r,'','muted')
        def save_manual(value):
            db.log_manual(i,value)
            self.update_total(i)
        manual.valueChanged.connect(save_manual)
        self.update_total(i)
        self.study_section(l,t)
        c = card(l,margin=15)
        label(c,'یادداشت درس','heading')
        memo(c,t['note'],'چه یاد گرفتی؟ دفعهٔ بعد از کجا شروع می‌کنی؟',lambda x:db.save(i,'note',x))
        if t['root']:
            related = db.resources(i)
            chapter = PurePosixPath(t['path']).parent
            nearby = [f for f in related if PurePosixPath(f).parent==chapter]
            self.files(l,t['root'],nearby or related,'فایل‌های همین فصل' if nearby else 'منابع دوره',
                       more=len(related)>len(nearby) and bool(nearby))
        c = card(l,margin=15)
        r = row(c)
        custom = checkbox(r,'ساعت ویژهٔ این درس',bool(t['time']))
        time = timing(r,t['time'] or db.session(i)['time'])
        time.setEnabled(custom.isChecked())
        label(r,'مدت')
        minutes = spin(r,720,t['duration'],suffix=' دقیقه')
        minutes.setSpecialValueText('طبق مسیر')
        def save_slot():
            db.set_slot(i,gettime(time) if custom.isChecked() else '',minutes.value())
            self.go(1,i,True)
        custom.toggled.connect(time.setEnabled)
        button(r,'ثبت زمان',save_slot)
        label(c,'تغییر این ساعت فقط برای همین درس است. برای تایمر از نوبت بعد اعمال می‌شود.','muted',wrap=True)

    def update_total(self,i):
        clock = self.focus.clock
        pending = sum(clock.pending.values()) if clock.idx==i else 0
        self.lesson_total.setText('مجموع درس   ·   '+hours(self.db.seconds(i)+pending))

    def files(self,l,rid,files,title,more=False):
        if not files:
            return
        c = card(l,margin=15,spacing=7)
        head = row(c)
        label(head,title+'   ·   '+fa(len(files)),'heading',1,True)
        if more:
            button(head,'همهٔ منابع',lambda:self.go(7),'flat')
        r = row(c)
        q = select(r,[file_title(f) for f in files],0,width=13)
        q.setAccessibleName('انتخاب فایل جانبی')
        q.setSizePolicy(QSizePolicy.Expanding,QSizePolicy.Fixed)
        for i,f in enumerate(files):
            q.setItemData(i,f,Qt.ToolTipRole)
        def selected():
            return files[q.currentIndex()]
        open_btn = button(r,'باز کردن',lambda:self.open_file(rid,selected()))
        external = button(r,'بیرونی',lambda:self.open_file(rid,selected(),external=True),'flat')
        button(r,'در پوشه',lambda:self.open_file(rid,selected(),True))
        hint = label(c,'','muted',wrap=True)
        def describe(*args):
            rel = selected()
            q.setToolTip(rel)
            direct = ext(rel) in DIRECT
            open_btn.setVisible(direct)
            external.setVisible(ext(rel)=='pdf')
            trail = [self.db.roots[rid]['label'],*PurePosixPath(rel).parts[:-1]]
            suffix = '' if direct else '    ·    برای استفاده، فایل را در پوشه ببین.'
            hint.setText('پوشهٔ فایل    '+ ' / '.join('\u2068'+name+'\u2069' for name in trail)+suffix)
        q.currentIndexChanged.connect(describe)
        describe()

    def library(self,l):
        c=card(l,margin=15)
        a=row(c)
        label(a,'کتاب، تمرین و امتحان','heading',1,True)
        button(a,'+  مبحث تازه',lambda:self.study_form('topic'))
        button(a,'تقویم درس‌ها',self.calendar_dialog,'flat')
        q=select(c,[t['title'] for t in self.db.tasks],self.db.next_index())
        r=row(c)
        button(r,'منبع یا کار تازه',lambda:self.study_form(lid=self.db.tasks[q.currentIndex()]['id']),'primary')
        button(r,'دیدن منابع مبحث',lambda:self.go(1,q.currentIndex()))
        r.addStretch()
        c = card(l)
        r = row(c)
        emblem(r,'folder',66)
        label(r,'پوشه‌ها و درس‌های دستی','heading',1,True)
        button(r,'افزودن یا ویرایش',lambda:self.create(True),'primary')
        label(c,'برای اتصال فایل‌های تازه، ویرایش را بزن و یک پوشه را دوباره اسکن کن. ترتیب درس‌های قبلی حفظ می‌شود.','muted',wrap=True)
        for rid,root in self.db.roots.items():
            assigned = {t['path'] for t in self.db.tasks if t['root']==rid}
            rest = [f for f in root['files'] if f not in assigned]
            missing = assigned-set(root['files'])
            label(c,root['label']+'   ·   '+fa(f'{len(assigned)} درس و {len(rest)} منبع'),'tag',wrap=True)
            label(c,'\u200e'+root['path'],'muted',wrap=True)
            if missing:
                label(c,fa(f'{len(missing)} درس در آخرین بررسی پیدا نشد. سوابق آن‌ها محفوظ است.'),'dinner',wrap=True)
            self.files(l,rid,rest,root['label']+'   ·   منابع جانبی')
        lesson_tree(card(l),self,hierarchy=False)

    def tree(self,l):
        c = card(l,stretch=1)
        r = row(c)
        label(r,self.db.cfg['name'],'heading',1,True)
        button(r,'فهرست' if self.map_mode else 'نمودار شاخه‌ها',self.map_toggle,'primary',4)
        button(r,'ویرایش مسیر',lambda:self.create(True))
        if self.map_mode:
            self.flow = Flow(self,c)
        else:
            lesson_tree(c,self)

    def map_toggle(self):
        self.map_mode = not self.map_mode
        self.go(4)

    def period(self,l):
        db,j = self.db,self.index
        if set(db.study['managed']).intersection(t['id'] for t in db.tasks):
            tools=row(l)
            label(tools,'اینجا وضعیت مبحث‌ها را می‌بینی. برای صفحه‌های هر روز، تقویم را باز کن.','muted',1,True)
            button(tools,'برنامهٔ روزانه',lambda:self.calendar_dialog(True),'primary')
        month = self.page==3
        factor = 4 if month else 1
        count = (len(db.weeks)+factor-1)//factor
        name = 'ماه آموزشی' if month else 'هفته'
        r = row(l)
        button(r,'قبلی',lambda:self.go(self.page,j-1)).setEnabled(j>0)
        select(r,[name+' '+fa(n+1) for n in range(count)],j,lambda k:self.go(self.page,k))
        button(r,'بعدی',lambda:self.go(self.page,j+1)).setEnabled(j<count-1)
        r.addStretch()
        weeks = range(j*factor,min((j+1)*factor,len(db.weeks)))
        ids = [i for w in weeks for i in db.weeks[w]]
        label(r,jalali(db.dates[ids[0]])+'   تا   '+jalali(db.dates[ids[-1]]),'muted')
        c = card(l)
        r = row(c)
        emblem(r,'cup' if month else 'target',82)
        label(r,fa(f'{db.done(ids)} از {len(ids)} درس انجام شده'),'heading',1,True)
        label(r,percent(db.done(ids),len(ids)),'value')
        bar(c,db.done(ids),len(ids))
        if month:
            for w in weeks:
                part = db.weeks[w]
                a = row(c)
                button(a,'هفتهٔ '+fa(w+1),lambda k=w:self.go(2,k),'flat')
                bar(a,db.done(part),len(part))
                label(a,percent(db.done(part),len(part)),'tag')
        else:
            for d in sorted(set(db.dates[i] for i in ids)):
                label(c,datestr(d),'tag')
                for i in ids:
                    if db.dates[i]==d:
                        self.task_row(c,i)
        c = card(l)
        key = ('m' if month else 'w')+str(j)
        review = db.cfg['reviews'].get(key,dict(goal='',project='',note='',score=-1)).copy()
        def update(field,v):
            review[field] = v
            db.config(reviews={**db.cfg['reviews'],key:review})
        a = row(c)
        label(a,'هدف و ارزیابی '+name,'heading',1)
        label(a,'امتیاز از ۱۰')
        score = spin(a,10,review['score'],-1)
        score.setSpecialValueText('بدون امتیاز')
        score.valueChanged.connect(lambda x:update('score',x))
        for k,hint in [('goal','هدف این بازه'),('project','پروژه یا خروجی قابل تحویل')]:
            line(c,hint,review[k]).textChanged.connect(lambda text,f=k:update(f,text))
        memo(c,review['note'],'کجا پیشرفت کردی؟ کدام بخش نیاز به تمرین بیشتر دارد؟',lambda v:update('note',v))

    def stats(self,l):
        db = self.db
        today = date.today()
        done,n = db.done(),len(db.tasks)
        c = card(l,'hero')
        r = row(c)
        emblem(r,'stats',100)
        a = col(r)
        label(a,'پیشرفت مسیر','mint')
        label(a,fa(f'{done} درس انجام‌شده   ·   {n-done} باقی‌مانده'),'heroTitle',wrap=True)
        if set(db.study['managed']).intersection(t['id'] for t in db.tasks):
            label(a,'تیک مبحث با پیشرفت هر کتاب و تکلیف جداست.','white',wrap=True)
        else:
            label(a,'پایان طبق زمان‌بندی   ·   '+datestr(db.dates[-1]),'white',wrap=True)
        r.addWidget(Ring(done,n))
        self.study_stats(l)
        r = row(l)
        fields = [metric(r,h,'',icon) for h,icon in [('امروز',10),('۷ روز اخیر',1),('۳۰ روز اخیر',3)]]
        c = card(l)
        r = row(c)
        label(r,'زمان مطالعه در هفت روز گذشته','heading',1,True)
        streak = label(r,'','tag')
        bars = []
        for i in reversed(range(7)):
            r = row(c)
            d = today-timedelta(days=i)
            label(r,DAYS[(d.weekday()+2)%7],'muted').setFixedWidth(85)
            bars.append((d,bar(r,0,1),label(r,'','tag')))
        total = label(c,'','heading')
        def refresh():
            logs = db.activity()
            clock_obj = self.focus.clock
            logs.update(clock_obj.pending)
            for f,k in zip(fields,[1,7,30]):
                f.setText(hours(sum(logs[today-timedelta(days=i)] for i in range(k))))
            best = max(1,*(logs[d] for d,b,v in bars))
            for d,b,v in bars:
                b.setMaximum(best)
                b.setValue(logs[d])
                v.setText('\u200e'+duration(logs[d]))
            run = 0
            end = today if logs[today] else today-timedelta(days=1)
            while logs[end-timedelta(days=run)]>0:
                run += 1
            streak.setText(fa(f'{run} روز متوالی'))
            total.setText('کل زمان ثبت‌شده   ·   \u200e'+duration(sum(logs.values())))
        self.refresh_stats = refresh
        refresh()
        c = card(l)
        label(c,'پیشرفت بر اساس منبع','heading')
        parts = {}
        for i,t in enumerate(db.tasks):
            parts.setdefault(t['root'],[]).append(i)
        for ids in parts.values():
            r = row(c)
            label(r,db.branches(ids[0])[0],'text',1,True)
            label(r,percent(db.done(ids),len(ids)),'tag')
            bar(c,db.done(ids),len(ids))

    def settings(self,l):
        db = self.db
        r=row(l)
        label(r,'مسیر انتخابی   ·   '+db.cfg['name'],'heading',1,True)
        button(r,'تغییر نام',self.change_name,'flat')
        button(r,'حذف‌شده‌ها',self.show_removed)
        self.identity_field(l)
        c=card(l,margin=14)
        r=row(c)
        label(r,'وقت روزانهٔ همهٔ درس‌ها','heading',1,True)
        label(r,fa(str(db.study['budget'])+' دقیقه') if db.study['budget'] else 'بدون سقف','tag')
        button(r,'تغییر زمان',self.set_budget)
        c = card(l)
        r = row(c)
        preview=Illustration(db.badge(db.next_index()),62)
        r.addWidget(preview)
        label(r,'برنامهٔ مسیر','heading',1)
        button(r,'زمان‌بندی',lambda:self.create(True,2),'primary')
        label(c,'، '.join(DAYS[d] for d in db.cfg['days'])+'   ·   '+
              fa(f"{db.cfg['pace']} درس در روز   ·   هر درس {db.cfg['duration']} دقیقه"),'muted',wrap=True)
        r = row(c)
        label(r,'نشان درس')
        q = badges(r,db.cfg['badge'])
        q.setAccessibleName('نشان درس')
        def change_badge(index):
            db.config(badge=q.itemData(index))
            preview.set_scene(db.badge(db.next_index()))
        q.activated.connect(change_badge)
        r.addStretch()
        button(r,'تغییر پوسته',self.appearance)
        motion = checkbox(r,'حرکت نرم',self.motion_enabled)
        def animate(on):
            self.motion_enabled = on
            self.pref.setValue('motion',on)
        motion.toggled.connect(animate)
        settings_block(l,db)
        c = card(l)
        label(c,'حفظ اطلاعات','heading')
        label(c,'ذخیرهٔ خودکار روی این رایانه فعال است. پشتیبان شامل نشانی فایل‌ها و یادداشت‌هاست. فیلم‌ها و منابع را جدا نگه دار.','muted',wrap=True)
        r = row(c)
        button(r,'پشتیبان محلی',self.backup,'primary')
        button(r,'خروجی JSON',self.export)
        button(r,'بازیابی / ورود',self.restore)
        button(r,'پوشهٔ داده',lambda:QDesktopServices.openUrl(QUrl.fromLocalFile(str(db.folder))))
        label(c,'\u200e'+str(db.path),'muted',wrap=True)
        label(c,'My Academy   ·   نسخهٔ ۲٫۰٫۵   ·   FARZIFY','tag')

        label(c,'کد و مستندات تحت MIT © ۲۰۲۶ FARZIFY  ·  تصاویر با مجوز جداگانه', 'muted', wrap=True)
        label(c,'Qt، PySide6 و Shiboken6 با LGPLv3 و تقویم jalali_core با LGPLv2.1 یا بالاتر. متن مجوزها و راهنمای جایگزینی در پوشهٔ برنامه است.', 'muted', wrap=True)
        base = Path(sys.executable if getattr(sys, 'frozen', False) else __file__).resolve().parent
        notices = QUrl.fromLocalFile(str(base / 'licenses'))
        button(c,'مشاهدهٔ پوشهٔ مجوزها',lambda:QDesktopServices.openUrl(notices))

    def backup(self):
        if self.unlocked():
            dest = self.db.backup()
            tell(self,'پشتیبان همهٔ مسیرها ذخیره شد.\n'+str(dest))

    def export(self):
        if not self.unlocked():
            return
        path,_ = QFileDialog.getSaveFileName(self,'خروجی همهٔ مسیرها','academy-backup.json','JSON (*.json)')
        if path:
            self.db.export(path)
            tell(self,'خروجی ذخیره شد.')

    def restore(self):
        if not self.unlocked():
            return
        path,_ = QFileDialog.getOpenFileName(self,'بازیابی نسخهٔ عمومی',str(self.db.backups),'JSON (*.json)')
        if not path:
            return
        try:
            data = read_backup(path)
            if not data['plans']:
                return tell(self,'در این پشتیبان هیچ مسیری نیست.')
            if tell(self,fa(f"{len(data['plans'])} مسیر بازیابی می‌شود. همهٔ مسیرهای فعلی پس از پشتیبان‌گیری جایگزین می‌شوند. فقط پشتیبان خودت را وارد کن. ادامه می‌دهی؟"),confirm=True):
                self.db.restore(data,confirmed=True)
                self.pending_undo=None
                self.show_course=False
                self.build()
        except (OSError,ValueError) as e:
            tell(self,e)

    def closeEvent(self,e):
        if self.focus.clock.mode not in ('idle','complete') and not tell(self,'تایمر پایان یابد و برنامه بسته شود؟',confirm=True):
            e.ignore()
            return
        self.focus.shutdown()
        self.pref.sync()
        e.accept()
