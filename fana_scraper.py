# fana_scraper.py
# Scrapes multiple pages of Fana news, extracts articles, cleans Amharic text,
# auto-detects category via keywords (score-based), saves into datasets/<category>/,
# logs metadata into index.csv and marks low-confidence as 'uncertain'.
# Previous files are deleted at the start to start fresh.

import requests
from bs4 import BeautifulSoup
import os
import re
import csv
import time
import random
from datetime import datetime
import shutil

# ---------- CONFIG ----------
BASE_LISTING_URL = "https://www.fanamc.com/ዜና/page/{}"  # page 1..N
TOTAL_PAGES = 5               # adjust as needed
REQUEST_DELAY = (0.8, 2.0)    # seconds between requests
SAVE_ROOT = "datasets"         # root folder where category folders will be created
INDEX_CSV = "index.csv"        # master index of scraped articles
USER_AGENT = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AmharicScraper/2.0"

# Category keywords
CATEGORY_KEYWORDS = {
    "sport":    ["ስፖርት", "ኳስ", "ጨዋታ", "ቡድን", "እግር ኳስ", "ውድድር", "ተዋጽኦ", "ስፖር", "ተጫዋች"],
    "economics":["ኢኮኖሚ", "ገንዘብ", "ገቢ", "ንግድ", "ቢዝነስ", "ገበያ", "ባንክ", "መንበር"],
    "accident": ["አደጋ", "ጉዳት", "እሳት", "እርግጠኛ ጉዳት", "መኪና", "በሽታ", "ተረስ", "የጉዳት"],
    "tech":     ["ቴክ", "ቴክኖሎጂ", "ኮምፒዩተር", "ስልክ", "ሞባይል", "AI", "አይይ", "ቴክናቶሎጂ", "መሣሪያ", "ሶፍትዌር"]
}
ALL_CATEGORIES = list(CATEGORY_KEYWORDS.keys()) + ["other", "uncertain"]

# Threshold for confident category assignment
CONFIDENCE_THRESHOLD = 2

# ---------- UTILITIES ----------
session = requests.Session()
session.headers.update({
    "User-Agent": USER_AGENT,
    "Accept-Language": "en-US,en;q=0.9",
    "Referer": "https://www.google.com/",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Connection": "keep-alive"
})

def clean_text_amharic(txt: str) -> str:
    if not txt:
        return ""
    txt = txt.replace("\r", " ").replace("\n", " ")
    txt = re.sub(r"[^፡።፣፤፥፦፧፨0-9፩-፱ሀ-ፐሁ-ቆቘ-ፚa-zA-Z\u0600-\u06FF\u0750-\u077F\u20A0-\u20CF\.,:;!?()\"'٪٪% ]+", " ", txt)
    txt = re.sub(r"\s+", " ", txt).strip()
    return txt

def score_category(text, title=""):
    scores = {}
    for cat, keywords in CATEGORY_KEYWORDS.items():
        count = sum(text.count(kw) for kw in keywords)
        count += sum(title.count(kw) * 2 for kw in keywords)  # title weighted double
        scores[cat] = count
    best_cat = max(scores, key=scores.get)
    best_score = scores[best_cat]
    return best_cat, best_score, scores

def ensure_folder(cat):
    p = os.path.join(SAVE_ROOT, cat)
    os.makedirs(p, exist_ok=True)
    return p

def next_filename(folder):
    existing = [f for f in os.listdir(folder) if f.endswith(".txt")]
    if not existing:
        return os.path.join(folder, f"001.txt")
    nums = []
    for f in existing:
        try:
            nums.append(int(os.path.splitext(f)[0]))
        except:
            pass
    next_num = max(nums) + 1 if nums else len(existing) + 1
    return os.path.join(folder, f"{next_num:03d}.txt")

# ---------- SCRAPE LOGIC ----------
def extract_article_from_url(url):
    try:
        resp = session.get(url, timeout=12)
        resp.raise_for_status()
    except Exception as e:
        print("  ! Request failed:", e)
        return None, None

    soup = BeautifulSoup(resp.text, "html.parser")
    title_tag = soup.find("h1")
    content_div = soup.find("div", class_=re.compile(r"td-post-content"))

    paragraphs = []
    if content_div:
        for p in content_div.find_all("p"):
            text = p.get_text(strip=True)
            if text:
                paragraphs.append(text)
    else:
        for p in soup.find_all("p"):
            t = p.get_text(strip=True)
            if t:
                paragraphs.append(t)

    title = title_tag.get_text(strip=True) if title_tag else ""
    body = " ".join(paragraphs)
    title = clean_text_amharic(title)
    body = clean_text_amharic(body)
    if not body:
        return None, None
    return title, body

def append_index_row(row):
    write_header = not os.path.exists(INDEX_CSV)
    with open(INDEX_CSV, "a", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        if write_header:
            writer.writerow(["filename", "category", "predicted_category", "score", "url", "title", "saved_at"])
        writer.writerow(row)

def scrape_listing_page(page_num, article_index_start):
    url = BASE_LISTING_URL.format(page_num)
    print(f"\n== Page {page_num} : {url}")
    try:
        r = session.get(url, timeout=12)
        r.raise_for_status()
    except Exception as e:
        print("  ! Failed to fetch listing page:", e)
        return 0

    soup = BeautifulSoup(r.text, "html.parser")
    link_tags = soup.find_all("a", class_="post-url post-title")
    print(f"Found {len(link_tags)} article links on page {page_num}")

    count = 0
    for a in link_tags:
        href = a.get("href")
        if not href:
            continue
        title, body = extract_article_from_url(href)
        if not body:
            continue

        best_cat, best_score, scores = score_category(body, title)
        save_cat = best_cat if best_score >= CONFIDENCE_THRESHOLD else "uncertain"
        print(f"Scores for '{title}': {scores} -> saved as {save_cat}")

        folder = ensure_folder(save_cat)
        file_path = next_filename(folder)

        with open(file_path, "w", encoding="utf-8") as fout:
            fout.write(f"URL: {href}\nTitle: {title}\n\n{body}")

        timestamp = datetime.utcnow().isoformat()
        append_index_row([os.path.basename(file_path), save_cat, best_cat, best_score, href, title, timestamp])

        count += 1
        time.sleep(random.uniform(*REQUEST_DELAY))

    return count

def main():
    # --- delete previous datasets and index ---
    if os.path.exists(SAVE_ROOT):
        shutil.rmtree(SAVE_ROOT)
        print(f"Deleted old '{SAVE_ROOT}' folder.")

    if os.path.exists(INDEX_CSV):
        os.remove(INDEX_CSV)
        print(f"Deleted old '{INDEX_CSV}'.")

    os.makedirs(SAVE_ROOT, exist_ok=True)
    for c in ALL_CATEGORIES:
        ensure_folder(c)

    total_scraped = 0
    next_article_index = 1
    for page in range(1, TOTAL_PAGES + 1):
        scraped = scrape_listing_page(page, next_article_index)
        total_scraped += scraped
        next_article_index += scraped
        time.sleep(random.uniform(*REQUEST_DELAY))

    print(f"\nDone. Total articles scraped: {total_scraped}")
    print(f"Saved into '{SAVE_ROOT}/<category>/' folders. Check '{INDEX_CSV}' for metadata.")

if __name__ == "__main__":
    main()
