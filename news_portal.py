"""Automated Arabic News Portal Generator for news.egyptaway.com (gh-pages).

Replaces the old Google Web Stories with a fast, responsive Arabic News Portal
powered by live Egyptaway articles + Google AdSense (ca-pub-4492907070980138).
"""
import datetime
import html
import json
import os
import re
import urllib.request

CAIRO = datetime.timezone(datetime.timedelta(hours=2))
SITE_FEED = "https://www.egyptaway.com/feeds/posts/default?alt=json&max-results=36"
ADSENSE_PUB = "ca-pub-4492907070980138"
SLOT_DISPLAY = "8819678690"
SLOT_MULTIPLEX = "2110914821"


def fetch_latest_posts():
    req = urllib.request.Request(SITE_FEED, headers={"User-Agent": "Mozilla/5.0"})
    data = json.loads(urllib.request.urlopen(req, timeout=20).read().decode("utf-8", errors="ignore"))
    entries = data.get("feed", {}).get("entry", [])
    posts = []
    for e in entries:
        title = html.unescape(e.get("title", {}).get("$t", "").strip())
        url = next((l["href"] for l in e.get("link", []) if l.get("rel") == "alternate"), "")
        pub = e.get("published", {}).get("$t", "")[:10]
        cats = [c.get("term", "") for c in e.get("category", []) if c.get("term")]
        cat = cats[0] if cats else "أخبار"
        body = e.get("content", {}).get("$t", "")
        m_img = re.search(r'<img[^>]+src=["\']([^"\']+)["\']', body, re.I)
        img = m_img.group(1) if m_img else "https://cdn.jsdelivr.net/gh/mohsenxpca/matches-data@main/img/ea_logo_dark_80.png"
        txt = re.sub(r"<(script|style)[^>]*>.*?</\1>", " ", body, flags=re.S | re.I)
        txt = re.sub(r"<[^>]+>", " ", txt)
        txt = re.sub(r"\s+", " ", html.unescape(txt)).strip()
        snippet = (txt[:135] + "...") if len(txt) > 135 else txt
        if title and url:
            posts.append({
                "title": title,
                "url": url,
                "date": pub,
                "cat": cat,
                "cats": cats,
                "img": img,
                "snippet": snippet,
            })
    return posts


def build_html(posts):
    now_str = datetime.datetime.now(CAIRO).strftime("%Y-%m-%d %H:%M")
    top_cats = ["الكل", "رياضة", "خدمات", "اقتصاد", "هواتف", "تقنية", "ألعاب", "الربح", "منوعات"]

    tabs_html = "".join(
        f'<button class="tab{" active" if i == 0 else ""}" data-cat="{html.escape(c)}">{html.escape(c)}</button>'
        for i, c in enumerate(top_cats)
    )

    cards = []
    for i, p in enumerate(posts):
        cats_attr = "|".join(p["cats"])
        card = (
            f'<article class="card" data-cats="{html.escape(cats_attr)}">'
            f'<a class="thumb" href="{html.escape(p["url"])}" rel="noopener">'
            f'<img src="{html.escape(p["img"])}" alt="{html.escape(p["title"])}" loading="{"eager" if i < 3 else "lazy"}" width="640" height="360"/>'
            f'<span class="badge">{html.escape(p["cat"])}</span>'
            f'</a>'
            f'<div class="body">'
            f'<h2><a href="{html.escape(p["url"])}" rel="noopener">{html.escape(p["title"])}</a></h2>'
            f'<p>{html.escape(p["snippet"])}</p>'
            f'<div class="meta"><span>{html.escape(p["date"])}</span><a class="more" href="{html.escape(p["url"])}" rel="noopener">اقرأ التفاصيل ←</a></div>'
            f'</div>'
            f'</article>'
        )
        cards.append(card)
        if i == 5:
            cards.append(
                f'<div class="ad-box mid-ad">'
                f'<ins class="adsbygoogle" style="display:block" data-ad-client="{ADSENSE_PUB}" '
                f'data-ad-slot="{SLOT_DISPLAY}" data-ad-format="auto" data-full-width-responsive="true"></ins>'
                f'<script>(adsbygoogle=window.adsbygoogle||[]).push({{}});</script>'
                f'</div>'
            )

    grid_html = "\n".join(cards)

    return f"""<!doctype html>
<html lang="ar" dir="rtl">
<head>
  <meta charset="utf-8"/>
  <meta name="viewport" content="width=device-width, initial-scale=1"/>
  <title>أخبار ايجبتاوى | أحدث أخبار مصر والرياضة والاقتصاد والتكنولوجيا 2026</title>
  <meta name="description" content="بوابة أخبار ايجبتاوى: تغطية لحظية لأهم أخبار الرياضة، الاقتصاد، أسعار الذهب والدولار، الهواتف، الألعاب، والخدمات في مصر."/>
  <link rel="canonical" href="https://news.egyptaway.com/"/>
  <link rel="icon" href="https://www.egyptaway.com/favicon.ico"/>
  <script async crossorigin="anonymous" src="https://pagead2.googlesyndication.com/pagead/js/adsbygoogle.js?client={ADSENSE_PUB}"></script>
  <style>
    :root{{--bg:#f8fafc;--card:#ffffff;--ink:#0f172a;--mut:#64748b;--acc:#ea580c;--navy:#0e1424;--bd:#e2e8f0}}
    *{{box-sizing:border-box;margin:0;padding:0}}
    body{{font-family:system-ui,-apple-system,"Segoe UI",Tahoma,Arial,sans-serif;background:var(--bg);color:var(--ink);line-height:1.6}}
    header{{background:linear-gradient(90deg,var(--navy),#1e293b);color:#fff;border-bottom:3px solid var(--acc);position:sticky;top:0;z-index:50}}
    .wrap{{max-width:1200px;margin:0 auto;padding:0 14px}}
    .top{{display:flex;align-items:center;justify-content:space-between;gap:12px;padding:12px 0;flex-wrap:wrap}}
    .brand{{display:flex;align-items:center;gap:10px;text-decoration:none;color:#fff;font-weight:800;font-size:20px}}
    .brand img{{height:34px;width:auto}}
    .nav-links{{display:flex;gap:10px;flex-wrap:wrap}}
    .nav-links a{{color:#e2e8f0;text-decoration:none;font-size:13.5px;font-weight:600;padding:6px 12px;border-radius:999px;background:rgba(255,255,255,.08)}}
    .nav-links a:hover{{background:var(--acc);color:#fff}}
    .tabs{{display:flex;gap:8px;overflow-x:auto;padding:14px 0 6px;scrollbar-width:none}}
    .tab{{border:1px solid var(--bd);background:#fff;color:var(--ink);padding:7px 15px;border-radius:999px;font-size:13.5px;font-weight:700;cursor:pointer;white-space:nowrap}}
    .tab.active,.tab:hover{{background:var(--acc);color:#fff;border-color:var(--acc)}}
    .ad-box{{margin:16px auto;text-align:center;width:100%;overflow:hidden;min-height:90px}}
    .mid-ad{{grid-column:1 / -1}}
    .grid{{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:18px;margin:14px 0 28px}}
    @media(max-width:900px){{.grid{{grid-template-columns:repeat(2,minmax(0,1fr))}}}}
    @media(max-width:600px){{.grid{{grid-template-columns:1fr}}}}
    .card{{background:var(--card);border:1px solid var(--bd);border-radius:14px;overflow:hidden;display:flex;flex-direction:column;transition:transform .15s,box-shadow .15s}}
    .card:hover{{transform:translateY(-2px);box-shadow:0 8px 20px rgba(15,23,42,.08)}}
    .thumb{{position:relative;display:block;aspect-ratio:16/9;background:#e2e8f0;overflow:hidden}}
    .thumb img{{width:100%;height:100%;object-fit:cover;display:block}}
    .badge{{position:absolute;top:10px;right:10px;background:var(--acc);color:#fff;font-size:12px;font-weight:700;padding:3px 10px;border-radius:999px}}
    .body{{padding:14px;display:flex;flex-direction:column;gap:8px;flex:1}}
    .body h2{{font-size:16px;line-height:1.45}}
    .body h2 a{{color:var(--ink);text-decoration:none}}
    .body h2 a:hover{{color:var(--acc)}}
    .body p{{font-size:13.5px;color:var(--mut);flex:1}}
    .meta{{display:flex;align-items:center;justify-content:space-between;font-size:12px;color:var(--mut);padding-top:8px;border-top:1px solid var(--bd)}}
    .more{{color:var(--acc);font-weight:700;text-decoration:none}}
    footer{{background:var(--navy);color:#cbd5e1;padding:22px 0;margin-top:24px;text-align:center;font-size:13px}}
    footer a{{color:#fbbf24;text-decoration:none;margin:0 8px}}
  </style>
</head>
<body>
  <header>
    <div class="wrap top">
      <a class="brand" href="https://news.egyptaway.com/">
        <img src="https://cdn.jsdelivr.net/gh/mohsenxpca/matches-data@main/img/ea_logo_dark_80.png" alt="أخبار ايجبتاوى"/>
        <span>أخبار ايجبتاوى</span>
      </a>
      <nav class="nav-links">
        <a href="https://www.egyptaway.com/">الموقع الرئيسي</a>
        <a href="https://www.egyptaway.com/p/matches-today.html">مباريات اليوم</a>
        <a href="https://www.egyptaway.com/p/gold-prices-egypt.html">أسعار الذهب</a>
        <a href="https://www.egyptaway.com/p/currency-prices-egypt.html">سعر الدولار</a>
        <a href="https://www.egyptaway.com/p/mobile-prices-egypt.html">أسعار الهواتف</a>
      </nav>
    </div>
  </header>

  <main class="wrap">
    <div class="ad-box">
      <ins class="adsbygoogle" style="display:block" data-ad-client="{ADSENSE_PUB}" data-ad-slot="{SLOT_DISPLAY}" data-ad-format="auto" data-full-width-responsive="true"></ins>
      <script>(adsbygoogle=window.adsbygoogle||[]).push({{}});</script>
    </div>

    <div class="tabs" id="tabs">{tabs_html}</div>

    <section class="grid" id="grid">
      {grid_html}
    </section>

    <div class="ad-box">
      <ins class="adsbygoogle" style="display:block" data-ad-client="{ADSENSE_PUB}" data-ad-slot="{SLOT_MULTIPLEX}" data-ad-format="autorelaxed"></ins>
      <script>(adsbygoogle=window.adsbygoogle||[]).push({{}});</script>
    </div>
  </main>

  <footer>
    <div class="wrap">
      <p>© 2026 أخبار ايجبتاوى — آخر تحديث: {now_str} بتوقيت القاهرة</p>
      <p style="margin-top:8px;">
        <a href="https://www.egyptaway.com/">ايجبتاوى</a>
        <a href="https://www.egyptaway.com/p/about-us.html">من نحن</a>
        <a href="https://www.egyptaway.com/p/privacy-policy.html">سياسة الخصوصية</a>
        <a href="https://www.egyptaway.com/p/contact-us.html">اتصل بنا</a>
      </p>
    </div>
  </footer>

  <script>
    (function(){{
      var tabs=document.querySelectorAll('#tabs .tab'), cards=document.querySelectorAll('#grid .card');
      tabs.forEach(function(btn){{
        btn.addEventListener('click',function(){{
          tabs.forEach(function(b){{b.classList.remove('active');}});
          btn.classList.add('active');
          var cat=btn.getAttribute('data-cat');
          cards.forEach(function(c){{
            var cs=(c.getAttribute('data-cats')||'').split('|');
            c.style.display=(cat==='الكل'||cs.indexOf(cat)!==-1)?'flex':'none';
          }});
        }});
      }});
    }})();
  </script>
</body>
</html>"""


def main():
    out_dir = os.environ.get("OUT_DIR", "out_news")
    os.makedirs(out_dir, exist_ok=True)
    posts = fetch_latest_posts()
    html_out = build_html(posts)
    with open(os.path.join(out_dir, "index.html"), "w", encoding="utf-8") as fp:
        fp.write(html_out)
    with open(os.path.join(out_dir, "CNAME"), "w", encoding="utf-8") as fp:
        fp.write("news.egyptaway.com\n")
    with open(os.path.join(out_dir, "ads.txt"), "w", encoding="utf-8") as fp:
        fp.write("google.com, pub-4492907070980138, DIRECT, f08c47fec0942fa0\n")
    with open(os.path.join(out_dir, "robots.txt"), "w", encoding="utf-8") as fp:
        fp.write("User-agent: *\nAllow: /\n")
    print(f"Built news.egyptaway.com portal with {len(posts)} posts + AdSense ({ADSENSE_PUB}) -> {out_dir}/")


if __name__ == "__main__":
    main()
