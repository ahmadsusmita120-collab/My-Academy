"""Render a single, portable Persian HTML guide using the in-app text."""
from base64 import b64encode
from html import escape
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from guide_content import TOPICS,QUICK,QUICK_STEPS,PICTURES,RELATED,STARTS


def fa(value):
    return str(value).translate(str.maketrans('0123456789','۰۱۲۳۴۵۶۷۸۹'))


def encode(path):
    return b64encode((ROOT/path).read_bytes()).decode('ascii')


def render():
    toc,body = [],[]
    for n,(key,topic) in enumerate(TOPICS.items(),1):
        toc.append(f'<a href="#{key}" data-words="{escape(topic.aliases)}"><b>{fa(n)}</b> {topic.name}</a>')
        steps = ''.join(f'<li>{escape(step)}</li>' for step in topic.steps)
        picture=''
        if key in PICTURES and key!='start':
            src=encode('assets/guide/'+PICTURES[key]+'.png')
            picture=f'<details class="example"><summary>مثال تصویری</summary><img loading="lazy" class="screen" alt="{escape(topic.question)}" src="data:image/png;base64,{src}"></details>'
        links=''.join(f'<a href="#{k}">{TOPICS[k].name}</a>' for k in RELATED[key])
        body.append(f'''<article id="{key}"><header><img width="46" height="46" alt="" src="data:image/png;base64,{encode('assets/'+topic.icon+'.png')}">
        <div><small>{fa(n)} / {topic.name}</small><h2>{topic.question}</h2></div></header>
        <p class="quick">{escape(QUICK[key])}</p>{picture}
        <ol>{steps}</ol><aside class="{key}">{topic.tip}</aside><div class="links">{links}</div>
        <a href="#toc" class="up">بازگشت به فهرست ↑</a></article>''')
    template = '''<!doctype html><html dir="rtl" lang="fa"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1"><title>اولین درس من • راهنمای آکادمی من</title>
<style>
@font-face{font-family:V;src:url(data:font/ttf;base64,@@FONT@@)}
.links{display:flex;flex-wrap:wrap;gap:8px;margin-top:12px}
:root{--surface:white;--paper:#f6f7f9;--ink:#152436;--accent:#08695f;--tint:#e7f4f0;--edge:#e1e7ed;--soft:#f4f6f9;--primary:#087062;--action:white;--warning:#fff4e2;--caution:#824907;--radius:14px}
*{box-sizing:border-box}
body{background:var(--paper);color:var(--ink);font:18px/1.92 V,Tahoma,sans-serif;margin:0}
main{max-width:854px;margin:auto;padding:18px}
section,article{padding:clamp(16px,5vw,35px);border:1px solid var(--edge);border-radius:var(--radius);background:var(--surface);margin:16px 0}
.hero{border-inline-start:4px solid var(--primary)}
.links a,.example summary{font-weight:bold;background:var(--tint);color:var(--accent);padding:7px 12px;border-radius:9px;font-size:16px}
.hero .links a:first-child{background:var(--primary);color:var(--action)}
.quick{font-weight:bold;color:var(--accent);padding:14px 0}
summary{cursor:pointer}
input{width:100%;margin:12px 0 18px;font:inherit;color:inherit;background:var(--soft);border:1px solid var(--edge);border-radius:9px;padding:8px 14px}
input::placeholder{color:inherit;opacity:.73}
article,p,li{overflow-wrap:anywhere}
nav [hidden]{display:none}
h1,h2,p{margin:0}h2{font-size:23px}h1{font-size:clamp(24px,5vw,38px)}small,b{font-weight:bold;color:var(--accent)}
header{display:flex;gap:16px;align-items:center}nav{display:grid;grid-template-columns:1fr 1fr;gap:7px}
nav a,aside{padding:10px 15px;background:var(--soft);border-radius:9px}a{color:var(--accent);text-decoration:none}a:hover{text-decoration:underline}
a.up{display:inline-block;font-size:.86em;margin-top:9px}b{margin-left:6px}
article:target,:focus-visible{outline:2px solid var(--accent);outline-offset:2px}aside.backup{background:var(--warning);color:var(--caution)}
li{margin:8px 0;padding-right:4px}li::marker{color:var(--accent);font-weight:bold}ol{list-style-type:persian;padding-right:27px}
.screen{width:100%;border-radius:12px;margin:10px 0 0}bdi{direction:ltr;display:inline-block;overflow-wrap:anywhere;color:var(--accent)}details{font-size:14px}
@media screen and (prefers-color-scheme:dark){
:root{color-scheme:dark;--paper:#0d1b32;--ink:#fafbff;--accent:#87f4dd;--tint:#22d7c32e;--surface:#11223eb0;--edge:#b9deff35;--soft:#cae3ff1c;--primary:#ffb564;--action:#13202c;--warning:#ffac4824;--caution:#ffda94;--radius:19px}
body{background:radial-gradient(ellipse at 2% 12%,#a03f36,transparent 37%),radial-gradient(ellipse at 18% 99%,#154c88,transparent 39%),radial-gradient(ellipse at 87% 90%,#006663,transparent 42%),radial-gradient(ellipse at 84% 4%,#0b435c,transparent 42%),var(--paper);background-attachment:fixed}
section,article{background:linear-gradient(130deg,#d2e7ff15,transparent 240px),var(--surface);backdrop-filter:blur(20px);box-shadow:inset 0 1px #effaff26}
.hero .links a[href="#folders"]{background:#54d9c8;color:var(--action)}
.hero .links a[href="#paper"]{background:#85bfff;color:var(--action)}
.hero .links a[href="#school"]{background:#ff997b;color:var(--action)}
}
@media(max-width:550px){main{padding:9px}nav{grid-template-columns:1fr}body{font-size:16px}h2{font-size:20px}header{gap:8px}}
@page{size:A4;margin:14mm}@media print{body{font-size:11pt;line-height:1.7;background:white}main{padding:0}section,article{margin:0;padding:14px;break-inside:avoid}a.up,#toc,details{display:none}.hero{background:white;color:#163945}.hero small{color:#096558}h2{font-size:16pt}.screen{max-height:106mm;object-fit:contain}li{margin:5px 0}}
</style></head><body><main>
<section class="hero"><small>My Academy • آکادمی من • راهنمای فارسی ویندوز</small><h1>شروع در سه قدم</h1>
<p>@@STEPS@@</p><div class="links">@@ROUTES@@<a href="#toc">همهٔ موضوع‌ها</a></div></section>
<section id="toc"><h2>کجای کار هستی؟</h2><input placeholder="جست‌وجو، مثلاً عقب افتادم یا ثبت صفحه" type="search" aria-label="جست‌وجوی راهنما" id="search" hidden><nav>@@NAV@@</nav><p id="missing" hidden>عبارت کوتاه‌تری بنویس یا جست‌وجو را پاک کن.</p></section>
<section><h2>برنامه را چطور باز کنم؟</h2>
<ol><li>روی فایل فشردهٔ ویندوز با پسوند <bdi>ZIP</bdi> کلیک راست کن. «استخراج همه» یا <bdi>Extract All</bdi> را بزن. محل را انتخاب کن و «استخراج» را بزن.</li>
<li>پوشهٔ بازشده و بعد پوشهٔ <bdi>My-Academy</bdi> را باز کن. روی <bdi>My-Academy.exe</bdi> دو بار کلیک کن. ممکن است ویندوز پسوند <bdi>.exe</bdi> را نشان ندهد.</li>
<li>اگر خطای <bdi>MSVCP140</bdi> یا <bdi>VCRUNTIME140</bdi> دیدی، پیش‌نیاز <bdi>Microsoft Visual C++ v14 x64</bdi> را از نشانی رسمی داخل <bdi>QUICKSTART_FA.txt</bdi> بگیر و نصب کن.</li>
<li>پوشهٔ <bdi>_internal</bdi> را کنار برنامه نگه دار. وارد حسابی نمی‌شوی و اینترنت هم لازم نیست. اگر نسخهٔ قبلی عمومی باز است، اول آن را ببند.</li></ol>
<p>برای دورهٔ آموزشی «ساخت اولین مسیر»، برای کتاب و جزوه «شروع مطالعه» و برای مدرسه یا دانشگاه «برنامهٔ درسی» را انتخاب کن. نام نمایشی اختیاری است. با «راهنمای استفاده» یا کلید <bdi>F1</bdi> راهنمای همان بخش را ببین.</p>
<img class="screen" alt="صفحهٔ آغاز و دکمهٔ ساخت اولین مسیر" src="data:image/png;base64,@@SCREEN@@"></section>
@@BODY@@
<details><summary>مجوز متن و تصاویر</summary><div dir="ltr" style="white-space:pre-wrap">@@MIT@@</div>
<div dir="auto" style="white-space:pre-wrap">@@ART@@</div></details>
<details><summary>مجوز قلم وزیرمتن</summary><div dir="ltr">@@LICENSE@@</div></details></main>
<script>
const q=document.getElementById('search'), missing=document.getElementById('missing');
const norm=s=>s.toLowerCase().replaceAll('ي','ی').replaceAll('ك','ک').replace(/[۰-۹]/g,x=>String(x.charCodeAt(0)-1776)).replace(/[ َُِّ‌]/g,'');
const entries=Array.from(document.querySelectorAll('nav a'),a=>{
  const article=document.getElementById(a.hash.slice(1));
  const name=norm(a.textContent.replace(/^[۰-۹]+/,''));
  const words=norm(a.dataset.words+' '+Array.from(article.querySelectorAll('h2,.quick,li,aside')).map(el=>el.textContent).join(' ')+' '+name);
  return {a,words,name,aliases:norm(a.dataset.words)};
});
let visible=entries.slice();
q.hidden=false;
q.oninput=()=>{
  const terms=q.value.trim().split(/ +/).map(norm).filter(Boolean);
  const phrase=terms.join('');
  const score=e=>terms.reduce((s,t)=>s+8*e.name.includes(t)+4*e.name.startsWith(t)+2*e.aliases.includes(t),
    terms.length>1&&e.aliases.includes(phrase)?16:0);
  visible=entries.filter(e=>terms.every(t=>e.words.includes(t))).sort((a,b)=>score(b)-score(a));
  for(const entry of entries) entry.a.hidden=!visible.includes(entry);
  for(const entry of visible) entry.a.parentElement.append(entry.a);
  missing.hidden=visible.length>0;
};
q.onkeydown=e=>{if(e.key==='Enter'&&visible.length)visible[0].a.click()};
</script></body></html>'''
    return (template.replace('@@SCREEN@@',encode('docs/welcome.png')).replace('@@NAV@@',''.join(toc))
            .replace('@@STEPS@@','   '.join(fa(i)+'  '+step for i,step in enumerate(QUICK_STEPS,1)))
            .replace('@@ROUTES@@',''.join(f'<a href="#{k}">{name}</a>' for _,_,name,_,_,k in STARTS))
            .replace('@@BODY@@',''.join(body)).replace('@@FONT@@',encode('assets/Vazirmatn-Regular.ttf'))
            .replace('@@MIT@@',escape((ROOT/'LICENSE').read_text(encoding='utf-8')))
            .replace('@@ART@@',escape((ROOT/'ASSETS.md').read_text(encoding='utf-8')))
            .replace('@@LICENSE@@',escape((ROOT/'assets/OFL.txt').read_text(encoding='utf-8'))))


if __name__=='__main__':
    (ROOT/'docs'/'START-FA.html').write_text(render(),encoding='utf-8',newline='\n')
