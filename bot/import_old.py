import os
import json
from bs4 import BeautifulSoup

CATEGORIES = ["latest", "admit", "result", "admission", "answer", "syllabus"]
DB_PATH = "data/posts_db.json"

def import_existing_html():
    os.makedirs("data", exist_ok=True)
    posts = []

    for cat in CATEGORIES:
        if not os.path.exists(cat):
            continue
        for fname in os.listdir(cat):
            if not fname.endswith(".html") or fname == "index.html":
                continue
            fpath = os.path.join(cat, fname)
            with open(fpath, "r", encoding="utf-8") as f:
                soup = BeautifulSoup(f.read(), "html.parser")
            
            h1 = soup.find("h1")
            title = h1.get_text(strip=True) if h1 else fname.replace(".html", "").replace("-", " ").title()
            slug = fname.replace(".html", "")

            posts.append({
                "title": title,
                "short_card_title": title[:65],
                "subtitle": "Click to view full details",
                "slug": slug,
                "category": cat,
                "source_url": f"legacy://{cat}/{slug}",
                "is_new": False
            })

    with open(DB_PATH, "w", encoding="utf-8") as f:
        json.dump(posts, f, indent=2, ensure_ascii=False)
    print(f"Total {len(posts)} purani posts database mein save ho gayi hain!")

if __name__ == "__main__":
    import_existing_html()