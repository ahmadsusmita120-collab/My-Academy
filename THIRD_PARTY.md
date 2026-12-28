# My Academy 2.0.5 | اعلان اجزای همراه

© 2026 FARZIFY. [MIT برای کد و متن](LICENSE) و [شرایط جداگانه برای نام و تصاویر](ASSETS.md) فقط ناظر بر بخش‌های متعلق به FARZIFY هستند. هیچ‌یک از مجوزهای وابستگی‌ها با MIT جایگزین نمی‌شود. نسخهٔ ویندوز، متن اعلان‌ها و سورس‌های زیر را در پوشهٔ مجاور فایل اجرایی قرار می‌دهد.

## رابط و تقویم

- Qt 6.12.1 متعلق به The Qt Company Ltd و مشارکت‌کنندگان، شامل Core، Gui، Widgets، Network، Svg، افزونه‌های ویندوز، فرمت‌های تصویر و ترجمه‌ها، با اتصال پویا عرضه شده است. PySide6 Essentials و Shiboken6 نسخهٔ 6.12.1 نیز از پروژهٔ Qt for Python هستند. برای اجزای یادشده از گزینهٔ LGPL نسخهٔ ۳ استفاده می‌کنیم. متن‌های [LGPLv3](licenses/LGPL-3.0.txt) و [GPLv3](licenses/GPL-3.0.txt) همراه‌اند. [شرایط Qt](https://www.qt.io/development/open-source-lgpl-obligations) و [مجوزهای Qt for Python](https://doc.qt.io/qtforpython-6/licenses.html) در دسترس‌اند.
- فایل licenses/Qt-NOTICES.txt شامل اعلان‌های گردآوری‌شده از سورس همان نسخه است. فهرست شامل برخی مؤلفه‌های اختیاری و مخصوص پلتفرم‌های دیگر نیز هست. هر بخش مجوز اصلی خود را دارد.
- This software is based in part on the work of the Independent JPEG Group.
- [jalali_core 1.0.1](https://pypi.org/project/jalali-core/1.0.1/) تحت LGPL نسخهٔ ۲٫۱ یا بالاتر است. متن در licenses/jalali_core.txt و سورس کامل استفاده‌شده با اعلان پدیدآورندگان در `_internal/jalali_core/__init__.py` قرار دارد.
- [jdatetime 6.1.1](https://pypi.org/project/jdatetime/6.1.1/) اثر Milad Rastian با مجوز پایتون است. اعلان در licenses/jdatetime.txt و متن مجوز در licenses/Python.txt است.

## خوانشگر PDF

- [pypdfium2 5.16.1](https://pypi.org/project/pypdfium2/5.16.1/) با PDFium 161.0.8216.0 از wheel ویندوز x64 عرضه می‌شود. فایل باینری در `_internal/pypdfium2_raw/pdfium.dll` و شناسهٔ هر دو نسخه در `version.json` ماژول‌هایشان است. متن‌های BSD-3-Clause و Apache-2.0 و اعلان‌های مؤلفه‌های همراه از همان توزیع در `licenses/pdfium` نگهداری شده‌اند.
- SHA-256 فایل `pypdfium2-5.16.1-py3-none-win_amd64.whl` برابر `90e3484ee3eec10daddf2d1509e7d7bd06e845437b76941e870720633df13391` است. شناسهٔ سورس موتور در بسته `5f9b5daac01fad24c0d6604d120922ce10a7b910` است. [کد اتصالات](https://github.com/pypdfium2-team/pypdfium2) و [سورس PDFium](https://pdfium.googlesource.com/pdfium/+/5f9b5daac01fad24c0d6604d120922ce10a7b910/) در اختیار سازنده‌اند.

## سورس کتابخانه‌ها و نحوهٔ جایگزینی

سورس نسخه‌های توزیع‌شدهٔ Qt و اتصالات پایتون، بدون تغییر، در `licenses/sources` داخل ZIP ویندوز است. در [فهرست اثر انگشت](licenses/Qt-SHA256.txt) مقدار SHA-256 هر فایل ثبت شده است. منبع اصلی آن‌ها به ترتیب [qtbase](https://download.qt.io/official_releases/qt/6.12/6.12.1/submodules/qtbase-everywhere-src-6.12.1.tar.xz)، [qtsvg](https://download.qt.io/official_releases/qt/6.12/6.12.1/submodules/qtsvg-everywhere-src-6.12.1.tar.xz)، [qtimageformats](https://download.qt.io/official_releases/qt/6.12/6.12.1/submodules/qtimageformats-everywhere-src-6.12.1.tar.xz)، [qttranslations](https://download.qt.io/official_releases/qt/6.12/6.12.1/submodules/qttranslations-everywhere-src-6.12.1.tar.xz) و [pyside-setup شامل Shiboken](https://download.qt.io/official_releases/QtForPython/pyside6/PySide6-6.12.1-src/pyside-setup-everywhere-src-6.12.1.tar.xz) است. این آرشیوها حاوی اسکریپت‌های ساخت و اعلان‌های اصلی هستند. استخراج آن‌ها برای اجرای برنامه لازم نیست.

برای استفادهٔ شخصی، اصلاح این کتابخانه‌ها، مهندسی معکوس برای اشکال‌زدایی تغییرات و اجرای نسخهٔ سازگار تغییر‌یافته، محدودیتی از سوی FARZIFY وجود ندارد. برنامه در زمان اجرا امضا یا اثر انگشت کتابخانه‌ها را کنترل نمی‌کند.

۱. برنامه را ببندید و پوشهٔ استخراج‌شده را برای آزمایش کپی کنید. از داده‌ها نیز پشتیبان بگیرید.

۲. در نسخهٔ کپی، DLLها، افزونه‌ها یا فایل‌های PYD را در `_internal/PySide6` و `_internal/shiboken6` با ساخت سازگار Windows x64 و رابط دودویی سازگار جایگزین کنید. ساختار پوشه‌ها را نگه دارید. برای تغییر کد پایتون، فایل `__init__.py` در همان دو پوشه و در `_internal/jalali_core` قابل جایگزینی است. فایل اجرایی نیازی به بازسازی ندارد.

۳. در پوشهٔ کپی دستور `.\My-Academy.exe --verify-ui` را اجرا کنید. این آزمون دادهٔ موقت می‌سازد. برای بازگشت، دوباره از پوشهٔ اصلی اجرا کنید.

## اجزای دیگر

- [CPython 3.13.7](https://www.python.org/downloads/release/python-3137/) با مجوز PSF و اعلان‌های همراه در licenses/Python.txt و licenses/CPython-components.txt است. اعلان Unicode در licenses/Unicode-3.0.txt آمده است. فایل‌های libffi و bzip2 در اعلان پایتون پوشش داده شده‌اند. برای OpenSSL 3.0.16، zlib 1.3.1 و liblzma از XZ Utils 5.2.5 به ترتیب licenses/openssl.txt، licenses/zlib.txt و licenses/xz.txt را ببینید. [SQLite 3.50.4](https://www.sqlite.org/copyright.html) در مالکیت عمومی است.
- [راه‌انداز PyInstaller 6.22.3](https://pyinstaller.org/en/stable/license.html) بدون تغییر با استثنای Bootloader توزیع می‌شود. متن در licenses/PyInstaller.txt و licenses/GPL-2.0-only.txt است. ابزارهای صرفاً مخصوص ساخت در requirements.txt ثبت شده‌اند.
- [Vazirmatn](https://github.com/rastikerdar/vazirmatn) اثر پدیدآورندگان قلم وزیرمتن تحت SIL Open Font License 1.1 است. متن در سورس در assets/OFL.txt، در راهنمای HTML و در بستهٔ ویندوز در licenses/Vazirmatn.txt آمده است.
- فایل جداگانهٔ زمان اجرای Microsoft Visual C++ یا UCRT در بسته توزیع نمی‌شود. برای دستگاه فاقد پیش‌نیاز از [نصاب رسمی x64](https://aka.ms/vc14/vc_redist.x64.exe) استفاده کنید. حقوق اجزای مایکروسافت مشمول شرایط خود مایکروسافت است. [راهنمای توزیع مایکروسافت](https://learn.microsoft.com/en-us/cpp/windows/redistributing-visual-cpp-files) را ببینید.

برای بازتوزیع همین نسخه، ZIP کامل شامل متن مجوزها، اعلان‌ها و سورس‌های همراه را حفظ کنید. اگر کتابخانه‌ای را تغییر می‌دهید یا نسخه‌ای را عوض می‌کنید، سورس متناظر، تغییرات، اعلان‌ها و شرایط همان نسخه را بازبینی کنید.
