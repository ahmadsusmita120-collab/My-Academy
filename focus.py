"""Opt-in study clock. No access to other applications or input activity."""
from datetime import datetime,timedelta
import time

from academy import minute,fa

def duration(s):
    return fa(f'{s//3600:02d}:{s//60%60:02d}:{s%60:02d}')

def dinner(cfg,now):
    """Return the actual local pause window only if the selected plan uses it."""
    if not cfg['dinner']:
        return None
    start = minute(cfg['time'])
    offset = (minute(cfg['out'])-start)%1440
    if offset>=cfg['duration']:
        return None
    midnight = now.replace(hour=0,minute=0,second=0,microsecond=0)
    begin = midnight+timedelta(minutes=minute(cfg['out']))
    end = begin+timedelta(minutes=(minute(cfg['back'])-minute(cfg['out']))%1440)
    if now<begin and now>=begin-timedelta(days=1) and now<end-timedelta(days=1):
        begin,end = begin-timedelta(days=1),end-timedelta(days=1)
    if now>=end:
        return begin+timedelta(days=1),end+timedelta(days=1)
    return begin,end

class FocusClock:
    def __init__(self,db,wall=datetime.now,ticks=time.monotonic):
        self.db,self.wall,self.ticks = db,wall,ticks
        self.mode = 'idle'
        self.idx = None
        self.pending = {}
        self.remaining = self.logged = self.goal = 0
        self.ignore_until = None
        self.until = None

    def start(self,i):
        if self.mode!='idle':
            return
        self.idx = i
        self.logged = 0
        self.ignore_until = None
        self.cfg = dict(self.db.session(i))
        self.cycle = self.db.focus['work']*60
        self.rest = self.db.focus['rest']*60
        left = self.cfg['duration']*60-self.db.seconds(i)
        self.goal = left if left>0 else self.cycle
        self.remaining = min(self.goal,self.cycle)
        self.mode = 'paused'
        return self.resume()

    def _meal(self,now):
        if self.ignore_until and now<self.ignore_until:
            return False
        pause = dinner(self.cfg,now)
        if pause and pause[0]<=now<pause[1]:
            self.mode = 'dinner'
            self.until = pause[1]
            self.remaining = max(0,int((self.until-now).total_seconds()))
            return True
        return False

    def resume(self):
        if self.mode not in ('paused','ready','break','dinner'):
            return
        now = self.wall()
        if self.mode=='dinner':
            self.ignore_until = self.until
        if self.mode!='paused':
            self.remaining = min(self.cycle,self.goal-self.logged)
        if self._meal(now):
            return 'dinner'
        self.mode = 'work'
        self.last = self.ticks()
        self.last_wall = now
        return None

    def flush(self):
        if self.pending:
            self.db.credit(self.idx,self.pending)
            self.pending.clear()

    def pause(self):
        event = self.update()
        if self.mode=='work':
            self.mode = 'paused'
        self.flush()
        return event

    def finish(self):
        if self.mode=='work':
            self.update()
        self.flush()
        self.mode = 'idle'
        self.idx = None

    def next_action(self):
        if self.mode=='work':
            now = self.wall()
            pause = dinner(self.cfg,now)
            if pause and now<pause[0]<=now+timedelta(seconds=self.remaining):
                return 'تا شام', max(0,int((pause[0]-now).total_seconds()))
            return ('تا پایان' if self.logged+self.remaining>=self.goal else 'تا استراحت'),self.remaining
        return {'break':'استراحت','paused':'مکث','dinner':'وقت شام','ready':'آمادهٔ ادامه','complete':'پایان مطالعه','idle':''}[self.mode], self.remaining

    def update(self):
        now = self.wall()
        if self.mode in ('dinner','break'):
            if self.mode=='break' and self._meal(now):
                return 'dinner'
            self.remaining = max(0,int((self.until-now).total_seconds()+.999))
            if now>=self.until:
                self.mode = 'ready'
                return 'ready'
            return
        if self.mode!='work':
            return
        tick = self.ticks()
        delta = int(tick-self.last)
        # Don't charge a suspended computer, a stalled UI or a large clock jump.
        if delta>15 or abs((now-self.last_wall).total_seconds()-delta)>15:
            self.mode = 'paused'
            self.flush()
            return 'gap'
        if delta<=0:
            return
        self.last += delta
        self.last_wall = now
        event = None
        for n in range(delta):
            stamp = now-timedelta(seconds=delta-n)
            if self._meal(stamp):
                event = 'dinner'
                break
            day = stamp.date()
            self.pending[day] = self.pending.get(day,0)+1
            self.logged += 1
            self.remaining -= 1
            boundary = stamp+timedelta(seconds=1)
            if self.logged>=self.goal:
                self.mode = event = 'complete'
                break
            if self._meal(boundary):
                event = 'dinner'
                break
            if self.remaining==0:
                self.mode = event = 'break'
                self.remaining = self.rest
                self.until = boundary+timedelta(seconds=self.rest)
                break
        if event or sum(self.pending.values())>=5:
            self.flush()
        return event

    def notice(self,event):
        if event=='dinner':
            return 'وقت شام', 'مطالعه را متوقف کن. تا ساعت '+fa(self.until.strftime('%H:%M'))+' وقت شام و استراحت است.'
        if event=='break':
            return 'وقت استراحت', fa(f'{self.rest//60} دقیقه از صفحه فاصله بگیر. وقتی برگشتی «ادامه» را بزن.')
        if event=='ready':
            return 'استراحت تمام شد', 'هر وقت آماده‌ای، برای شروع دوباره روی «ادامه» بزن.'
        if event=='complete':
            return 'زمان مطالعه تمام شد', 'زمان فعال ذخیره شد. نتیجهٔ تمرین را بررسی کن و یادداشتت را بنویس.'
        return 'تایمر مکث کرد','وقفه‌ای در اجرای برنامه پیش آمد. وقتی آماده‌ای «ادامه» را بزن.'
