"""Entry point for source and frozen distributions."""
import sys
import tempfile
import traceback
from pathlib import Path
from PySide6.QtCore import QLockFile,QTimer,QStandardPaths,Qt
from PySide6.QtWidgets import QApplication,QMessageBox
from academy import Store,new_plan,lesson
from design import init
from setup_ui import tell,Editor
from window import Window
from help_ui import Guide


def verify(app,folder):
    db = Store(folder)
    window = Window(db)
    window.show()
    app.processEvents()
    assert not db.pid and window.layoutDirection()==Qt.RightToLeft
    from PySide6.QtWidgets import QLineEdit
    assert window.academy_name=='آکادمی من'
    window.findChild(QLineEdit,'learnerName').setText('رضا')
    assert window.windowTitle()=='آکادمی رضا'
    guide = Guide(window)
    guide.show()
    app.processEvents()
    from help_ui import illustration
    from guide_content import PICTURES
    from PySide6.QtGui import QPixmap
    from illustration import SCENES,artwork
    for scene in SCENES:
        assert not artwork(scene).isNull(),scene
    for key in PICTURES:
        assert not QPixmap(str(illustration(key))).isNull()
    guide.query.setText('عقب افتادم')
    assert guide.topic=='catchup'
    guide.query.setText('تایمر')
    assert guide.topic=='timer'
    guide.query.setText('حذف درس')
    assert guide.topic=='delete'
    guide.query.setText('تغییر نام')
    assert guide.topic=='find'
    guide.close()
    editor = Editor(window)
    editor.name.setText('مسیر آزمایش')
    editor.raw.setPlainText('تمرین اول\nتمرین دوم')
    editor.advance()
    assert editor.tree.topLevelItemCount()==2
    editor.advance()
    editor.days[0].setChecked(True)
    editor.duration.setValue(45)
    editor.advance()
    db.save(0,'status',2)
    window.build()
    assert window.brand.text()=='آکادمی رضا'
    for page in (0,1,2,3,4,5,6,7):
        window.go(page)
        app.processEvents()
    window.go(4)
    window.map_toggle()
    window.appearance()
    app.processEvents()
    # Test the packaged calendar, resource store and PDF renderer in this temporary profile.
    from study_forms import StudyEditor
    from study_ui import CalendarDialog
    from reader import ReaderDialog
    from PySide6.QtGui import QPdfWriter,QPainter
    source=folder/'test.pdf'
    writer=QPdfWriter(str(source))
    painter=QPainter(writer)
    painter.drawText(300,300,'Test')
    writer.newPage()
    painter.drawText(300,300,'Page 2')
    painter.end()
    del writer
    d=StudyEditor(window,'attach',db.tasks[1]['id'],kind='pdf')
    d.source.setText(str(source))
    d.last.setValue(2)
    d.save()
    item=db.study['items'][0]
    reader=ReaderDialog(window,db,source,item['id'])
    reader.show()
    app.processEvents()
    reader.move(1)
    assert not reader.picture.pixmap().isNull() and db.study['marks'][item['id']]==2
    reader.reject()
    window.go(0)
    dialog=CalendarDialog(window)
    dialog.show_table(True)
    assert dialog.tree.topLevelItemCount()>=7
    dialog.reject()
    window.close()
    db.close()
    db = Store(folder)
    assert db.tasks[0]['status']==2
    assert db.study['marks'][item['id']]==2
    from removal import remove,recover
    before=db.snapshot()
    token=remove(db,db.pid,confirmed=True)
    assert not db.pid and not db.plans and source.exists()
    recover(db,token,confirmed=True)
    assert db.snapshot()==before
    db.close()


def profile_folder():
    # Keep the original public profile AND lock when the product is renamed.
    return Path(QStandardPaths.writableLocation(QStandardPaths.GenericDataLocation))/'Farzin AI Academy Public'


def main():
    app = QApplication(sys.argv[:1])
    init(app)
    if '--verify-ui' in sys.argv:
        errors = []
        sys.excepthook = lambda *args:errors.append(traceback.format_exception(*args))
        try:
            with tempfile.TemporaryDirectory() as folder:
                verify(app,Path(folder))
        except Exception:
            errors.append(traceback.format_exc())
        if errors:
            if sys.stderr:
                print(errors,file=sys.stderr)
            return 1
        return 0
    folder = profile_folder()
    try:
        folder.mkdir(parents=True,exist_ok=True)
        lock = QLockFile(str(folder/'academy.lock'))
        lock.setStaleLockTime(0)
        if not lock.tryLock(0):
            tell(None,'برنامه از قبل باز است یا امکان نوشتن در پوشهٔ داده وجود ندارد.')
            return 2
        db = Store(folder)
        window = Window(db)
    except Exception:
        tell(None,'شروع برنامه ممکن نشد. فضای خالی و دسترسی به پوشهٔ داده را بررسی کن.\n'+str(folder))
        return 1
    def problem(*args):
        if sys.stderr:
            traceback.print_exception(*args)
        tell(window,'در انجام این کار مشکلی پیش آمد. فضای ذخیره‌سازی و دسترسی به فایل‌ها را بررسی کن. تغییر آخر را دوباره بررسی کن.')
    sys.excepthook = problem
    window.show()
    result = app.exec()
    db.close()
    lock.unlock()
    return result


if __name__=='__main__':
    sys.exit(main())
