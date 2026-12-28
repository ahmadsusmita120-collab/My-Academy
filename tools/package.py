"""Package a standalone public Windows directory. Only ship named files."""
from pathlib import Path
from compliance import include_sources, verify_tree, QT, PY_PACKAGES
from importlib.metadata import distribution
from zipfile import ZipFile, ZIP_DEFLATED
import os, shutil, sys, subprocess, tempfile

ROOT = Path(__file__).resolve().parents[1]
VERSION = '2.0.5'
APP = ROOT/'dist'/VERSION/'My-Academy'
OUT = ROOT/'release'/VERSION
NAME = 'My-Academy'
BAD = {'.db','.sqlite','.sqlite3','.ini','.lock','.log','.mdmp','.pyc'}


def package():
    if sys.version_info[:3] != (3, 13, 7):
        raise RuntimeError('Review CPython notices before changing Python 3.13.7')
    for package, expected in [('PySide6_Essentials', QT), ('shiboken6', QT),
                              ('jdatetime', '6.1.1'), ('jalali_core', '1.0.1'),
                              ('pyinstaller', '6.22.3'), ('pypdfium2','5.16.1')]:
        if distribution(package).version != expected:
            raise RuntimeError('Review licenses for '+package)
    OUT.mkdir(parents=True,exist_ok=True)
    licenses = APP/'licenses'
    shutil.copytree(ROOT/'licenses',licenses,dirs_exist_ok=True)
    pdf = distribution('pypdfium2')
    notices = next(pdf.locate_file(x).parent for x in pdf.files if x.name=='METADATA')/'licenses'
    shutil.copytree(notices,licenses/'pdfium',dirs_exist_ok=True)
    for dep,file in [('PyInstaller','COPYING.txt'),('jdatetime','LICENSE'),('jalali_core','LICENSE')]:
        info = distribution(dep)
        src = next(info.locate_file(x) for x in info.files if x.name==file and 'licenses' in x.parts)
        shutil.copy2(src,licenses/(dep+'.txt'))
    shutil.copy2(Path(sys.base_prefix)/'LICENSE.txt',licenses/'Python.txt')
    shutil.copy2(ROOT/'assets'/'OFL.txt',licenses/'Vazirmatn.txt')
    include_sources(licenses)
    for f in ('LICENSE','ASSETS.md','THIRD_PARTY.md','docs/QUICKSTART_FA.txt','docs/START-FA.html','requirements.txt'):
        shutil.copy2(ROOT/f,APP/Path(f).name)
    verify_tree(APP)
    dest = OUT/f'{NAME}-{VERSION}-windows-x64.zip'
    files = sorted(f for f in APP.rglob('*') if f.is_file())
    for f in files:
        if f.suffix.lower() in BAD or set(f.relative_to(APP).parts)&{'data','backups','.git','qa'}:
            raise RuntimeError('Unexpected file in release: '+str(f))
    with ZipFile(dest.with_suffix('.tmp'),'w',compression=ZIP_DEFLATED,compresslevel=6) as z:
        for f in files:
            z.write(f,f.relative_to(APP.parent),compress_type=0 if f.suffix=='.xz' else ZIP_DEFLATED)
    with tempfile.TemporaryDirectory(dir=ROOT/'temp') as folder:
        with ZipFile(dest.with_suffix('.tmp')) as zipfile:
            zipfile.extractall(folder)
        exe = Path(folder)/NAME/(NAME+'.exe')
        verify_tree(exe.parent)
        env = dict(os.environ, QT_QPA_PLATFORM='offscreen', LOCALAPPDATA=folder,
                   PATH=os.pathsep.join([os.path.join(os.environ['SystemRoot'],'System32'),
                                         os.environ['SystemRoot']]))
        for key in ('QT_QPA_FONTDIR','QT_PLUGIN_PATH','PYTHONPATH','PYTHONHOME'):
            env.pop(key, None)
        def launch():
            subprocess.run([exe,'--verify-ui'],check=True,cwd=folder,timeout=90,env=env)
        launch()
        # Check the external Python loaders with harmless changes in the temporary copy.
        for pkg in PY_PACKAGES:
            init = exe.parent/'_internal'/pkg/'__init__.py'
            with init.open('ab') as stream:
                stream.write(b'\nfrom pathlib import Path as _ProofPath\n'
                             b'_ProofPath(__file__).with_name("loaded.test").touch()\n')
        launch()
        for pkg in PY_PACKAGES:
            if not (exe.parent/'_internal'/pkg/'loaded.test').exists():
                raise RuntimeError('Not replaceable: '+pkg)
        print('Clean PATH and three module replacements verified')
    os.replace(dest.with_suffix('.tmp'),dest)
    print('Verified packaged executable:',dest,len(files),'files')


if __name__=='__main__':
    package()
