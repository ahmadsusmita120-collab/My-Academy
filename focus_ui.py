"""Persistent controls, tray and non-activating reminder shared across Academy pages."""
from PySide6.QtCore import Qt,QTimer
from PySide6.QtWidgets import QApplication,QWidget,QSystemTrayIcon,QMenu,QFrame,QCheckBox
from design import logo,box,row,card,label,button,spin
from academy import fa
from focus import FocusClock,duration

class FocusPanel(QFrame):
    def __init__(self,owner):
        super().__init__()
        self.owner = owner
        self.clock = FocusClock(owner.db)
        self.setObjectName('card')
        self.hide()
        layout = box(self,margin=11,spacing=3)
        r = row(layout,8)
        self.link = button(r,'',self.open_day,'flat',10)
        self.caption = label(r,'','heading',1,True)
        self.toggle_btn = button(r,'مکث',self.toggle,'primary')
        self.stop_btn = button(r,'پایان',self.finish)
        self.elapsed = label(layout,'','muted',wrap=True)
        self.beat = QTimer(self)
        self.beat.setInterval(500)
        self.beat.timeout.connect(self.tick)
        self.popup = None
        self.tray = None
        self.live = QApplication.platformName()=='windows'
        if self.live and QSystemTrayIcon.isSystemTrayAvailable():
            self.tray = QSystemTrayIcon(logo(),self)
            self.menu = QMenu(self)
            self.menu.addAction('باز کردن آکادمی',self.open_day)
            self.pause_action = self.menu.addAction('مکث',self.toggle)
            self.menu.addAction('پایان و ثبت زمان',self.finish)
            self.tray.setContextMenu(self.menu)
            self.tray.activated.connect(self.activated)

    def activated(self,reason):
        if reason==QSystemTrayIcon.ActivationReason.Trigger:
            self.open_day()

    def open_day(self):
        if self.clock.idx is not None:
            self.owner.go(1,self.clock.idx)
        if self.owner.isMinimized():
            self.owner.showNormal()
        self.owner.show()
        self.owner.raise_()
        self.owner.activateWindow()
        self.dismiss()

    def start(self,i):
        if self.clock.mode!='idle':
            self.open_day()
            return
        event = self.clock.start(i)
        if not self.owner.db.tasks[i]['status']:
            self.owner.db.save(i,'status',1)
        self.show()
        if self.tray:
            self.tray.show()
        self.beat.start()
        self.owner.go(1,i)
        self.render(event)

    def tick(self):
        try:
            event = self.clock.update()
        except Exception:
            self.clock.mode = 'paused'
            self.beat.stop()
            self.render()
            raise
        self.render(event)

    def toggle(self):
        self.dismiss()
        if self.clock.mode=='work':
            event = self.clock.pause()
        else:
            self.clock.flush()
            event = self.clock.resume()
        if not self.beat.isActive():
            self.beat.start()
        self.render(event)

    def finish(self):
        self.shutdown()
        self.owner.go(self.owner.page,self.owner.index,True)

    def shutdown(self):
        self.beat.stop()
        self.clock.finish()
        self.dismiss()
        self.hide()
        if self.tray:
            self.tray.hide()

    def dismiss(self):
        if self.popup:
            self.popup.hide()
            self.popup.deleteLater()
            self.popup = None

    def render(self,event=None):
        c = self.clock
        if c.mode=='idle':
            return
        title,seconds = c.next_action()
        caption = title+('   \u200e'+duration(seconds) if seconds else '')
        self.link.setText(fa(f'جلسهٔ {c.idx+1}'))
        self.caption.setText(caption)
        self.elapsed.setText('مطالعهٔ فعال   \u200e'+duration(c.logged)+'     •     '+(
            'هنگام کار در برنامه‌های دیگر هم زمان ثبت می‌شود.' if c.mode=='work' else
            'زمان ذخیره شد.' if c.mode=='complete' else 'تا وقتی ادامه را نزنی، زمان مطالعه ثبت نمی‌شود.'))
        action = 'مکث' if c.mode=='work' else 'ادامه'
        self.toggle_btn.setVisible(c.mode!='complete')
        self.toggle_btn.setText(action)
        self.stop_btn.setText('بستن' if c.mode=='complete' else 'پایان')
        if self.tray:
            self.tray.setToolTip(self.owner.academy_name+'   •   '+caption)
            self.pause_action.setText(action)
            self.pause_action.setVisible(c.mode!='complete')
        if event:
            self.alert(event)
        if self.owner.page==0:
            self.owner.update_home_time()
        if self.owner.page==5 and self.owner.refresh_stats:
            self.owner.refresh_stats()
        if self.owner.page==1 and self.owner.index==c.idx and self.owner.tracked:
            self.owner.update_total(c.idx)
            self.owner.tracked.setText('زمان تایمر این درس   •   \u200e'+duration(self.owner.db.seconds(c.idx,manual=False)+sum(c.pending.values()))+'    (جدا از ثبت دستی)')

    def alert(self,event):
        self.dismiss()
        title,text = self.clock.notice(event)
        p = QWidget(None,Qt.Tool|Qt.FramelessWindowHint|Qt.WindowStaysOnTopHint|Qt.WindowDoesNotAcceptFocus)
        self.popup = p
        p.setAttribute(Qt.WA_ShowWithoutActivating)
        p.setAttribute(Qt.WA_TranslucentBackground)
        p.setLayoutDirection(Qt.RightToLeft)
        p.setWindowTitle(self.owner.academy_name)
        p.setFixedWidth(395)
        l = card(box(p),'hero',margin=20)
        label(l,self.owner.academy_name+'   •   '+fa(f'جلسهٔ {self.clock.idx+1}'),'mint',wrap=True)
        label(l,title,'heroTitle')
        label(l,text,'white',wrap=True)
        a = row(l)
        if event in ('ready','gap'):
            button(a,'ادامه',self.toggle,'mint')
        elif event=='complete':
            button(a,'ثبت یادداشت',self.open_day,'mint')
        else:
            button(a,'دیدن تایمر',self.open_day,'mint')
        button(a,'بستن پیام',self.dismiss)
        p.adjustSize()
        area = self.owner.screen().availableGeometry()
        p.move(area.right()-p.width()-18,area.bottom()-p.height()-18)
        p.show()
        p.raise_()
        if self.live:
            if self.owner.db.focus['sound']:
                QApplication.beep()
            QApplication.alert(self.owner,12000)

def settings_block(lay,db):
    l = card(lay)
    label(l,'تایمر مطالعه','heading')
    r = row(l)
    label(r,'مطالعه')
    for key,name,limit in [('work','مطالعه',240),('rest','استراحت',90)]:
        if key=='rest':
            label(r,name)
        v = spin(r,1,limit,db.focus[key],lambda value,k=key:db.save_focus(**{k:value}),' دقیقه')
        v.setKeyboardTracking(False)
        v.setAccessibleName(name)
    sound = QCheckBox('صدای یادآوری')
    sound.setChecked(db.focus['sound'])
    sound.clicked.connect(lambda on:db.save_focus(sound=on))
    r.addWidget(sound)
    label(l,'تغییر مدت‌ها از شروع بعدی تایمر اعمال می‌شود. وقفهٔ شام را می‌توانی در برنامهٔ مسیر تنظیم کنی. برای کار در پس‌زمینه پنجره را کوچک کن.','muted',wrap=True)
