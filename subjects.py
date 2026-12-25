"""Offline lesson emblem choices. All identifiers are local, never paths from settings."""
import re
import unicodedata
TITLES = {
    'auto':'تشخیص از روی نام', 'books':'کتاب', 'home':'معماری', 'idea':'ایده', 'video':'فیلم', 'target':'هدف',
    'study':'هوش مصنوعی', 'code':'برنامه‌نویسی', 'maths':'ریاضی',
    'stats':'آمار و احتمال', 'campus':'دانشگاه', 'school':'مدرسه',
    'english':'انگلیسی', 'craft':'مهارت فنی', 'power':'برق', 'thermal':'ترمودینامیک',
}
# Specific terms before general levels such as school or university.
TERMS = {
    'home':'معماری|معمار|طراحی داخلی|نقشه کشی|اتوکد|رویت|architecture|architectural|autocad|revit|sketchup|interior design|bim',
    'thermal':'ترمودینامیک|ترمو دینامیک|گرماشناسی|انتقال حرارت|انتروپی|آنتروپی|آنتالپی|مکانیک سیالات|thermodynamics|thermodynamic|heat transfer|entropy|enthalpy|carnot|heat engine',
    'power':'برق|برقی|الکتریکی|الکتریسیته|الکترونیک|سیم کشی|ولتاژ|مدارهای الکتریکی|مدارهای الکترونیکی|الکترونیکی|مدار الکتریکی|electricity|electrical|electronics|wiring|voltage|electric circuit|circuits|electrician',
    'english':'زبان انگلیسی|انگلیسی|آیلتس|تافل|مکالمه انگلیسی|گرامر|لغات انگلیسی|english|ielts|toefl|esl|english grammar|vocabulary',
    'stats':'آمار|احتمال|احتمالات|واریانس|بیز|آزمون فرض|probability|statistics|statistical|variance|hypothesis testing|bayes',
    'maths':'ریاضی|ریاضیات|حسابان|جبر|هندسه|مثلثات|مشتق|انتگرال|ماتریس|معادلات|math|maths|mathematics|algebra|calculus|geometry|trigonometry|derivatives|linear systems',
    'study':'هوش مصنوعی|یادگیری عمیق|یادگیری ماشین|مدل زبانی|شبکه عصبی|پایتورچ|عامل هوشمند|ai|ml|llm|llms|mcp|agents|machine learning|deep learning|artificial intelligence|pytorch|neural networks|embeddings|rag|cnn|prompt engineering|tensorflow',
    'code':'پایتون|برنامه نویسی|برنامهنویسی|کدنویسی|کد نویسی|جاوااسکریپت|جاوا|سی شارپ|python|coding|programming|javascript|java script|typescript|type script|java|html|sql|numpy|pandas|matplotlib|django|flask|css',
    'craft':'مهارت فنی|فنی|مهارت|نجاری|تعمیرات|مکانیک خودرو|جوشکاری|تراشکاری|تأسیسات|تاسیسات|خیاطی|carpentry|woodworking|welding|mechanic|plumbing|vocational|repair|workshop',
    'school':'مدرسه|دبیرستان|هنرستان|دبیرستانی|متوسطه|ابتدایی|کنکور|دهم|یازدهم|دوازدهم|school|highschool|secondary school',
    'campus':'دانشگاه|دانشگاهی|دانشکده|کارشناسی|دانشجو|دکتری|university|college|undergraduate|campus',
}


def normalized(text):
    text = unicodedata.normalize('NFKC',text).casefold().translate(str.maketrans('يك','یک'))
    text = ''.join(c for c in text if unicodedata.category(c)!='Mn')
    return ' '+' '.join(re.findall(r'[^\W_]+',text))+' '


def match(text):
    value = normalized(text) + normalized(re.sub(r'(?<=[a-z])(?=[A-Z])',' ',text))
    if re.search(r'(?i)(?<!\w)c(?:\+\+|#)(?!\w)',text):
        return 'code'
    for name, phrases in TERMS.items():
        for word in phrases.split('|'):
            if ' '+word+' ' in value:
                return name
    return None
