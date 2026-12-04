"""Homepage thumbnails for new posts (mohsen 2026-11-01), every 20 minutes on GitHub Actions (thumbfix.yml).

The theme draws the homepage cards from the feed's media$thumbnail, and Blogger only sets that when the post's first image
is hosted by Google. Our engines use wsrv.nl / Pexels / jsdelivr images, so those cards started empty and the theme had to
fetch every post page to find a picture (slow, and blurry when resized). Once a post is live, Blogger renders its first image
through lh3.googleusercontent.com/blogger_img_proxy/... (the og:image of the post page). This swaps the first image's src for
that Google-hosted link through the API: same picture, same URL and date, and the card gets a real thumbnail.
Same idea as thumbs.py on mohsen's PC. Env: DRY_RUN=1, HOURS (default 48).
"""
import datetime, os, re, sys, time
import requests
import football as f

BLOGS = {"egyptaway": ("8325646053257070334", "https://www.egyptaway.com"),
         "review": ("2997328666613207792", "https://www.review-mobile.com")}
GOOGLE_HOSTED = re.compile(r"(?i)^https?://([a-z0-9-]+\.)*(googleusercontent\.com|blogspot\.com|ggpht\.com)/")
FIRST_IMG = re.compile(r"""(?is)(<img\b[^>]*?(?<![\w\-])src=)(["'])([^"']+)(\2)""")
PROXY = re.compile(r"(https://lh3\.googleusercontent\.com/blogger_img_proxy/[A-Za-z0-9_\-]+)")
DRY = os.environ.get("DRY_RUN") == "1"
HOURS = int(os.environ.get("HOURS") or 48)


def via_translate(url):
    """Cloudflare's Bot Fight Mode answers GitHub runners with 403, so read the page through Google Translate's proxy
    (www.egyptaway.com -> www-egyptaway-com.translate.goog); it keeps the og:image meta as is."""
    host, path = re.match(r"https?://([^/]+)(/.*)?$", url).groups()
    return "https://" + host.replace("-", "--").replace(".", "-") + ".translate.goog" + (path or "/") + \
        "?_x_tr_sl=ar&_x_tr_tl=en&_x_tr_hl=en"


def proxy_for(url):
    """Google-hosted link Blogger made for the post's first image, or None."""
    r = None
    for u in (url, via_translate(url)):
        try:
            r = requests.get(u, headers=f.HEAD, timeout=40)
        except requests.RequestException as e:
            print("  page error:", e)
            continue
        if r.status_code == 200:
            break
    if r is None or r.status_code != 200:
        print("  page not readable", r.status_code if r is not None else "", url)
        return None
    og = re.search(r"""<meta[^>]+property=['"]og:image['"][^>]+content=['"]([^'"]+)""", r.text) or \
        re.search(r"""<meta[^>]+content=['"]([^'"]+)['"][^>]+property=['"]og:image""", r.text)
    m = PROXY.search(og.group(1) if og else "")
    if not m:
        return None
    proxy_url = m.group(1) + "=s1600"
    try:
        chk = requests.get(proxy_url, headers=f.HEAD, timeout=10)
        if chk.status_code != 200 or len(chk.content) < 1000:
            print("  proxy image returned", chk.status_code, "skipping:", url)
            return None
    except Exception:
        return None
    return proxy_url


FIRST_IMG_TAG = re.compile(r"(?is)<img\b[^>]*>")
ORIG_SRC = re.compile(r"""(?is)\bdata-orig-src=(["'])([^"']+)\1""")


def restore_expiring_proxies(tok):
    """Google expires hardcoded lh3.googleusercontent.com/blogger_img_proxy tokens after ~30 days (HTTP 403).
    Before a post hits day 30 (window: 24-33 days old), restore its permanent data-orig-src URL so
    the in-post hero image never 403s and Blogger dynamically signs fresh thumbnails forever."""
    now = datetime.datetime.now(datetime.timezone.utc)
    if os.environ.get("REFRESH_EXPIRED") != "1" and now.minute >= 7:
        return 0
    start = (now - datetime.timedelta(days=33)).isoformat()
    end = (now - datetime.timedelta(days=24)).isoformat()
    restored = 0
    for name, (blog, site) in BLOGS.items():
        try:
            res = f.api("GET", f"/blogs/{blog}/posts", tok, {
                "status": "live", "startDate": start, "endDate": end, "maxResults": 100,
                "fetchBodies": "true", "fields": "items(id,url,content)"
            })
        except RuntimeError as e:
            print(name, "anti-expiry scan skipped:", e)
            continue
        items = res.get("items", [])
        cand = []
        for p in items:
            html_s = p.get("content", "")
            mt = FIRST_IMG_TAG.search(html_s)
            if not mt:
                continue
            tag = mt.group(0)
            ms = FIRST_IMG.search(tag)
            if not ms or "blogger_img_proxy/" not in ms.group(3):
                continue
            mo = ORIG_SRC.search(tag)
            orig_url = mo.group(2) if mo else None
            if not orig_url:
                # Fallback for pre-Nov-17 posts without data-orig-src: check if local repo img/ has the exact slug image
                slug = re.sub(r"\.html$", "", (p.get("url") or "").rstrip("/").split("/")[-1])
                for fn in (f"sports-{slug}.jpg", f"{slug}.jpg", f"review-{slug}-0.jpg"):
                    if os.path.exists(os.path.join("img", fn)):
                        orig_url = f"https://cdn.jsdelivr.net/gh/mohsenxpca/matches-data@main/img/{fn}"
                        break
            if orig_url:
                cand.append((p, mt, ms, orig_url))
        print(f"{name} anti-expiry (24-33d): {len(items)} posts checked, {len(cand)} with expiring proxy + recoverable permanent src")
        for p, mt, ms, orig_attr in cand[:20]:
            orig = orig_attr.replace("&amp;", "&")
            try:
                chk = requests.get(orig, headers=f.HEAD, timeout=12)
                if chk.status_code != 200 or len(chk.content) < 1500:
                    print("  orig not 200, keeping proxy:", orig[:70])
                    continue
            except Exception:
                continue
            if DRY:
                print("  DRY would restore permanent src:", p["url"])
                continue
            html_s = p["content"]
            tag = mt.group(0)
            new_tag = tag[:ms.start(3)] + orig_attr + tag[ms.end(3):]
            new_html = html_s[:mt.start()] + new_tag + html_s[mt.end():]
            out = f.api("PATCH", f"/blogs/{blog}/posts/{p['id']}", tok, None, {"content": new_html})
            if out.get("url") != p["url"]:
                print("  WARNING url changed on restore:", p["url"], "->", out.get("url"))
            else:
                print("  restored permanent src (anti-30d-403):", p["url"])
                restored += 1
            time.sleep(0.8)
    return restored


def main():
    tok = f.token()
    since = (datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(hours=HOURS)).isoformat()
    fixed = 0
    for name, (blog, site) in BLOGS.items():
        try:
            res = f.api("GET", f"/blogs/{blog}/posts", tok, {"status": "live", "startDate": since, "maxResults": 60,
                                                             "fetchBodies": "true", "fields": "items(id,url,content)"})
        except RuntimeError as e:
            print(name, "skipped:", e)
            continue
        items = res.get("items", [])
        todo = [p for p in items if (m := FIRST_IMG.search(p.get("content", ""))) and not GOOGLE_HOSTED.match(m.group(3))]
        print(f"{name}: {len(items)} live posts in the last {HOURS}h, {len(todo)} without a Google-hosted first image")
        for p in todo:
            new = proxy_for(p["url"])
            if not new:
                print("  no proxy yet:", p["url"])
                continue
            html = p["content"]
            m = FIRST_IMG.search(html)
            if DRY:
                print("  DRY would fix", p["url"])
                continue
            orig_src = m.group(3)
            mt = FIRST_IMG_TAG.search(html)
            has_orig = bool(mt and ORIG_SRC.search(mt.group(0)))
            if has_orig:
                new_attr = new
            else:
                new_attr = f'{new}{m.group(4)} data-orig-src={m.group(2)}{orig_src}'
            out = f.api("PATCH", f"/blogs/{blog}/posts/{p['id']}", tok, None, {"content": html[:m.start(3)] + new_attr + html[m.end(3):]})
            if out.get("url") != p["url"]:
                print("  WARNING url changed:", p["url"], "->", out.get("url"))
            else:
                print("  fixed", p["url"])
                fixed += 1
            time.sleep(1)
    restored = restore_expiring_proxies(tok)
    print("done:", fixed, "fixed,", restored, "restored (anti-30d-403)")


if __name__ == "__main__":
    sys.exit(main())
