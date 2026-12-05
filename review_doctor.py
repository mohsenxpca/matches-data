"""Daily Review Mobile Health Check & In-Place Auto-Fix Engine (review_doctor.py).

Audits ALL published posts on www.review-mobile.com (Blog ID: 2997328666613207792)
for any errors affecting Google AdSense approval, and repairs them IN-PLACE on live posts.

STRICT SAFETY CONSTRAINTS:
1. NEVER deletes any post (zero DELETE calls).
2. NEVER reverts any post to draft (zero revert/draft calls).
3. All repairs are applied via Blogger API PATCH directly on LIVE published posts.
4. Preserves all URLs, slugs, dates, and post IDs.
5. All modified HTML must pass html_guard to ensure theme layout never breaks.

Audited and Automatically Repaired Issues:
1. Canned AI Boilerplate Removal: Strips identical copy-paste filler sections & dead TOC items.
2. Contextual Widget Cleanup: Removes misplaced price converters, comparison CTAs & static polls from non-price news posts.
3. Real Source Attribution: Replaces generic "المصدر التقني المعلن" with the actual publisher name from the URL.
4. Lead Image Caption Cleanup: Replaces repetitive boilerplate captions with the article's actual title.
5. Truncated Title Repair: Fixes cut-off Arabic titles (dangling prepositions/commas) without altering URLs.
6. Broken Internal Links: Replaces 404 internal links with closest live matching posts or official hubs.
7. Editorial Disclaimers & Low Internal Links (< 2): Ensures reviews have official disclaimers and all posts have >= 2 live internal links.
8. Image Optimizations & Accurate Label Sanitation: Fixes missing alt tags, proxies play-lh images, and enforces accurate single labels.
"""

import argparse
import html
import json
import os
import re
import sys
import time
import urllib.parse
import requests

if hasattr(sys.stdout, "reconfigure"):
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass

try:
    import html_guard
except ImportError:
    html_guard = None

BLOG_ID = "2997328666613207792"
DOMAIN = "www.review-mobile.com"
UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/124 Safari/537.36"}

HUBS = {
    "reviews_hub": f"https://{DOMAIN}/p/mobile-reviews-hub.html",
    "compare": f"https://{DOMAIN}/p/compare-phones.html",
    "best_camera": f"https://{DOMAIN}/p/best-camera-battery-phones.html",
    "best_gaming": f"https://{DOMAIN}/p/best-gaming-phones-egypt.html",
    "best_budget": f"https://{DOMAIN}/p/best-phone-for-budget.html",
    "editorial": f"https://{DOMAIN}/p/editorial-policy.html",
    "privacy": f"https://{DOMAIN}/p/privacy-policy.html",
    "terms": f"https://{DOMAIN}/p/terms.html",
    "home": f"https://{DOMAIN}/"
}

VALID_BRANDS = [
    ("ريد ماجيك", re.compile(r"\b(red ?magic|nubia)\b|ريد ماجيك", re.I)),
    ("سامسونج", re.compile(r"\b(samsung|galaxy)\b|سامسونج|جالاكسي", re.I)),
    ("أبل", re.compile(r"\b(iphone|apple)\b|(?:\b|(?<=[\s,.:]))(أبل|آبل|ابل|آيفون|ايفون)(?:\b|(?=[\s,.:]))", re.I)),
    ("شاومي", re.compile(r"\b(xiaomi|redmi|poco)\b|شاومي|ريدمي|بوكو", re.I)),
    ("اوبو", re.compile(r"\b(oppo|find\s*x|reno)\b|اوبو|أوبو", re.I)),
    ("فيفو", re.compile(r"\b(vivo|iqoo)\b|فيفو|آيكو", re.I)),
    ("هونر", re.compile(r"\b(honor|magic)\b|هونر", re.I)),
    ("ريلمى", re.compile(r"\b(realme)\b|ريلمى|ريلمي", re.I)),
    ("هواوي", re.compile(r"\b(huawei|mate|pura)\b|هواوي|هوواوى", re.I)),
    ("وان بلس", re.compile(r"\b(oneplus|one plus|nord)\b|وان بلس|ون بلس", re.I)),
    ("انفينكس", re.compile(r"\b(infinix|zero|hot\s*\d+|smart\s*\d+)\b|انفينكس|انفنيكس", re.I)),
    ("تيكنو", re.compile(r"\b(tecno|camon|spark|phantom)\b|تيكنو|تكنو", re.I)),
    ("موتورولا", re.compile(r"\b(motorola|moto\b|razr|edge\s*\d+)\b|موتورولا|موتوريلا", re.I)),
    ("بيكسل", re.compile(r"\b(pixel|google pixel)\b|بيكسل", re.I)),
    ("اسوس", re.compile(r"\b(asus|rog phone|zenfone)\b|اسوس", re.I)),
    ("نوكيا", re.compile(r"\b(nokia)\b|نوكيا", re.I)),
]

VALID_BRAND_NAMES = {name for name, _ in VALID_BRANDS} | {"اخرى"}

SOURCE_DISPLAY_NAMES = {
    "gsmarena.com": "GSMArena",
    "sammobile.com": "SamMobile",
    "gizmochina.com": "Gizmochina",
    "androidauthority.com": "Android Authority",
    "phonearena.com": "PhoneArena",
    "9to5google.com": "9to5Google",
    "9to5mac.com": "9to5Mac",
    "notebookcheck.net": "Notebookcheck",
    "masrawy.com": "مصراوي",
    "theverge.com": "The Verge",
    "androidcentral.com": "Android Central",
    "androidpolice.com": "Android Police",
    "xda-developers.com": "XDA Developers",
    "macrumors.com": "MacRumors",
    "appleinsider.com": "AppleInsider",
    "techradar.com": "TechRadar",
    "tomsguide.com": "Tom's Guide",
    "wired.com": "WIRED",
    "cnet.com": "CNET",
    "engadget.com": "Engadget",
}

EXACT_TITLE_FIXES = {
    "387985654040529337": "عمالقة الذكاء الاصطناعي يهددون سامسونج: هل تتغير خريطة الهواتف؟",
    "7785999550103911233": "شاومي تطلق جهاز Xiaomi Tag لتتبع الأغراض بدعم أندرويد وiOS",
    "8007797390821385714": "تحذير أمني لمستخدمي تطبيق Pancake: كيف تحمي بياناتك على أندرويد؟",
    "6738765643025843135": "مراجعة Huawei Mate 90 Air: المواصفات الكاملة والسعر والعيوب",
    "7147500611864718469": "مراجعة itel City 300 الشاملة: المواصفات والأداء والسعر",
    "5085545345167561448": "جوجل تختبر Android Fast Switch لاستخدام رقم هاتف واحد على جهازين",
    "4464400959972218481": "مراجعة Oppo Reno17 Pro النسخة الصينية: المواصفات الكاملة والسعر",
    "1512602574836679221": "مراجعة Honor Choice T10: المواصفات الكاملة والأداء والسعر",
    "2741804248315249309": "مراجعة هاتف Philips S7220: المواصفات الكاملة والسعر والمميزات",
    "6273885145817672922": "مراجعة اختبار أفضل هاتف لميزة إزالة الأجسام بالذكاء الاصطناعي",
    "6954785854782776079": "هاتف Honor القادم ببطارية 13,500 مللي أمبير: أبرز التسريبات",
    "2674108935378100260": "تسريبات هواتف iPhone 18 وiPhone Air 2: أبرز التغييرات المتوقعة",
}

DISCLAIMER_HTML = (
    '<div class="rv-box" style="background:#f8fafc;border-right:4px solid #64748b;'
    'padding:12px 16px;margin:18px 0;font-size:14px;color:#334155;border-radius:8px;line-height:1.7;">'
    '<strong>تنويه تحريري:</strong> هذه المراجعة مبنية على المواصفات الرسمية والمصادر المعلنة، وليست تجربة استخدام شخصية.'
    '</div>'
)


def get_token():
    """Retrieves Blogger OAuth access token from GitHub secrets or local storage."""
    client_id = os.environ.get("BLOGGER_CLIENT_ID", "").strip().strip('"')
    client_secret = os.environ.get("BLOGGER_CLIENT_SECRET", "").strip().strip('"')
    refresh_token = os.environ.get("BLOGGER_REFRESH_TOKEN", "").strip().strip('"')

    if client_id and client_secret and refresh_token:
        r = requests.post("https://oauth2.googleapis.com/token", data={
            "client_id": client_id,
            "client_secret": client_secret,
            "refresh_token": refresh_token,
            "grant_type": "refresh_token"
        }, timeout=30)
        if r.status_code == 200:
            return r.json()["access_token"]
        print(f"Warning: Token refresh failed ({r.status_code}): {r.text[:150]}")

    # Try importing local blogger_api (auto-refreshes token if expired)
    try:
        pipeline_dir = r"c:\Users\H\Documents\blogger-pipeline"
        if os.path.isdir(pipeline_dir) and pipeline_dir not in sys.path:
            sys.path.insert(0, pipeline_dir)
        import blogger_api as ba
        if hasattr(ba, "_access_token"):
            return ba._access_token()
    except Exception as e:
        print("Local blogger_api token error:", e)

    sys.exit("Error: No valid Blogger OAuth credentials found.")


def fetch_all_live_posts(tok, limit=2000):
    """Fetches all published live posts from Blogger API."""
    posts = []
    page = None
    while len(posts) < limit:
        q = {
            "maxResults": min(100, limit - len(posts)),
            "fetchBodies": "true",
            "status": "live"
        }
        if page:
            q["pageToken"] = page
        url = f"https://www.googleapis.com/blogger/v3/blogs/{BLOG_ID}/posts"
        r = requests.get(url, params=q, headers={"Authorization": f"Bearer {tok}"}, timeout=60)
        if r.status_code != 200:
            print(f"Error fetching posts ({r.status_code}): {r.text[:200]}")
            break
        data = r.json()
        items = data.get("items", [])
        if not items:
            break
        posts.extend(items)
        page = data.get("nextPageToken")
        if not page:
            break
    return posts


def extract_path(u):
    p = urllib.parse.urlparse(u.strip())
    return urllib.parse.unquote(p.path).rstrip("/")


def extract_brand(text):
    for name, pattern in VALID_BRANDS:
        if pattern.search(text):
            return name
    return "اخرى"


def source_name_from_url(url):
    try:
        host = (urllib.parse.urlparse(url).netloc or "").lower().lstrip("www.")
        for dom, name in SOURCE_DISPLAY_NAMES.items():
            if host == dom or host.endswith("." + dom):
                return name
        return host or "المصدر الرسمي"
    except Exception:
        return "المصدر الرسمي"


def is_review_or_specs(title):
    """Accurately distinguishes dedicated phone reviews/specs/comparisons from general smartphone news."""
    t = (title or "").strip().lower()

    # Dedicated phone reviews starting with "مراجعة" (except generic roundups/deals)
    if t.startswith("مراجعة ") and not re.search(r"مراجعة عروض|مراجعة الدليل|مراجعة اختبار", t):
        return True

    # Explicitly news-style articles even if they mention "أسعار" or "مواصفات"
    news_signals = (
        r"لماذا\s|تسريب|تسريبات|تخفيضات|رفع أسعار|رفعت.*أسعار|ترفع أسعار|زيادة.*أسعار|صدمة أسعار|"
        r"تستعد لإطلاق|تخطط|هل تقترب|هل تقتحم|هل تنافس|هل ستدفع|تحذير|ثغرة|برمجية خبيثة|حصان طروادة|"
        r"حجز مسبق|موعد إطلاق|أزمة|تحديث\s|مستقبل\s|ثورة الصوتيات|سماعات|تتبع الأغراض|باور بانك|"
        r"مراجعة عروض|هاتف آبل القابل للطي بسعر|هاتف بنفس الاسم|أرخص هاتف|أرخص موبايل|أفضل هواتف|"
        r"افضل هواتف|أفضل الهواتف|أقوى وأفضل|موبايلات بتشغل|حل مشكلة|كيف تحول|كيف تعثر|كيف تستعيد|"
        r"أفضل موبايل|افضل موبايل|موبايل شاومي في حدود|الفرق بين هاتف الشركة"
    )
    if re.search(news_signals, t, re.I):
        return False

    # True dedicated phone reviews, specs sheets, and head-to-head phone comparisons
    review_signals = (
        r"^مراجعة\b|مراجعة هاتف|مراجعة شاملة|"
        r"سعر ومواصفات|مواصفات وسعر|أسعار ومواصفات|اسعار ومواصفات|مواصفات وأسعار|"
        r"السعر والمواصفات الكاملة|بهذا السعر والمواصفات|المواصفات والمميزات|"
        r"مواصفات .* التفصيلية|مواصفات .* الكاملة|المواصفات الكاملة والسعر|"
        r"^تقييم\s|^دليل شراء\s|^معاينة\s|"
        r"مقارنة .* ضد|مقارنة شاملة بين|مقارنة بين\s|الفرق بين هاتف سامسونج"
    )
    if re.search(review_signals, t, re.I):
        return True

    # Bare model specs announcements like "Oppo Reno 17 Pro: المواصفات الكاملة والسعر"
    if re.search(r"المواصفات الكاملة|المميزات والعيوب", t, re.I) and re.search(r"[a-z]{2,}\s+\w*\d", t, re.I):
        return True

    return False


def remove_balanced_div_by_class(content, class_name, preceding_h2_pattern=None):
    """Safely removes a <div class="...class_name...">...</div> block respecting nested divs and scripts/quotes."""
    pattern = re.compile(
        rf'<div\b[^>]*\bclass=["\'][^"\']*\b{re.escape(class_name)}\b[^"\']*["\'][^>]*>',
        re.I
    )
    changed = False
    while True:
        m = pattern.search(content)
        if not m:
            break
        start = m.start()
        # Optionally strip immediately preceding heading (e.g. <h2>أداة تفاعلية...</h2>)
        if preceding_h2_pattern:
            before = content[:start]
            hm = re.search(preceding_h2_pattern + r"\s*$", before, re.I | re.S)
            if hm:
                start = hm.start()

        # Walk forward tracking <div> depth while skipping <script>...</script> and quoted attribute strings
        pos = m.end()
        depth = 1
        n = len(content)
        while pos < n and depth > 0:
            # Skip <script>...</script> blocks completely
            if content[pos:pos + 7].lower() == "<script":
                end_sc = content.lower().find("</script>", pos)
                if end_sc == -1:
                    break
                pos = end_sc + 9
                continue
            if content[pos] == "<":
                # Find tag end respecting quotes inside attributes (e.g. onclick="...<div>...</div>...")
                i = pos + 1
                in_q = None
                while i < n:
                    ch = content[i]
                    if in_q:
                        if ch == in_q:
                            in_q = None
                    else:
                        if ch in ('"', "'"):
                            in_q = ch
                        elif ch == ">":
                            break
                    i += 1
                tag_str = content[pos:i + 1]
                tag_low = tag_str.lower()
                if re.match(r"^<div(?:\s|>)", tag_low):
                    depth += 1
                elif re.match(r"^</div\s*>", tag_low):
                    depth -= 1
                pos = i + 1
            else:
                pos += 1

        if depth != 0:
            # Unbalanced source HTML; abort this removal safely
            break

        content = content[:start] + content[pos:]
        changed = True
    return content, changed


def strip_canned_boilerplate(content):
    """Removes identical copy-paste filler sections injected by older engine versions."""
    orig = content
    removed = False

    # 1. Old review_engine news filler: "الأثر المتوقع على المنافسة وتجربة المستخدم" + "نصيحة محرري «رفيو» للمقبلين على الشراء"
    p_news_filler = re.compile(
        r'<h2[^>]*>\s*الأثر المتوقع على المنافسة وتجربة المستخدم\s*</h2>\s*'
        r'<p>\s*يمثل هذا التطور خطوة استراتيجية هامة في مسار شركة.*?</p>'
        r'(?:\s*<p>\s*ومن المتوقع أن يدفع هذا الإعلان.*?</p>)?'
        r'(?:\s*<h3[^>]*>\s*نصيحة محرري «رفيو» للمقبلين على الشراء\s*</h3>\s*'
        r'<p>\s*إن كنت تفكر في اقتناء هاتف جديد.*?</p>)?',
        re.S
    )
    new_c, n1 = p_news_filler.subn("", content)
    if n1:
        content = new_c
        removed = True

    # 2. Old review_engine review filler: "تحليل إضافي وتوقعات الأداء للمستخدم"
    p_rev_filler = re.compile(
        r'<h2[^>]*>\s*تحليل إضافي وتوقعات الأداء للمستخدم\s*</h2>\s*'
        r'<p>\s*بالنظر إلى مواصفات.*?</p>'
        r'(?:\s*<p>\s*كما تساهم الواجهة المحدثة.*?</p>)?',
        re.S
    )
    new_c, n2 = p_rev_filler.subn("", content)
    if n2:
        content = new_c
        removed = True

    # 3. Old review_doctor canned FAQ filler
    p_doc_faq = re.compile(
        r'<div class="rv-box"[^>]*>\s*<h3[^>]*>\s*الأسئلة الأكثر شيوعاً ودليل الشراء حول.*?ما هي أبرز نقاط القوة التي يقدمها الهاتف في فئته السعرية\?.*?</div>',
        re.S
    )
    new_c, n3 = p_doc_faq.subn("", content)
    if n3:
        content = new_c
        removed = True

    if removed:
        # Clean dead TOC jump items referencing removed filler headings
        content = re.sub(
            r'<li[^>]*>\s*<a[^>]*>\s*(?:الأثر المتوقع على المنافسة وتجربة المستخدم|تحليل إضافي وتوقعات الأداء للمستخدم)\s*</a>\s*</li>',
            "",
            content
        )
        # Ensure we didn't make the article thin (< 500 visible words)
        visible_words = len(re.sub(r'<style[\s\S]*?</style>|<script[\s\S]*?</script>|<[^>]+>', ' ', content).split())
        if visible_words < 500:
            return orig, False

    return content, removed


def fix_truncated_title(pid, title):
    """Repairs cut-off Arabic titles safely without changing post permalinks."""
    t = (title or "").strip()
    if pid in EXACT_TITLE_FIXES and t != EXACT_TITLE_FIXES[pid]:
        return EXACT_TITLE_FIXES[pid]

    # General cleanup for trailing broken punctuation
    if re.search(r"[،,:;]$", t):
        cleaned = re.sub(r"[،,:;\s]+$", "", t).strip()
        if len(cleaned) >= 20:
            return cleaned

    # General cleanup for dangling Arabic preposition/pronoun at the very end
    dangling = re.compile(r"\s+(مع|في|من|على|إلى|عن|أو|بسبب|بعد|قبل|عند|حول|بدون|بين|ضد|خلال|هو|هي|التي|الذي)$")
    if dangling.search(t):
        if ":" in t and len(t.split(":")[0].strip()) >= 24:
            return t.split(":")[0].strip()
        return dangling.sub("", t).strip()

    return t


def find_best_link_replacement(broken_href, live_posts_map, fallback_brand=None):
    """Finds the most relevant live article to replace a broken 404 internal link."""
    pth = extract_path(broken_href)
    slug = pth.split("/")[-1].replace(".html", "").replace("-", " ").strip().lower()

    if "xiaomi-wide-screen" in broken_href:
        for p in live_posts_map.values():
            if "xiaomi-wide-screen-smartphone-leak" in p.get("url", ""):
                return p.get("url"), p.get("title")
    if "enough-phone" in broken_href:
        for p in live_posts_map.values():
            if "enough-phone-review-small-android" in p.get("url", ""):
                return p.get("url"), p.get("title")
    if "realme-p1" in broken_href:
        for p in live_posts_map.values():
            if "realme" in p.get("url", "") and "مراجعة" in p.get("title", ""):
                return p.get("url"), p.get("title")
    if "v40" in broken_href:
        for p in live_posts_map.values():
            if "vivo" in p.get("url", ""):
                return p.get("url"), p.get("title")

    slug_tokens = set(slug.split()) - {"review", "phone", "specs", "html", "the", "and"}
    best_match = None
    best_score = 0
    for p_url, p_obj in live_posts_map.items():
        p_pth = extract_path(p_url)
        p_slug = p_pth.split("/")[-1].replace(".html", "").replace("-", " ").strip().lower()
        p_tokens = set(p_slug.split())
        overlap = len(slug_tokens & p_tokens)
        score = overlap * 2 + (1 if is_review_or_specs(p_obj.get("title", "")) else 0)
        if overlap >= 2 and score > best_score:
            best_score = score
            best_match = (p_url, p_obj.get("title"))

    if best_match:
        return best_match

    brand = fallback_brand or extract_brand(slug)
    if brand and brand != "اخرى":
        for p_url, p_obj in live_posts_map.items():
            if brand in p_obj.get("labels", []) and is_review_or_specs(p_obj.get("title", "")):
                return p_url, p_obj.get("title")

    if is_review_or_specs(slug) or "review" in slug:
        return HUBS["reviews_hub"], "دليل مراجعات الموبايلات الشامل"
    return HUBS["compare"], "قارن بين الهواتف الذكية"


def patch_post(tok_box, post_id, payload):
    """Safely updates title, content and/or labels on a live published post via PATCH (auto-refreshes token on 401)."""
    if html_guard and "content" in payload:
        html_guard.check(payload, f"/posts/{post_id}")

    url = f"https://www.googleapis.com/blogger/v3/blogs/{BLOG_ID}/posts/{post_id}"
    for attempt in range(3):
        r = requests.patch(
            url,
            headers={"Authorization": f"Bearer {tok_box[0]}", "Content-Type": "application/json"},
            json=payload,
            timeout=45
        )
        if r.status_code == 200:
            return True, "OK"
        if r.status_code == 401 and attempt == 0:
            print("  🔄 Access token expired mid-run; refreshing OAuth token...")
            tok_box[0] = get_token()
            continue
        if r.status_code >= 500 and attempt < 2:
            time.sleep(3 * (attempt + 1))
            continue
        return False, f"HTTP {r.status_code}: {r.text[:200]}"
    return False, "Max retries exceeded"


def audit_and_repair_blog(dry_run=False, limit=2000):
    """Main audit & in-place repair routine (ZERO deletions, ZERO drafts)."""
    print(f"[{time.strftime('%Y-%m-%d %H:%M:%S')}] Starting Review Doctor v2 (Dry Run: {dry_run}, Limit: {limit})...")
    tok_box = [get_token()]
    posts = fetch_all_live_posts(tok_box[0], limit=limit)
    print(f"Loaded {len(posts)} live published posts from Review Mobile.")

    live_posts_map = {p.get("url"): p for p in posts if p.get("url")}
    live_paths = {extract_path(u) for u in live_posts_map.keys()}

    total_scanned = len(posts)
    stats = {
        "broken_links": 0,
        "boilerplate_stripped": 0,
        "widgets_cleaned": 0,
        "sources_named": 0,
        "captions_cleaned": 0,
        "titles_fixed": 0,
        "disclaimers": 0,
        "internal_links": 0,
        "alt_tags": 0,
        "labels": 0,
    }
    thin_posts_list = []
    updated_posts = 0
    report = []

    for idx, p in enumerate(posts, 1):
        pid = p.get("id")
        title = p.get("title", "")
        post_url = p.get("url", "")
        labels = p.get("labels", [])
        content = p.get("content", "")

        new_title = title
        new_content = content
        new_labels = list(labels)
        post_modified = False
        post_reasons = []

        # ---------------------------------------------------------
        # 0. Truncated Title Fix (preserves exact permalink URL)
        # ---------------------------------------------------------
        fixed_t = fix_truncated_title(pid, title)
        if fixed_t != title:
            new_title = fixed_t
            post_modified = True
            stats["titles_fixed"] += 1
            post_reasons.append(f"Fixed truncated title -> {fixed_t}")

        brand = extract_brand(new_title)
        is_specs_or_rev = is_review_or_specs(new_title)
        mentions_price = bool(re.search(r"سعر|أسعار|دولار|يورو|جنيه|ريال|درهم|خصم|تخفيض|\$|€|£", new_title))

        # ---------------------------------------------------------
        # 1. Strip Canned Copy-Paste Boilerplate Filler
        # ---------------------------------------------------------
        cleaned_bp, bp_changed = strip_canned_boilerplate(new_content)
        if bp_changed:
            new_content = cleaned_bp
            post_modified = True
            stats["boilerplate_stripped"] += 1
            post_reasons.append("Stripped copy-paste boilerplate filler")

        # ---------------------------------------------------------
        # 2. Remove Misplaced Phone Widgets on Non-Price News Posts
        # ---------------------------------------------------------
        if not is_specs_or_rev and not mentions_price:
            w_changed = False
            new_content, c1 = remove_balanced_div_by_class(
                new_content,
                "rv-tool",
                preceding_h2_pattern=r"<h2[^>]*>\s*أداة تفاعلية:[^<]*</h2>"
            )
            new_content, c2 = remove_balanced_div_by_class(new_content, "rv-cta")
            new_content, c3 = remove_balanced_div_by_class(new_content, "rv-vote")
            w_changed = c1 or c2 or c3
            if w_changed:
                post_modified = True
                stats["widgets_cleaned"] += 1
                post_reasons.append("Removed misplaced phone price/CTA/poll widgets from news post")

        # ---------------------------------------------------------
        # 3. Replace Generic Source Text ("المصدر التقني المعلن") with Real Publisher Name
        # ---------------------------------------------------------
        src_pat = re.compile(
            r'(المصادر الرسمية:\s*)?<a([^>]*href=["\'](https?://[^"\']+)["\'][^>]*)>\s*المصدر التقني المعلن\s*</a>',
            re.I
        )
        if src_pat.search(new_content):
            def _rep_src(m):
                prefix = "المصدر: " if m.group(1) else ""
                attrs = m.group(2)
                href = m.group(3)
                return f'{prefix}<a{attrs}>{html.escape(source_name_from_url(href))}</a>'
            new_content = src_pat.sub(_rep_src, new_content)
            post_modified = True
            stats["sources_named"] += 1
            post_reasons.append("Named real source publisher")

        # ---------------------------------------------------------
        # 4. Replace Repetitive Generic Image Caption
        # ---------------------------------------------------------
        cap_pat = re.compile(r'<figcaption>\s*صورة تفصيلية توضح عتاد ومواصفات [^<]+</figcaption>')
        if cap_pat.search(new_content):
            new_content = cap_pat.sub(f"<figcaption>{html.escape(new_title)}</figcaption>", new_content)
            post_modified = True
            stats["captions_cleaned"] += 1
            post_reasons.append("Replaced repetitive lead figcaption")

        # ---------------------------------------------------------
        # 5. Broken Internal Link Audit & Auto-Fix (against ALL live posts)
        # ---------------------------------------------------------
        int_links = set(re.findall(r'href=[\"\']\s*(https?://(?:www\.)?review-mobile\.com/[^\"\'#?]+?)\s*[\"\']', new_content))
        for l in int_links:
            clean_l = l.strip()
            pth = extract_path(clean_l)
            if re.match(r"^/\d{4}/\d\d/[^/]+\.html$", pth) and pth not in live_paths:
                rep_url, _ = find_best_link_replacement(clean_l, live_posts_map, fallback_brand=brand)
                if rep_url and rep_url != clean_l:
                    new_content = re.sub(
                        r'href=[\"\']\s*' + re.escape(clean_l) + r'\s*[\"\']',
                        f'href="{rep_url}"',
                        new_content
                    )
                    post_modified = True
                    stats["broken_links"] += 1
                    post_reasons.append(f"Fixed broken link: {pth} -> {extract_path(rep_url)}")

        # ---------------------------------------------------------
        # 6. Editorial Disclaimer Audit (Reviews)
        # ---------------------------------------------------------
        if is_specs_or_rev and "مراجعة" in new_title and "هذه المراجعة مبنية على المواصفات الرسمية" not in new_content:
            if '<div class="rv-wrap">' in new_content:
                new_content = new_content.replace('<div class="rv-wrap">', f'<div class="rv-wrap">\n{DISCLAIMER_HTML}\n', 1)
            elif "<h2>" in new_content:
                new_content = new_content.replace("<h2>", f"{DISCLAIMER_HTML}\n<h2>", 1)
            else:
                new_content = f"{DISCLAIMER_HTML}\n{new_content}"
            post_modified = True
            stats["disclaimers"] += 1
            post_reasons.append("Injected official editorial disclaimer")

        # ---------------------------------------------------------
        # 7. Low Internal Links Check (< 2 links)
        # ---------------------------------------------------------
        current_links = set(re.findall(r'href=[\"\']\s*(https?://(?:www\.)?review-mobile\.com/[^\"\'#?]+?)\s*[\"\']', new_content))
        if len(current_links) < 2:
            cands = []
            for pu, po in live_posts_map.items():
                if pu != post_url and (brand in po.get("labels", []) or brand == "اخرى"):
                    cands.append((pu, po.get("title", "")))
                if len(cands) >= 2:
                    break
            if len(cands) < 2:
                cands.append((HUBS["reviews_hub"], "دليل مراجعات الموبايلات الشامل 2026"))
                cands.append((HUBS["compare"], "قارن بين مواصفات وأسعار الهواتف الذكية"))

            links_box = f'''
<div class="rv-box" style="background:#f1f5f9;border-right:4px solid #2563eb;padding:14px 18px;margin:22px 0;border-radius:8px;">
  <h4 style="margin:0 0 10px;font-size:16px;color:#0f172a;">مقالات ذات صلة على رفيو:</h4>
  <ul style="margin:0;padding-right:20px;line-height:1.8;">
    <li><a href="{cands[0][0]}" style="color:#2563eb;font-weight:600;text-decoration:none;">{html.escape(cands[0][1])}</a></li>
    <li><a href="{cands[1][0]}" style="color:#2563eb;font-weight:600;text-decoration:none;">{html.escape(cands[1][1])}</a></li>
  </ul>
</div>
'''
            if "</div>" in new_content:
                last_div = new_content.rfind("</div>")
                new_content = new_content[:last_div] + links_box + new_content[last_div:]
            else:
                new_content += links_box

            post_modified = True
            stats["internal_links"] += 1
            post_reasons.append("Added internal links box (< 2 links)")

        # ---------------------------------------------------------
        # 8. Track Thin Posts (< 700 visible words) — REPORT ONLY, NEVER stuff canned FAQ!
        # ---------------------------------------------------------
        visible_words = len(re.sub(r'<style[\s\S]*?</style>|<script[\s\S]*?</script>|<[^>]+>', ' ', new_content).split())
        if visible_words < 700:
            thin_posts_list.append({"id": pid, "title": new_title, "url": post_url, "words": visible_words})

        # ---------------------------------------------------------
        # 9. Image Audit (Alt tags & wsrv proxy)
        # ---------------------------------------------------------
        def fix_img_tag(match):
            nonlocal post_modified
            img_html = match.group(0)

            if 'alt=' not in img_html or re.search(r'alt=[\"\']\s*[\"\']', img_html):
                clean_t = html.escape(new_title)
                if 'alt=' in img_html:
                    img_html = re.sub(r'alt=[\"\'][^\"\']*[\"\']', f'alt="{clean_t}"', img_html)
                else:
                    img_html = img_html.replace('<img ', f'<img alt="{clean_t}" ')
                stats["alt_tags"] += 1
                post_modified = True

            if "play-lh.googleusercontent.com" in img_html and "wsrv.nl" not in img_html:
                m_src = re.search(r'src=[\"\']([^\"\']+)[\"\']', img_html)
                if m_src:
                    raw_src = m_src.group(1)
                    enc_src = urllib.parse.quote(raw_src)
                    new_src = f"https://wsrv.nl/?url={enc_src}&w=1000&output=webp&q=75"
                    img_html = img_html.replace(raw_src, new_src)
                    post_modified = True

            return img_html

        new_content = re.sub(r'<img[^>]+>', fix_img_tag, new_content)

        # ---------------------------------------------------------
        # 10. Accurate Label Sanitation
        # ---------------------------------------------------------
        has_single_valid_brand = len(labels) == 1 and labels[0] in VALID_BRAND_NAMES
        has_single_news_label = len(labels) == 1 and labels[0] == "أخبار هواتف"

        if is_specs_or_rev:
            target_label = brand if brand in VALID_BRAND_NAMES else "اخرى"
            if not has_single_valid_brand or (labels[0] == "اخرى" and target_label != "اخرى"):
                new_labels = [target_label]
                post_modified = True
                stats["labels"] += 1
                post_reasons.append(f"Standardized review/specs label {labels} -> [{target_label}]")
        else:
            if not has_single_news_label:
                new_labels = ["أخبار هواتف"]
                post_modified = True
                stats["labels"] += 1
                post_reasons.append(f"Standardized news label {labels} -> ['أخبار هواتف']")

        # ---------------------------------------------------------
        # 11. Apply Safe Live PATCH to Blogger API
        # ---------------------------------------------------------
        if post_modified:
            if html_guard and new_content != content:
                prob = html_guard.problem(new_content)
                if prob:
                    print(f"⚠️ Warning: Skipped content edit on post {pid} ({new_title[:50]}): html_guard error: {prob}")
                    new_content = content

            payload = {}
            if new_title != title:
                payload["title"] = new_title
            if new_content != content:
                payload["content"] = new_content
            if new_labels != labels:
                payload["labels"] = new_labels

            if not payload:
                continue

            if not dry_run:
                ok, err = patch_post(tok_box, pid, payload)
                if ok:
                    updated_posts += 1
                    print(f"✅ Fixed Post {idx}/{total_scanned}: {new_title[:55]} | {', '.join(post_reasons)}")
                else:
                    print(f"❌ Failed to patch post {pid}: {err}")
                time.sleep(0.35)
            else:
                updated_posts += 1
                print(f"[DRY-RUN] Would fix Post {idx}/{total_scanned}: {new_title[:55]} | {', '.join(post_reasons)}")

            report.append({
                "id": pid,
                "title": new_title,
                "url": post_url,
                "fixes": post_reasons
            })

    print("\n" + "=" * 64)
    print("🎯 REVIEW DOCTOR v2 AUDIT & IN-PLACE REPAIR SUMMARY")
    print("=" * 64)
    print(f"Total Posts Scanned: {total_scanned}")
    print(f"Posts Repaired In-Place: {updated_posts}")
    print(f"  - Canned Boilerplate Stripped: {stats['boilerplate_stripped']}")
    print(f"  - Misplaced News Widgets Removed: {stats['widgets_cleaned']}")
    print(f"  - Generic Sources Named: {stats['sources_named']}")
    print(f"  - Repetitive Lead Captions Fixed: {stats['captions_cleaned']}")
    print(f"  - Truncated Titles Repaired: {stats['titles_fixed']}")
    print(f"  - Broken Internal Links Repaired: {stats['broken_links']}")
    print(f"  - Disclaimers Added: {stats['disclaimers']}")
    print(f"  - Internal Links Boxes Added: {stats['internal_links']}")
    print(f"  - Alt Tags / Images Fixed: {stats['alt_tags']}")
    print(f"  - Labels Standardized: {stats['labels']}")
    print(f"Thin Posts (<700w, reported only): {len(thin_posts_list)}")
    print(f"Mode: {'DRY RUN (No live changes)' if dry_run else 'LIVE APPLIED (Safe In-Place PATCH)'}")
    print("=" * 64)

    report_data = {
        "timestamp": time.strftime("%Y-%m-%d %H:%M:%S"),
        "dry_run": dry_run,
        "scanned": total_scanned,
        "repaired": updated_posts,
        "fixes": stats,
        "thin_posts_count": len(thin_posts_list),
        "thin_posts": thin_posts_list[:30],
        "details": report[:50]
    }
    with open("review_doctor_report.json", "w", encoding="utf-8") as fp:
        json.dump(report_data, fp, ensure_ascii=False, indent=2)

    gh = os.environ.get("GITHUB_TOKEN")
    repo = os.environ.get("GITHUB_REPOSITORY")
    if gh and repo and not dry_run and (updated_posts > 0 or thin_posts_list):
        issue_lines = [
            f"## تقرير فحص وصيانة رفيو اليومي لأدسنس ({time.strftime('%Y-%m-%d')})",
            "",
            f"- **إجمالي المقالات المفحوصة:** {total_scanned}",
            f"- **إجمالي المقالات التي تم معالجتها فوراً على المنشور (بدون حذف أو مسودات):** {updated_posts}",
            f"- **فقرات حشو مكررة تم تنظيفها:** {stats['boilerplate_stripped']}",
            f"- **أدوات أسعار/تصويت غير مناسبة تم إزالتها من الأخبار:** {stats['widgets_cleaned']}",
            f"- **مصادر عامة تم تحديثها باسم المصدر الحقيقي:** {stats['sources_named']}",
            f"- **عناوين مقطوعة تم تصحيحها:** {stats['titles_fixed']}",
            f"- **روابط داخلية مكسورة تم استبدالها بروابط حية:** {stats['broken_links']}",
            f"- **تصنيفات تم تصحيحها:** {stats['labels']}",
            f"- **مقالات قصيرة (< 700 كلمة) للمراجعة اليدوية:** {len(thin_posts_list)}",
            "",
            "### عينة من المقالات التي تم إصلاحها وتحديثها:",
            ""
        ]
        for item in report[:40]:
            issue_lines.append(f"- [{item['title']}]({item['url']}):")
            for f_item in item["fixes"]:
                issue_lines.append(f"  - {f_item}")

        try:
            r = requests.post(
                f"https://api.github.com/repos/{repo}/issues",
                json={
                    "title": f"تقرير صيانة رفيو اليومي لأدسنس ({time.strftime('%Y-%m-%d')}): تم تصحيح {updated_posts} مقال تلقائياً",
                    "body": "\n".join(issue_lines)
                },
                headers={"Authorization": f"Bearer {gh}", "Accept": "application/vnd.github+json"},
                timeout=30
            )
            if r.status_code == 201:
                print("GitHub Issue created:", r.json().get("html_url"))
            else:
                print(f"GitHub Issue warning ({r.status_code}): {r.text[:150]}")
        except Exception as e:
            print("GitHub Issue error:", e)

    return report_data


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Review Mobile Daily Health Check & In-Place Auto-Fix Engine")
    parser.add_argument("--dry-run", action="store_true", help="Audit and preview fixes without modifying posts")
    parser.add_argument("--limit", type=int, default=2000, help="Maximum number of posts to audit (default: 2000)")
    args = parser.parse_args()

    audit_and_repair_blog(dry_run=args.dry_run, limit=args.limit)
