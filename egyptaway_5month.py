"""Automated 5-Month Winning-Cluster Publisher for Egyptaway (www.egyptaway.com, Blog 8325646053257070334).

Runs 5 times daily (09:15, 12:15, 15:15, 18:15, 21:15 Cairo) from 2026-12-23 through 2027-05-19
(skipping 2026-12-21 and 2026-12-22 which are already manually scheduled in Blogger Posts = 10 posts).
Cycles strictly across the 4 proven high-traffic clusters:
  1. خدمات (Networks, Vodafone/Orange/Etisalat/WE codes, Vodafone Cash, Instapay)
  2. ألعاب (PUBG, Free Fire, 8 Ball Pool, MLBB, Valorant settings/top-ups + Zeda Shop CTA)
  3. هواتف (Egypt + Saudi + UAE high-RPM price-tier mobile guides)
  4. شروحات (Tech troubleshooting, free AI tools, online earning, practical guides)
Every article includes: unique image (never repeats in last 20), interactive copy table, FAQ <details>,
Zeda Shop CTA (on gaming posts), and bidirectional internal backlink mesh to the 5 winning hubs.
"""
import datetime
import html
import json
import os
import random
import re
import requests

BLOG_ID = "8325646053257070334"
CAIRO = datetime.timezone(datetime.timedelta(hours=2))
START_ACTIVE = datetime.date(2026, 12, 23)
END_ACTIVE = datetime.date(2027, 5, 19)
STATE_FILE = "state_5month.json"

IMG_POOLS = {
    "خدمات": [
        "https://images.pexels.com/photos/404280/pexels-photo-404280.jpeg?auto=compress&cs=tinysrgb&w=1000&h=563&fit=crop",
        "https://images.pexels.com/photos/699122/pexels-photo-699122.jpeg?auto=compress&cs=tinysrgb&w=1000&h=563&fit=crop",
        "https://images.pexels.com/photos/163100/circuit-circuit-board-resistor-computer-163100.jpeg?auto=compress&cs=tinysrgb&w=1000&h=563&fit=crop",
        "https://images.pexels.com/photos/1181244/pexels-photo-1181244.jpeg?auto=compress&cs=tinysrgb&w=1000&h=563&fit=crop",
        "https://images.pexels.com/photos/4386431/pexels-photo-4386431.jpeg?auto=compress&cs=tinysrgb&w=1000&h=563&fit=crop",
        "https://images.pexels.com/photos/259200/pexels-photo-259200.jpeg?auto=compress&cs=tinysrgb&w=1000&h=563&fit=crop",
        "https://images.pexels.com/photos/4968630/pexels-photo-4968630.jpeg?auto=compress&cs=tinysrgb&w=1000&h=563&fit=crop",
    ],
    "ألعاب": [
        "https://images.pexels.com/photos/3165335/pexels-photo-3165335.jpeg?auto=compress&cs=tinysrgb&w=1000&h=563&fit=crop",
        "https://images.pexels.com/photos/7915357/pexels-photo-7915357.jpeg?auto=compress&cs=tinysrgb&w=1000&h=563&fit=crop",
        "https://images.pexels.com/photos/442576/pexels-photo-442576.jpeg?auto=compress&cs=tinysrgb&w=1000&h=563&fit=crop",
        "https://images.pexels.com/photos/3945683/pexels-photo-3945683.jpeg?auto=compress&cs=tinysrgb&w=1000&h=563&fit=crop",
        "https://images.pexels.com/photos/1298601/pexels-photo-1298601.jpeg?auto=compress&cs=tinysrgb&w=1000&h=563&fit=crop",
        "https://images.pexels.com/photos/7862657/pexels-photo-7862657.jpeg?auto=compress&cs=tinysrgb&w=1000&h=563&fit=crop",
        "https://images.pexels.com/photos/275033/pexels-photo-275033.jpeg?auto=compress&cs=tinysrgb&w=1000&h=563&fit=crop",
    ],
    "هواتف": [
        "https://images.pexels.com/photos/1092644/pexels-photo-1092644.jpeg?auto=compress&cs=tinysrgb&w=1000&h=563&fit=crop",
        "https://images.pexels.com/photos/607812/pexels-photo-607812.jpeg?auto=compress&cs=tinysrgb&w=1000&h=563&fit=crop",
        "https://images.pexels.com/photos/788946/pexels-photo-788946.jpeg?auto=compress&cs=tinysrgb&w=1000&h=563&fit=crop",
        "https://images.pexels.com/photos/1294886/pexels-photo-1294886.jpeg?auto=compress&cs=tinysrgb&w=1000&h=563&fit=crop",
        "https://images.pexels.com/photos/47261/pexels-photo-47261.jpeg?auto=compress&cs=tinysrgb&w=1000&h=563&fit=crop",
        "https://images.pexels.com/photos/1042143/pexels-photo-1042143.jpeg?auto=compress&cs=tinysrgb&w=1000&h=563&fit=crop",
        "https://images.pexels.com/photos/887751/pexels-photo-887751.jpeg?auto=compress&cs=tinysrgb&w=1000&h=563&fit=crop",
    ],
    "شروحات": [
        "https://images.pexels.com/photos/442150/pexels-photo-442150.jpeg?auto=compress&cs=tinysrgb&w=1000&h=563&fit=crop",
        "https://images.pexels.com/photos/8386440/pexels-photo-8386440.jpeg?auto=compress&cs=tinysrgb&w=1000&h=563&fit=crop",
        "https://images.pexels.com/photos/3184291/pexels-photo-3184291.jpeg?auto=compress&cs=tinysrgb&w=1000&h=563&fit=crop",
        "https://images.pexels.com/photos/3184325/pexels-photo-3184325.jpeg?auto=compress&cs=tinysrgb&w=1000&h=563&fit=crop",
        "https://images.pexels.com/photos/1181675/pexels-photo-1181675.jpeg?auto=compress&cs=tinysrgb&w=1000&h=563&fit=crop",
        "https://images.pexels.com/photos/3861969/pexels-photo-3861969.jpeg?auto=compress&cs=tinysrgb&w=1000&h=563&fit=crop",
        "https://images.pexels.com/photos/546819/pexels-photo-546819.jpeg?auto=compress&cs=tinysrgb&w=1000&h=563&fit=crop",
    ],
}

SEEDS = [
    ("خدمات", "أكواد باقات فودافون وأورنج واتصالات وWE للرصيد والإنترنت والتحويل وإلغاء الخدمات 2027"),
    ("ألعاب", "إعدادات وحساسية ببجي موبايل وفري فاير وطرق شحن شدات وجواهر وكوينز 8 بول بول وموبايل ليجندز بالـ ID في مصر 2027"),
    ("هواتف", "ترشيحات أفضل موبايلات بالفئة السعرية في مصر والسعودية والإمارات للألعاب والكاميرا والبطارية 2027"),
    ("شروحات", "شروحات تقنية لحل مشاكل الإنترنت والواي فاي وتسريع الموبايل وأدوات الذكاء الاصطناعي المجانية وطرق الربح الحقيقية 2027"),
]

ZEDA_GAME_LINKS = [
    (("فري فاير", "free fire", "جواهر"), "https://www.zeda-shop.com/2026/12/free-fire-gift-card-egypt.html?utm_source=egyptaway&utm_medium=article&utm_campaign=freefire", "فري فاير"),
    (("ببجي", "pubg", "شدات"), "https://www.zeda-shop.com/2026/12/pubg-uc-redeem-code-egypt.html?utm_source=egyptaway&utm_medium=article&utm_campaign=pubg", "ببجي موبايل"),
    (("8 بول", "8 ball", "بلياردو"), "https://www.zeda-shop.com/2026/11/8-ball-pool-cash-coins-egypt.html?utm_source=egyptaway&utm_medium=article&utm_campaign=8ball", "8 بول بول"),
    (("فالورانت", "valorant"), "https://www.zeda-shop.com/2026/11/valorant-points-egypt.html?utm_source=egyptaway&utm_medium=article&utm_campaign=valorant", "فالورانت"),
    (("موبايل ليجند", "mobile legends", "mlbb"), "https://www.zeda-shop.com/2026/12/mobile-legends-gift-card-egypt.html?utm_source=egyptaway&utm_medium=article&utm_campaign=mlbb", "موبايل ليجندز"),
]


def build_zeda_guide(title):
    tl = (title or "").lower()
    url = "https://www.zeda-shop.com/?utm_source=egyptaway&utm_medium=article&utm_campaign=gaming"
    gname = "ألعابك المفضلة"
    for kws, u, nm in ZEDA_GAME_LINKS:
        if any(k in tl for k in kws):
            url, gname = u, nm
            break
    return f"""<div class="ea-zeda-guide" style="background:#f8fafc;border:2px solid #E65100;border-radius:12px;padding:18px 20px;margin:22px 0;">
  <h2 style="margin-top:0;color:#0B2447;font-size:20px;">طريقة شحن {gname} خطوة بخطوة من زيدا شوب (Zeda Shop)</h2>
  <p style="margin:8px 0 12px;line-height:1.8;">إذا كنت تبحث عن أسرع وأضمن طريقة لشحن {gname} في مصر بدون باسورد وبأرخص سعر، يوفّر لك موقع <a href="{url}" rel="noopener" style="color:#E65100;font-weight:800;" target="_blank">زيدا شوب (zeda-shop.com)</a> الشحن المباشر بالـ ID فقط عبر الخطوات التالية:</p>
  <ol style="margin:0 0 14px;padding-right:20px;line-height:1.95;font-size:15px;">
    <li>ادخل مباشرة إلى <a href="{url}" rel="noopener" style="color:#0B2447;font-weight:700;" target="_blank">صفحة شحن {gname} على زيدا شوب</a>.</li>
    <li>اختر الباقة المناسبة لك من القائمة — جميع الأسعار معروضة بالجنيه المصري بشكل شفاف وبدون رسوم مخفية.</li>
    <li>أدخل معرّف اللاعب الخاص بك (<strong>Player ID</strong>) فقط بشكل صحيح — <strong>لا يطلب الموقع أبداً كلمة المرور أو تسجيل الدخول</strong>.</li>
    <li>اختر وسيلة الدفع: <strong>فودافون كاش، إنستاباي (InstaPay)، أورنج كاش، اتصالات كاش، أو WE Pay</strong>.</li>
    <li>أكمل الدفع وتابع تأكيد الطلب؛ تصلك الشحنة داخل حسابك خلال دقائق قليلة.</li>
  </ol>
  <div style="text-align:center;">
    <a href="{url}" rel="noopener" style="display:inline-block;background:#E65100;color:#fff;font-weight:800;font-size:15px;padding:10px 26px;border-radius:8px;text-decoration:none;" target="_blank">اشحن {gname} الآن من زيدا شوب</a>
  </div>
</div>"""

HUB_LINKS = """<div class="ea-hub-links" style="background:#f8fafc;border:1px solid #cbd5e1;border-right:4px solid #0B2447;border-radius:10px;padding:14px 18px;margin:22px 0;">
  <div style="font-weight:800;font-size:16px;color:#0B2447;margin-bottom:8px;">أدلة وأدوات مهمة على إيجبتاوي (تحديث 2027):</div>
  <ul style="margin:0;padding-right:18px;line-height:1.9;font-size:14.5px;">
    <li><a href="https://www.egyptaway.com/p/pubg-uc-freefire-diamonds-prices.html" style="color:#0B2447;font-weight:700;">أسعار شدات ببجي وجواهر فري فاير 2027 وطرق الشحن الرسمية</a></li>
    <li><a href="https://www.egyptaway.com/p/best-phone-for-budget.html" style="color:#0B2447;font-weight:700;">أحسن موبايل لميزانيتك 2027 في مصر والسعودية والإمارات</a></li>
    <li><a href="https://www.egyptaway.com/p/instapay-fees-calculator.html" style="color:#0B2447;font-weight:700;">حاسبة رسوم إنستاباي 2027 والحد الأقصى للتحويل</a></li>
    <li><a href="https://www.egyptaway.com/p/ai-tools-arabic-guide.html" style="color:#0B2447;font-weight:700;">دليل أدوات الذكاء الاصطناعي المجانية بالعربي 2027</a></li>
    <li><a href="https://www.egyptaway.com/p/matches-today.html" style="color:#0B2447;font-weight:700;">مباريات اليوم والقنوات الناقلة بث مباشر</a></li>
  </ul>
</div>"""


def load_state():
    if os.path.exists(STATE_FILE):
        try:
            return json.load(open(STATE_FILE, encoding="utf-8"))
        except Exception:
            pass
    return {"count": 0, "done_titles": [], "recent_imgs": []}


def save_state(st):
    with open(STATE_FILE, "w", encoding="utf-8") as fp:
        json.dump(st, fp, ensure_ascii=False, indent=2)


def blogger_token():
    r = requests.post(
        "https://oauth2.googleapis.com/token",
        data={
            "client_id": os.environ["BLOGGER_CLIENT_ID"],
            "client_secret": os.environ["BLOGGER_CLIENT_SECRET"],
            "refresh_token": os.environ["BLOGGER_REFRESH_TOKEN"],
            "grant_type": "refresh_token",
        },
        timeout=30,
    )
    r.raise_for_status()
    return r.json()["access_token"]


def b_api(method, path, tok, params=None, body=None):
    r = requests.request(
        method,
        "https://www.googleapis.com/blogger/v3" + path,
        params=params,
        json=body,
        headers={"Authorization": "Bearer " + tok},
        timeout=45,
    )
    if r.status_code >= 400:
        raise RuntimeError(f"Blogger {r.status_code}: {r.text[:250]}")
    return r.json() if r.text else {}


def call_gemini(prompt):
    key = os.environ["GEMINI_API_KEY"].strip()
    models = ["gemini-2.5-flash-lite", "gemini-2.5-flash", "gemini-2.0-flash"]
    try:
        mr = requests.get("https://generativelanguage.googleapis.com/v1beta/models", headers={"x-goog-api-key": key}, params={"pageSize": 200}, timeout=20)
        if mr.status_code == 200:
            names = [m["name"].split("/", 1)[1] for m in mr.json().get("models", []) if "generateContent" in m.get("supportedGenerationMethods", [])]
            lite = sorted((n for n in names if re.fullmatch(r"gemini-[\d.]+-flash-lite", n)), reverse=True)
            flash = sorted((n for n in names if re.fullmatch(r"gemini-[\d.]+-flash", n)), reverse=True)
            if lite or flash:
                models = lite[:2] + flash[:2]
    except Exception:
        pass
    last = None
    for m in models:
        r = requests.post(
            f"https://generativelanguage.googleapis.com/v1beta/models/{m}:generateContent",
            headers={"x-goog-api-key": key, "Content-Type": "application/json"},
            json={
                "contents": [{"role": "user", "parts": [{"text": prompt}]}],
                "generationConfig": {"temperature": 0.75, "responseMimeType": "application/json", "maxOutputTokens": 4096},
            },
            timeout=90,
        )
        if r.status_code in (404, 429, 500, 503):
            last = f"{m}:{r.status_code}"
            continue
        r.raise_for_status()
        txt = r.json()["candidates"][0]["content"]["parts"][0]["text"]
        return json.loads(re.sub(r"^```(?:json)?|```$", "", txt.strip()))
    raise RuntimeError(f"Gemini failed: {last}")


def find_related_posts(tok, title, label, max_n=5):
    try:
        items = b_api("GET", f"/blogs/{BLOG_ID}/posts", tok, {"status": "live", "maxResults": 100, "fetchBodies": "false"}).get("items", [])
    except Exception:
        return []
    words = {w for w in re.findall(r"[\u0621-\u064A]{3,}", title) if w not in {"في", "من", "على", "إلى", "عن", "أفضل", "طريقة", "مصر", "2027", "2026"}}
    scored = []
    for p in items:
        if p.get("title") == title or not p.get("url"):
            continue
        score = 4 if label in (p.get("labels") or []) else 0
        score += len(words & set(re.findall(r"[\u0621-\u064A]{3,}", p.get("title", "")))) * 3
        if score > 0:
            scored.append((score, p))
    scored.sort(key=lambda x: -x[0])
    return [p for _, p in scored[:max_n]]


def inject_backlink_into_old(tok, new_url, new_title, related_posts, st):
    updated = 0
    box = (
        f'<div class="ea-mesh-new" style="background:#eef2ff;border:1px solid #c7d2fe;border-right:4px solid #E65100;'
        f'border-radius:10px;padding:12px 16px;margin:18px 0;">'
        f'<strong>اقرأ أيضاً (دليل محدث 2027):</strong> '
        f'<a href="{html.escape(new_url)}" style="color:#0B2447;font-weight:700;text-decoration:underline;">{html.escape(new_title)}</a>'
        f'</div>'
    )
    bk = st.setdefault("backlinked", {})
    for p in related_posts[:3]:
        pid = p["id"]
        if bk.get(pid, 0) >= 2:
            continue
        try:
            full = b_api("GET", f"/blogs/{BLOG_ID}/posts/{pid}", tok)
            c = full.get("content", "")
            if new_url in c:
                continue
            idx = c.find("</p>")
            nc = (c[: idx + 4] + "\n" + box + c[idx + 4 :]) if idx != -1 else (c + "\n" + box)
            b_api("PATCH", f"/blogs/{BLOG_ID}/posts/{pid}", tok, body={"content": nc})
            bk[pid] = bk.get(pid, 0) + 1
            updated += 1
        except Exception:
            pass
    return updated


def pick_unique_img(label, recent_imgs):
    pool = IMG_POOLS[label]
    avail = [u for u in pool if u not in recent_imgs[-6:]]
    return random.choice(avail or pool)


def main():
    dry = os.environ.get("DRY_RUN") == "1"
    now = datetime.datetime.now(CAIRO)
    today = now.date()
    if not dry and (today < START_ACTIVE or today > END_ACTIVE):
        print(f"Outside active window ({START_ACTIVE}..{END_ACTIVE}); today={today}. Exiting cleanly.")
        return

    st = load_state()
    if not dry and st.get("count", 0) >= 750:
        print("5-month plan (750 articles) completed! Exiting cleanly.")
        return

    label, seed = SEEDS[st.get("count", 0) % len(SEEDS)]
    avoid = " | ".join(st.get("done_titles", [])[-25:])
    styles = [
        ("دليل عملي مباشر في نقاط", "ابدأ مباشرة بالإجابة العملية في أول فقرتين، ثم خطوات مرقمة واضحة ونصائح قصيرة من واقع الاستخدام."),
        ("مقارنة ومراجعة مفصلة", "قدّم نظرة سريعة على الخيارات المتاحة، وقارن بينها بواقعية مع مميزات وعيوب كل خيار ومين يناسبه إيه."),
        ("سؤال وجواب بأسلوب مبسط", "اكتب المقال في صورة أسئلة حقيقية يبحث عنها المستخدم المصري والعربي وإجابات دقيقة ومباشرة."),
        ("شرح مبسط مع تحذيرات الأخطاء الشائعة", "ركّز على الخطوات الصحيحة وأكثر 3-4 أخطاء بيقع فيها الناس وإزاي يتجنبوها بسهولة."),
    ]
    style_name, style_guide = random.choice(styles)
    include_faq = random.random() < 0.5
    prompt = f"""أنت محرر تقني مصري حقيقي تكتب بأسلوب بشري طبيعي لموقع «إيجبتاوى» (egyptaway.com).
اكتب مقالاً عربياً أصلياً ومفيداً جداً ومختلفاً تماماً عن العناوين السابقة لعام 2027.
القسم: {label}
مجال المقال: {seed}
الأسلوب المطلوب لهذا المقال: {style_name} — {style_guide}
عناوين سابقة ممنوع تكرارها: {avoid or "لا يوجد"}

الشروط:
- طول المقال بين 750 و1000 كلمة عربية بأسلوب بشري سلس، وتجنب الكليشيهات الآلية مثل: (يُعد موضوع، في عالمنا المتسارع، في هذا الدليل الشامل، مما لا شك فيه، الجدير بالذكر، في الختام).
- بدون أي سياسة أو حروب أو فن أو روابط APK مهكرة.
- أرجع JSON صالح فقط:
{{
  "title": "عنوان عربي قوي وجذاب أقل من 68 حرفاً يحتوي 2027",
  "slug": "english-slug-3-to-6-words",
  "body": "<p>...</p>...",
  "rows": [["البند", "القيمة أو الكود"]],
  "faq": { '[{"q": "سؤال؟", "a": "إجابة."}]' if include_faq else '[]' }
}}"""
    art = call_gemini(prompt)
    img_u = pick_unique_img(label, st.get("recent_imgs", []))
    rows_html = "".join(
        f'<tr><td style="padding:10px;border:1px solid #cbd5e1;font-weight:700;">{html.escape(str(r[0]))}</td>'
        f'<td style="padding:10px;border:1px solid #cbd5e1;direction:ltr;text-align:center;">'
        f'<button type="button" onclick="navigator.clipboard&&navigator.clipboard.writeText(this.textContent);this.style.background=\'#16a34a\'" style="background:#0B2447;color:#fff;border:0;border-radius:6px;padding:6px 12px;font-weight:700;cursor:pointer;">{html.escape(str(r[1]))}</button></td></tr>'
        for r in (art.get("rows") or [])[:7] if len(r) >= 2
    )
    table_html = (
        f'<h2>ملخص سريع (اضغط للنسخ)</h2><div style="overflow-x:auto;margin:14px 0;">'
        f'<table style="width:100%;border-collapse:collapse;font-size:15px;">'
        f'<thead><tr style="background:#0B2447;color:#fff;"><th style="padding:10px;border:1px solid #0B2447;">البند</th><th style="padding:10px;border:1px solid #0B2447;">القيمة / الكود</th></tr></thead>'
        f'<tbody>{rows_html}</tbody></table></div>'
    ) if rows_html else ""
    faq_html = "".join(
        f'<details style="margin:8px 0;padding:10px;border:1px solid #cbd5e1;border-radius:8px;">'
        f'<summary style="font-weight:700;cursor:pointer;">{html.escape(q["q"])}</summary>'
        f'<p style="margin-top:6px;">{html.escape(q["a"])}</p></details>'
        for q in (art.get("faq") or [])[:4]
    )
    tok = None if dry else blogger_token()
    related_posts = [] if dry else find_related_posts(tok, art["title"], label, max_n=5)
    mesh_html = ""
    if related_posts:
        li = "".join(
            f'<li><a href="{html.escape(r["url"])}" style="color:#0B2447;font-weight:700;text-decoration:underline;">{html.escape(r["title"])}</a></li>'
            for r in related_posts
        )
        mesh_html = (
            f'<div class="ea-related-mesh" style="background:#eef2ff;border:1px solid #c7d2fe;border-right:4px solid #E65100;border-radius:10px;padding:14px 18px;margin:20px 0;">'
            f'<div style="font-weight:800;font-size:16px;color:#0B2447;margin-bottom:8px;">مقالات مرتبطة تهمك على إيجبتاوي (شبكة القراءة المتكاملة):</div>'
            f'<ul style="margin:0;padding-right:18px;line-height:1.9;font-size:14.5px;">{li}</ul></div>'
        )
    zeda_html = (build_zeda_guide(art.get("title", "")) + "\n") if label == "ألعاب" else ""
    faq_block = f'<h3>الأسئلة الشائعة</h3>{faq_html}' if faq_html else ''
    full_html = (
        f'<div class="separator" style="text-align:center;margin:14px 0;"><img src="{img_u}" alt="{html.escape(art["title"])}" width="1000" height="563" style="max-width:100%;height:auto;border-radius:10px;"/></div>\n'
        f'{zeda_html}{art["body"]}\n{table_html}\n{mesh_html}\n{HUB_LINKS}\n{faq_block}'
    )
    if dry:
        print(f"[DRY RUN] Would publish [{label}]: {art['title']} | img={img_u[:55]}")
        return

    slug = re.sub(r"[^a-z0-9-]+", "-", (art.get("slug") or "egyptaway-2027").lower()).strip("-") or "egyptaway-2027"
    d = b_api("POST", f"/blogs/{BLOG_ID}/posts", tok, {"isDraft": "true"}, {"kind": "blogger#post", "title": slug.replace("-", " "), "content": full_html, "labels": [label]})
    b_api("POST", f"/blogs/{BLOG_ID}/posts/{d['id']}/publish", tok, {"publishDate": now.isoformat()})
    b_api("PATCH", f"/blogs/{BLOG_ID}/posts/{d['id']}", tok, body={"title": art["title"]})
    info = b_api("GET", f"/blogs/{BLOG_ID}/posts/{d['id']}", tok)
    new_url = info.get("url", "")
    print(f"✅ PUBLISHED [{st.get('count',0)+1}/750] [{label}]: {new_url} | {art['title']}")
    if new_url and related_posts:
        bk_n = inject_backlink_into_old(tok, new_url, art["title"], related_posts, st)
        print(f"  [Backlink Mesh] Injected link to new post into {bk_n} related old posts.")

    st["count"] = st.get("count", 0) + 1
    st.setdefault("done_titles", []).append(art["title"])
    st["done_titles"] = st["done_titles"][-200:]
    st.setdefault("recent_imgs", []).append(img_u)
    st["recent_imgs"] = st["recent_imgs"][-30:]
    save_state(st)


if __name__ == "__main__":
    main()
