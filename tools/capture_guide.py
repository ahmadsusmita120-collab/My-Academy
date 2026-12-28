"""Regenerate the walkthrough illustrations offscreen, using only disposable profiles."""
import os
os.environ['QT_QPA_PLATFORM']='offscreen'
import sys
import tempfile
from pathlib import Path
from datetime import date,timedelta
from shutil import copyfile
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from PySide6.QtWidgets import QApplication,QPushButton,QLineEdit
from PySide6.QtCore import QTimer
from PySide6.QtTest import QTest
from PySide6.QtGui import QPdfWriter,QPainter,QFont,QColor
from academy import Store,jalali
from design import init
from window import Window
from setup_ui import Editor
from study_forms import StudyEditor,ProgressDialog,GradeDialog
from study_ui import CalendarDialog
from reader import ReaderDialog
from help_ui import Guide
from guide_content import PICTURES

out=ROOT/'assets'/'guide'
qa=ROOT/'qa'/'v205'


def snap(w,name,width=950,height=690,folder=out):
    w.resize(width,height)
    w.show()
    QTest.qWait(20)
    if hasattr(getattr(w,'scroll',None),'horizontalScrollBar'):
        assert not w.scroll.horizontalScrollBar().maximum(),name
    assert w.grab().save(str(folder/(name+'.png')))


def sample_pdf(file):
    writer=QPdfWriter(str(file))
    writer.setResolution(105)
    p=QPainter(writer)
    for n in range(3):
        if n:
            writer.newPage()
        p.setPen(QColor('#0d605c'))
        p.setFont(QFont('Vazirmatn',22))
        p.drawText(100,115,'دفتر تمرین ریاضی')
        p.setPen(QColor('#1e334a'))
        p.setFont(QFont('Vazirmatn',14))
        p.drawText(100,180,'تغییرات تابع را با یک مثال روی نمودار توضیح بده.')
        for y in range(230,920,48):
            p.drawLine(105,y,710,y)
    p.end()


def capture(tmp):
    db=Store(tmp/'profile')
    w=Window(db)
    w.motion_enabled=False
    def after(days):
        return jalali(date.today()+timedelta(days=days))
    try:
        snap(w,'welcome',1080,655)
        copyfile(out/'welcome.png',ROOT/'docs'/'welcome.png')
        w.appearance()
        snap(w,'welcome-dark-205',1080,655,ROOT/'docs')
        w.appearance()
        snap(w,'small',890,540,qa)
        w.resize(980,710)
        w.findChild(QLineEdit,'learnerName').setText('رضا')
        snap(w,'personalized',1080,655,ROOT/'docs')
        w.findChild(QLineEdit,'learnerName').clear()
        clips=tmp/'یادگیری پایتون'
        clips.mkdir()
        for filename in ['۱ آشنایی.mp4','۲ متغیرها.mp4','۳ تمرین.mp4']:
            (clips/filename).touch()
        e=Editor(w)
        e.show()
        e.begin(str(clips))
        for _ in range(125):
            if e.stack.isEnabled():
                break
            QTest.qWait(20)
        assert len(e.items)==3
        snap(e,'import',805,680)
        e.advance()
        snap(e,'preview',805,630)
        e.advance()
        e.days[(date.today().weekday()+2)%7].setChecked(True)
        e.duration.setValue(25)
        snap(e,'schedule',810,606)
        e.reject()
        d=StudyEditor(w,'school',kind='task')
        d.name.setText('ریاضی هفتم')
        d.topic.setText('عددهای صحیح')
        d.name_item.setText('حل سؤال‌های ۱ تا ۳ در دفتر')
        d.minutes.setValue(20)
        d.due.setText(after(1))
        snap(d,'task',730,760)
        d.reject()
        d=StudyEditor(w,'book')
        d.name.setText('ریاضی')
        d.topic.setText('مشتق')
        d.name_item.setText('کتاب حسابان')
        d.first.setValue(21)
        d.last.setValue(60)
        d.due.setText(after(5))
        snap(d,'book',718,727)
        d.save()
        lid=d.lid
        w.build()
        snap(w,'today',940,710)
        # Compare the same lesson, same size and same scroll position.
        snap(w,'light-205',1120,730,ROOT/'docs')
        w.appearance()
        snap(w,'dark-205',1120,730,ROOT/'docs')
        w.appearance()
        w.resize(940,710)
        w.delete_button.setFocus()
        QTest.qWait(20)
        # Keep the actual selector and delete button readable in the guide.
        rail=w.selector.parentWidget()
        assert rail.grab(rail.rect().adjusted(0,0,0,166-rail.height())).save(str(out/'remove.png'))
        def cancel_delete():
            dialog=QApplication.activeModalWidget()
            QTest.qWait(25)
            dialog.grab().save(str(qa/'confirm.png'))
            dialog.reject()
        QTimer.singleShot(40,cancel_delete)
        w.delete_button.click()
        assert db.pid and not db.conn.execute('SELECT 1 FROM removed').fetchone()
        w.delete_button.clearFocus()
        def find_example():
            dialog=QApplication.activeModalWidget()
            dialog.findChild(QLineEdit).setText('حسابان')
            snap(dialog,'search',585,372)
            dialog.reject()
        QTimer.singleShot(30,find_example)
        w.find_lesson()
        cal=CalendarDialog(w)
        cal.show_table(True)
        snap(cal,'week',914,585)
        cal.reject()
        d=ProgressDialog(w,db.study['items'][0],10)
        d.value.setValue(26)
        snap(d,'progress',607,345)
        d.save()
        w.go(0)
        snap(w,'tomorrow',940,663)
        gd=GradeDialog(w,lid,'مشتق')
        gd.question.setText('مشتق چه ارتباطی با شیب خط مماس دارد؟')
        gd.level.setCurrentIndex(1)
        snap(gd,'grade',658,433)
        gd.reject()
        e=StudyEditor(w,'attach',lid,kind='task')
        e.name_item.setText('حل تمرین‌های ۱ تا ۳')
        e.due.setText(after(2))
        e.save()
        w.go(1)
        w.resize(984,650)
        QTest.qWait(30)
        w.scroll_to_study()
        snap(w,'items',984,650)
        w.focus.start(0)
        snap(w,'timer',984,640)
        w.focus.shutdown()
        doc=tmp/'تمرین.pdf'
        sample_pdf(doc)
        reader=ReaderDialog(w,db,doc,'test',first=2,checkpoint=lambda _:True)
        snap(reader,'pdf',800,510)
        reader.reject()
        assert all((out/(key+'.png')).is_file() for key in PICTURES.values())
        guide=Guide(w,'paper',example=True)
        snap(guide,'help',936,706,ROOT/'docs')
        guide.reject()
        w.appearance()
        guide=Guide(w,'start')
        snap(guide,'dark-guide',700,440,qa)
        guide.reject()
    finally:
        w.focus.shutdown()
        w.close()
        db.close()


if __name__=='__main__':
    app=QApplication([])
    init(app)
    qa.mkdir(exist_ok=True,parents=True)
    out.mkdir(exist_ok=True,parents=True)
    with tempfile.TemporaryDirectory() as folder:
        capture(Path(folder))
