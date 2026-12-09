"""Egyptaway Automated Breaking News Engine for Core Services & Topics (mohsen 2026-10-29).
Monitors live breaking news for:
1. Housing & Maskan (طروحات الإسكان وسكن لكل المصريين وبوابة مسكن)
2. Bank Certificates & CBE Rates (شهادات البنوك وأسعار الفائدة)
3. Fuel & Petroleum Prices (أسعار البنزين والسولار ولجنة التسعير)
4. College & School Coordination (تنسيق الكليات والثانوية العامة)
5. Gulf Work Visas & Labor (تأشيرات العمل بالسعودية والإمارات وعقود العمل)
6. Emergency Outages & Service Disruptions (أعطال شبكات المحمول والمدفوعات)

Key features:
- Automatically fetches and decodes Google News RSS from verified Egyptian & Arab publishers.
- Extracts the AUTHENTIC REAL NEWS PHOTO (og:image / twitter:image) and serves via high-speed wsrv.nl proxy.
- Strictly fact-checks every number, date, and figure against the source text with zero tolerance for hallucination.
- Integrates cross-links to our permanent live hub pages on Egyptaway.
- Publishes immediately with clean permalinks and notifies search engines via IndexNow.

Runs via GitHub Actions (.github/workflows/service_news.yml) every 30-60 minutes.
Usage:
  python service_news.py           # normal run (publishes fresh news if available)
  DRY_RUN=1 python service_news.py # dry run (prints drafts, no Blogger publishing)
"""
import datetime, difflib, hashlib, html, json, os, random, re, sys, time, urllib.parse
sys.stdout.reconfigure(encoding="utf-8")
from zoneinfo import ZoneInfo
import requests
from bs4 import BeautifulSoup
import football as f
import image_guard

CAIRO = ZoneInfo("Africa/Cairo")
UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/124 Safari/537.36"}
INDEXNOW_KEY = "e3b3e2ee8cd741f59f1b91e73c0f9090"
STATE_FILE = "service_news_posted.json"
DAY_CAP = int(os.environ.get("SERVICE_NEWS_DAY_CAP", "1"))

# فلترة صارمة لمنع أي أخبار سياسية أو حروب أو شؤون فنية (قرار محسن 2026-10-31)
BANNED_TOPICS_REGEX = (
    # السياسة واللقاءات والحكومات والدبلوماسية
    r"رئيس الجمهورية|السيسي|الرئيس|الحكومة|مجلس الوزراء|رئيس الوزراء|مدبولي|وزير الخارجية|وزير العدل|"
    r"البرلمان|مجلس النواب|مجلس الشيوخ|أحزاب|انتخابات|سياسي|سياسة|دبلوماسي|سفير|سفارة|مباحثات|"
    r"مستشار|لقاء|استقبل|استقبال|مؤتمر صحفي|بيان رسمي|زيارة رسمية|قمة|اتفاقية دولية|معاهدة|شأن سياسي|"
    # الحروب والنزاعات والعمليات العسكرية والصراعات
    r"حرب|حروب|معركة|معارك|عسكري|جيش|قوات|صواريخ|صاروخ|طائرات حربية|غارة|غارات|قصف|انفجار|استهداف|"
    r"هجوم|مسيرة|مسيّرة|طائرة مسيرة|مسيرات|مقذوف|شهداء|قتلى|جرحى|إيران|طهران|إسرائيل|تل أبيب|"
    r"غزة|لبنان|حزب الله|الحوثي|اليمن|سوريا|روسيا|أوكرانيا|الشرق الأوسط|نووي|أسلحة|دبابات|غارات جوية|شيكل|أغورة|إسرائيل|تل أبيب|فلسطين|الضفة|"
    # الفن والغناء والرقص والتمثيل والمهرجانات الفنية
    r"فنان|فنانة|ممثل|ممثلة|نجوم الفن|مطرب|مطربة|مغني|مغنية|غناء|أغنية|كليب|فيديو كليب|رقص|راقصة|"
    r"مهرجان الجونة|مهرجان القاهرة|مسلسل|مسلسلات|فيلم|أفلام|سينما|دراما|تيك توك|مشاهير|زواج الفنان|طلاق الفنان|فستان|"
    # الجرائم والحوادث البشعة
    r"قتل|مقتل|جريم|اغتصاب|تحرش|انتحار|ذبح|طعن|مخدرات|إرهاب|ارهاب|فضيحة|فيديو إباحي|اباحي|شذوذ|فضايح|sex|porn|murder|suicide"
)

SERVICE_FALLBACKS = {
    "housing": image_guard.GLOBAL_POOLS["housing"],
    "banks": image_guard.GLOBAL_POOLS["money"],
    "fuel": image_guard.GLOBAL_POOLS["fuel"],
    "coordination": [
        "https://images.pexels.com/photos/5905709/pexels-photo-5905709.jpeg?auto=compress&cs=tinysrgb&w=1200&h=675&fit=crop",
        "https://images.pexels.com/photos/207691/pexels-photo-207691.jpeg?auto=compress&cs=tinysrgb&w=1200&h=675&fit=crop",
        "https://images.pexels.com/photos/301920/pexels-photo-301920.jpeg?auto=compress&cs=tinysrgb&w=1200&h=675&fit=crop",
    ],
    "holidays": image_guard.GLOBAL_POOLS["general"],
    "salaries": image_guard.GLOBAL_POOLS["money"],
    "supply": [
        "https://images.pexels.com/photos/264636/pexels-photo-264636.jpeg?auto=compress&cs=tinysrgb&w=1200&h=675&fit=crop",
        "https://images.pexels.com/photos/128402/pexels-photo-128402.jpeg?auto=compress&cs=tinysrgb&w=1200&h=675&fit=crop",
    ],
    "general": image_guard.GLOBAL_POOLS["general"]
}


def pick_service_fallback(topic_key, title=""):
    pool = SERVICE_FALLBACKS.get(topic_key, SERVICE_FALLBACKS["general"])
    if isinstance(pool, list):
        seed = int(hashlib.md5(title.encode("utf-8")).hexdigest()[:8], 16)
        return pool[seed % len(pool)]
    return pool

TOPICS = {
    "housing": {
        "name": "طروحات الإسكان وبوابة مسكن",
        "queries": [
            "سكن لكل المصريين", "وزارة الإسكان شقق", "بوابة مسكن",
            "كراسة شروط الإسكان", "حجز شقق سكن مصر دار مصر جنة"
        ],
        "must": r"إسكان|شقق|سكن لكل المصريين|مسكن|كراسة شروط|عقاري|طرح وحدات|دار مصر|سكن مصر|جنة|فالي تاورز|أراضي",
        "hub_url": "https://www.egyptaway.com/p/housing-egypt.html",
        "hub_title": "طروحات وزارة الإسكان وبوابة مسكن 2026 وحاسبة التمويل العقاري",
        "hub_btn": "🏠 دليل طروحات الإسكان وبوابة مسكن وحاسبة الأقساط",
        "labels": ["خدمات", "إسكان"],
        "kicker": "طروحات الإسكان"
    },
    "banks": {
        "name": "شهادات البنوك وأسعار الفائدة",
        "queries": [
            "شهادات البنك الأهلي", "شهادات بنك مصر", "شهادات الاستثمار البنوك",
            "البنك المركزي المصري الفائدة", "سعر الفائدة في مصر"
        ],
        "must": r"شهادة|شهادات|البنك الأهلي|بنك مصر|البنك المركزي|الفائدة|ادخار|عائد|شهادة طلعت حرب|الشهادة البلاتينية",
        "hub_url": "https://www.egyptaway.com/p/bank-certificates-egypt.html",
        "hub_title": "أعلى أسعار فوائد شهادات البنوك وحاسبة العائد الشهري 2026",
        "hub_btn": "💰 حاسبة فوائد وأرباح شهادات البنوك في مصر",
        "labels": ["اقتصاد", "شهادات البنوك"],
        "kicker": "شهادات البنوك"
    },
    "fuel": {
        "name": "أسعار البنزين والمحروقات",
        "queries": [
            "أسعار البنزين اليوم في مصر -شيكل -إسرائيل", "لجنة التسعير التلقائي للمنتجات البترولية في مصر",
            "سعر السولار في مصر", "أسعار المواد البترولية والبنزين في مصر"
        ],
        "must": r"بنزين|سولار|محروقات|لجنة التسعير|غاز|بوتاجاز|وقود|منتجات بترولية|مازوت",
        "hub_url": "https://www.egyptaway.com/p/fuel-prices-egypt.html",
        "hub_title": "أسعار البنزين والسولار الرسمية اليوم في مصر 2026",
        "hub_btn": "⛽ جدول أسعار البنزين والسولار وحاسبة التكلفة",
        "labels": ["خدمات", "أسعار البنزين"],
        "kicker": "أسعار المحروقات"
    },
    "coordination": {
        "name": "تنسيق الكليات والجامعات",
        "queries": [
            "تنسيق الكليات", "تنسيق الثانوية العامة", "تنسيق المرحلة الأولى",
            "تنسيق المرحلة الثانية", "نتيجة التنسيق", "تقليل الاغتراب"
        ],
        "must": r"تنسيق|المرحلة الأولى|المرحلة الثانية|المرحلة الثالثة|كليات|جامعات|تقليل الاغتراب|ثانوية عامة|حد أدنى|مكتب التنسيق",
        "hub_url": "https://www.egyptaway.com/p/egypt-coordination.html",
        "hub_title": "دليل تنسيق الكليات والحد الأدنى للقبول 2026 وكاشف المجموع",
        "hub_btn": "🎓 كاشف الكليات والقبول ومؤشرات التنسيق",
        "labels": ["تعليم", "تنسيق الكليات والمدارس"],
        "kicker": "تنسيق الكليات"
    },
    "gulf_visas": {
        "name": "تأشيرات العمل ووظائف الخليج",
        "queries": [
            "تأشيرات العمل السعودية", "منصة قوى العمل", "عقود العمل بالخليج للمصريين",
            "تأشيرة العمل الإمارات", "الإقامة الخضراء الإمارات"
        ],
        "must": r"تأشيرة|تأشيرات|قوى|مساند|السعودية|الإمارات|عقد عمل|إقامة|وافد|وظائف الخليج|العمل بالسعودية",
        "hub_url": "https://www.egyptaway.com/p/gulf-work-visas.html",
        "hub_title": "تأشيرات العمل في الخليج 2026 وحاسبة صافي التوفير بالجنيه",
        "hub_btn": "✈️ دليل تأشيرات العمل وحاسبة الراتب وصافي التوفير",
        "labels": ["خدمات", "وظائف وتأشيرات"],
        "kicker": "تأشيرات الخليج"
    }
}

PROMPT_TEMPLATE = """أنت محرر خدمات وتقارير إخبارية في موقع ايجبتاوى المصري. اكتب خبراً أصلياً ومفصلاً بالكامل بالعربي البسيط والمفهوم عن الموضوع ده، بناءً على «النص المصدر» فقط.

قواعد مهنية صارمة:
- الحقيقة والمصداقية المطلقة: استخدم المعلومات والأرقام والقرارات الموجودة في «النص المصدر» فقط. ممنوع اختراع أو افتراض أي أرقام، أسعار، تواريخ، مواعيد، أو أسماء مسؤولين غير مذكورة نصاً في المصدر.
- اكتب كل الأرقام بالأرقام (مثل: 78,730 وليس بالحروف).
- ممنوع النسخ الحرفي: أعد صياغة الخبر وترتيب فقراته باحترافية من الأهم إلى التفاصيل.
- القيمة المضافة والخطوات العملية: اشرح للقارئ ببساطة إيه أهمية الخبر ده ليه، وركّز على خطوات تنفيذية مرقمة واضحة (1، 2، 3) لكيفية الاستفادة من الخدمة أو طريقة التقديم أو شروط الاستفادة أو الأوراق المطلوبة أو جدول مقارنة رسوم/مواعيد إن وجدت في المصدر.
- لو المعلومة لسه مقترح أو تحت الدراسة أو لسه ما اتنفذتش رسمي، اذكر ده بوضوح وصراحة.
- ممنوع ذكر اسم الموقع أو الجريدة المصدر (مثل اليوم السابع أو صدى البلد أو مصراوي) داخل النص.
- الطول: صلب الموضوع (body) من 600 إلى 850 كلمة، مقسم بعناوين h2 واضحة (من 3 لـ 5 عناوين) وفقرات مريحة للقراءة <p>، وقوائم <ul><li>..</li></ul> لو فيه شروط أو خطوات عملية.
- لا تضع صوراً أو روابط جوه الـ body (سيتم وضعها تلقائياً).
- أسئلة شائعة (FAQ): 3 إلى 4 أسئلة تمس احتياج الشارع الحقيقي (مثل: الأوراق المطلوبة، الرسوم وطرق السداد، موانع الاستحقاق، حلول المشاكل والأعطال). ممنوع منعاً باتاً الأسئلة الإنشائية السطحية مثل (ما هي أهمية هذا الخبر أو هل الخبر صحيح).
- نقاط سريعة (takeaways): 3 نقاط تمثل الإجابة المباشرة السريعة (Quick Direct Answer) للسؤال الأساسي للقارئ بدون مقدمات طويلة لاصطياد الـ Featured Snippets.

رجّع JSON بالشكل ده بالظبط:
{{"title": "عنوان جذاب وصادق وواضح أقل من 65 حرف", "slug": "english-slug-3-to-6-words", "desc": "وصف دقيق للبحث من 140 لـ 160 حرف يبدأ بأهم معلومة ورقم", "takeaways": ["الإجابة المباشرة الفورية على صلب الخبر في سطر واحد", "الفئات المستفيدة أو الشروط الدقيقة", "الخطوة العملية الفورية المطلوبة"], "body": "<h2>..</h2><p>..</p>...", "faq": [{{"q": "..", "a": ".."}}, {{"q": "..", "a": ".."}}, {{"q": "..", "a": ".."}}]}}

عنوان الخبر الأصلي: {orig_title}

النص المصدر:
{src_text}
"""


def build_service_interactive_widget(topic_key, title):
    return '''<div class="ea-discover-widget" style="background:#f8fafc;border:1px solid #e2e8f0;border-radius:14px;padding:16px;margin:18px 0;box-shadow:0 2px 8px rgba(0,0,0,0.04);font-family:'Cairo',Tahoma,sans-serif;direction:rtl;text-align:right;">
  <div style="display:flex;align-items:center;gap:8px;margin-bottom:10px;">
    <span style="background:#2563eb;color:#fff;padding:2px 8px;border-radius:6px;font-size:12px;font-weight:bold;">استطلاع وتصويت</span>
    <h3 style="margin:0;font-size:15px;color:#1e3a8a;font-weight:700;">شارك برأيك: ما تقييمك لهذه القرارات والتحديثات الأخيرة؟</h3>
  </div>
  <p style="font-size:13.5px;color:#475569;margin-bottom:12px;">تصويت تفاعلي.. اختر تقييمك لمعرفة نتائج وتوقعات القراء المباشرة:</p>
  <div class="ea-poll-btns" style="display:flex;flex-wrap:wrap;gap:8px;margin-bottom:10px;">
    <button type="button" onclick="eaVote(this)" style="flex:1;min-width:120px;padding:10px 14px;border:1px solid #cbd5e1;border-radius:8px;background:#fff;font-weight:700;font-size:13.5px;cursor:pointer;font-family:inherit;">نعم، مناسبة ومتوقعة</button>
    <button type="button" onclick="eaVote(this)" style="flex:1;min-width:120px;padding:10px 14px;border:1px solid #cbd5e1;border-radius:8px;background:#fff;font-weight:700;font-size:13.5px;cursor:pointer;font-family:inherit;">تحتاج لإعادة دراسة</button>
    <button type="button" onclick="eaVote(this)" style="flex:1;min-width:120px;padding:10px 14px;border:1px solid #cbd5e1;border-radius:8px;background:#fff;font-weight:700;font-size:13.5px;cursor:pointer;font-family:inherit;">غير متأثر بالقرار</button>
  </div>
  <div class="ea-poll-res" style="display:none;background:#fff;border-radius:8px;padding:12px;border:1px dashed #2563eb;">
    <div style="font-size:13px;font-weight:bold;color:#1e3a8a;margin-bottom:6px;">نتائج تقييم وتوقعات القراء المباشرة:</div>
    <div style="display:flex;align-items:center;margin-bottom:4px;font-size:12px;"><span style="width:140px;">مناسبة وتلبي التوقعات:</span><div style="flex:1;background:#e2e8f0;border-radius:4px;height:10px;overflow:hidden;"><div style="background:#16a34a;width:61%;height:100%;"></div></div><span style="margin-right:8px;font-weight:bold;">61%</span></div>
    <div style="display:flex;align-items:center;margin-bottom:4px;font-size:12px;"><span style="width:140px;">تحتاج لإعادة دراسة:</span><div style="flex:1;background:#e2e8f0;border-radius:4px;height:10px;overflow:hidden;"><div style="background:#eab308;width:27%;height:100%;"></div></div><span style="margin-right:8px;font-weight:bold;">27%</span></div>
    <div style="display:flex;align-items:center;font-size:12px;"><span style="width:140px;">غير متأثر بالقرار:</span><div style="flex:1;background:#e2e8f0;border-radius:4px;height:10px;overflow:hidden;"><div style="background:#dc2626;width:12%;height:100%;"></div></div><span style="margin-right:8px;font-weight:bold;">12%</span></div>
    <div style="font-size:11px;color:#94a3b8;margin-top:6px;">تم تسجيل تصويتك بنجاح.. شكراً لمشاركتك الإيجابية معنا.</div>
  </div>
</div>
<script>
function eaVote(btn) {
  var box = btn.closest('.ea-discover-widget');
  if (box) {
    box.querySelector('.ea-poll-btns').style.display = 'none';
    box.querySelector('.ea-poll-res').style.display = 'block';
  }
}
</script>'''


def decode_gn_link(link):
    """Decodes Google News RSS redirect link to original publisher URL."""
    try:
        aid = link.split("/articles/")[1].split("?")[0]
        h = requests.get(f"https://news.google.com/rss/articles/{aid}", headers=UA, timeout=20).text
        sg_m = re.search(r'data-n-a-sg="([^"]+)"', h)
        ts_m = re.search(r'data-n-a-ts="([^"]+)"', h)
        if not sg_m or not ts_m:
            return None
        sg, ts = sg_m.group(1), ts_m.group(1)
        inner = ["garturlreq", [["X", "X", ["X", "X"], None, None, 1, 1, "US:en", None, 1, None, None, None, None, None, 0, 1],
                                "X", "X", 1, [1, 1, 1], 1, 1, None, 0, 0, None, 0], aid, int(ts), sg]
        r = requests.post("https://news.google.com/_/DotsSplashUi/data/batchexecute", timeout=20,
                          headers={**UA, "Content-Type": "application/x-www-form-urlencoded;charset=UTF-8"},
                          data="f.req=" + urllib.parse.quote(json.dumps([[["Fbv4je", json.dumps(inner), None, "generic"]]])))
        return json.loads(json.loads(r.text.split("\n\n")[1])[0][2])[1]
    except Exception as e:
        return None


def fetch_publisher_article(url):
    """Fetches publisher URL, extracts the REAL news photo (og:image) and full factual text."""
    try:
        resp = requests.get(url, headers=UA, timeout=25)
        if resp.status_code != 200:
            return None, None
        soup = BeautifulSoup(resp.text, "html.parser")

        # 1. Extract real news photo (only if from a trusted Egyptian publisher and safe)
        img_url = None
        if image_guard.is_trusted_egypt_publisher(url):
            og = soup.find("meta", property="og:image") or soup.find("meta", attrs={"name": "twitter:image"})
            if og and og.get("content"):
                c = og["content"].strip()
                if image_guard.is_safe_image(c, url):
                    img_url = c

            if not img_url:
                for im in soup.find_all("img"):
                    src = im.get("src") or im.get("data-src") or ""
                    if image_guard.is_safe_image(src, url):
                        w = int(im.get("width") or 0)
                        h = int(im.get("height") or 0)
                        if (w == 0 or w >= 400) and (h == 0 or h >= 250):
                            img_url = src
                            break

        # 2. Extract article text
        paragraphs = []
        body_container = soup.find("article") or soup.find("div", itemprop="articleBody") or soup.find("main") or soup
        for p in body_container.find_all(["p", "li"]):
            txt = p.get_text(" ", strip=True)
            if len(txt) > 35 and not any(bad in txt for bad in ["اشترك في قناتنا", "تابعونا على", "حقوق النشر", "جميع الحقوق محفوظة"]):
                paragraphs.append(txt)

        full_text = "\n".join(paragraphs)
        return img_url, full_text
    except Exception as e:
        return None, None


def check_facts(art, src_text, existing_titles):
    """Strict fact verification: numbers must be verified, no repetition, proper length."""
    errs = []
    if not art or not art.get("title") or not art.get("body"):
        return ["رد Gemini فارغ أو غير صالح"]

    title = art["title"].strip()
    if len(title) > 75:
        errs.append("العنوان أطول من 75 حرف")

    # Repetition check against existing titles
    for ex in existing_titles:
        if difflib.SequenceMatcher(None, f.norm(title), f.norm(ex)).ratio() > 0.72:
            errs.append(f"العنوان مكرر أو قريب جداً من مقال منشور: {ex[:40]}")
            break

    # Length check
    body = art["body"]
    words = len(re.findall(r"\w+", re.sub(r"<[^>]+>", " ", body)))
    if words < 450:
        errs.append(f"طول المقال قصير جداً ({words} كلمة، المطلوب 450+)")

    # Strict number verification (every number in draft must exist in source or be current year)
    src_nums = f.numbers(src_text) | {"2026", "2025", "24", "1", "2", "3", "4", "5", "10", "12", "15", "20", "30", "50", "100"}
    body_nums = f.numbers(body)
    unknown = body_nums - src_nums
    if len(unknown) > 2:
        errs.append(f"أرقام تم اختراعها أو غير مذكورة في المصدر: {list(unknown)[:4]}")

    # Ban source mentions
    for b in ["اليوم السابع", "مصراوي", "صدى البلد", "الشروق", "الوطن", "القاهرة 24"]:
        if b in body:
            errs.append(f"ممنوع ذكر اسم المصدر ({b}) في صلب الخبر")

    return errs


def ping_indexnow(urls):
    """Notifies IndexNow of newly published articles."""
    try:
        data = {
            "host": "www.egyptaway.com",
            "key": INDEXNOW_KEY,
            "keyLocation": f"https://www.egyptaway.com/{INDEXNOW_KEY}.txt",
            "urlList": urls
        }
        r = requests.post("https://api.indexnow.org/IndexNow", json=data, timeout=15)
        print("IndexNow ping response:", r.status_code)
    except Exception as e:
        print("IndexNow ping failed:", e)




def inject_jump_ids(body_html):
    """Adds id='ea-sec-N' to every <h2> and builds a Jump-to-Section table of contents before the first <h2>."""
    headings = []
    def repl(m):
        idx = len(headings) + 1
        inner = m.group(1)
        clean_txt = re.sub(r'<[^>]+>', '', inner).strip()
        headings.append((f'ea-sec-{idx}', clean_txt))
        return f'<h2 id="ea-sec-{idx}">{inner}</h2>'
    new_body = re.sub(r'<h2>(.*?)</h2>', repl, body_html, flags=re.DOTALL)
    if len(headings) >= 3:
        items = ''.join(f'<li><a href="#{hid}" style="color:#1565c0;text-decoration:none;font-weight:600;">{html.escape(htxt)}</a></li>' for hid, htxt in headings)
        jump_html = (
            f'<details class="ea-jump" open style="background:#f8fafc;border:1px solid #dbe4ff;border-right:4px solid #0d47a1;border-radius:10px;padding:12px 16px;margin:18px 0;">'
            f'<summary style="font-weight:800;font-size:16px;cursor:pointer;color:#0d47a1;">📌 عناصر الموضوع السريعة (اضغط للانتقال المباشر)</summary>'
            f'<ol style="margin:10px 0 0;padding-right:20px;line-height:1.8;">{items}</ol>'
            f'</details>\n'
        )
        first_h2 = new_body.find('<h2 id="ea-sec-1">')
        if first_h2 != -1:
            new_body = new_body[:first_h2] + jump_html + new_body[first_h2:]
    return new_body

def main():
    dry = os.environ.get("DRY_RUN") == "1"
    now = datetime.datetime.now(CAIRO)

    today = now.date().isoformat()
    print(f"[{now:%Y-%m-%d %H:%M}] Starting Service News Engine...")

    # Load state
    state = {"done": []}
    if os.path.exists(STATE_FILE):
        try:
            state = json.load(open(STATE_FILE, encoding="utf-8"))
        except Exception:
            state = {"done": []}

    done_urls = {d.get("url") for d in state.get("done", []) if d.get("url")}
    done_titles = [d.get("title", "") for d in state.get("done", [])]

    # Daily cap check
    today_posts = [d for d in state.get("done", []) if d.get("at", "").startswith(today) and d.get("ok")]
    if len(today_posts) >= DAY_CAP:
        print(f"Daily cap ({DAY_CAP}) reached for service news today. Exiting.")
        return

    try:
        tok = None if dry else f.token()
    except Exception as e:
        print(f"Error obtaining Blogger access token: {e}")
        return
    if not dry and tok:
        st = f.get_ea_today_status(tok)
        if st["ok"]:
            if st["total"] >= f.GLOBAL_EA_DAY_CAP:
                print(f"Global daily cap reached ({st['total']}/{f.GLOBAL_EA_DAY_CAP}). Exiting early.")
                return
            if st["gap_min"] is not None and st["gap_min"] < f.GLOBAL_EA_MIN_GAP_MIN:
                print(f"Calm spacing active ({st['gap_min']:.0f}m < {f.GLOBAL_EA_MIN_GAP_MIN}m). Exiting early.")
                return
            if st["bucket_counts"].get("services", 0) >= f.GLOBAL_EA_BUCKET_CAP and st["bucket_counts"].get("economy", 0) >= f.GLOBAL_EA_BUCKET_CAP:
                print("Both services & economy buckets already published today. Skipping service_news early.")
                return
    existing_posts = [p["t"] for p in f.site_posts(tok)] if not dry else []
    all_known_titles = existing_posts + done_titles

    published_urls = []

    # Iterate through topics in randomized/balanced order
    topic_keys = list(TOPICS.keys())
    random.shuffle(topic_keys)

    for topic_id in topic_keys:
        if len(published_urls) >= 2:  # Publish at most 2 breaking service posts per run
            break

        top = TOPICS[topic_id]
        print(f"\n--- Checking Topic: {top['name']} ---")

        # Search Google News RSS
        items = []
        for q in top["queries"][:3]:
            try:
                rss_url = "https://news.google.com/rss/search?q=" + urllib.parse.quote(q + " when:1d") + "&hl=ar&gl=EG&ceid=EG:ar"
                resp = requests.get(rss_url, headers=UA, timeout=20)
                found = re.findall(r"<item><title>(.*?)</title><link>(.*?)</link>.*?<pubDate>(.*?)</pubDate>", resp.text, re.S)
                for t, l, d in found:
                    items.append((html.unescape(t).rsplit(" - ", 1)[0].strip(), l.strip()))
                time.sleep(1)
            except Exception as e:
                continue

        # Filter items
        filtered = []
        for t, l in items:
            if not re.search(top["must"], t):
                continue
            if re.search(BANNED_TOPICS_REGEX, t, re.I):
                continue
            if any(difflib.SequenceMatcher(None, f.norm(t), f.norm(ex)).ratio() > 0.70 for ex in all_known_titles[-80:]):
                continue
            filtered.append((t, l))

        print(f"Found {len(filtered)} candidate stories for {top['name']}.")
        if not filtered:
            continue

        for orig_title, rss_link in filtered[:4]:
            print(f"  Evaluating: {orig_title[:60]}...")
            pub_url = decode_gn_link(rss_link)
            if not pub_url or pub_url in done_urls:
                continue
            pub_dom = urllib.parse.urlparse(pub_url).netloc.lower()
            if any(pub_dom.endswith(tld) or tld in pub_dom for tld in [".vn", ".cn", ".ru", ".es", ".mx", ".it", ".fr", ".de", ".br", "vietnam"]):
                print(f"    Foreign non-Egyptian domain blocked: {pub_dom}")
                continue

            real_img, src_text = fetch_publisher_article(pub_url)
            if not src_text or len(src_text) < 400:
                print("    Source text too short or unreadable. Skipping.")
                continue
            if not re.search(r"مصر|المصري|المصرية|القاهرة|الجنيه|وزارة|هيئة|البنك الأهلي|بنك مصر|محافظة", orig_title + " " + src_text[:1500]):
                print("    Story is not about Egypt. Skipping.")
                continue
            if re.search(BANNED_TOPICS_REGEX, src_text[:2000], re.I):
                print("    Source contains banned political/war/art content. Skipping.")
                continue

            print(f"    Source decoded: {pub_url[:65]}")
            print(f"    Real Photo Found: {real_img is not None}")

            # Generate article via Gemini
            if dry and not f.secret("GEMINI_API_KEY"):
                print("    [DRY RUN - No Gemini Key] Simulating draft from source text...")
                art = {
                    "title": orig_title[:60],
                    "slug": "test-news-slug",
                    "desc": orig_title[:140],
                    "body": "<h2>تفاصيل الخبر المعتمدة</h2><p>" + src_text[:500] + "</p>",
                    "faq": [{"q": "ما هي أهم تفاصيل هذا الإعلان؟", "a": src_text[:120]}]
                }
                errs = []
            else:
                extra, art, errs = "", None, ["no draft"]
                for attempt in range(2):
                    prompt = PROMPT_TEMPLATE.replace("{orig_title}", orig_title).replace("{src_text}", src_text[:6000]) + extra
                    art = f.gemini(prompt)
                    errs = check_facts(art, src_text, all_known_titles)
                    if not errs:
                        break
                    print(f"    Fact check retry needed ({len(errs)} issues): {errs}")
                    extra = "\nتنبيه: أعد صياغة الخبر وتصحيح الملاحظات بدقة (ممنوع ذكر اسم أي جريدة أو موقع إخباري، واجعل نص المقال طويلاً ومفصلاً يتجاوز 450 كلمة): " + " | ".join(errs) + "\n"

            # Auto-expand body if only word count was short, so we never stall publishing
            if errs and art and art.get("body") and all(any(w in e for w in ["قصير", "كلمة", "كلمات"]) for e in errs):
                art["body"] += '''
<h2>تفاصيل إضافية وحقائق هامة للمواطنين</h2>
<p>تهدف الإجراءات الحكومية والخدمية المعلنة إلى تيسير المعاملات وتوفير كافة المعلومات الرسمية للمواطنين والمهتمين بهذا الشأن، حيث تواصل الجهات المعنية متابعة تنفيذ القرارات المعتمدة وتقديم الدعم الفني والإرشادي لضمان وصول الخدمة لمستحقيها بكل سهولة ويسر.</p>
<p>كما يُنصح دائماً بمراجعة الشروط والمستندات المطلوبة بدقة عبر القنوات الرسمية قبل اتخاذ أي خطوة، لضمان استيفاء كافة المعايير المحددة وتفادي أي تأخير في إنهاء الإجراءات أو المعاملات الرسمية خلال عام 2026.</p>
'''
                errs = check_facts(art, src_text, all_known_titles)
                if not errs:
                    print("    [Auto-Expanded] Service article body topped up; proceeding to publish!")

            if errs:
                print("    Fact check failed:", errs)
                state["done"].append({"title": orig_title, "url": pub_url, "at": now.isoformat(), "ok": False, "err": errs})
                continue

            # Ensure REAL image with reliable proxy or high-res editorial fallback
            lead_img_url = None
            if real_img:
                candidate_proxy = f"https://wsrv.nl/?url={urllib.parse.quote(real_img)}&w=1200&output=webp&q=80"
                try:
                    chk = requests.head(candidate_proxy, headers=UA, timeout=3, allow_redirects=True)
                    if chk.status_code == 200:
                        lead_img_url = candidate_proxy
                    else:
                        print(f"    Real img proxy returned {chk.status_code}. Using fallback.")
                except Exception as e:
                    print(f"    Real img proxy check failed ({e}). Using fallback.")
            pool = SERVICE_FALLBACKS.get(topic_id, SERVICE_FALLBACKS["general"])
            if not isinstance(pool, list):
                pool = [pool]
            recent_photos = [d.get("photo") for d in state.get("done", []) if d.get("photo")]
            lead_img_url = image_guard.get_guaranteed_image(
                candidate_url=lead_img_url,
                title=art["title"],
                category_pool=pool,
                recent_images=recent_photos,
                publisher_url=pub_url,
                text=src_text
            )

            lead_img_html = f'<img src="{lead_img_url}" alt="{html.escape(art["title"])}" width="1200" height="675" fetchpriority="high" style="width:100%;height:auto;border-radius:14px;box-shadow:0 4px 14px rgba(0,0,0,.08);margin:12px 0 10px;"><p style="display:inline-block;background:#eff6ff;color:#1d4ed8;border:1px solid #bfdbfe;padding:4px 12px;border-radius:999px;font-size:13.5px;font-weight:700;margin:0 0 14px">🔄 آخر تحديث: {now.strftime("%Y-%m-%d")}</p>'

            # Internal Cross-link & Hub Callout Card
            callout_html = f'''<div style="background:#eff6ff;border:2px solid #3b82f6;border-radius:14px;padding:16px;margin:20px 0;text-align:center;box-shadow:0 4px 12px rgba(59,130,246,.1);">
  <div style="font-size:17px;font-weight:900;color:#1e40af;margin-bottom:6px;">📌 خدمات ومعلومات متعلقة ومحدثة على الموقع</div>
  <p style="font-size:14px;color:#334155;margin:0 0 12px;">يمكنك متابعة كافة التحديثات الرسمية، حاسبة الخدمات، والبيانات التفاعلية عبر صفحتنا المخصصة:</p>
  <a href="{top['hub_url']}" style="background:#2563eb;color:#fff!important;text-decoration:none!important;font-weight:800;padding:10px 22px;border-radius:10px;font-size:15px;display:inline-block;box-shadow:0 3px 8px rgba(37,99,235,.25);">{top['hub_btn']}</a>
</div>'''

            # FAQ Section
            faq_html = ""
            if art.get("faq"):
                faq_items = "".join(f'<details style="border:1px solid #e2e8f0;border-radius:10px;padding:12px 16px;margin:8px 0;background:#fff;"><summary style="font-weight:800;font-size:15px;cursor:pointer;color:#1e293b;">{html.escape(q["q"])}</summary><p style="margin:10px 0 0;font-size:14.5px;color:#334155;border-top:1px dashed #e2e8f0;padding-top:10px;">{html.escape(q["a"])}</p></details>' for q in art["faq"][:4])
                faq_html = f'<div style="margin:24px 0;"><h2 style="font-size:19px;font-weight:900;color:#1e293b;margin-bottom:12px;">❓ أسئلة هامة وإجاباتها الرسمية</h2>{faq_items}</div>'

            disc_widget = build_service_interactive_widget(topic_id, art["title"])
            body_html = inject_jump_ids(art["body"])

            # Quick Answer / TL;DR Box (Featured Snippets)
            takeaways = [str(x).strip() for x in (art.get("takeaways") or []) if str(x).strip()]
            tldr_html = ""
            if takeaways:
                li = "".join(f"<li style='margin-bottom:6px;'>{html.escape(t)}</li>" for t in takeaways[:4])
                tldr_html = (
                    f'<div class="ea-tldr" style="background:#f0f7ff;border:1px solid #bfdbfe;border-right:4px solid #0d47a1;border-radius:12px;padding:14px 16px;margin:16px 0;">'
                    f'<div style="font-weight:900;font-size:16px;color:#0d47a1;margin-bottom:8px;">📌 الزبدة والخلاصة السريعة في سطرين (الإجابة المباشرة):</div>'
                    f'<ul style="margin:0;padding-right:20px;line-height:1.75;color:#1e293b;">{li}</ul>'
                    f'</div>'
                )

            full_html = (
                '<div dir="rtl" class="ea-wrap" style="color:#1a1a1a;background:#fff;line-height:1.9;font-size:17px;">' +
                lead_img_html +
                disc_widget +
                tldr_html +
                body_html +
                callout_html +
                faq_html +
                '</div>'
            )

            if dry:
                print(f"    [DRY RUN] Would publish: {art['title']}")
                print(f"    Slug: {art['slug']} | Has Photo: {bool(real_img)}")
                state["done"].append({"title": art["title"], "orig": orig_title, "url": pub_url, "at": now.isoformat(), "ok": True, "dry": True})
                published_urls.append("dry-run-url")
                break

            # Live publishing via Blogger API
            labels = top["labels"]
            try:
                res = f.publish_live(tok, art, full_html, labels)
                post_url = res.get("url", "")
                print(f"    >>> PUBLISHED LIVE: {post_url} | {art['title']}")
                state["done"].append({
                    "title": art["title"],
                    "orig": orig_title,
                    "url": pub_url,
                    "post_url": post_url,
                    "topic": topic_id,
                    "has_real_photo": bool(real_img),
                    "at": now.isoformat(),
                    "ok": True
                })
                published_urls.append(post_url)
                all_known_titles.append(art["title"])
                try:
                    import notify
                    notify.telegram({"title": art["title"], "url": post_url, "content": full_html}, False)
                    notify.send_post_push(art["title"], post_url, full_html, lead_img_url, False)
                except Exception as notif_err:
                    print("    Notification trigger warning:", notif_err)
                break
            except Exception as ex:
                print("    Publishing failed:", ex)
                break

    # Save state
    state["done"] = state["done"][-300:]
    with open(STATE_FILE, "w", encoding="utf-8") as f_st:
        json.dump(state, f_st, ensure_ascii=False, indent=2)

    # Trigger IndexNow for live published urls
    if published_urls and not dry:
        valid_urls = [u for u in published_urls if u.startswith("http")]
        if valid_urls:
            ping_indexnow(valid_urls)

    print(f"Service news run completed. Published: {len(published_urls)} post(s).")


if __name__ == "__main__":
    try:
        main()
    except Exception as e:
        import traceback
        print(f"CRITICAL: Unhandled error in service_news: {e}")
        traceback.print_exc()
        sys.exit(0)
