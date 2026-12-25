"""Render a single, portable Persian HTML guide using the in-app text."""
from base64 import b64encode
from html import escape
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from guide_content import TOPICS


def fa(value):
    return str(value).translate(str.maketrans('0123456789','۰۱۲۳۴۵۶۷۸۹'))


def encode(path):
    return b64encode((ROOT/path).read_bytes()).decode('ascii')


def render():
    toc,body = [],[]
    for n,(key,topic) in enumerate(TOPICS.items(),1):
        toc.append(f'<a href="#{key}"><b>{fa(n)}</b> {topic.name}</a>')
        steps = ''.join(f'<li>{escape(step)}</li>' for step in topic.steps)
        body.append(f'''<article id="{key}"><header><img width="46" height="46" alt="" src="data:image/png;base64,{encode('assets/'+topic.icon+'.png')}">
        <div><small>{fa(n)} / {topic.name}</small><h2>{topic.question}</h2></div></header>
        <ol>{steps}</ol><aside class="{key}">{topic.tip}</aside>
        <a href="#toc" class="up">بازگشت به فهرست ↑</a></article>''')
    template = '''<!doctype html><html dir="rtl" lang="fa"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1"><title>اولین درس من • راهنمای آکادمی من</title>
<style>
@font-face{font-family:V;src:url(data:font/ttf;base64,@@FONT@@)}
*{box-sizing:border-box}body{background:#ecf4f5;color:#14323f;font:18px/1.92 V,Tahoma,sans-serif;margin:0}
main{max-width:854px;margin:auto;padding:18px}section,article{padding:clamp(16px,5vw,35px);border-radius:20px;background:white;margin:16px 0}
.hero{background:linear-gradient(125deg,#126560,#10273c);color:white}.hero small{color:#ffda9e}
h1,h2,p{margin:0}h2{font-size:23px}h1{font-size:clamp(24px,5vw,38px)}small,b{font-weight:bold;color:#086a62}
header{display:flex;gap:16px;align-items:center}nav{display:grid;grid-template-columns:1fr 1fr;gap:7px}
nav a,aside{padding:10px 15px;background:#eaf5f2;border-radius:10px}a{color:#04625b;text-decoration:none}a:hover{text-decoration:underline}
a.up{display:inline-block;font-size:.86em;margin-top:9px}b{margin-left:6px}article:target{outline:2px solid teal}aside.backup{background:#fff1d9;color:#754609}
li{margin:8px 0;padding-right:4px}li::marker{color:#077269;font-weight:bold}ol{list-style-type:persian;padding-right:27px}
.screen{width:100%;border-radius:12px;margin:10px 0 0}bdi{direction:ltr;display:inline-block;overflow-wrap:anywhere;color:#0a6563}details{font-size:14px}
@media(max-width:550px){main{padding:9px}nav{grid-template-columns:1fr}body{font-size:16px}h2{font-size:20px}header{gap:8px}}
@page{size:A4;margin:14mm}@media print{body{font-size:11pt;line-height:1.7;background:white}main{padding:0}section,article{margin:0;padding:14px;break-inside:avoid}a.up,#toc,details{display:none}.hero{background:white;color:#163945}.hero small{color:#096558}h2{font-size:16pt}.screen{max-height:106mm;object-fit:contain}li{margin:5px 0}}
</style></head><body><main>
<section class="hero"><small>My Academy • آکادمی من • راهنمای فارسی ویندوز</small><h1>بیا اولین درس را شروع کنیم</h1>
<p>برای تمرین فقط یک اسم و یک درس کافی است. اگر فیلم یا کتاب هم نداری، می‌توانی همین حالا شروع کنی.</p></section>
<section><h2>برنامه را چطور باز کنم؟</h2>
<ol><li>روی فایل فشردهٔ ویندوز با پسوند <bdi>ZIP</bdi> کلیک راست کن. «استخراج همه» یا <bdi>Extract All</bdi> را بزن. محل را انتخاب کن و «استخراج» را بزن.</li>
<li>پوشهٔ بازشده و بعد پوشهٔ <bdi>My-Academy</bdi> را باز کن. روی <bdi>My-Academy.exe</bdi> دو بار کلیک کن. ممکن است ویندوز پسوند <bdi>.exe</bdi> را نشان ندهد.</li>
<li>اگر خطای <bdi>MSVCP140</bdi> یا <bdi>VCRUNTIME140</bdi> دیدی، پیش‌نیاز <bdi>Microsoft Visual C++ v14 x64</bdi> را از نشانی رسمی داخل <bdi>QUICKSTART_FA.txt</bdi> بگیر و نصب کن.</li>
<li>پوشهٔ <bdi>_internal</bdi> را کنار برنامه نگه دار. وارد حسابی نمی‌شوی و اینترنت هم لازم نیست. اگر نسخهٔ قبلی عمومی باز است، اول آن را ببند.</li></ol>
<p>اگر صفحهٔ زیر را دیدی، آماده‌ای. اگر دوست داری در «نام شما» اسم خودت را بنویس. با نوشتن رضا، عنوان به «آکادمی رضا» تغییر می‌کند. «ساخت اولین مسیر» را بزن. برای راهنمای همان صفحه روی «راهنمای استفاده» یا کلید <bdi>F1</bdi> بزن.</p>
<img class="screen" alt="صفحهٔ آغاز و دکمهٔ ساخت اولین مسیر" src="data:image/png;base64,@@SCREEN@@"></section>
<section id="toc"><h2>کجای کار هستی؟</h2><nav>@@NAV@@</nav></section>
@@BODY@@
<details><summary>مجوز متن و تصاویر</summary><div dir="ltr" style="white-space:pre-wrap">@@MIT@@</div>
<div dir="auto" style="white-space:pre-wrap">@@ART@@</div></details>
<details><summary>مجوز قلم وزیرمتن</summary><div dir="ltr">@@LICENSE@@</div></details></main></body></html>'''
    return (template.replace('@@SCREEN@@',encode('docs/welcome.png')).replace('@@NAV@@',''.join(toc))
            .replace('@@BODY@@',''.join(body)).replace('@@FONT@@',encode('assets/Vazirmatn-Regular.ttf'))
            .replace('@@MIT@@',escape((ROOT/'LICENSE').read_text(encoding='utf-8')))
            .replace('@@ART@@',escape((ROOT/'ASSETS.md').read_text(encoding='utf-8')))
            .replace('@@LICENSE@@',escape((ROOT/'assets/OFL.txt').read_text(encoding='utf-8'))))


if __name__=='__main__':
    (ROOT/'docs'/'START-FA.html').write_text(render(),encoding='utf-8',newline='\n')
