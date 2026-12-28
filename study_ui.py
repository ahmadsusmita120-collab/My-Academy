"""Shared agenda and lesson actions for both existing courses and subject-based learning."""
from datetime import date
from motion import Sheet
from PySide6.QtCore import Qt, QUrl, QEvent
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import QApplication,QTreeWidget,QTreeWidgetItem,QHeaderView,QWidget,QBoxLayout
from academy import fa, jalali, datestr
from catalog import ext
from design import box,row,card,label,button,emblem,bar
from reader import open_pdf,local_file
from setup_ui import tell
from guide_content import STARTS
from study import KINDS,PAGED,RATINGS,forecast,length,rating,set_progress,span
from study_forms import (Form,StudyEditor,ProgressDialog,GradeDialog,pretty,
                         find_item,save_item,budget_field)


class ChoiceHeader(QWidget):
    """Keep the original actions reachable at small window heights."""
    def __init__(self,layout,icon,title,body,host):
        super().__init__()
        self.heading=box(self,horizontal=True,spacing=6)
        self.art=emblem(self.heading,icon,58)
        self.caption=label(self.heading,title,'heading',1,True)
        layout.addWidget(self)
        self.detail=label(layout,body,'muted',wrap=True)
        self.panel=layout
        self.mode=None
        if host is not None:
            self.arrange(host.height())
            host.installEventFilter(self)

    def eventFilter(self,obj,event):
        if event.type()==QEvent.Resize:
            self.arrange(event.size().height())
        return False

    def arrange(self,height):
        compact=height<648
        spacious=height>=745
        size=50 if compact else 132 if spacious else 100
        if size==self.mode:
            return
        self.mode=size
        margin=10 if compact else 18 if spacious else 14
        self.panel.setContentsMargins(margin,margin,margin,margin)
        self.panel.setSpacing(4 if compact else 10 if spacious else 6)
        self.heading.setDirection(QBoxLayout.LeftToRight if compact else QBoxLayout.TopToBottom)
        self.art.setFixedSize(size,size)
        align=Qt.AlignRight|Qt.AlignAbsolute|Qt.AlignVCenter if compact else Qt.AlignCenter
        self.caption.setAlignment(align)
        self.detail.setAlignment(align)


def start_choices(layout,choose,host=None,example=None):
    tiles=row(layout,10)
    for mode,icon,title,body,action,topic in STARTS:
        if host is None and mode=='course':
            action='شروع دوره'
        c=card(tiles,stretch=1,margin=14,spacing=7)
        c.parentWidget().setProperty('entryKind',mode)
        ChoiceHeader(c,icon,title,body,host)
        c.addStretch()
        button(c,action,lambda m=mode:choose(m),'primary').setAccessibleName(title)
        if example:
            button(c,'مثال تصویری',lambda k=topic:example(k),'flat').setAccessibleName('مثال '+title)


class CalendarDialog(Sheet):
    """All deadlines, plus a bounded daily preview based on actual checkpoints."""
    def __init__(self,parent):
        super().__init__(parent)
        from help_ui import show_guide,bind_help
        self.setWindowTitle('تقویم درس‌ها')
        self.db=parent.db
        self.pick=None
        self.setMinimumSize(720,460)
        size=parent.screen().availableGeometry()
        self.resize(min(965,size.width()-50),min(740,size.height()-75))
        l=box(self,margin=17)
        r=row(l)
        emblem(r,'calendar',46)
        label(r,'تقویم درس‌ها','title',1)
        self.deadlines=button(r,'امتحان و مهلت‌ها',lambda:self.show_table(False),'tab')
        self.daily=button(r,'برنامهٔ روزانه',lambda:self.show_table(True),'tab')
        for b in (self.deadlines,self.daily):
            b.setCheckable(True)
        help_action=lambda:show_guide(self,'agenda')
        self.help_key=bind_help(self,help_action)
        button(r,'راهنما',help_action,'flat')
        self.hint=label(l,'','muted',wrap=True)
        self.tree=QTreeWidget()
        self.tree.setAccessibleName('فهرست تاریخ‌ها و فعالیت‌ها')
        self.tree.setColumnCount(4)
        self.tree.setRootIsDecorated(False)
        self.tree.setUniformRowHeights(True)
        self.tree.setHorizontalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        self.tree.setTextElideMode(Qt.ElideLeft)
        self.tree.header().setStretchLastSection(False)
        self.tree.setColumnWidth(0,125)
        self.tree.setColumnWidth(1,151)
        self.tree.setColumnWidth(3,120)
        self.tree.header().setSectionResizeMode(2,QHeaderView.Stretch)
        self.tree.itemActivated.connect(lambda *_:self.open_selected())
        l.addWidget(self.tree,1)
        r=row(l)
        self.prev=button(r,'هفتهٔ قبل',lambda:self.move(-7),'flat')
        self.next=button(r,'هفتهٔ بعد',lambda:self.move(7),'flat')
        self.open_btn=button(r,'باز کردن مبحث',self.open_selected,'primary')
        r.addStretch()
        button(r,'بستن',self.reject)
        self.tree.currentItemChanged.connect(self.update_button)
        self.offset=0
        self.show_table(False)

    def update_button(self,*args):
        item=self.tree.currentItem()
        self.open_btn.setEnabled(bool(item and item.data(0,Qt.UserRole)))

    def put(self,day,course,title,detail,route):
        values=[jalali(day),course,title,detail]
        item=QTreeWidgetItem(values)
        for i,v in enumerate(values):
            item.setToolTip(i,datestr(day) if i==0 else v)
        item.setData(0,Qt.UserRole,route)
        self.tree.addTopLevelItem(item)

    def open_selected(self):
        item=self.tree.currentItem()
        if item and item.data(0,Qt.UserRole):
            self.pick=item.data(0,Qt.UserRole)
            self.accept()

    def move(self,step):
        self.offset=max(0,self.offset+step)
        self.show_table(True)

    def show_table(self,daily):
        today=date.today()
        self.deadlines.setChecked(not daily)
        self.daily.setChecked(daily)
        self.prev.setVisible(daily)
        self.next.setVisible(daily)
        self.prev.setEnabled(self.offset>0)
        self.next.setEnabled(self.offset<357)
        self.tree.clear()
        self.tree.setHeaderLabels(['تاریخ','درس','کار یا مبحث','زمان' if daily else 'وضعیت'])
        data=self.db.snapshot()
        if daily:
            self.hint.setText('پیش‌بینی هفتگی بر اساس انجام پیشنهادهاست. با ثبت مطالعه یا تغییر زمان، روزهای بعد دوباره تنظیم می‌شوند.')
            for a in forecast(data,today,self.offset+7)[self.offset:]:
                if not a.work and not a.events:
                    self.put(a.day,'','روز آزاد' if not a.deferred else 'ظرفیت امروز کافی نیست','',None)
                for due,pid,name,x in a.events:
                    self.put(a.day,name,KINDS[x['kind']]+'   ·   '+x['title'],
                             'عقب‌افتاده' if due<a.day else 'موعد', (pid,x['lesson']))
                for w in a.work:
                    self.put(a.day,w.name,w.title+('   ·   '+w.detail if w.detail else ''),
                             fa(f'{w.minutes} دقیقه'),(w.pid,w.lid))
                if a.deferred:
                    self.put(a.day,'زمان ناکافی','بیرون از سقف روزانه',fa(f'{a.deferred} دقیقه'),None)
        else:
            owners={t['id']:(r['config']['id'],r['config']['name']) for r in data['plans'] for t in r['lessons']}
            entries=[x for x in data['study']['items'] if x['due']]
            entries.sort(key=lambda x:(x['value']==length(x),x['due']))
            self.hint.setText('همهٔ مسیرها   ·   '+fa(len(entries))+' موعد   ·   برای ویرایش یا ثبت انجام، مبحث را باز کن.' if entries else
                              'در صفحهٔ درس «منبع یا کار تازه» را بزن و تاریخ امتحان یا تکلیف را ثبت کن.')
            for item in entries:
                pid,name=owners[item['lesson']]
                day=date.fromisoformat(item['due'])
                diff=(day-today).days
                state='انجام شد' if item['value']==length(item) else ('گذشته' if diff<0 else 'امروز' if not diff else fa(f'{diff} روز دیگر'))
                self.put(day,name,KINDS[item['kind']]+'   ·   '+item['title'],state,(pid,item['lesson']))
        if self.tree.topLevelItemCount():
            self.tree.setCurrentItem(self.tree.topLevelItem(0))
        self.update_button()


class StudyActions:
    def choose_path(self):
        if not self.unlocked():
            return
        d=Sheet(self)
        d.setWindowTitle('مسیر تازه')
        d.resize(min(860,self.width()-40),365)
        outer=box(d,margin=17)
        label(outer,'از کجا شروع می‌کنی؟','title')
        def choose(mode):
            d.mode=mode
            d.accept()
        start_choices(outer,choose)
        button(outer,'بازگشت',d.reject,'flat')
        if d.exec():
            self.start_path(d.mode)
        d.deleteLater()

    def start_path(self,mode):
        if mode=='course':
            self.create()
        else:
            self.study_form(mode,kind='task' if mode=='school' else 'book')

    def study_form(self,mode='attach',lid='',item=None,kind='book'):
        if mode!='attach' and not self.unlocked():
            return
        d=StudyEditor(self,mode,lid,item,kind)
        if d.exec():
            if mode!='attach':
                self.map_mode=False
                self.show_course=len(self.db.plans)>1
                self.build()
                if mode=='topic':
                    self.goto_topic(self.db.pid,d.new_lid)
            else:
                self.go(self.page,self.index,True)
        d.deleteLater()

    def goto_topic(self,pid,lid):
        if pid!=self.db.pid:
            if not self.unlocked():
                return
            self.db.switch(pid)
            self.show_course=True
            self.map_mode=False
            self.build()
        i=next((i for i,t in enumerate(self.db.tasks) if t['id']==lid),None)
        if i is not None:
            self.go(1,i)

    def calendar_dialog(self,daily=False):
        d=CalendarDialog(self)
        if daily:
            d.show_table(True)
        if d.exec() and d.pick:
            self.goto_topic(*d.pick)
        d.deleteLater()

    def set_budget(self):
        d=Form(self,'وقت روزانه','clock','agenda',600,330)
        c=card(d.body)
        label(c,'برای مجموع همهٔ درس‌ها روزی چقدر وقت داری؟','heading',wrap=True)
        r=row(c)
        budget=budget_field(r,self.db.study['budget'])
        for n in (30,60,90,120,0):
            button(r,fa(n) if n else 'بدون سقف',lambda v=n:budget.setValue(v),'flat')
        label(c,'برنامه با توجه به مهلت، خودسنجی، روزهای مطالعه و وقت باقی‌مانده تنظیم می‌شود.','muted',wrap=True)
        d.actions('ذخیره',d.accept)
        if d.exec():
            self.db.update_study(budget=budget.value())
            self.show_course=False
            self.go(self.page,self.index)
        d.deleteLater()

    def grade(self,lid,name):
        d=GradeDialog(self,lid,name)
        if d.exec():
            self.go(self.page,self.index,True)
        d.deleteLater()

    def checkpoint(self,x,target=None):
        d=ProgressDialog(self,x,target)
        if d.exec():
            self.last_checkpoint=x['id']
            self.go(self.page,self.index,True)
        d.deleteLater()

    def mark_exam(self,x):
        new=0 if x['value'] else 1
        save_item(self.db,set_progress(x,new))
        self.go(self.page,self.index,True)

    def toggle_extra(self,x):
        save_item(self.db,{**x,'enabled':not x['enabled']})
        self.go(self.page,self.index,True)

    def detach(self,x):
        if self.unlocked() and tell(self,'فقط «'+x['title']+'» و پیشرفت همین مورد حذف شود؟\nمبحث و فایل اصلی می‌مانند. از «حذف‌شده‌ها» می‌توانی برگردانی.',confirm='حذف این مورد'):
            self.commit_removal(self.db.pid,x['lesson'],x['id'])

    def read_resource(self,x):
        if x['kind']=='link':
            QApplication.clipboard().setText(x['source'])
            tell(self,'نشانی کپی شد. برای دیدن آموزش، خودت آن را در مرورگر باز کن.')
            return
        try:
            path=local_file(x['source'])
            if ext(path)=='pdf':
                def checkpoint(page):
                    current=find_item(self.db,x['id'])
                    if not current['first']<=page<=current['last']:
                        tell(self,'این صفحه خارج از محدودهٔ مطالعه است.')
                        return False
                    v=page-current['first']+1
                    if v<current['value'] and not tell(self,'نشانگر مطالعه به عقب برگردد؟',confirm=True):
                        return False
                    save_item(self.db,set_progress(current,v))
                    self.last_checkpoint=x['id']
                    return True
                open_pdf(self,self.db,path,x['id'],min(x['last'],x['first']+x['value']),
                         checkpoint if x['kind']=='pdf' else None)
                self.go(self.page,self.index,True)
            elif not QDesktopServices.openUrl(QUrl.fromLocalFile(str(path))):
                tell(self,'برنامهٔ پیش‌فرضی برای این فایل پیدا نشد.')
        except (OSError,ValueError):
            tell(self,'فایل پیدا نشد. در ویرایش، نشانی فایل را اصلاح کن. پیشرفتت محفوظ است.')

    def scroll_to_study(self):
        pos=self.study_anchor.mapTo(self.scroll.widget(),self.study_anchor.rect().topLeft())
        self.scroll.verticalScrollBar().setValue(max(0,pos.y()-12))
        self.study_anchor.setFocus()

    def study_section(self,l,t):
        lid=t['id']
        s=self.db.study
        grade=s['grades'].get(lid,rating())
        items=[x for x in s['items'] if x['lesson']==lid]
        c=card(l,margin=14,spacing=8)
        r=row(c)
        label(r,'مطالعه و تمرین','heading',1,True)
        self.study_anchor=button(r,'+  منبع یا کار تازه',lambda:self.study_form(lid=lid),'primary')
        button(r,'خودسنجی',lambda:self.grade(lid,t['title']))
        if grade['level'] or grade['question']:
            label(c,RATINGS[grade['level']]+('   ·   مرور از '+pretty(grade['next']) if grade['next'] else ''),'tag',wrap=True)
            if grade['question']:
                label(c,grade['question'],'muted',wrap=True)
        if not items:
            label(c,'کتاب، جزوه، فیلم، تمرین، امتحان یا لینک را به همین مبحث وصل کن.','muted',wrap=True)
        else:
            for x in items:
                k=x['kind']
                done=x['value']==length(x)
                h=row(c,6)
                emblem(h,'calendar' if k=='exam' else 'video' if k in ('video','link') else 'books' if k in PAGED else 'target',35)
                label(h,x['title'],'heading',1,True)
                if x['source']:
                    button(h,'کپی لینک' if k=='link' else 'باز کردن',lambda a=x:self.read_resource(a),'flat')
                button(h,'ویرایش',lambda a=x:self.study_form(lid=lid,item=a),'flat')
                remove=button(h,'حذف مورد',lambda a=x:self.detach(a),'removeAction')
                remove.setAccessibleName('حذف فقط '+x['title'])
                if x['source']:
                    label(c,'\u200e'+x['source'],'muted',wrap=True)
                info=[KINDS[k]]
                if k in PAGED:
                    info.append(span(x['first'],x['last']))
                    if not done:
                        info.append('ادامه از '+fa(x['first']+x['value']))
                elif k!='exam':
                    info.append(fa(f"{x['value']} از {length(x)} دقیقه"))
                if x['due']:
                    info.append(pretty(x['due']))
                if done:
                    info.append('انجام شد')
                r=row(c)
                label(r,'   ·   '.join(info),'tag',1,True)
                if k in ('video','link'):
                    button(r,'توقف برنامه‌ریزی' if x['enabled'] else 'افزودن به برنامه',lambda a=x:self.toggle_extra(a),'flat')
                if k=='exam':
                    button(r,'بازگرداندن' if done else 'امتحان دادم',lambda a=x:self.mark_exam(a))
                else:
                    button(r,'ثبت صفحه' if k in PAGED else 'ثبت پیشرفت',lambda a=x:self.checkpoint(a))
                    if not done and k not in PAGED:
                        button(r,'تمام شد',lambda a=x:self.finish_item(a),'flat')
                if k!='exam':
                    bar(c,x['value'],length(x))
        r=row(c)
        button(r,'+  مبحث تازه',lambda:self.study_form('topic'),'flat')
        button(r,'تقویم و مهلت‌ها',self.calendar_dialog,'flat')
        r.addStretch()

    def finish_item(self,x):
        save_item(self.db,set_progress(x,length(x)))
        self.go(self.page,self.index,True)

    def toggle_scope(self):
        self.show_course=not self.show_course
        self.go(0)

    def shared_view(self):
        s=self.db.study
        if self.show_course:
            return bool(set(s['managed']).intersection(t['id'] for t in self.db.tasks))
        return not self.show_course and bool(len(self.db.plans)>1 or s['items'] or s['grades'] or s['budget'] or s['managed'])

    def all_today(self,l):
        db=self.db
        s=db.study
        if not self.shared_view():
            r=row(l)
            if self.show_course:
                button(r,'همهٔ درس‌ها',self.toggle_scope,'primary')
            button(r,'تقویم و مهلت‌ها',self.calendar_dialog,'flat',1)
            button(r,'وقت روزانه',self.set_budget,'flat',10)
            r.addStretch()
            return False
        today=date.today()
        data=db.snapshot()
        now,tomorrow=forecast(data,today,2)
        # Filter after the common time budget is distributed. Switching a path
        # must never allocate those minutes a second time.
        selected={t['id'] for t in db.tasks}
        scoped=self.show_course
        if scoped:
            for day in (now,tomorrow):
                day.work=[w for w in day.work if w.pid==db.pid]
        visible=[x for x in s['items'] if not scoped or x['lesson'] in selected]
        self.live_day=today
        self.elapsed_before=sum(t['manual'].get(today.isoformat(),0)*60+t['logged'].get(today.isoformat(),0)
                                for record in data['plans'] for t in record['lessons'])
        timer=self.focus.clock
        if timer.idx is not None:
            self.elapsed_before-=db.tasks[timer.idx]['logged'].get(today.isoformat(),0)
        c=card(l,'hero',margin=17,spacing=8)
        r=row(c)
        scene=db.badge(db.next_index()) if scoped or len(db.plans)==1 else 'school'
        emblem(r,scene,94)
        head=box(spacing=4)
        r.addLayout(head,1)
        label(head,'برنامهٔ امروز   /   '+(db.cfg['name'] if scoped else 'همهٔ درس‌ها'),'mint',wrap=True)
        headline=fa(f'{len(now.work)} فعالیت   ·   {now.minutes} دقیقهٔ پیشنهادی')
        if not now.work:
            headline='وقت امروز پُر شده' if now.deferred and not scoped else 'فعلاً کاری برای امروز نمانده'
        label(head,headline,'heroTitle',wrap=True)
        budget=fa(f"سقف روزانه {s['budget']} دقیقه") if s['budget'] else 'بدون سقف انتخابی'
        label(head,budget+fa(f'   ·   {now.used} دقیقه صرف همهٔ درس‌ها شده'),'white',wrap=True)
        timebox=box(spacing=4)
        r.addLayout(timebox)
        label(timebox,'زمان ثبت‌شدهٔ کل','white')
        self.home_time=label(timebox,'','mint')
        self.update_home_time()
        r=row(c)
        button(r,'تقویم و مهلت‌ها',self.calendar_dialog,'mint')
        button(r,'وقت روزانه',self.set_budget)
        if scoped or len(db.plans)>1 or not selected.intersection(s['managed']):
            button(r,'همهٔ درس‌ها' if scoped else 'مسیر جاری',self.toggle_scope)
        button(r,'روزهای بعد',lambda:self.calendar_dialog(True))
        r.addStretch()
        if now.deferred or now.shortfall:
            warning=card(l,margin=12,spacing=4)
            if now.deferred:
                label(warning,fa(f'{now.deferred} دقیقه در برنامهٔ امروز جا نشد. کارهای ناتمام دوباره تقسیم می‌شوند.'),'dinner',wrap=True)
            if now.shortfall:
                label(warning,fa(f'{now.shortfall} دقیقه از کارهای نزدیک به موعد در خطر عقب‌افتادگی است. مهلت یا وقت روزانه را بررسی کن.'),'dinner',wrap=True)
        dated=sorted((x for x in visible if x['due'] and x['enabled'] and x['value']<length(x)),key=lambda x:x['due'])
        if dated:
            first=dated[0]
            r=row(l)
            date_text='نزدیک‌ترین موعد' if first['due']>=today.isoformat() else 'موعد گذشته'
            label(r,date_text+'   ·   '+first['title']+'   ·   '+pretty(first['due']),'dinner',1,True)
            button(r,'همهٔ موعدها',self.calendar_dialog,'flat')
        recent=next((x for x in visible if x['id']==getattr(self,'last_checkpoint',None)
                     and x['stamp']==today.isoformat()),None)
        if not recent:
            recent=next((x for x in reversed(visible) if x['kind'] in PAGED and x['value']
                         and x['stamp']==today.isoformat()),None)
        if recent:
            r=row(card(l,margin=12),6)
            text=('تا صفحهٔ '+fa(recent['first']+recent['value']-1) if recent['kind'] in PAGED
                  else fa(recent['value'])+' دقیقه') if recent['value'] else 'شروع نشده'
            label(r,recent['title']+'   ·   ثبت شد   ·   '+text,'tag',1,True)
            button(r,'اصلاح ثبت',lambda:self.checkpoint(recent),'flat')
        if not now.work and not recent:
            c=card(l,margin=16)
            label(c,'اگر خارج از برنامه مطالعه کردی، پیشرفتت را در صفحهٔ درس وارد کن.','muted',wrap=True)
            button(c,'دیدن درس و اصلاح پیشرفت',lambda:self.go(1),'flat')
        index={x['id']:x for x in s['items']}
        topics={t['id']:t['title'] for r in data['plans'] for t in r['lessons']}
        for w in now.work:
            c=card(l,margin=13,spacing=6)
            r=row(c)
            emblem(r,'books' if w.kind in PAGED else 'idea' if w.kind=='review' else 'video'
                   if w.kind in ('video','link') else 'target',48)
            col=box(spacing=3)
            r.addLayout(col,1)
            trail=w.name
            if w.kind not in ('lesson','review'):
                trail+='   /   '+topics[w.lid]
            label(col,trail,'tag',wrap=True)
            label(col,w.title,'heading',wrap=True)
            label(r,fa(f'{w.minutes} دقیقه'),'tag')
            if w.detail:
                label(c,w.detail,'text',wrap=True)
            r=row(c,7)
            button(r,'دیدن درس',lambda job=w:self.goto_topic(job.pid,job.lid),'primary')
            if w.item_id:
                item=index[w.item_id]
                if item['source']:
                    button(r,'کپی لینک' if w.kind=='link' else 'باز کردن',lambda x=item:self.read_resource(x))
                button(r,'تا کجا خواندی؟' if w.kind in PAGED else 'ثبت پیشرفت',
                       lambda x=item,v=w.target:self.checkpoint(x,v))
            if w.kind in ('review','lesson') or w.kind in PAGED:
                button(r,'خودسنجی',lambda job=w:self.grade(job.lid,topics[job.lid]),'flat')
            r.addStretch()
        c=card(l,margin=14,spacing=7)
        r=row(c)
        label(r,'فردا در صورت انجام برنامهٔ امروز' if now.work else 'پیشنهاد فردا','heading',1,True)
        button(r,'تقویم هفته',lambda:self.calendar_dialog(True),'flat')
        for w in tomorrow.work[:4]:
            label(c,'   ·   '.join(filter(None,[w.name,w.title,w.detail,fa(f'{w.minutes} دقیقه')])),'muted',wrap=True)
        if not tomorrow.work:
            label(c,'فعلاً فعالیتی برای فردا برنامه‌ریزی نشده.','muted',wrap=True)
        return True

    def study_stats(self,l):
        db=self.db
        ids={t['id'] for t in db.tasks}
        items=[x for x in db.study['items'] if x['lesson'] in ids]
        grades=[g for k,g in db.study['grades'].items() if k in ids]
        if not (items or grades):
            return
        c=card(l,margin=14)
        label(c,'مطالعه و خودسنجی','heading')
        books=[x for x in items if x['kind'] in PAGED]
        if books:
            n=sum(length(x) for x in books)
            read=sum(x['value'] for x in books)
            label(c,fa(f'{read} از {n} صفحه خوانده شده'),'tag')
            bar(c,read,n)
        label(c,'   ·   '.join(f"{RATINGS[k]} {fa(sum(g['level']==k for g in grades))}" for k in (3,2,1)),'muted',wrap=True)
        for t in db.tasks:
            grade=db.study['grades'].get(t['id'])
            if grade and grade['next']:
                r=row(c)
                label(r,t['title']+'   ·   '+pretty(grade['next']),'text',1,True)
                button(r,'مرور',lambda lid=t['id']:self.goto_topic(db.pid,lid),'flat')
