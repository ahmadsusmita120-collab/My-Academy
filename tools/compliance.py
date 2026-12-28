"""Offline runtime. Only the build downloads missing Qt source archives."""
from hashlib import sha256
from pathlib import Path
import json
import os
import posixpath
import shutil
import tarfile
import urllib.request

ROOT = Path(__file__).resolve().parents[1]
QT = "6.12.1"
CACHE = ROOT / "temp" / "qt-source"
INDEX = ROOT / "licenses" / "Qt-SHA256.txt"
MODULES = ("pyside-setup", "qtbase", "qtimageformats", "qtsvg", "qttranslations")
PY_PACKAGES = ("PySide6", "shiboken6", "jalali_core")
PDFIUM_DLL = "8ce04d95762c702e1ca4ad22dc32cb3fbc196db80d77dfc9b5682059cb127eaa"


def pins():
    values = {}
    for line in INDEX.read_text(encoding="ascii").splitlines():
        digest, name = line.split()
        values[name] = digest
    if set(values) != {f"{m}-everywhere-src-{QT}.tar.xz" for m in MODULES}:
        raise ValueError("Wrong Qt source list")
    return values


def source_url(name):
    if name not in pins():
        raise ValueError(name)
    path = (f"QtForPython/pyside6/PySide6-{QT}-src" if name.startswith("pyside-")
            else f"qt/{QT.rsplit('.', 1)[0]}/{QT}/submodules")
    return f"https://download.qt.io/official_releases/{path}/{name}"


def check_digest(path, expected):
    if sha256(path.read_bytes()).hexdigest() != expected:
        raise ValueError(f"Source hash mismatch: {path.name}")


def obtain(name, expected):
    target = CACHE / name
    if not target.exists():
        CACHE.mkdir(parents=True, exist_ok=True)
        tmp = target.with_suffix(".part")
        url = source_url(name)
        for base in [url, url.replace("/official_releases/", "/archive/")]:
            try:
                with urllib.request.urlopen(base, timeout=120) as response, tmp.open("wb") as out:
                    shutil.copyfileobj(response, out)
                check_digest(tmp, expected)
                os.replace(tmp, target)
                break
            except OSError:
                if base != url:
                    raise
    check_digest(target, expected)
    return target


def attributions(archive):
    """Read metadata and accompanying texts without extracting arbitrary paths."""
    records = []
    wanted = set()
    with tarfile.open(archive, "r|xz") as stream:
        for entry in stream:
            path = entry.name.split("/", 1)[-1]
            if not (entry.isfile() and path.startswith(("src/", "sources/"))
                    and path.endswith("/qt_attribution.json")):
                continue
            data = json.loads(stream.extractfile(entry).read(), strict=False)
            for rec in data if isinstance(data, list) else [data]:
                records.append((path, rec))
                for key in ("LicenseFile", "LicenseFiles", "CopyrightFile", "CopyrightFiles"):
                    files = rec.get(key, [])
                    for item in [files] if isinstance(files, str) else files:
                        if item:
                            wanted.add(posixpath.normpath(posixpath.join(posixpath.dirname(path), item)))
    if not records:
        return
    yield "\n\n" + archive.name + "\n"
    for path, rec in records:
        yield "\n" + path + "\n"
        for key in ("Name", "Version", "Homepage", "Copyright", "License", "LicenseId",
                    "LicenseFile", "LicenseFiles", "CopyrightFile", "CopyrightFiles"):
            if rec.get(key):
                yield f"{key}: {rec[key]}\n"
    with tarfile.open(archive, "r|xz") as stream:
        for entry in stream:
            path = entry.name.split("/", 1)[-1]
            if entry.isfile() and path in wanted:
                raw = stream.extractfile(entry).read()
                yield "\n" + path + "\n\n" + raw.decode("utf8") + "\n"
                wanted.remove(path)
    if wanted:
        raise ValueError(f"Unresolved notices in {archive.name}: {sorted(wanted)}")


def include_sources(licenses):
    dest = licenses / "sources"
    dest.mkdir(parents=True, exist_ok=True)
    with (licenses / "Qt-NOTICES.txt").open("w", encoding="utf8", newline="\n") as notes:
        notes.write("Qt 6.12.1 / Qt for Python 6.12.1\n"
                    "Source-tree notices include optional and platform-specific components.\n"
                    "This software is based in part on the work of the Independent JPEG Group.\n")
        for name, digest in pins().items():
            path = obtain(name, digest)
            shutil.copyfile(path, dest / name)
            check_digest(dest / name, digest)
            notes.write("\n" + source_url(name) + "\n")
            notes.writelines(attributions(path))


def verify_tree(app):
    check_digest(app/'_internal'/'pypdfium2_raw'/'pdfium.dll',PDFIUM_DLL)
    for name in ('LICENSES/BSD-3-Clause.txt','LICENSES/Apache-2.0.txt','BUILD_LICENSES/pdfium.txt'):
        if not (app/'licenses'/'pdfium'/name).stat().st_size:
            raise ValueError(name)
    for package in ('pypdfium2','pypdfium2_raw'):
        src=Path(__import__(package).__file__).parent
        for f in (['version.json','pdfium.dll'] if package.endswith('raw') else ['version.json']):
            check_digest(app/'_internal'/package/f,sha256((src/f).read_bytes()).hexdigest())
    for name in ("LICENSE", "ASSETS.md", "THIRD_PARTY.md", "licenses/Qt-NOTICES.txt",
                 "licenses/GPL-3.0.txt", "licenses/LGPL-3.0.txt", "licenses/jalali_core.txt",
                 "licenses/Python.txt", "licenses/Vazirmatn.txt", "licenses/jdatetime.txt",
                 "licenses/PyInstaller.txt", "licenses/Qt-SHA256.txt"):
        if not (app / name).stat().st_size:
            raise ValueError(name)
    for source in (ROOT / "licenses").glob("*.txt"):
        original = source.read_bytes().replace(b"\r\n", b"\n")
        shipped = (app / "licenses" / source.name).read_bytes().replace(b"\r\n", b"\n")
        if not original or original != shipped:
            raise ValueError("Mismatched notice: " + source.name)
    for name, digest in pins().items():
        check_digest(app / "licenses" / "sources" / name, digest)
    for name in PY_PACKAGES:
        code = Path(__import__(name).__file__)
        if (app / "_internal" / name / "__init__.py").read_bytes() != code.read_bytes():
            raise ValueError(f"Missing or modified module: {name}")
    for file in app.rglob("*.dll"):
        if file.name.lower().startswith(("api-ms-win-", "ucrtbase", "msvcp", "vcruntime",
                                         "concrt", "opengl32sw")):
            raise ValueError(f"Excluded DLL: {file.name}")
