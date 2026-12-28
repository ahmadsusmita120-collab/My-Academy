"""Visible, scoped actions for a selected course, one topic or a resource."""
from datetime import datetime
import sqlite3

from motion import Sheet
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QListWidget,QListWidgetItem
from academy import fa,jalali
from design import box,row,card,label,button
from setup_ui import tell,line
from help_ui import bind_help,show_guide,key
from removal import history,remove,recover


class ManageActions:
    pending_undo=None

    def find_lesson(self):
        if not self.db.pid:
            return
        d=Sheet(self)
        d.setWindowTitle('جست‌وجو در همهٔ درس‌ها')
        d.resize(min(self.width()-50,650),470)
        outer=box(d,margin=17)
        label(outer,d.windowTitle(),'heading')
        field=line(outer,'نام درس، مبحث، کتاب یا تکلیف را بنویس')
        field.setAccessibleName('جست‌وجوی درس و منبع')
        hint=label(outer,'','muted',wrap=True)
        choices=QListWidget()
        choices.setAccessibleName('نتیجه‌های جست‌وجو')
        outer.addWidget(choices,1)
        action=row(outer)
        go=button(action,'باز کردن مبحث',d.accept,'primary')
        go.setAutoDefault(False)
        button(action,'بستن',d.reject,'flat').setAutoDefault(False)
        data=self.db.snapshot()
        items={}
        for x in data['study']['items']:
            items.setdefault(x['lesson'],[]).append(x['title'])
        entries=[]
        for rec in data['plans']:
            p=rec['config']
            for t in rec['lessons']:
                title='  /  '.join(v for v in (p['name'],t['section'],t['title']) if v)
                extras=items.get(t['id'],[])
                entries.append((key(' '.join([title,*extras])),title,extras,(p['id'],t['id'])))
        def display(text):
            terms=[key(v) for v in text.split() if key(v)]
            choices.clear()
            for index,title,extra,route in entries:
                if all(v in index for v in terms):
                    suffix=next((x for x in extra if any(v in key(x) for v in terms)),None)
                    full=title+('   ·   '+suffix if suffix else '')
                    result=QListWidgetItem(full)
                    result.setToolTip(full)
                    result.setData(Qt.UserRole,route)
                    choices.addItem(result)
                    if choices.count()==100:
                        break
            n=choices.count()
            go.setEnabled(bool(n))
            if n:
                choices.setCurrentRow(0)
            hint.setText('صد نتیجهٔ اول را می‌بینی. برای محدود کردن، بیشتر بنویس.' if n==100 else
                         fa(f'{n} مبحث   ·   با Enter باز کن.') if n else 'نتیجه‌ای نبود. بخشی از نام را امتحان کن.')
        field.textChanged.connect(display)
        field.returnPressed.connect(go.click)
        choices.itemActivated.connect(lambda *_:go.click())
        display('')
        field.setFocus()
        if d.exec() and choices.currentItem():
            self.goto_topic(*choices.currentItem().data(Qt.UserRole))
        d.deleteLater()

    def change_name(self,topic=False):
        if not self.unlocked():
            return
        db=self.db
        entry=db.tasks[self.index] if topic else db.cfg
        name=entry['title' if topic else 'name']
        d=Sheet(self)
        d.setWindowTitle('تغییر نام مبحث' if topic else 'تغییر نام مسیر')
        d.setMinimumWidth(435)
        body=box(d,margin=20,spacing=13)
        label(body,d.windowTitle(),'heading')
        field=line(body,'نام تازه',name,180 if topic else 100)
        field.setAccessibleName(d.windowTitle())
        field.selectAll()
        field.setFocus()
        hint=label(body,'زمان‌بندی، یادداشت‌ها و پیشرفتت حفظ می‌شوند.','muted',wrap=True)
        actions=row(body)
        def save():
            if field.text().strip()==name:
                return d.reject()
            try:
                db.rename_entry(field.text(),entry['id'] if topic else '')
            except ValueError as exc:
                hint.setText(str(exc))
                field.setFocus()
                field.selectAll()
                return
            d.accept()
        button(actions,'ذخیره',save,'primary').setDefault(True)
        button(actions,'انصراف',d.reject,'flat')
        if d.exec():
            page,index=self.page,self.index
            self.build()
            if page:
                self.go(page,index)
        d.deleteLater()

    def delete_entry(self,topic=False):
        if not self.unlocked():
            return
        db=self.db
        pid=db.pid
        lid=''
        name=db.cfg['name']
        if topic:
            task=db.tasks[self.index]
            lid=task['id']
            title='حذف مبحث «'+task['title']+'» از «'+name+'»؟'
            body='فقط همین مبحث با منابع، یادداشت و پیشرفتش از برنامه کنار می‌رود. بقیهٔ مباحث می‌مانند.'
        else:
            title='حذف کل مسیر «'+name+'»؟'
            ids={t['id'] for t in db.tasks}
            n=sum(i['lesson'] in ids for i in db.study['items'])
            body=fa(f'{len(ids)} مبحث و {n} منبع یا کار، همراه یادداشت‌ها و پیشرفت این مسیر از برنامه کنار می‌روند.')
        if tell(self,title+'\n'+body+'\nفایل‌های اصلی روی دستگاه می‌مانند. از «حذف‌شده‌ها» می‌توانی برگردانی.',
                title='حذف مبحث' if topic else 'حذف مسیر',confirm='حذف مبحث' if topic else 'حذف مسیر'):
            self.commit_removal(pid,lid)

    def commit_removal(self,pid,lid='',item_id=''):
        try:
            token=remove(self.db,pid,lid=lid,item_id=item_id,confirmed=True)
        except (ValueError,OSError,sqlite3.Error) as exc:
            tell(self,'حذف انجام نشد. پشتیبان و دسترسی به پوشهٔ داده را بررسی کن.\n'+str(exc))
            return
        self.pending_undo=token
        self.show_course=self.map_mode=False
        if lid:
            self.go(1,min(self.index,len(self.db.tasks)-1))
        else:
            self.build()

    def undo_notice(self,l):
        if self.pending_undo is None:
            return
        token=self.pending_undo
        rowdata=self.db.conn.execute('SELECT title FROM removed WHERE id=?',(token,)).fetchone()
        if not rowdata:
            self.pending_undo=None
            return
        block=card(l,margin=10,spacing=4)
        r=row(block,6)
        label(r,rowdata[0]+' حذف شد.','heading',1,True)
        button(r,'برگرداندن',lambda:self.recover_entry(token),'primary')
        button(r,'حذف‌شده‌ها',self.show_removed,'flat')
        def close():
            self.pending_undo=None
            if not self.db.pid:
                self.go(0)
            else:
                block.parentWidget().hide()
        button(r,'بستن',close,'flat')

    def recover_entry(self,token):
        if not self.unlocked():
            return
        try:
            lid=recover(self.db,token,confirmed=True)
        except (OSError,ValueError,sqlite3.Error) as exc:
            tell(self,str(exc) if isinstance(exc,ValueError) else
                 'فایل پشتیبان در دسترس نیست یا فضای کافی وجود ندارد. اطلاعات فعلی تغییری نکرد.')
            return
        self.pending_undo=None
        self.show_course=self.map_mode=False
        self.build()
        if lid:
            self.goto_topic(self.db.pid,lid)

    def show_removed(self):
        if not self.unlocked():
            return
        d=Sheet(self)
        d.setWindowTitle('حذف‌شده‌ها')
        d.resize(min(self.width()-50,635),410)
        d.setMinimumSize(445,300)
        layout=box(d,margin=18,spacing=12)
        top=row(layout)
        label(top,'حذف‌شده‌ها','title',1)
        help_action=lambda:show_guide(d,'delete')
        d.help_key=bind_help(d,help_action)
        button(top,'راهنما',help_action,'flat').setAutoDefault(False)
        label(layout,'فقط موردی که انتخاب می‌کنی برمی‌گردد. تغییرات بقیهٔ درس‌ها حفظ می‌شود.','muted',wrap=True)
        entries=history(self.db)
        choices=QListWidget()
        choices.setAccessibleName('حذف‌شده‌های همین رایانه')
        choices.setWordWrap(True)
        choices.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        for token,title,stamp in entries:
            when=datetime.fromisoformat(stamp)
            it=QListWidgetItem(title+'\n'+jalali(when.date())+'   ·   '+fa(when.strftime('%H:%M')))
            it.setData(Qt.UserRole,token)
            it.setToolTip(title)
            choices.addItem(it)
        if entries:
            choices.setCurrentRow(0)
            layout.addWidget(choices,1)
        else:
            label(layout,'موردی برای برگرداندن وجود ندارد.','heading',1,True)
        act=row(layout)
        back=button(act,'برگرداندن مورد انتخابی',d.accept,'primary')
        back.setEnabled(bool(entries))
        back.setAutoDefault(False)
        button(act,'انصراف',d.reject,'flat').setDefault(True)
        if d.exec() and choices.currentItem():
            self.recover_entry(choices.currentItem().data(Qt.UserRole))
        d.deleteLater()
