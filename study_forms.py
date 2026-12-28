"""Small RTL forms for subjects, attachments, self-assessments and checkpoints."""
from datetime import date,timedelta
from pathlib import Path
from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QFileDialog,QScrollArea,QComboBox,QPushButton,QWidget)
from academy import DAYS, fa, jalali, lesson, new_plan
from design import box, row, card, label, button, emblem
from help_ui import show_guide, bind_help
from guide_content import KIND_HELP
from motion import Sheet,Surface
from reader import page_count, pdf, local_file
from setup_ui import line, spin, tell, parse_date
from study import (KINDS, PAGED, RATINGS, new_item, length, check_source, rating,
                   set_progress, study_days, suggestion, span)


def picker(lay, pairs, selected):
    combo=QComboBox()
    for code,title in pairs.items():
        combo.addItem(title,code)
    combo.setCurrentIndex(combo.findData(selected))
    lay.addWidget(combo)
    return combo


def budget_field(lay,value):
    q=spin(lay,1440,value,suffix=' دقیقه')
    q.setSpecialValueText('بدون سقف')
    q.setAccessibleName('سقف زمان مجموع همهٔ درس‌ها در روز')
    return q


def pretty(iso):
    return jalali(date.fromisoformat(iso)) if iso else ''


def save_item(db,item):
    values=[item if x['id']==item['id'] else x for x in db.study['items']]
    if not any(x['id']==item['id'] for x in values):
        values.append(item)
    db.update_study(items=values)


def find_item(db,key):
    return next(x for x in db.study['items'] if x['id']==key)


class Form(Sheet):
    def __init__(self,parent,title,icon='books',help_key='study',width=740,height=730):
        super().__init__(parent)
        self.setWindowTitle(title)
        self.db=parent.db
        area=parent.screen().availableGeometry()
        self.resize(min(area.width()-50,width),min(area.height()-70,height))
        self.setMinimumSize(min(600,width),min(420,height))
        outer=box(self,margin=15,spacing=9)
        head=row(outer)
        emblem(head,icon,48)
        label(head,title,'title',1,True)
        self.help_topic=help_key
        help_action=lambda:show_guide(self,self.help_topic)
        self.help_key=bind_help(self,help_action)
        button(head,'راهنما',help_action,'flat',12)
        self.scroll=QScrollArea()
        self.scroll.setWidgetResizable(True)
        page=Surface()
        self.scroll.setWidget(page)
        outer.addWidget(self.scroll,1)
        self.body=box(page,margin=5,spacing=10)
        self.footer=row(outer)

    def actions(self,title,save):
        self.body.addStretch()
        self.submit=button(self.footer,title,save,'primary')
        self.footer.addStretch()
        button(self.footer,'انصراف',self.reject,'flat')
        for widget in self.findChildren(QPushButton):
            widget.setAutoDefault(False)


class StudyEditor(Form):
    """Create path + first topic + resource atomically, or add content to an existing path."""
    def __init__(self,parent,mode='attach',lid='',item=None,kind='book'):
        creating=mode in ('book','school')
        adding=mode=='topic'
        title=({'book':'کتاب و جزوه','school':'مدرسه و دانشگاه','topic':'مبحث تازه'}
               .get(mode,'ویرایش منبع یا کار' if item else 'منبع یا کار تازه'))
        super().__init__(parent,title,'campus' if mode=='school' else 'books')
        self.mode,self.initial,self.lid=mode,item,lid
        self.fresh=creating or adding
        self.creating=creating
        self.new_lid=''
        initial=item or new_item(lid,kind,'',last=20,minutes=2 if kind in PAGED else 20)
        self.prev_kind=initial['kind']
        c=card(self.body,margin=13,spacing=7)
        if creating:
            r=row(c)
            label(r,'نام درس (لازم)','heading')
            self.name=line(r,'مثلاً ریاضی هفتم یا آمار دانشگاه',length=100)
            self.name.setAccessibleName('نام درس، لازم')
        if self.fresh:
            r=row(c)
            label(r,'مبحث (اختیاری)','heading')
            self.topic=line(r,'مثلاً کسرها، فصل اول یا نام کتاب',length=180)
        else:
            t=next(t for t in self.db.tasks if t['id']==lid)
            label(c,self.db.cfg['name']+'   /   '+t['title'],'tag',wrap=True)
        r=row(c)
        label(r,'نوع','heading')
        self.kind=picker(r,KINDS,initial['kind'])
        self.kind.setAccessibleName('نوع منبع یا کار')
        self.kind.setEnabled(item is None)
        self.name_item=line(r,'عنوان منبع یا کار (اختیاری)',initial['title'],250)

        self.files=QWidget()
        c.addWidget(self.files)
        col=box(self.files,spacing=5)
        r=row(col)
        self.source=line(r,'نشانی فایل محلی',initial['source'],32767)
        self.source.setLayoutDirection(Qt.LeftToRight)
        self.pick=button(r,'انتخاب فایل',self.browse)
        self.hint=label(col,'','muted',wrap=True)
        self.pages=QWidget()
        c.addWidget(self.pages)
        r=box(self.pages,horizontal=True)
        label(r,'از صفحه')
        self.first=spin(r,1000000,initial['first'],1)
        label(r,'تا صفحه')
        self.last=spin(r,1000000,initial['last'],1)
        self.first.setAccessibleName('صفحهٔ شروع')
        self.last.setAccessibleName('صفحهٔ پایان')
        self.first.setEnabled(not item or not item['value'])
        r=row(c)
        self.estimate=label(r,'','text',1,True)
        self.minutes=spin(r,1440,initial['minutes'],1,' دقیقه')
        r=row(c)
        self.date_label=label(r,'مهلت')
        self.due=line(r,'شمسی یا میلادی',pretty(initial['due']),10)
        self.due.setLayoutDirection(Qt.LeftToRight)
        self.due.setMaximumWidth(148)
        self.due.setMinimumWidth(118)
        self.due.setToolTip('نمونه   '+jalali(date.today())+'   یا   '+date.today().isoformat())
        for n,title in [(0,'امروز'),(1,'فردا'),(7,'یک هفته بعد')]:
            button(r,title,lambda delta=n:self.due.setText(jalali(date.today()+timedelta(days=delta))),'flat')
        r.addStretch()
        if creating:
            c=card(self.body,margin=13,spacing=8)
            r=row(c)
            label(r,'شروع')
            self.start=line(r,'شمسی یا میلادی',jalali(date.today()),10)
            self.start.setLayoutDirection(Qt.LeftToRight)
            self.start.setMaximumWidth(145)
            label(r,'زمان هر نوبت')
            self.duration=spin(r,720,30,1,' دقیقه')
            r=row(c,4)
            self.days=[]
            for name in DAYS:
                b=button(r,name,None,'weekday')
                b.setCheckable(True)
                b.setChecked(True)
                self.days.append(b)
                b.toggled.connect(self.preview)
            r=row(c)
            label(r,'وقت روزانه برای مجموع همهٔ درس‌ها','tag',1,True)
            self.budget=budget_field(r,self.db.study['budget'])
            self.budget.valueChanged.connect(self.preview)
            self.duration.valueChanged.connect(self.preview)
            self.start.textChanged.connect(self.preview)
        self.summary=label(card(self.body,'hero',margin=14),'','white',wrap=True)
        self.kind.currentIndexChanged.connect(self.changed)
        for signal in (self.first.valueChanged,self.last.valueChanged,self.minutes.valueChanged,
                       self.due.textChanged):
            signal.connect(self.preview)
        self.changed()
        self.actions('ساخت مسیر' if creating else 'ذخیره',self.save)
        if creating:
            self.name.setFocus()
        elif adding:
            self.topic.setFocus()

    def changed(self,*args):
        k=self.kind.currentData()
        self.help_topic=KIND_HELP.get(k,'study')
        if k!=self.prev_kind:
            if (k in PAGED)!=(self.prev_kind in PAGED):
                self.minutes.setValue(2 if k in PAGED else 20)
            self.source.clear()
            self.prev_kind=k
        links=k=='link'
        self.pages.setVisible(k in PAGED)
        self.files.setVisible(k not in ('book','notes','exam'))
        self.pick.setVisible(not links)
        self.source.setPlaceholderText('https://…' if links else 'نشانی فایل محلی')
        self.hint.setText('فقط نشانی ذخیره می‌شود. برای تماشا آن را در مرورگر خودت بچسبان.' if links
                          else 'فایل از روی همین دستگاه خوانده می‌شود.' if k in ('pdf','video')
                          else 'اختیاری • PDF، عکس یا فایل متنی تمرین')
        self.estimate.setVisible(k!='exam')
        self.minutes.setVisible(k!='exam')
        self.estimate.setText('زمان تقریبی هر صفحه' if k in PAGED else 'زمان کل این کار')
        self.minutes.setAccessibleName(self.estimate.text())
        self.date_label.setText('روز امتحان (لازم)' if k=='exam' else
                                'امتحان یا پایان (اختیاری)' if k in PAGED else 'مهلت (اختیاری)')
        self.due.setAccessibleName(self.date_label.text())
        self.preview()

    def browse(self):
        k=self.kind.currentData()
        f={'pdf':'PDF (*.pdf)','video':'رسانه (*.mp4 *.mkv *.mov *.avi *.webm *.m4v *.wmv *.mpg *.mpeg *.flv *.ts *.mts *.m2ts *.ogv *.3gp *.mp3 *.m4a *.wav *.ogg *.opus *.flac *.aac *.wma)'}
        source,_=QFileDialog.getOpenFileName(self,'انتخاب فایل محلی','',f.get(k,'تمرین (*.pdf *.jpg *.jpeg *.png *.webp *.txt)'))
        if source:
            self.source.setText(source)
            if not self.name_item.text():
                self.name_item.setText(Path(source).stem)
            if k=='pdf' and not self.initial:
                try:
                    self.last.setValue(page_count(source))
                except (OSError,ValueError,RuntimeError,pdf.PdfiumError):
                    tell(self,'تعداد صفحه‌های PDF خوانده نشد. یک فایل سالم و بدون رمز انتخاب کن.')

    def timing(self):
        if self.creating:
            days=[i for i,b in enumerate(self.days) if b.isChecked()]
            if not days:
                raise ValueError('حداقل یک روز مطالعه را انتخاب کن.')
            return parse_date(self.start.text()),days,self.duration.value(),self.budget.value()
        p=self.db.cfg
        return date.fromisoformat(p['start']),p['days'],p['duration'],self.db.study['budget']

    def values(self):
        k=self.kind.currentData()
        due=self.due.text().strip()
        if k=='exam' and not due:
            raise ValueError('تاریخ امتحان را وارد کن.')
        if k in PAGED and self.first.value()>self.last.value():
            raise ValueError('صفحهٔ پایان باید بعد از شروع یا برابر آن باشد.')
        return k,parse_date(due) if due else None

    def preview(self,*args):
        try:
            k,due=self.values()
            begin,days,session,budget=self.timing()
            start=max(date.today(),begin)
            if k in PAGED:
                first=self.first.value()+(self.initial['value'] if self.initial else 0)
                left=self.last.value()-first+1
                rate=self.minutes.value()
                if left<=0:
                    text='این بخش را خوانده‌ای.'
                else:
                    n=study_days(start,due,days) if due else 0
                    target=suggestion(left,start,due,days) if due else min(left,max(1,session//rate))
                    text='نوبت بعدی   ·   '+span(first,first+target-1)+fa(f'   ·   حدود {target*rate} دقیقه')
                    if due:
                        text+=fa(f'\n{n} روز مطالعه تا موعد')+('، با یک روز برای مرور' if n>1 else '، بدون فرصت جدا برای مرور')
                    if budget and target*rate>budget:
                        text+='\nزمان لازم از سقف روزانه بیشتر است. مهلت یا زمان را بازبینی کن.'
            elif k=='exam':
                text='امتحان در تقویم ثبت می‌شود. آخرین روز مطالعه پیش از آن برای جمع‌بندی است.'
            else:
                text='این کار همراه سایر درس‌ها در «امروز» قرار می‌گیرد. مهلت نزدیک‌تر اولویت دارد.'
            if due and due<start:
                text='این موعد پیش از اولین روز ممکن است. تاریخ را بررسی کن.'
        except ValueError as exc:
            text=str(exc)
        self.summary.setText(text)

    def save(self):
        try:
            if self.creating:
                name=self.name.text().strip()
                if not name or any(p['name'].strip().casefold()==name.casefold() for p in self.db.plans.values()):
                    self.scroll.ensureWidgetVisible(self.name)
                    self.name.setFocus()
                    self.name.selectAll()
                    raise ValueError('نام درس را بنویس، مثلاً ریاضی.' if not name else
                                     'این نام را قبلاً انتخاب کرده‌ای. برای افزودن به همین درس، از «درس‌ها» و «منبع یا کار تازه» استفاده کن.')
            k,due=self.values()
            start,days,session,budget=self.timing()
            source=self.source.text().strip()
            if k in ('video','pdf') and not source:
                raise ValueError('یک فایل محلی انتخاب کن.')
            check_source(k,source)
            if source and k!='link' and (not self.initial or source!=self.initial['source'] or
                                         (k=='pdf' and self.last.value()!=self.initial['last'])):
                path=local_file(source)
                if k=='pdf' and self.last.value()>page_count(path):
                    raise ValueError('صفحهٔ پایان از تعداد صفحه‌های PDF بیشتر است.')
            db=self.db
            if self.creating:
                p=new_plan()
                p.update(name=name,days=days,duration=session,start=start.isoformat())
            else:
                p=db.cfg
            if self.fresh:
                topic=self.topic.text().strip() or self.name_item.text().strip() or p['name']
                task=lesson(topic)
                self.lid=task['id']
            title=self.name_item.text().strip() or KINDS[k]
            a=new_item(self.lid,k,title,source=source,first=self.first.value() if k in PAGED else 1,
                       last=self.last.value() if k in PAGED else 1,minutes=self.minutes.value(),
                       due=due.isoformat() if due else '')
            if self.initial:
                a.update({key:self.initial[key] for key in ('id','stamp','effort','value','enabled')})
                if a['value']>length(a):
                    raise ValueError('این تغییر پیشرفت ثبت‌شده را کوتاه می‌کند. ابتدا نشانگر را اصلاح کن.')
            if self.fresh:
                state={**db.study,'items':db.study['items']+[a],'budget':budget,
                       'managed':db.study['managed']+[task['id']]}
                db.apply(p,[task] if self.creating else [*db.tasks,task],study=state)
            else:
                save_item(db,a)
            self.new_lid=self.lid
            self.accept()
        except (ValueError,OSError,RuntimeError,pdf.PdfiumError) as exc:
            tell(self,'فایل باز نشد. محل فایل و سالم بودن آن را بررسی کن.' if
                 isinstance(exc,(OSError,pdf.PdfiumError)) else str(exc))


class ProgressDialog(Form):
    def __init__(self,parent,item,target=None):
        super().__init__(parent,'ثبت پیشرفت','pin','progress',600,365)
        self.item=item
        c=card(self.body,margin=14)
        label(c,item['title'],'heading',wrap=True)
        self.base=item['first']-1 if item['kind'] in PAGED else 0
        high=self.base+length(item)
        r=row(c)
        label(r,'تا پایان کدام صفحه خواندی؟' if item['kind'] in PAGED else 'تا حالا چند دقیقه از این کار انجام شد؟','text',1,True)
        self.value=spin(r,high,self.base+item['value'],self.base)
        self.value.setSpecialValueText('شروع نشده')
        self.value.setAccessibleName('مقدار انجام‌شده')
        button(r,'تا آخر',lambda:self.value.setValue(high),'flat')
        if target is not None:
            suggestion=self.base+target
            text=fa(f'تا صفحهٔ {suggestion}') if item['kind'] in PAGED else fa(f'مجموع {suggestion} دقیقه')
            button(c,'انتخاب پیشنهاد امروز   ·   '+text,lambda:self.value.setValue(suggestion),'soft')
        label(c,'این نشانگر برای برنامه‌ریزی است. زمان واقعی را با تایمر یا ثبت دستی درس وارد کن.','muted',wrap=True)
        self.actions('ثبت پیشرفت',self.save)
        self.value.setFocus()
        self.value.selectAll()

    def save(self):
        value=self.value.value()-self.base
        if value<self.item['value'] and not tell(self,'نشانگر به عقب برگردد؟',confirm=True):
            return
        save_item(self.db,set_progress(self.item,value))
        self.accept()


class GradeDialog(Form):
    def __init__(self,parent,lid,name):
        super().__init__(parent,'خودسنجی و مرور','idea','review',660,430)
        self.lid=lid
        self.old=self.db.study['grades'].get(lid,rating())
        c=card(self.body,margin=14)
        label(c,name,'heading',wrap=True)
        label(c,'بدون نگاه به منبع جواب بده. می‌توانی سؤال خودت را برای مرورهای بعدی بنویسی.','muted',wrap=True)
        self.question=line(c,'چه چیزی یاد گرفتم و چطور آن را توضیح می‌دهم؟',self.old['question'],500)
        self.level=picker(c,dict(enumerate(RATINGS)),self.old['level'])
        self.level.setAccessibleName('میزان یادگیری')
        self.summary=label(c,'','tag',wrap=True)
        self.level.currentIndexChanged.connect(self.refresh)
        self.refresh()
        self.actions('ثبت خودسنجی',self.save)

    def refresh(self,*args):
        g=rating(self.level.currentIndex())
        self.summary.setText(('مرور بعدی   ·   '+pretty(g['next'])) if g['next'] else
                          ('مرور جدا لازم نیست. جمع‌بندی امتحان باقی می‌ماند.' if g['level'] else 'بعداً هم می‌توانی نتیجه را ثبت کنی.'))

    def save(self):
        db=self.db
        g=rating(self.level.currentIndex(),self.question.text().strip())
        db.update_study(grades={**db.study['grades'],self.lid:g})
        self.accept()
