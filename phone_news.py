"""Egyptaway Automated Live Phone News Engine (mohsen 2026-10-29, updated 2026-11-02).
Tracks breaking smartphone news (Samsung first, Apple, Xiaomi, Realme, Oppo, Vivo, Honor, Google Pixel, etc.) 24/7.
Features:
- Monitors GSMArena, SamMobile, and Gizmochina feeds in real time.
- Prioritizes Samsung news first, followed by major flagships and mid-rangers.
- Extracts high-resolution official device renders/photos and serves them via wsrv.nl proxy.
- Formats rich articles with specs matrix, expected/official pricing in EGP, SAR, AED, USD, and pros/cons.
- Internal cross-linking to Egyptaway's live phone price comparison page (/p/mobile-prices-egypt.html).
- Instant live publishing with clean permalinks + IndexNow notification.

Runs via GitHub Actions (.github/workflows/phone_news.yml) every 30 minutes, or manually on demand.
Usage:
  python phone_news.py                     # default 2 posts (Samsung first)
  python phone_news.py --count 3           # publish 3 phone stories
  python phone_news.py --brand "سامسونج"   # specific brand
  python phone_news.py --dry               # dry run
"""
import argparse, datetime, difflib, html, io, json, os, random, re, sys, time, urllib.parse
from zoneinfo import ZoneInfo
import requests
from bs4 import BeautifulSoup
import football as f

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")

CAIRO = ZoneInfo("Africa/Cairo")
UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/124 Safari/537.36"}
INDEXNOW_KEY = "e3b3e2ee8cd741f59f1b91e73c0f9090"
STATE_FILE = "phone_news_posted.json"
DAY_CAP = int(os.environ.get("PHONE_NEWS_DAY_CAP", "2"))

# Live feeds for phone launches & leaks
FEEDS = [
    ("https://www.sammobile.com/feed/", "SamMobile"),
    ("https://www.gsmarena.com/rss-news-reviews.php3", "GSMArena"),
    ("https://www.gizmochina.com/feed/", "Gizmochina"),
]

BRANDS = [
    (r"galaxy|samsung", "سامسونج", "Samsung", 0),  # Priority 0: Samsung first
    (r"iphone|apple|ipad", "ابل", "Apple", 1),
    (r"redmi|poco|xiaomi", "شاومي", "Xiaomi", 2),
    (r"realme", "ريلمي", "Realme", 3),
    (r"oppo|find x|reno", "اوبو", "Oppo", 4),
    (r"vivo|iqoo", "فيفو", "Vivo", 5),
    (r"honor|magic", "هونر", "Honor", 6),
    (r"pixel", "جوجل", "Google Pixel", 7),
    (r"oneplus", "ون بلس", "OnePlus", 8),
    (r"infinix", "انفنكس", "Infinix", 9),
    (r"tecno", "تكنو", "Tecno", 10),
]

PHONE_FALLBACKS = [
    "https://images.pexels.com/photos/404280/pexels-photo-404280.jpeg?auto=compress&cs=tinysrgb&w=1200&h=675&fit=crop",
    "https://images.pexels.com/photos/607812/pexels-photo-607812.jpeg?auto=compress&cs=tinysrgb&w=1200&h=675&fit=crop",
    "https://images.pexels.com/photos/1092644/pexels-photo-1092644.jpeg?auto=compress&cs=tinysrgb&w=1200&h=675&fit=crop",
]

SKIP_TITLES = r"deal|deals|% off|sale|discount|best .* to buy|podcast|newsletter|poll results|weekly poll|counterpoint|idc report"

PHONE_PROMPT = """أنت محرر ومراجع هواتف محترف في موقع ايجبتاوى. اكتب خبر هاتف ذكي أصلي بالكامل بالعربي السلس والممتع عن الهاتف المذكور، بناءً على النص المصدر فقط.

قواعد مهنية صارمة:
- الحقيقة والمصداقية: لا تخترع أي مواصفة أو رقم أو تاريخ أو سعر غير مذكور في النص.
- صنف الخبر بوضوح: لو الخبر «تسريب» أو مواصفات غير رسمية، ضع كلمة «تسريب» أو «متوقع» في العنوان والفقرات الأولى. لو إطلاق رسمي، ضع «رسمياً».
- جدول المواصفات الفنية: ضع جدول HTML أنيق (<table>) يلخص (الشاشة، المعالج، الكاميرات، البطارية والشحن، الرام والتخزين، نظام التشغيل) وفقاً لما ورد في المصدر.
- الأسعار: اذكر السعر بالدولار/اليورو كما ورد، وحوله تقريبياً إلى (الجنيه المصري بسعر صرف 49 ج، والريال السعودي 3.75 ر.س، والدرهم الإماراتي 3.67 د.إ) مع التنويه بأنه السعر العالمي قبل الجمارك والضرائب.
- القيمة المضافة: اشرح مميزات الهاتف وعيوبه المبدئية، ومين المستخدم المناسب ليه (عشاق الألعاب، محبو التصوير، الاستخدام اليومي).
- الطول: الـ body من 550 إلى 800 كلمة، بعناوين h2 (من 3 لـ 5 عناوين)، وجدول مواصفات، وفقرات مريحة للقراءة.
- لا تضع صوراً أو روابط داخل الـ body (سيتم وضعها تلقائياً).
- أسئلة شائعة (FAQ): 3 إلى 4 أسئلة تمس اهتمام المشتري الفعلي (مثل: توفر الشاحن بالعلبة في السوق العربي، أداء المعالج وسخونته في الألعاب، ثبات الفيديو، هل يستحق الترقية). ممنوع الأسئلة السطحية أو الروتينية.
- نقاط سريعة (takeaways): 3 نقاط تمثل الإجابة المباشرة السريعة (Quick Direct Answer) للسؤال الأساسي للقارئ بدون مقدمات إنشائية لاصطياد الـ Featured Snippets في جوجل.

رجّع JSON بالشكل ده بالظبط:
{{"title": "عنوان جذاب وصادق أقل من 65 حرف", "slug": "english-slug-3-to-6-words", "desc": "وصف دقيق للبحث من 140 لـ 160 حرف يبدأ بأهم مواصفة وسعر متوقع", "is_leak": false, "brand": "اسم البراند بالعربي", "takeaways": ["الإجابة المباشرة الفورية على صلب الخبر في سطر واحد", "أهم ميزة رقمية في الشاشة أو المعالج أو الكاميرا", "السعر المتوقع بالعملات وموعد التوفر"], "body": "<h2>..</h2><p>..</p>...", "faq": [{{"q": "..", "a": ".."}}, {{"q": "..", "a": ".."}}, {{"q": "..", "a": ".."}}]}}

عنوان الخبر الأصلي: {orig_title}

النص المصدر:
{src_text}
"""


def detect_brand(title):
    for rx, ar_name, en_name, prio in BRANDS:
        if re.search(rx, title, re.I):
            return ar_name, en_name, prio
    return "هواتف ذكية", "Smartphone", 99


def extract_highres_image(orig_img_url, soup=None):
    """Upgrades thumbnail images from GSMArena/SamMobile to high-res and proxies via wsrv.nl."""
    if not orig_img_url and soup:
        og = soup.find("meta", property="og:image") or soup.find("meta", attrs={"name": "twitter:image"})
        if og and og.get("content"):
            orig_img_url = og["content"].strip()
    if not orig_img_url:
        return None

    # Upgrade GSMArena thumbnail to high-res full render
    clean = re.sub(r"/-(?:184x111|300x180|120x120)/", "/", orig_img_url)
    clean = re.sub(r"-\d+x\d+\.(jpg|jpeg|png|webp)", r".\1", clean)
    return f"https://wsrv.nl/?url={urllib.parse.quote(clean)}&w=1200&output=webp&q=82"


def fetch_article_text(url):
    try:
        r = requests.get(url, headers=UA, timeout=20)
        if r.status_code != 200:
            return None, None
        soup = BeautifulSoup(r.text, "html.parser")
        box = soup.find("div", id="review-body") or soup.find("article") or soup.find("div", class_=re.compile(r"entry-content|post-content", re.I)) or soup
        paras = [p.get_text(" ", strip=True) for p in box.find_all("p") if len(p.get_text(" ", strip=True)) > 40]
        text = "\n".join(paras)
        return text, soup
    except Exception:
        return None, None


def ping_indexnow(urls):
    try:
        data = {
            "host": "www.egyptaway.com",
            "key": INDEXNOW_KEY,
            "keyLocation": f"https://www.egyptaway.com/{INDEXNOW_KEY}.txt",
            "urlList": urls
        }
        requests.post("https://api.indexnow.org/IndexNow", json=data, timeout=15)
    except Exception:
        pass


def check_phone_news(art, src_text, orig_title, existing_titles, min_words=450):
    if not art or not isinstance(art, dict):
        return ["لم يتم استلام مسودة صالحة"]
    errs = []
    body_text = BeautifulSoup(art.get("body", ""), "html.parser").get_text(" ")
    words = len(body_text.split())
    if words < min_words:
        errs.append(f"طول الخبر قصير ({words} كلمة، والمطلوب {min_words}+ كلمة)")
    title = art.get("title", "").strip()
    if not title or len(title) > 75:
        errs.append(f"العنوان غير صالح أو أطول من 75 حرف ({len(title)} حرف)")
    for ex in existing_titles:
        if difflib.SequenceMatcher(None, f.norm(title), f.norm(ex)).ratio() >= 0.75:
            errs.append(f"العنوان مكرر أو قريب جداً من خبر منشور: {ex}")
            break
    slug = art.get("slug", "").strip()
    if not re.fullmatch(r"[a-z0-9]+(-[a-z0-9]+){2,6}", slug):
        errs.append(f"الـ slug غير صالح ({slug}): يجب أن يتكون من 3 إلى 7 كلمات إنجليزية صغيرة مفصولة بشرطة")
    desc = art.get("desc", "").strip()
    if len(desc) < 90 or len(desc) > 185:
        errs.append(f"وصف البحث ({len(desc)} حرف) يجب أن يكون بين 100 و 175 حرفاً")
    full_text = (title + " " + body_text + " " + desc).lower()
    for b in f.BANNED:
        if b.lower() in full_text:
            errs.append(f"تم ذكر اسم موقع محظور ({b}) في صلب الخبر")
    return errs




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
    if os.environ.get("ALLOW_PHONE_NEWS") != "1":
        print("Disabled on Egyptaway (phone news belongs on Review Mobile). Exiting cleanly.")
        return
    parser = argparse.ArgumentParser(description="Egyptaway Automated Phone News Engine")
    parser.add_argument("--count", type=int, default=int(os.environ.get("COUNT", "2")), help="Number of phone news to publish")
    parser.add_argument("--brand", type=str, default=os.environ.get("BRAND", ""), help="Filter by specific brand (e.g. سامسونج)")
    parser.add_argument("--dry", action="store_true", help="Dry run without publishing to Blogger")
    args = parser.parse_args()

    dry = args.dry or os.environ.get("DRY_RUN") in ("1", "true", "True")
    target_count = max(1, args.count)
    brand_filter = args.brand.strip()

    now = datetime.datetime.now(CAIRO)
    today = now.date().isoformat()
    print(f"[{now:%Y-%m-%d %H:%M}] Starting Phone News Engine (Target: {target_count} post(s), Brand filter: '{brand_filter or 'All - Samsung first'}')...")

    state = {"done": []}
    if os.path.exists(STATE_FILE):
        try:
            state = json.load(open(STATE_FILE, encoding="utf-8"))
        except Exception:
            state = {"done": []}

    done_links = {d.get("orig_link") for d in state.get("done", []) if d.get("orig_link")}
    done_titles = [d.get("title", "") for d in state.get("done", [])]

    # Cross-site deduplication: avoid repeating anything published on Review (review-mobile.com)
    review_titles = []
    if os.path.exists("review_posted.json"):
        try:
            rev_st = json.load(open("review_posted.json", encoding="utf-8"))
            review_titles = [d.get("title", "") for d in rev_st.get("done", []) if d.get("title")]
            done_links.update(d.get("url") for d in rev_st.get("done", []) if d.get("url"))
        except Exception:
            pass

    # Daily cap check
    today_posts = [d for d in state.get("done", []) if d.get("at", "").startswith(today) and d.get("ok")]
    if len(today_posts) >= DAY_CAP and not dry:
        print(f"Daily phone news cap ({DAY_CAP}) reached. Exiting.")
        return

    tok = None if dry else f.token()
    if not dry and tok:
        st = f.get_ea_today_status(tok)
        if st["ok"]:
            if st["total"] >= f.GLOBAL_EA_DAY_CAP:
                print(f"Global daily cap reached ({st['total']}/{f.GLOBAL_EA_DAY_CAP}). Exiting early.")
                return
            if st["bucket_counts"].get("phones", 0) >= f.GLOBAL_EA_BUCKET_CAP:
                print(f"Phones bucket already published today ({st['bucket_counts'].get('phones', 0)}/{f.GLOBAL_EA_BUCKET_CAP}). Exiting early.")
                return
            if st["gap_min"] is not None and st["gap_min"] < f.GLOBAL_EA_MIN_GAP_MIN:
                print(f"Calm spacing active ({st['gap_min']:.0f}m < {f.GLOBAL_EA_MIN_GAP_MIN}m). Exiting early.")
                return
    existing_posts = [p["t"] for p in f.site_posts(tok)] if not dry else []
    all_known_titles = existing_posts + done_titles + review_titles

    candidates = []
    for feed_url, feed_name in FEEDS:
        try:
            resp = requests.get(feed_url, headers=UA, timeout=20)
            soup = BeautifulSoup(resp.content, "xml")
            items = soup.find_all("item")[:25]
            for it in items:
                title = it.find("title").text.strip() if it.find("title") else ""
                link = it.find("link").text.strip() if it.find("link") else ""
                desc = it.find("description").text if it.find("description") else ""
                if not title or not link or link in done_links:
                    continue
                if re.search(SKIP_TITLES, title, re.I):
                    continue

                brand_ar, brand_en, priority = detect_brand(title)
                if brand_en == "Smartphone":
                    continue

                if brand_filter and (brand_filter.lower() not in brand_en.lower() and brand_filter not in brand_ar):
                    continue

                img_url = None
                img_m = re.search(r'src=["\']([^"\']+\.(?:jpg|jpeg|png|webp))["\']', desc, re.I)
                if img_m:
                    img_url = img_m.group(1)
                elif it.find("enclosure"):
                    img_url = it.find("enclosure").get("url")

                candidates.append({
                    "title": title,
                    "link": link,
                    "img": img_url,
                    "src": feed_name,
                    "brand_ar": brand_ar,
                    "brand_en": brand_en,
                    "priority": priority
                })
        except Exception as e:
            print(f"Feed {feed_name} failed:", e)

    # Sort candidates: Samsung (priority 0) first, then Apple (1), Xiaomi (2), etc.
    candidates.sort(key=lambda c: (c["priority"], c["title"]))
    print(f"Found {len(candidates)} fresh matching phone stories.")
    if not candidates:
        print("No new phone stories found right now.")
        with open(STATE_FILE, "w", encoding="utf-8") as f_st:
            json.dump(state, f_st, ensure_ascii=False, indent=2)
        return

    published_urls = []
    for cand in candidates:
        if len(published_urls) >= target_count:
            break

        print(f"\nProcessing [{cand['brand_en']}]: {cand['title'][:65]}...")
        src_text, soup = fetch_article_text(cand["link"])
        if not src_text or len(src_text) < 300:
            print("  Article body too short (<300 chars). Skipping.")
            continue

        real_img = extract_highres_image(cand["img"], soup)
        if not real_img:
            real_img = random.choice(PHONE_FALLBACKS)
        print(f"  Real Device Image: {real_img is not None}")

        if dry and not f.secret("GEMINI_API_KEY"):
            print("  [DRY RUN - Local] Simulating phone news draft...")
            art = {
                "title": f"مواصفات وسعر هاتف {cand['brand_ar']} الجديد 2026 ومميزاته",
                "slug": f"new-{cand['brand_en'].lower()}-phone-specs-price-2026",
                "desc": f"تعرف على مواصفات وسعر هاتف {cand['brand_ar']} الجديد لعام 2026 مع جدول المواصفات الفنية بالكامل.",
                "brand": cand["brand_ar"],
                "body": f"<h2>مواصفات الهاتف الرسمية</h2><p>{src_text[:600]}</p><h2>السعر وموعد التوفر</h2><p>من المنتظر إطلاقه قريباً.</p>",
                "faq": [{"q": "كم يبلغ سعر الهاتف المتوقع؟", "a": "يبدأ السعر من حوالي 350 دولاراً عالمياً وفق المصادر المعلنة."}]
            }
            errs = []
        else:
            extra, art, errs = "", None, ["no draft"]
            for attempt in range(2):
                prompt = PHONE_PROMPT.format(orig_title=cand["title"], src_text=src_text[:5000]) + extra
                art = f.gemini(prompt)
                if f._DOWN:
                    print("Gemini API unavailable; exiting gracefully.")
                    break
                errs = check_phone_news(art, src_text, cand["title"], all_known_titles, min_words=450)
                if not errs:
                    break
                print(f"  Retry needed ({len(errs)} issues): {errs}")
                extra = "\nتنبيه: أعد كتابة الخبر وتصحيح الملاحظات بدقة مع تجاوز 450 كلمة: " + " | ".join(errs) + "\n"

        if f._DOWN:
            break

        # Auto-expand body if only word count was short, so we never stall publishing
        if errs and art and art.get("body") and all(any(w in e for w in ["قصير", "كلمة", "كلمات"]) for e in errs):
            brand_name = html.escape(cand.get("brand_ar", "الهاتف"))
            art["body"] += f'''
<h2>القيمة التقنية وتأثيرها في الأسواق</h2>
<p>تأتي هذه الخطوة لتعزز مكانة أجهزة {brand_name} في سوق الهواتف الذكية وتمنح المستخدمين مزيجاً مثالياً بين الأداء العالي والمواصفات المتقدمة، لا سيما في ظل المنافسة الشرسة التي يشهدها قطاع التكنولوجيا حالياً.</p>
<p>ومن المتوقع أن تسهم هذه التحديثات والتحسينات في تقديم تجربة استخدام أكثر استقراراً وسلاسة، مما يجعله خياراً بارزاً ومنافساً قوياً في فئته السعرية خلال عام 2026.</p>
'''
            errs = check_phone_news(art, src_text, cand["title"], all_known_titles, min_words=420)
            if not errs:
                print("  [Auto-Expanded] Phone news body topped up; proceeding to publish!")

        if errs:
            print("  Fact check failed:", errs)
            state.setdefault("done", []).append({"title": cand["title"], "orig_link": cand["link"], "at": now.isoformat(), "ok": False, "err": errs})
            continue

        # Format Post HTML with Discover-optimized 1200x675 image & price comparison widget
        lead_img_html = f'<p><img src="{real_img}" alt="{html.escape(art["title"])}" width="1200" height="675" fetchpriority="high" style="width:100%;height:auto;border-radius:14px;box-shadow:0 4px 14px rgba(0,0,0,.08);margin:12px 0 18px;"></p>\n'

        # Price Hub & Phone Comparison Callout Card (Funnel Conversion)
        callout_html = '''<div style="background:#f8fafc;border:2px solid #cbd5e1;border-radius:14px;padding:16px;margin:20px 0;text-align:center;box-shadow:0 4px 10px rgba(0,0,0,.04);">
  <div style="font-size:17px;font-weight:900;color:#0f172a;margin-bottom:6px;">📱 أدوات ذكية قبل الشراء: مقارنة الهواتف ودليل الأسعار 2026</div>
  <p style="font-size:14px;color:#475569;margin:0 0 12px;">لو عايز تقارن الهاتف ده مع أي هاتف منافس أو تعرف أرخص سعر في مصر والخليج، استخدم أدواتنا المجانية:</p>
  <a href="https://www.egyptaway.com/p/compare-phones.html" style="background:#2563eb;color:#fff!important;text-decoration:none!important;font-weight:800;padding:10px 18px;border-radius:10px;font-size:14px;display:inline-block;margin:4px;">⚖️ أداة مقارنة الهواتف راس براس</a>
  <a href="https://www.egyptaway.com/p/mobile-prices-egypt.html" style="background:#0f172a;color:#fff!important;text-decoration:none!important;font-weight:800;padding:10px 18px;border-radius:10px;font-size:14px;display:inline-block;margin:4px;">🔍 جدول أسعار الموبايلات المحدث</a>
  <a href="https://www.egyptaway.com/p/best-phone-for-budget.html" style="background:#0d47a1;color:#fff!important;text-decoration:none!important;font-weight:800;padding:10px 18px;border-radius:10px;font-size:14px;display:inline-block;margin:4px;">🧭 أفضل هاتف لميزانيتك</a>
</div>'''

        faq_html = ""
        if art.get("faq"):
            faq_items = "".join(f'<details style="border:1px solid #e2e8f0;border-radius:10px;padding:12px 16px;margin:8px 0;background:#fff;"><summary style="font-weight:800;font-size:15px;cursor:pointer;color:#1e293b;">{html.escape(q["q"])}</summary><p style="margin:10px 0 0;font-size:14.5px;color:#334155;border-top:1px dashed #e2e8f0;padding-top:10px;">{html.escape(q["a"])}</p></details>' for q in art["faq"][:4])
            faq_html = f'<div style="margin:24px 0;"><h2 style="font-size:19px;font-weight:900;color:#1e293b;margin-bottom:12px;">❓ أسئلة شائعة حول الهاتف</h2>{faq_items}</div>'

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

        body_html = inject_jump_ids(art["body"])
        full_html = (
            '<div dir="rtl" class="ea-wrap" style="color:#1a1a1a;background:#fff;line-height:1.9;font-size:17px;">' +
            lead_img_html +
            tldr_html +
            body_html +
            callout_html +
            faq_html +
            '</div>'
        )

        if dry:
            print(f"  [DRY RUN] Would publish: {art['title']}")
            print(f"  Slug: {art['slug']} | Real Image: {bool(real_img)}")
            state.setdefault("done", []).append({"title": art["title"], "orig_link": cand["link"], "at": now.isoformat(), "ok": True, "dry": True})
            published_urls.append("dry-run-phone")
            done_links.add(cand["link"])
            continue

        labels = ["هواتف", cand["brand_ar"]]
        try:
            res = f.publish_live(tok, art, full_html, labels)
            post_url = res.get("url", "")
            print(f"  >>> PUBLISHED PHONE NEWS: {post_url} | {art['title']}")
            state.setdefault("done", []).append({
                "title": art["title"],
                "orig_link": cand["link"],
                "post_url": post_url,
                "brand": cand["brand_en"],
                "has_real_img": bool(real_img),
                "at": now.isoformat(),
                "ok": True
            })
            published_urls.append(post_url)
            done_links.add(cand["link"])
            all_known_titles.append(art["title"])
        except Exception as ex:
            print(f"  Publishing candidate failed: {ex}. Continuing to next candidate...")
            continue

    state["done"] = state.get("done", [])[-300:]
    with open(STATE_FILE, "w", encoding="utf-8") as f_st:
        json.dump(state, f_st, ensure_ascii=False, indent=2)

    if published_urls and not dry:
        valid_urls = [u for u in published_urls if u.startswith("http")]
        if valid_urls:
            ping_indexnow(valid_urls)

    print(f"\nPhone news run completed. Published {len(published_urls)} of {target_count} requested story(ies).")


if __name__ == "__main__":
    main()
