import re, time, shutil
import pandas as pd
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.chrome.service import Service


def get_driver():
    options = Options()
    options.add_argument("--headless=new")
    options.add_argument("--no-sandbox")
    options.add_argument("--disable-dev-shm-usage")
    options.add_argument("--window-size=1920,1080")
    chromium = shutil.which("chromium")          # présent sur le serveur Streamlit
    chromedriver = shutil.which("chromedriver")
    if chromium and chromedriver:
        options.binary_location = chromium
        return webdriver.Chrome(service=Service(chromedriver), options=options)
    return webdriver.Chrome(options=options)     # en local


# ---------- BOOKS ----------
def scrape_books(nb_pages):
    driver = get_driver()
    liens, rows = [], []
    try:
        for p in range(1, nb_pages + 1):
            driver.get(f"https://books.toscrape.com/catalogue/page-{p}.html")
            livres = driver.find_elements(By.CSS_SELECTOR, "article.product_pod h3 a")
            for l in livres:
                liens.append((l.get_attribute("href"), p, len(livres)))

        for url, page, nb in liens:
            driver.get(url)
            infos = {}
            for tr in driver.find_elements(By.CSS_SELECTOR, "table.table-striped tr"):
                infos[tr.find_element(By.TAG_NAME, "th").text] = tr.find_element(By.TAG_NAME, "td").text
            desc = driver.find_elements(By.CSS_SELECTOR, "#product_description ~ p")
            rows.append({
                "titre": driver.find_element(By.CSS_SELECTOR, "div.product_main h1").text,
                "prix": driver.find_element(By.CSS_SELECTOR, "p.price_color").text,
                "disponibilite": driver.find_element(By.CSS_SELECTOR, "p.availability").text,
                "nb_produits_page": nb,
                "note": driver.find_element(By.CSS_SELECTOR, "p.star-rating").get_attribute("class"),
                "nb_reviews": infos.get("Number of reviews"),
                "description": desc[0].text if desc else None,
                "categorie": driver.find_elements(By.CSS_SELECTOR, "ul.breadcrumb li a")[2].text,
                "tax": infos.get("Tax"),
                "page": page,
            })
    finally:
        driver.quit()
    return clean_books(pd.DataFrame(rows))


def clean_books(df):
    df = df.copy()
    df["prix"] = df["prix"].str.replace(r"[^\d.]", "", regex=True).astype(float)
    df["tax"] = df["tax"].str.replace(r"[^\d.]", "", regex=True).astype(float)
    df["quantite"] = df["disponibilite"].str.extract(r"(\d+)").astype(float)
    df["disponibilite"] = df["disponibilite"].str.contains("In stock").map(
        {True: "En stock", False: "Rupture de stock"})
    mapping = {"One": 1, "Two": 2, "Three": 3, "Four": 4, "Five": 5}
    df["note"] = df["note"].str.replace("star-rating ", "").map(mapping)
    df["nb_reviews"] = df["nb_reviews"].astype(int)
    return df


# ---------- GAARAAS ----------
MARQUES_2_MOTS = ["Land Rover", "Alfa Romeo", "Great Wall", "Mercedes Benz", "Aston Martin"]

def parse_annonce(texte):
    lignes = [l.strip() for l in texte.split("\n") if l.strip()]
    d = {"marque": None, "modele": None, "annee": None, "prix": None,
         "kilometrage": None, "boite": None, "region": None}
    for i, l in enumerate(lignes):
        m = re.match(r"^(\d{4})\s+(.+)$", l)
        if m and d["annee"] is None:
            d["annee"] = m.group(1)
            reste = m.group(2)
            marque = reste.split(" ")[0]
            for mm in MARQUES_2_MOTS:
                if reste.lower().startswith(mm.lower()):
                    marque = mm
                    break
            d["marque"] = marque
            d["modele"] = reste[len(marque):].strip()
            if i + 1 < len(lignes):
                d["region"] = lignes[i + 1]
        if l.upper() == "PRIX" and i + 1 < len(lignes):
            d["prix"] = lignes[i + 1]
        if l.upper().startswith("KILOM") and i + 1 < len(lignes):
            d["kilometrage"] = lignes[i + 1]
        if l.lower() in ("manuelle", "automatique"):
            d["boite"] = l
    return d


def scrape_gaaraas(nb_pages):
    driver = get_driver()
    annonces, vus = [], set()
    try:
        for p in range(1, nb_pages + 1):
            driver.get(f"https://www.gaaraas.com/fr/users/dakar-auto?page={p}")
            time.sleep(1)
            cartes = driver.find_elements(By.CSS_SELECTOR, "a[href*='/vehicle_listings/annonce-']")
            nouveaux = 0
            for c in cartes:
                lien = c.get_attribute("href")
                if lien in vus:
                    continue
                vus.add(lien)
                nouveaux += 1
                d = parse_annonce(c.text)
                d["lien"] = lien
                d["page"] = p
                annonces.append(d)
            if nouveaux == 0:
                break
    finally:
        driver.quit()
    return clean_gaaraas(pd.DataFrame(annonces))


def clean_gaaraas(df):
    df = df.copy()
    if df.empty:
        return df
    df["prix"] = pd.to_numeric(df["prix"].str.replace(r"[^\d]", "", regex=True), errors="coerce")
    df["kilometrage"] = pd.to_numeric(df["kilometrage"].str.replace(r"[^\d]", "", regex=True), errors="coerce")
    df["annee"] = pd.to_numeric(df["annee"], errors="coerce")
    for col in ["marque", "modele", "boite", "region"]:
        df[col] = df[col].str.strip().str.title()
    return df.drop_duplicates(subset="lien")