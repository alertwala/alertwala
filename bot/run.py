import os
import json
import re
import time
from datetime import datetime
from bs4 import BeautifulSoup
from curl_cffi import requests as cffi_requests
from writer import write_alertwala_post

DB_PATH = "data/posts_db.json"
CATEGORIES = ["latest", "admit", "result", "answer", "syllabus", "admission"]
SITE_URL = "https://www.alertwala.com"

def load_db():
    os.makedirs("data", exist_ok=True)
    if os.path.exists(DB_PATH):
        with open(DB_PATH, "r", encoding="utf-8") as f:
            return json.load(f)
    return []

def save_db(posts):
    with open(DB_PATH, "w", encoding="utf-8") as f:
        json.dump(posts, f, indent=2, ensure_ascii=False)

def clean_slug(text):
    slug = re.sub(r'[^a-z0-9]+', '-', text.lower()).strip('-')
    return slug[:80]

def get_html(url, retries=3):
    """Asli Chrome browser TLS impersonation ke saath page fetch karta hai."""
    for attempt in range(retries):
        try:
            resp = cffi_requests.get(url, impersonate="chrome124", timeout=30)
            if resp.status_code == 200:
                return resp.text
        except Exception as e:
            if attempt < retries - 1:
                time.sleep(2 + attempt * 2)
            else:
                print(f"[ERROR] Fetch failed ({url}): {e}")
    return ""

def fetch_top_notifications():
    """
    Har category ke page se sirf asli notification links nikalta hai.
    Banners, ads, aur category counters ko filter out karta hai.
    """
    sources = [
        {"url": "https://www.freejobalert.com/latest-notifications/", "cat": "latest"},
        {"url": "https://www.freejobalert.com/admit-card/", "cat": "admit"},
        {"url": "https://www.freejobalert.com/exam-results/", "cat": "result"},
        {"url": "https://www.freejobalert.com/answer-key/", "cat": "answer"},
        {"url": "https://www.freejobalert.com/syllabus/", "cat": "syllabus"},
        {"url": "https://www.sarkariresult.com/admission/", "cat": "admission"},
        {"url": "https://www.freejobalert.com/entrance-exam/", "cat": "admission"},
    ]

    grouped = {cat: [] for cat in CATEGORIES}

    skip_url_words = (
        "latest-notifications", "admit-card", "exam-results", "answer-key",
        "syllabus", "entrance-exam", "admission", "category", "tag",
        "privacy-policy", "contact", "about", "wp-content", "telegram", "whatsapp",
        "10th-pass", "12th-pass", "diploma-jobs", "iti-jobs", "graduate-jobs", "btech"
    )

    junk_title_words = (
        "preferred source", "click checkbox", "last 24 hrs", "new jobs",
        "download app", "install app", "join telegram", "join whatsapp",
        "follow us", "read more", "view all"
    )

    for src in sources:
        cat = src["cat"]
        html_text = get_html(src["url"])
        if not html_text:
            continue

        soup = BeautifulSoup(html_text, "html.parser")
        seen_in_page = set()

        # Main content area ke andar hi search karein (header/sidebar ads se bachne ke liye)
        container = soup.select_one(".entry-content") or soup.select_one("#post") or soup.select_one("main") or soup

        for a_tag in container.select("table tr a[href], ul li a[href]"):
            href = a_tag.get("href", "").strip()
            link_text = " ".join(a_tag.get_text().split())

            parent_tr = a_tag.find_parent("tr")
            row_text = " ".join(parent_tr.get_text(" ").split()) if parent_tr else link_text
            title = row_text if len(link_text) < 15 else link_text
            title_lower = title.lower()

            # Junk banners aur qualification counters skip karein
            if any(jw in title_lower for jw in junk_title_words):
                continue
            if re.match(r'^(10th|12th|diploma|iti|graduate|post graduate)\s*\(', title_lower):
                continue

            if (
                href.startswith("http")
                and href not in seen_in_page
                and len(title) >= 20
                and not any(w in href.lower() for w in skip_url_words)
                and ("freejobalert.com" in href or "sarkariresult.com" in href)
            ):
                seen_in_page.add(href)
                grouped[cat].append({
                    "raw_title": title[:140],
                    "url": href,
                    "cat": cat
                })
        time.sleep(1.5)

    return grouped

def scrape_detail_page(url):
    BAD_LINK_KEYWORDS = (
        "whatsapp", "telegram", "t.me", "chat.whatsapp",
        "download app", "install app", "play.google.com", "apps.apple.com",
        "join group", "join channel", "youtube.com", "youtu.be",
        "facebook.com", "instagram.com", "twitter.com", "x.com"
    )

    html_text = get_html(url)
    if not html_text:
        return ""

    soup = BeautifulSoup(html_text, "html.parser")
    for tag in soup(["script", "style", "nav", "footer", "header", "aside"]):
        tag.decompose()

    article = soup.select_one(".entry-content") or soup.select_one("article") or soup.body
    if not article:
        return ""

    raw_text = article.get_text(separator="\n", strip=True)

    extracted_links = []
    seen_urls = set()
    for a in article.select("a[href]"):
        link_url = a.get("href", "").strip()
        link_text = " ".join(a.get_text().split())
        combined_check = f"{link_text} {link_url}".lower()

        if (
            link_url.startswith("http")
            and "freejobalert.com" not in link_url
            and "sarkariresult.com" not in link_url
            and link_url not in seen_urls
            and not any(bad in combined_check for bad in BAD_LINK_KEYWORDS)
        ):
            seen_urls.add(link_url)
            extracted_links.append(f"- {link_text or 'Official Link'}: {link_url}")

    links_block = "\n".join(extracted_links[:15])
    return f"{raw_text}\n\n=== EXTRACTED OFFICIAL LINKS ===\n{links_block}"

def generate_post_file(post, all_posts=None):
    with open("templates/post_template.html", "r", encoding="utf-8") as f:
        tpl = f.read()

    canonical_path = f"{post['category']}/{post['slug']}.html"

    # Related Posts Internal Links (SEO Boost)
    related_html = ""
    if all_posts:
        same_cat = [p for p in all_posts if p["category"] == post["category"] and p["slug"] != post["slug"]][:4]
        if same_cat:
            rel_links = "\n".join(
                f'<li><a href="{r["slug"]}.html" class="text-brand-700 hover:underline font-medium flex items-center gap-2"><i class="fa-solid fa-angle-right text-xs"></i> {r["title"]}</a></li>'
                for r in same_cat
            )
            related_html = f'''
            <div class="bg-white rounded-2xl shadow-md border border-slate-200 p-6 space-y-3">
                <h2 class="font-bold text-brand-900 text-base border-b pb-2">🔗 Related {post["category"].upper()} Updates (Must Check)</h2>
                <ul class="space-y-2 text-xs sm:text-sm">{rel_links}</ul>
            </div>'''

    body_with_related = post["main_html"].replace("<!-- RELATED_POSTS_BOX -->", related_html)

    seo_schema = f"""
    <script type="application/ld+json">
    {{
      "@context": "https://schema.org",
      "@type": "NewsArticle",
      "headline": "{post['title'].replace('"', '')}",
      "datePublished": "{post.get('iso_date', datetime.now().strftime('%Y-%m-%d'))}",
      "author": {{"@type": "Organization", "name": "AlertWala"}}
    }}
    </script>
    """

    html = (
        tpl.replace("{{META_TITLE}}", post["title"])
        .replace("{{META_DESCRIPTION}}", post["meta_description"])
        .replace("{{META_KEYWORDS}}", post["meta_keywords"])
        .replace("{{CANONICAL_PATH}}", canonical_path)
        .replace("{{GEMINI_MAIN_CONTENT}}", seo_schema + "\n" + body_with_related)
    )

    os.makedirs(post["category"], exist_ok=True)
    with open(canonical_path, "w", encoding="utf-8") as f:
        f.write(html)
    print(f"[CREATED] {canonical_path}")

def rebuild_site_pages(all_posts):
    with open("templates/category_index_template.html", "r", encoding="utf-8") as f:
        cat_tpl = f.read()

    cat_names = {
        "latest": "Latest Govt Jobs",
        "admit": "Admit Card",
        "result": "Sarkari Results",
        "admission": "Admission Forms",
        "answer": "Answer Keys",
        "syllabus": "Exam Syllabus"
    }

    for cat in CATEGORIES:
        cat_posts = [p for p in all_posts if p["category"] == cat]
        li_html = "\n".join(
            f'''<li class="group">
                <a href="{p['slug']}.html" class="block p-3 rounded-xl hover:bg-brand-50 transition">
                    <div class="flex items-center justify-between">
                        <span class="text-sm font-semibold text-brand-900 group-hover:text-brand-600">{p['title']}</span>
                        <span class="text-[10px] bg-brand-100 text-brand-800 font-bold px-2 py-0.5 rounded ml-2 whitespace-nowrap">{p.get('date_str', '2026')}</span>
                    </div>
                </a>
            </li>'''
            for p in cat_posts
        )
        page_html = cat_tpl.replace("{{CATEGORY_TITLE}}", cat_names[cat])
        page_html = page_html.replace("<!-- CATEGORY_POSTS_LIST -->", li_html)

        os.makedirs(cat, exist_ok=True)
        with open(f"{cat}/index.html", "w", encoding="utf-8") as f:
            f.write(page_html)

    with open("templates/main_index_template.html", "r", encoding="utf-8") as f:
        main_tpl = f.read()

    top_3 = all_posts[:3]
    ticker_html = " &nbsp;|&nbsp; ".join(
        f'<a href="{p["category"]}/{p["slug"]}.html" class="font-medium text-amber-300 hover:underline">🔥 {p["short_card_title"]}</a>'
        for p in top_3
    )
    main_tpl = main_tpl.replace("{{LIVE_TICKER}}", ticker_html)

    latest_jobs = [p for p in all_posts if p["category"] == "latest"]
    hero_post = latest_jobs[0] if latest_jobs else all_posts[0]
    main_tpl = main_tpl.replace("{{HERO_TITLE}}", hero_post["title"])
    main_tpl = main_tpl.replace("{{HERO_SUBTITLE}}", hero_post.get("meta_description", "Check eligibility, important dates, and apply online now."))
    main_tpl = main_tpl.replace("{{HERO_LINK}}", f"{hero_post['category']}/{hero_post['slug']}.html")

    for cat in CATEGORIES:
        box_posts = [p for p in all_posts if p["category"] == cat][:10]
        li_items = []
        for idx, p in enumerate(box_posts):
            new_badge = '<span class="text-[10px] bg-red-100 text-red-700 font-bold px-1.5 py-0.5 rounded ml-2 whitespace-nowrap">NEW</span>' if idx < 2 else ""
            li_items.append(f'''<li class="group">
                <a href="{cat}/{p['slug']}.html" class="block p-2 rounded-xl hover:bg-brand-50 transition">
                    <div class="flex items-center justify-between">
                        <span class="text-sm font-semibold text-slate-900 group-hover:text-brand-600 line-clamp-1">{p['short_card_title']}</span>
                        {new_badge}
                    </div>
                    <span class="text-xs text-slate-500 block mt-0.5">{p.get('subtitle', 'Updated: ' + p.get('date_str', '2026'))}</span>
                </a>
            </li>''')
        main_tpl = main_tpl.replace(f"<!-- {cat.upper()}_LIST -->", "\n".join(li_items))

    with open("index.html", "w", encoding="utf-8") as f:
        f.write(main_tpl)

    urls = [f"<url><loc>{SITE_URL}/</loc><priority>1.0</priority></url>"]
    for cat in CATEGORIES:
        urls.append(f"<url><loc>{SITE_URL}/{cat}/index.html</loc><priority>0.8</priority></url>")
    for p in all_posts:
        urls.append(f"<url><loc>{SITE_URL}/{p['category']}/{p['slug']}.html</loc><lastmod>{p.get('iso_date', datetime.now().strftime('%Y-%m-%d'))}</lastmod><priority>0.9</priority></url>")

    sitemap_xml = f"""<?xml version="1.0" encoding="UTF-8"?>
<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">
{chr(10).join(urls)}
</urlset>"""
    with open("sitemap.xml", "w", encoding="utf-8") as f:
        f.write(sitemap_xml)

    with open("robots.txt", "w", encoding="utf-8") as f:
        f.write(f"User-agent: *\nAllow: /\nSitemap: {SITE_URL}/sitemap.xml\n")

    print("[SUCCESS] index.html, all 6 category pages, aur sitemap.xml update ho gaye!")

def main():
    db = load_db()
    existing_urls = {p["source_url"] for p in db}
    existing_slugs = {p["slug"] for p in db}

    grouped_candidates = fetch_top_notifications()
    new_added = 0

    for cat in CATEGORIES:
        print(f"\n--- Checking Category: {cat.upper()} (Found {len(grouped_candidates[cat])} links) ---")
        
        # 1. Sirf TOP 5 sabse fresh links hi check karega (neeche ke purane links par nahi jayega)
        for item in grouped_candidates[cat][:5]:
            if item["url"] in existing_urls:
                continue

            # 2. Purane saal (2024/2025) ke archived posts ko skip karega
            title_check = item["raw_title"]
            if ("2024" in title_check or "2025" in title_check) and ("2026" not in title_check and "2027" not in title_check):
                print(f"   [OLD SKIP] Purana post skip kiya: {title_check}")
                continue

            print(f"[{cat.upper()}] Scraping Top New Item: {item['raw_title']}")
            raw_text = scrape_detail_page(item["url"])
            if len(raw_text) < 250:
                continue

            try:
                ai_post = write_alertwala_post(item["raw_title"], raw_text, cat)
                detected_cat = ai_post["category"]

                # Agar ADMISSION box ke liye scrape kiya aur woh actually koi job nikli, toh skip karein
                if cat == "admission" and detected_cat != "admission":
                    print(f"   [SKIP] '{item['raw_title']}' admission nahi balki {detected_cat} hai, agla check kar rahe hain...")
                    continue

                slug = clean_slug(ai_post["slug"])
                if slug in existing_slugs:
                    slug = f"{slug}-{int(time.time())}"

                post_record = {
                    "title": ai_post["title"],
                    "short_card_title": ai_post["short_card_title"],
                    "subtitle": f"Updated: {datetime.now().strftime('%d %b %Y')}",
                    "slug": slug,
                    "category": detected_cat,
                    "meta_description": ai_post["meta_description"],
                    "meta_keywords": ai_post["meta_keywords"],
                    "main_html": ai_post["main_html"],
                    "source_url": item["url"],
                    "date_str": datetime.now().strftime("%d %b %Y"),
                    "iso_date": datetime.now().strftime("%Y-%m-%d"),
                }

                generate_post_file(post_record, db)
                db.insert(0, post_record)
                existing_urls.add(item["url"])
                existing_slugs.add(slug)
                new_added += 1
                time.sleep(3)
                break  # 1 clean post ban gaya is category ka -> ab agli category par jao!
            except Exception as e:
                print(f"[ERROR] Gemini failed ({cat}): {e}")

    if new_added > 0:
        save_db(db)
        rebuild_site_pages(db)
    else:
        print("\nSabhi categories ke top items pehle se up-to-date hain!")

if __name__ == "__main__":
    main()