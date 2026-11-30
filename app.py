import streamlit as st
import pandas as pd
import sqlite3
from scraper import scrape_books, scrape_gaaraas

DB = "data_collection.db"

st.set_page_config(page_title="Data Collection", layout="wide")
st.title("📊 Projet Data Collection")

page = st.sidebar.radio("Menu", ["🕷️ Scraper", "⬇️ Données brutes", "📈 Dashboard", "📝 Évaluation"])


def lire(table):
    conn = sqlite3.connect(DB)
    df = pd.read_sql(f"SELECT * FROM {table}", conn)
    conn.close()
    return df


def sauvegarder(df, table, cle):
    """Ajoute dans la base seulement les lignes pas encore présentes."""
    conn = sqlite3.connect(DB)
    existants = pd.read_sql(f"SELECT {cle} FROM {table}", conn)[cle]
    nouveau = df[~df[cle].isin(existants)]
    nouveau.to_sql(table, conn, if_exists="append", index=False)
    conn.close()
    return len(nouveau)


# ---------- PAGE 1 : SCRAPER ----------
if page == "🕷️ Scraper":
    st.header("Scraper des données")
    source = st.selectbox("Source", ["Books to Scrape", "Gaaraas"])
    max_pages = 5 if source == "Books to Scrape" else 13
    nb = st.slider("Nombre de pages", 1, max_pages, 2)

    if st.button("Lancer le scraping"):
        with st.spinner("Scraping en cours..."):
            df = scrape_books(nb) if source == "Books to Scrape" else scrape_gaaraas(nb)
        st.session_state["df"] = df
        st.session_state["source"] = source

    if "df" in st.session_state:
        df = st.session_state["df"]
        st.success(f"{len(df)} lignes récupérées ({st.session_state['source']})")
        st.dataframe(df)
        st.download_button("Télécharger en CSV", df.to_csv(index=False).encode("utf-8"),
                           "scraping.csv", "text/csv")
        if st.button("💾 Enregistrer dans la base"):
            if st.session_state["source"] == "Books to Scrape":
                n = sauvegarder(df, "books", "titre")
            else:
                n = sauvegarder(df, "voitures", "lien")
            st.info(f"{n} nouvelles lignes ajoutées à la base.")


# ---------- PAGE 2 : DONNÉES BRUTES ----------
elif page == "⬇️ Données brutes":
    st.header("Données brutes (Web Scraper, non nettoyées)")
    for nom, fichier in [("Books to Scrape", "data/books_brut_webscraper.csv"),
                         ("Gaaraas", "data/gaaraas_brut_webscraper.csv")]:
        try:
            with open(fichier, "rb") as f:
                st.download_button(f"Télécharger {nom}", f, file_name=fichier.split("/")[-1],
                                   mime="text/csv")
        except FileNotFoundError:
            st.warning(f"Fichier {fichier} introuvable.")


# ---------- PAGE 3 : DASHBOARD ----------
elif page == "📈 Dashboard":
    st.header("Dashboard (données nettoyées, Selenium)")
    tab1, tab2 = st.tabs(["📚 Livres", "🚗 Voitures"])

    with tab1:
        b = lire("books")
        c1, c2, c3 = st.columns(3)
        c1.metric("Livres", len(b))
        c2.metric("Prix moyen (£)", round(b["prix"].mean(), 2))
        c3.metric("Note moyenne", round(b["note"].mean(), 2))
        st.subheader("Prix moyen par catégorie (top 10)")
        st.bar_chart(b.groupby("categorie")["prix"].mean().sort_values(ascending=False).head(10))
        st.subheader("Répartition des notes")
        st.bar_chart(b["note"].value_counts().sort_index())

    with tab2:
        v = lire("voitures")
        c1, c2, c3 = st.columns(3)
        c1.metric("Annonces", len(v))
        c2.metric("Prix moyen (FCFA)", f"{v['prix'].mean():,.0f}")
        c3.metric("Km moyen", f"{v['kilometrage'].mean():,.0f}")
        st.subheader("Marques les plus fréquentes")
        st.bar_chart(v["marque"].value_counts().head(10))
        st.subheader("Prix moyen par année")
        st.line_chart(v.groupby("annee")["prix"].mean())
        st.subheader("Type de boîte")
        st.bar_chart(v["boite"].value_counts())


# ---------- PAGE 4 : ÉVALUATION ----------
elif page == "📝 Évaluation":
    st.header("Évaluer l'application")
    st.link_button("Formulaire Kobo", "https://ee.kobotoolbox.org/x/K7tvtYLa")
    st.link_button("Formulaire Google Forms", "https://docs.google.com/forms/d/e/1FAIpQLSdFKdIVpaskd401kVaJHKYgQJwfLAUYjMPMiP-jeTfcJmihjg/viewform")