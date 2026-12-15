import json
import os
import sys
import urllib.parse as up

import requests
from bs4 import BeautifulSoup

TOKEN = os.environ.get("TELEGRAM_TOKEN", "")
CHAT_ID = os.environ.get("TELEGRAM_CHAT_ID", "")
TEST = os.environ.get("TEST", "") == "1"
KEYWORDS = ["coğrafi bilgi sistemleri", "CBS uzmanı", "GIS", "harita mühendisi"]
LOCATION = "Turkey"
SEEN_FILE = "seen.json"
HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/124.0 Safari/537.36",
    "Accept-Language": "tr-TR,tr;q=0.9,en;q=0.8",
}


def linkedin(kw):
    window = "r604800" if TEST else "r3600"  # test: son 1 hafta, normal: son 1 saat
    url = (
        "https://www.linkedin.com/jobs-guest/jobs/api/seeMoreJobPostings/search?"
        + up.urlencode({"keywords": kw, "location": LOCATION, "f_TPR": window, "start": 0})
    )
    r = requests.get(url, headers=HEADERS, timeout=20)
    r.raise_for_status()
    soup = BeautifulSoup(r.text, "html.parser")
    for card in soup.select("li"):
        a = card.select_one("a.base-card__full-link")
        title = card.select_one(".base-search-card__title")
        company = card.select_one(".base-search-card__subtitle")
        if a and title:
            yield "linkedin", a["href"].split("?")[0], title.get_text(strip=True), (
                company.get_text(strip=True) if company else ""
            )


def kariyernet(kw):
    url = "https://www.kariyer.net/is-ilanlari?" + up.urlencode({"kw": kw, "cp": 1, "sort": "date"})
    r = requests.get(url, headers=HEADERS, timeout=20)
    r.raise_for_status()
    soup = BeautifulSoup(r.text, "html.parser")
    for a in soup.select("a[href*='/is-ilani/']"):
        title = a.get_text(" ", strip=True)
        if title:
            yield "kariyer.net", up.urljoin("https://www.kariyer.net", a["href"].split("?")[0]), title, ""


SOURCES = [linkedin, kariyernet]


def send_telegram(text):
    r = requests.post(
        f"https://api.telegram.org/bot{TOKEN}/sendMessage",
        json={"chat_id": CHAT_ID, "text": text},
        timeout=20,
    )
    r.raise_for_status()


def main():
    if not TOKEN or not CHAT_ID:
        sys.exit("TELEGRAM_TOKEN ve TELEGRAM_CHAT_ID ayarlanmalı.")
    first_run = not os.path.exists(SEEN_FILE)
    seen = set(json.load(open(SEEN_FILE))) if not first_run else set()
    new_count = 0
    for source in SOURCES:
        for kw in KEYWORDS:
            try:
                items = list(source(kw))
                print(f"{source.__name__} / {kw}: {len(items)} ilan bulundu")
                if TEST:
                    for site, link, title, company in items[:1]:
                        send_telegram(f"🧪 TEST ({site})\n{title}\n{company}\n{link}")
                    continue
                for site, link, title, company in items:
                    if link in seen:
                        continue
                    seen.add(link)
                    if first_run:
                        continue
                    new_count += 1
                    send_telegram(f"🗺️ Yeni ilan ({site})\n{title}\n{company}\n{link}")
            except Exception as e:
                print(f"[{source.__name__}/{kw}] hata: {e}", file=sys.stderr)
    if TEST:
        print("Test modu bitti, seen.json değiştirilmedi.")
        return
    json.dump(sorted(seen), open(SEEN_FILE, "w"), ensure_ascii=False)
    print(f"Bitti. Yeni ilan: {new_count}")


if __name__ == "__main__":
    main()
