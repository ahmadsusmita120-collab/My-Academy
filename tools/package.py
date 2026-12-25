"""Package a standalone public Windows directory. Only ship named files."""
from pathlib import Path
from importlib.metadata import distribution
from zipfile import ZipFile, ZIP_DEFLATED
import os, shutil, sys, subprocess, tempfile

ROOT = Path(__file__).resolve().parents[1]
VERSION = '1.0.2'
APP = ROOT/'dist'/VERSION/'My-Academy'
OUT = ROOT/'release'/VERSION
NAME = 'My-Academy'
BAD = {'.db','.sqlite','.sqlite3','.ini','.lock','.log','.mdmp','.pyc'}


def package():
    OUT.mkdir(parents=True,exist_ok=True)
    licenses = APP/'licenses'
    shutil.copytree(ROOT/'licenses',licenses,dirs_exist_ok=True)
    for dep,file in [('PyInstaller','COPYING.txt'),('jdatetime','LICENSE'),('jalali_core','LICENSE')]:
        info = distribution(dep)
        src = next(info.locate_file(x) for x in info.files if x.name==file and 'licenses' in x.parts)
        shutil.copy2(src,licenses/(dep+'.txt'))
    shutil.copy2(Path(sys.base_prefix)/'LICENSE.txt',licenses/'Python.txt')
    shutil.copy2(ROOT/'assets'/'OFL.txt',licenses/'Vazirmatn.txt')
    for f in ('THIRD_PARTY.md','docs/QUICKSTART_FA.txt','docs/START-FA.html','requirements.txt'):
        shutil.copy2(ROOT/f,APP/Path(f).name)
    dest = OUT/f'{NAME}-{VERSION}-windows-x64.zip'
    files = sorted(f for f in APP.rglob('*') if f.is_file())
    for f in files:
        if f.suffix.lower() in BAD or set(f.relative_to(APP).parts)&{'data','backups','.git','qa'}:
            raise RuntimeError('Unexpected file in release: '+str(f))
    with ZipFile(dest.with_suffix('.tmp'),'w',compression=ZIP_DEFLATED,compresslevel=6) as z:
        for f in files:
            z.write(f,f.relative_to(APP.parent))
    with tempfile.TemporaryDirectory(dir=ROOT/'temp') as folder:
        with ZipFile(dest.with_suffix('.tmp')) as zipfile:
            zipfile.extractall(folder)
        exe = Path(folder)/NAME/(NAME+'.exe')
        subprocess.run([exe,'--verify-ui'],check=True,cwd=folder,timeout=90,
                       env=dict(os.environ,QT_QPA_PLATFORM='offscreen',LOCALAPPDATA=folder))
    os.replace(dest.with_suffix('.tmp'),dest)
    print('Verified packaged executable:',dest,len(files),'files')


if __name__=='__main__':
    package()
