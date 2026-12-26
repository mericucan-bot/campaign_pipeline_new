import time

import requests
from urllib.parse import urljoin
from bs4 import BeautifulSoup

from ..core.db import kayitli_detaylar
from .generic import HEADERS, clean_text

# Liste JSON'u yalnız başlık + görsel veriyor; description/teaserDescription
# alanlarının 192'sinde de değeri None. Bu yüzden açıklama ve tarih DETAY
# sayfasından okunur: koşullar <li> maddelerinde, ilk anlamlı madde kampanyanın
# özeti ve geçerlilik tarihi de onun içinde geçiyor.
# Açıklama dolunca normalize_item gerisini kendisi çıkarır: valid_to
# (extract_deadline), reward_type/value (detect_reward), kategori ve özet.

# Detay sayfası yalnız yeni (ya da başlığı değişmiş) kampanyalar için, aralıklı
# açılır: her turda ~190 sayfayı arka arkaya indirmek siteye gereksiz yük.
DETAY_BEKLEME_SN = 1

# Sayfadaki menü/yasal uyarı maddelerini ayıklamak için.
_PARAF_COP = (
    "çerez", "cookie", "kişisel veri", "aydınlatma metni", "tüm hakları saklıdır",
    "copyright", "halk bankası a.ş. kampanya koşullarının tamamında",
    "müşteri hizmetleri", "bize ulaşın",
)


def _paraf_detay(session, url):
    """Detay sayfasından (açıklama, koşullar) döner; ulaşılamazsa (None, None)."""
    try:
        response = session.get(url, headers=HEADERS, timeout=(8, 25))
        response.raise_for_status()
    except requests.RequestException:
        return None, None
    response.encoding = "utf-8"
    soup = BeautifulSoup(response.text, "html.parser")
    for etiket in soup(["script", "style", "nav", "footer", "header"]):
        etiket.decompose()

    maddeler = []
    for li in soup.find_all("li"):
        metin = clean_text(li.get_text(" ", strip=True))
        if not metin or len(metin) < 40:
            continue
        if any(cop in metin.casefold() for cop in _PARAF_COP):
            continue
        if metin not in maddeler:
            maddeler.append(metin)

    if not maddeler:
        return None, None
    # İlk madde kampanyanın kendisini (ve tarihini) anlatır; kalanı koşullar.
    return maddeler[0], " ".join(maddeler[:12])[:4000]


def fetch_paraf():
    url = "https://www.paraf.com.tr/content/parafcard/tr/kampanyalar/_jcr_content/root/responsivegrid/filter.filtercampaigns.all.json"
    res = requests.get(url, headers=HEADERS, timeout=25)
    res.raise_for_status()
    data = res.json()

    items = []
    session = requests.Session()
    kayitli = kayitli_detaylar("Paraf")
    for x in data:
        page_url = "https://www.paraf.com.tr" + x["url"] if x["url"].startswith("/") else x["url"]
        image_url = x.get("teaserImage")
        aciklama = x.get("description") or x.get("teaserDescription")
        kosullar = None
        if not aciklama:
            baslik, eski_aciklama, eski_kosullar = kayitli.get(x["url"], (None, None, None))
            if eski_aciklama and baslik == x["title"]:
                aciklama, kosullar = eski_aciklama, eski_kosullar
            else:
                time.sleep(DETAY_BEKLEME_SN)
                aciklama, kosullar = _paraf_detay(session, page_url)
        items.append({
            "external_id": x["url"],
            "title": x["title"],
            "description": aciklama,
            "conditions": kosullar,
            "image_url": urljoin("https://www.paraf.com.tr", image_url) if image_url else None,
            "url": page_url,
        })

    return items


def fetch_paraf_premium():
    url = "https://www.paraf.com.tr/tr/kart-cesitleri/Paraf-Premium.html"
    response = requests.get(url, headers=HEADERS, timeout=(10, 60))
    response.raise_for_status()
    response.encoding = "utf-8"
    soup = BeautifulSoup(response.text, "html.parser")

    items = []
    seen = set()
    for card in soup.select(".teaser--card-list-grid-item, .teaser--prop-list-grid-item"):
        title_el = card.select_one("h2")
        link = card.select_one("a[href]")
        image = card.select_one("img")
        if not title_el or not link:
            continue

        title = clean_text(title_el.get_text(" ", strip=True))
        href = link.get("href")
        detail_url = urljoin(url, href)
        if not title or detail_url in seen:
            continue

        description = clean_text(card.get_text(" ", strip=True))
        description = description.replace(title, "", 1).replace("Keşfet", "").strip()
        image_url = None
        if image:
            image_url = image.get("src") or image.get("data-src")

        seen.add(detail_url)
        items.append(
            {
                "bank": "Paraf Premium",
                "external_id": detail_url,
                "title": title,
                "description": description or None,
                "image_url": urljoin(url, image_url) if image_url else None,
                "url": detail_url,
            }
        )

    return items
