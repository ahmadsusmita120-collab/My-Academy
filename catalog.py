"""Read-only catalogue. No execution, codecs, remote requests or deep content reads."""
import os
import re
from pathlib import Path, PureWindowsPath

VIDEO = set("mp4 mkv mov avi webm m4v wmv mpg mpeg flv ts mts m2ts ogv 3gp".split())
AUDIO = set("mp3 m4a wav ogg opus flac aac wma".split())
READING = set("pdf epub txt md doc docx ppt pptx odt odp xls xlsx".split())
EXTRAS = set(("srt vtt ass sub zip rar 7z jpg jpeg webp gif png bmp tif tiff psd ai svg "
              "dwg dxf skp rvt ifc rfa 3dm 3ds max blend obj stl fbx cad pln "
              "csv py ipynb html css js java cpp c sql json unitypackage").split())
SUBTITLES = {'srt','vtt','ass','sub'}
DIRECT = VIDEO | AUDIO | {'pdf','txt','png','jpg','jpeg','webp'}
EXTRAS.update('tsv toml yaml yml tsx jsx vue rs go rb php cs h hpp kotlin kt swift dart scss r lua sql sqlproj pln ply dae glb gltf 3mf las eps svgz c4d grasshopper gh'.split())
SUPPORTED = VIDEO | AUDIO | READING | EXTRAS
MODES = ['خودکار', 'ویدئو و صدا', 'کتاب و جزوه', 'رسانه و متن', 'همهٔ فایل‌های پشتیبانی‌شده']
MODE_TYPES = [None, VIDEO | AUDIO, READING, VIDEO | AUDIO | READING, SUPPORTED]


def ext(rel):
    return PureWindowsPath(rel).suffix.lower()[1:]


def kind(rel):
    e = ext(rel)
    return ('ویدئو' if e in VIDEO else 'صدا' if e in AUDIO else 'متن' if e in READING
            else 'زیرنویس' if e in SUBTITLES else 'فایل تمرین' if rel else 'تمرین')


def file_title(rel):
    # Separate the extension from bidirectional names without changing the actual path.
    path = PureWindowsPath(rel)
    return '\u2068'+path.stem+'\u2069   ·   \u200e'+path.suffix[1:].upper()


def natural(s):
    return tuple((0,int(x)) if x.isdecimal() else (1,x.casefold())
                 for x in re.split(r'(\d{1,200})', s))


def local_path(value):
    win = PureWindowsPath(value)
    if (not win.is_absolute() or not re.fullmatch(r'[a-zA-Z]:',win.drive)
            or '..' in win.parts or ':' in str(win)[2:] or '\0' in value):
        raise ValueError('یک پوشهٔ محلی با نشانی کامل انتخاب کن.')
    if os.name == 'nt':
        import ctypes
        if ctypes.windll.kernel32.GetDriveTypeW(str(win.anchor)) == 4:
            raise ValueError('پوشه را از یک دیسک محلی انتخاب کن.')
    return Path(win)


def safe_relative(rel):
    p = PureWindowsPath(rel)
    if (not p.parts or p.anchor or '..' in p.parts or ':' in rel or '\0' in rel
            or p.as_posix()!=rel or ext(rel) not in SUPPORTED
            or any(x.rstrip(' .')!=x or os.path.isreserved(x) for x in p.parts)):
        raise ValueError('نشانی فایل معتبر نیست.')


def resolve_file(root, rel):
    safe_relative(rel)
    base = local_path(root).resolve(strict=True)
    target = (base/rel).resolve(strict=True)
    if not target.is_relative_to(base) or not target.is_file() or ext(target)!=ext(rel):
        raise ValueError('فایل در پوشهٔ انتخابی نیست.')
    return target


def scan(path, cancelled=lambda: False):
    """Return relative paths, ignored count and unreadable count. Never follow links."""
    base = local_path(path)
    if not base.name or base.is_symlink() or base.is_junction() or not base.is_dir():
        raise ValueError('خود پوشهٔ آموزش را انتخاب کن. دسترسی به این مسیر ممکن نیست.')
    stack = [base]
    files = []
    ignored = errors = 0
    while stack:
        folder = stack.pop()
        if cancelled():
            return None
        try:
            with os.scandir(folder) as children:
                for entry in children:
                    if cancelled():
                        return None
                    try:
                        attrs = getattr(entry.stat(follow_symlinks=False),'st_file_attributes',0)
                        if (entry.name.startswith('.') or entry.is_symlink() or attrs & (2|4|1024)
                                or entry.name.lower() in ('node_modules','__pycache__','venv','__macosx')):
                            ignored += 1
                            continue
                        f = Path(entry.path)
                        if entry.is_dir(follow_symlinks=False):
                            stack.append(f)
                        elif entry.is_file(follow_symlinks=False) and ext(entry.name) in SUPPORTED:
                            rel = f.relative_to(base).as_posix()
                            safe_relative(rel)
                            files.append(rel)
                        else:
                            ignored += 1
                    except (ValueError, OSError):
                        errors += 1
        except OSError:
            errors += 1
    files.sort(key=lambda item: tuple(natural(x) for x in item.split('/')))
    return files, ignored, errors


def classify(files, mode):
    types = MODE_TYPES[mode]
    if not mode:
        types = next((t for t in (VIDEO|AUDIO, READING, SUPPORTED-SUBTITLES)
                      if any(ext(f) in t for f in files)), set())
    return [f for f in files if ext(f) in types]


def manual_lines(raw):
    rows = []
    for line in raw.splitlines():
        parts = [s.strip() for s in re.split('[<>]',line) if s.strip()]
        if parts:
            rows.append((' / '.join(parts[:-1]), parts[-1]))
    return rows
