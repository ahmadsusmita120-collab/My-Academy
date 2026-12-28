"""Create local release assets from a clean commit. Does not contact a remote."""
from hashlib import sha256
import json
from pathlib import Path
import subprocess
from zipfile import ZipFile
from package import VERSION,NAME,OUT,ROOT,APP


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def main():
    def git(*args):
        return subprocess.check_output(['git',*args],cwd=ROOT)
    if git('status','--porcelain').strip():
        raise RuntimeError('Commit the reviewed public tree before finalizing.')
    prefix = f'{NAME}-{VERSION}'
    binary = OUT/(prefix+'-windows-x64.zip')
    baseline = json.loads((ROOT/'handoff'/'baseline.json').read_text(encoding='utf-8'))
    if (baseline['version']!=VERSION or baseline['windows_zip_sha256']!=digest(binary)
            or baseline['exe_sha256']!=digest(APP/(NAME+'.exe'))):
        raise RuntimeError('Refresh handoff/baseline.json for this build.')
    source = OUT/(prefix+'-source.zip')
    handoff = OUT/(prefix+'-handoff.zip')
    for path,paths in [(source,[]),(handoff,['HANDOFF.md','AGENTS.md','README.md','PROJECT_REPORT_FA.md',
                                         'LICENSE','ASSETS.md','THIRD_PARTY.md','licenses','assets/OFL.txt','docs','handoff'])]:
        git('archive','--format=zip',f'--prefix={prefix}/','-o',str(path),'HEAD',*paths)
    checksums = []
    for package in [binary,source,handoff]:
        with ZipFile(package) as z:
            for required in ('LICENSE','ASSETS.md','THIRD_PARTY.md','licenses/Qt-SHA256.txt'):
                folder = NAME if package == binary else prefix
                content = z.read(folder+'/'+required).replace(b'\r\n',b'\n')
                if content != (ROOT/required).read_bytes().replace(b'\r\n',b'\n'):
                    raise RuntimeError('License mismatch: '+required)
            if z.testzip():
                raise RuntimeError('Bad archive')
            for file in z.namelist():
                path = Path(file)
                if (set(path.parts) & {'.venv','qa','data','backups','temp','creator','.git','__pycache__'}
                    or path.suffix.lower() in {'.sqlite','.sqlite3','.db','.lock','.ini','.log','.pyc'}
                    or (path.suffix=='.json' and path.name!='baseline.json'
                        and file not in {f'{NAME}/_internal/{module}/version.json'
                                         for module in ('pypdfium2','pypdfium2_raw')})):
                    raise RuntimeError('Review unexpected file: '+file)
                if path.suffix in {'.py','.md','.html','.txt','.cmd','.json','.exe','.pyd','.dll'}:
                    raw = z.read(file).lower()
                    for location in (Path.home(),ROOT):
                        if any(x.lower().encode() in raw for x in (str(location),location.as_posix())):
                            raise RuntimeError('Private path in '+file)
        checksums.append(digest(package)+'  '+package.name)
    (OUT/'SHA256SUMS.txt').write_text('\n'.join(checksums)+'\n',encoding='ascii')
    print('\n'.join(checksums))


if __name__=='__main__':
    main()
