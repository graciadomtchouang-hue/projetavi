import streamlit as st
import pandas as pd
import numpy as np
import plotly.express as px
import plotly.graph_objects as go
import re
import base64, os
import streamlit.components.v1 as components
from statsmodels.tsa.statespace.sarimax import SARIMAX
from datetime import date

st.set_page_config(page_title="AviInsight", layout="wide", page_icon="🎓")

# ══════════════════════════════════════════════════════════════════
# COULEURS + NOMS FRANÇAIS DES JOURS/MOIS (pour éviter les soucis de
# locale système et pouvoir afficher la date du jour nous-mêmes)
# ══════════════════════════════════════════════════════════════════
C = {
    "bleu": "#0038A8", "bleu_c": "#2563EB", "rouge": "#E31B23",
    "vert": "#1A8C4E", "or": "#B8860B", "gris_f": "#F5F7FB",
    "gris_t": "#6B7A9B", "texte": "#0D1733",
}
JOURS = ["lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi", "dimanche"]
MOIS  = ["janvier", "février", "mars", "avril", "mai", "juin", "juillet",
         "août", "septembre", "octobre", "novembre", "décembre"]

def logo_html(chemin="logo.png", largeur="140px"):
    """Encode une image en base64 pour l'afficher dans du HTML injecté
    (un simple <img src="fichier.png"> ne fonctionne pas dans st.markdown).
    Réutilisée aussi pour la mascotte (mascotte.png)."""
    if os.path.exists(chemin):
        with open(chemin, "rb") as f:
            b64 = base64.b64encode(f.read()).decode()
        return f'<img src="data:image/png;base64,{b64}" style="width:{largeur}; display:block; margin:auto;">'
    return ""   # pas d'image trouvée : on n'affiche rien plutôt qu'un texte moche

def date_du_jour():
    """Renvoie la date du jour en français, ex: 'Mercredi 8 juillet 2026'."""
    d = date.today()
    return f"{JOURS[d.weekday()].capitalize()} {d.day} {MOIS[d.month-1]} {d.year}"

def mois_annee_fr(d):
    """Formate une date pandas en 'Juillet 2026'."""
    return f"{MOIS[d.month-1].capitalize()} {d.year}"

def titre_page(nom):
    """Titre de page en HTML pur : évite l'icône 'lien' que Streamlit
    ajoute automatiquement à st.title() au survol. La date du jour est
    affichée à droite, sur la même ligne que le titre (flexbox)."""
    st.markdown(f"""
    <div style="display:flex; justify-content:space-between; align-items:baseline; margin-bottom:6px;">
        <h1 style="color:{C['texte']}; margin:0;">{nom}</h1>
        <p style="color:{C['gris_t']}; font-size:13px; margin:0;">{date_du_jour()}</p>
    </div>
    """, unsafe_allow_html=True)

# ── CSS global ──────────────────────────────────────────────────
st.markdown(f"""
<style>
/* même police que la maquette : police système, pas de police custom */
html, body, [class*="css"] {{ font-family: 'Segoe UI', system-ui, sans-serif !important; }}

#MainMenu, footer {{visibility: hidden;}}
[data-testid="collapsedControl"] {{ visibility: visible !important; }}
.stApp {{ background-color: {C['gris_f']}; }}

/* impression : SEUL le rapport (classe .zone-imprimable) doit apparaître */
@media print {{
    body * {{ visibility: hidden !important; }}
    .zone-imprimable, .zone-imprimable * {{ visibility: visible !important; }}
    .zone-imprimable {{ position: absolute; left: 0; top: 0; width: 100%; }}
}}

/* la page commence plus haut (moins d'espace vide en haut) */
.block-container {{ padding-top: 2rem; padding-bottom: 1rem; }}

section[data-testid="stSidebar"] {{ background-color: {C['bleu']}; }}
section[data-testid="stSidebar"] * {{ color: white !important; }}
/* sidebar compacte : moins d'espace entre les éléments, tient sur un écran */
section[data-testid="stSidebar"] .block-container {{ padding-top: 1.2rem; }}

/* espace entre boutons d'un même groupe (Panorama/Activité, Simulateur/Réglages...) */
section[data-testid="stSidebar"] [data-testid="stVerticalBlock"] {{ gap: 0.2rem; }}

.nav-label {{
    font-size: 10px; letter-spacing: 1.5px; text-transform: uppercase;
    opacity: 0.45; margin: 16px 8px 8px;   /* marge basse suffisante : pas de chevauchement avec le bouton actif */
}}

/* boutons de navigation : même alignement gauche que les titres de groupe */
section[data-testid="stSidebar"] .stButton button {{
    width: 100%; text-align: left; background: transparent;
    border: none; font-weight: 500; font-size: 12px; padding: 4px 8px;
}}
section[data-testid="stSidebar"] .stButton button[kind="primary"] {{
    background: {C['bleu_c']}; border-radius: 8px; border-left: 3px solid {C['rouge']} !important;
}}

/* titres et cartes : tailles réduites */
h1 {{ font-size: 22px !important; border-bottom: 3px solid {C['rouge']}; display:inline-block; padding-bottom:2px; }}
.kpi-card {{
    background: white; border-radius: 12px; padding: 14px 16px;
    border-left: 5px solid {C['bleu_c']}; box-shadow: 0 2px 12px rgba(0,31,91,0.08);
}}
.kpi-label {{ font-size: 11px; color: {C['gris_t']}; text-transform: uppercase; }}
.kpi-value {{ font-size: 20px; font-weight: 800; color: {C['texte']}; margin: 3px 0; }}
.kpi-sub   {{ font-size: 11px; color: {C['gris_t']}; }}

.chart-box {{
    background: white; border-radius: 12px; padding: 16px 18px;
    box-shadow: 0 2px 12px rgba(0,31,91,0.08); margin-bottom: 14px;
}}

/* champ de recherche "Dossiers" : rectangle grisé, texte plus sombre */
.stTextInput input {{
    background-color: #E9ECF4 !important; border: 1px solid #C7CEDD !important;
    border-radius: 8px !important; color: #333 !important;
}}
.stTextInput input::placeholder {{ color: #5B6478 !important; opacity: 1; }}
</style>
""", unsafe_allow_html=True)

# ══════════════════════════════════════════════════════════════════
# SESSION (connexion) — collez ici votre page de connexion validée
# ══════════════════════════════════════════════════════════════════
if "connecte" not in st.session_state:
    st.session_state.connecte = False
if "role" not in st.session_state:
    st.session_state.role = ""

if not st.session_state.connecte:

    # CSS propre à la page de connexion (couleurs + champs, repris de votre HTML)
    st.markdown(f"""
    <style>
    .login-gauche {{
        background:#002395; min-height:88vh; border-radius:10px;
        padding:30px 20px; display:flex; flex-direction:column; justify-content:space-between;
    }}
    .login-logo {{ background:white; border-radius:8px; padding:10px; width:150px; }}
    .login-app h2 {{ color:white; font-size:22px; font-weight:900; }}
    .login-app p {{ color:white; opacity:0.7; font-size:12px; margin-top:4px; }}
    .login-slogan {{ color:white; opacity:0.8; font-size:14px; line-height:1.8; margin-top:25px; }}
    .login-droite {{
        background:#ED2939; min-height:88vh; border-radius:10px;
        display:flex; flex-direction:column; align-items:center; justify-content:center;
        text-align:center; padding:30px 20px;
    }}
    .login-droite h2 {{ color:white; font-size:26px; font-weight:900; line-height:1.2; }}
    .login-droite p {{ color:white; font-size:13px; line-height:1.6; margin-top:14px; }}
    .login-trajet {{ color:white; font-size:22px; font-weight:800; letter-spacing:2px; margin-top:20px; }}
    .stTextInput input, .stSelectbox > div {{
        background:#F9FAFB !important; border:1.5px solid #E5E7EB !important; border-radius:10px !important;
    }}
    </style>
    """, unsafe_allow_html=True)

    col_g, col_c, col_d = st.columns([1, 2, 1])

    # ── Colonne gauche : bleue, logo + slogan ──
    with col_g:
        st.markdown(f"""
        <div class="login-gauche">
            <div class="login-logo">
                {logo_html()}
            </div>
            <div class="login-app">
                <h2>AvInsight</h2>
                <p>Système d'aide à la décision</p>
                <div class="login-slogan">Piloter<br>Analyser<br>Décider</div>
            </div>
        </div>
        """, unsafe_allow_html=True)

    # ── Colonne centre : formulaire réel ──
    with col_c:
        st.markdown("<br>", unsafe_allow_html=True)
        st.markdown(f"""
        <div style="text-align:center;">
            <h1 style="color:#0D1B3E; font-size:28px; font-weight:900; margin:0 0 6px;">Connexion</h1>
            <div style="width:40px; height:3px; background:#E31B23; margin:0 auto 16px;"></div>
            <p style="color:#9CA3AF; font-size:14px; margin:0 0 20px;">Accédez à votre espace de pilotage</p>
        </div>
        """, unsafe_allow_html=True)

        email = st.text_input("ADRESSE EMAIL", placeholder="prenom.nom@avicenter.fr")
        mdp   = st.text_input("MOT DE PASSE", placeholder="••••••••", type="password")
        role  = st.selectbox("PROFIL", ["Directeur", "Gestionnaire"])

        if st.button("Se connecter →", use_container_width=True):
            # Format exigé : prenom.nom@avicenter.fr
            # - uniquement des lettres de chaque côté du point (pas de tiret, chiffre, espace...)
            # - un prénom ET un nom obligatoires (séparés par un seul point)
            # - domaine @avicenter.fr exact
            motif_email = r"^[a-zA-Zàâäéèêëîïôöùûüç]+\.[a-zA-Zàâäéèêëîïôöùûüç]+@avicenter\.fr$"
            if not email or not mdp:
                st.error("Remplissez l'email et le mot de passe.")
            elif not re.match(motif_email, email, re.IGNORECASE):
                st.error("Adresse email invalide. Format attendu : prenom.nom@avicenter.fr "
                         "(prénom et nom obligatoires, sans tiret ni autre caractère).")
            else:
                st.session_state.connecte = True
                st.session_state.role = role.lower()
                st.rerun()

    # ── Colonne droite : rouge, message + mascotte ──
    with col_d:
        st.markdown(f"""
        <div class="login-droite">
            <h2>La France<br>vous attend</h2>
            <p>Chaque caution accordée<br>rapproche un étudiant camerounais<br>de son avenir en France.</p>
            <div class="login-trajet">CMR → FR</div>
            <div style="margin-top:20px;">{logo_html("mascotte.png", "110px")}</div>
        </div>
        """, unsafe_allow_html=True)

    st.stop()

# ══════════════════════════════════════════════════════════════════
# CHARGEMENT DES DONNÉES
# ══════════════════════════════════════════════════════════════════
@st.cache_data
def charger_donnees(fichier):
    """Charge les données selon 3 priorités :
    1) le fichier importé par l'utilisateur (page Réglages)
    2) la base PostgreSQL de l'entreprise si elle est accessible
    3) le CSV local, en secours (utile en développement/démo)"""
    if fichier is not None:
        df = pd.read_csv(fichier) if fichier.name.lower().endswith(".csv") else pd.read_excel(fichier)
    else:
        try:
            import psycopg2
            conn = psycopg2.connect(host="localhost", database="aviinsight",
                                     user="postgres", password="MOT_DE_PASSE", client_encoding="utf8")
            df = pd.read_sql("SELECT * FROM dossiers", conn)
            conn.close()
            # PostgreSQL renvoie les colonnes en minuscules : on les remet
            # aux noms attendus par le reste du code (Ville, Frais, etc.)
            df = df.rename(columns={
                "nom_etudiant": "Noms et Prénoms de l'étudiant", "ville": "Ville",
                "ecole": "Ecole", "gestionnaire": "Gestionnaire", "frais": "Frais",
                "delai_jours": "Delai_jours", "date_paiement_avi": "Date paiement AVI",
            })
        except Exception:
            df = pd.read_csv("dossiers_propres.csv")

    df.columns = df.columns.str.strip()

    # ── uniformiser les gestionnaires mal orthographiés ──
    df["Gestionnaire"] = df["Gestionnaire"].replace({
        "cynthai": "Cynthia", "cyntjia": "Cynthia", "CYNTHI": "Cynthia", "cynthia": "Cynthia",
        "CYNTTHI": "Cynthia", "CYNTHIA": "Cynthia", "cYNTHIA": "Cynthia",
        "Kyria": "Kyra", "Marting": "Martin", "marting": "Martin", "martin": "Martin", "MARTIN": "Martin",
        "MURIEL": "Murielle", "Muriele": "Murielle", "murielle": "Murielle",
        "Sdonie": "Sidonie", "Sindonie": "Sidonie", "sidonie": "Sidonie", "SIDONIE": "Sidonie",
        "STEPHANE": "Stephane", "stephane": "Stephane", "stephanbe": "Stephane",
        "wilfried": "Wilfried", "WILFRIED": "Wilfried",
        "vanessa": "Vanessa", "Yasmine": "Yasmina", "yasmina": "Yasmina",
        "serge": "Serge", "SERGE": "Serge", "sonia": "Sonia", "paul": "Paul", "PAUL": "Paul",
        "tatiana": "Tatiana", "michèle": "Michele", "Michèle": "Michele",
        "isaac": "Isaac", "ISAAC": "Isaac", "jordan": "Jordan", "JORDAN": "Jordan",
        "barbara": "Barbara", "BARBARA": "Barbara", "nelly": "Nelly", "nancy": "Nancy", "paloma": "Paloma",
    })

    # ── filet de sécurité : uniformise la CASSE, quelle que soit la variante ──
    # (le dictionnaire ci-dessus corrige les fautes d'orthographe connues, mais ne peut pas
    # prévoir toutes les combinaisons de majuscules/minuscules comme "MArtin" ou "CYNTHIA" :
    # ici, on compare en minuscule et on remet le nom correct, quelle que soit sa casse d'origine)
    noms_corrects = ["Cynthia", "Kyra", "Martin", "Murielle", "Sidonie", "Stephane", "Wilfried",
                     "Vanessa", "Yasmina", "Serge", "Sonia", "Paul", "Tatiana", "Michele",
                     "Isaac", "Jordan", "Barbara", "Nelly", "Nancy", "Paloma"]
    correspondance_casse = {nom.lower(): nom for nom in noms_corrects}
    df["Gestionnaire"] = df["Gestionnaire"].apply(lambda g: correspondance_casse.get(str(g).strip().lower(), g))

    # ── uniformiser les villes mal orthographiées ──
    df["Ville"] = df["Ville"].replace({
        "Yde": "Yaoundé", "yde": "Yaoundé", "Yaounde": "Yaoundé", "Ydé": "Yaoundé", "YDE": "Yaoundé",
        "DLA": "Douala", "Dla": "Douala", "dla": "Douala", "dl": "Douala",
        "Baf": "Bafoussam", "bafoussam": "Bafoussam",
    })
    # liste blanche : seules ces 4 villes existent, tout le reste devient INCONNU
    # (Country, Inconnu, INCONU, Siège, variantes non prévues, etc.)
    villes_valides = ["Yaoundé", "Douala", "Bafoussam", "France"]
    df["Ville"] = df["Ville"].apply(lambda v: v if v in villes_valides else "INCONNU")

    col_date = [c for c in df.columns if "paiement" in c.lower() or "paiment" in c.lower()][0]
    df["Date_AVI"] = pd.to_datetime(df[col_date])
    df["Annee"] = df["Date_AVI"].dt.year
    df["Mois_num"] = df["Date_AVI"].dt.month
    return df

# on utilise le fichier importé s'il existe, sinon le fichier par défaut
fichier_importe = st.session_state.get("fichier_importe", None)
FICHIER_SAISIES = "saisies_gestionnaires.csv"   # utilisé aussi plus bas, dans la page Saisie
FICHIER_MODIF = "dossiers_modifies.csv"

if os.path.exists(FICHIER_MODIF):
    # une fois que des modifications ont été enregistrées dans le Registre,
    # elles deviennent la référence : plus prioritaire que PostgreSQL/CSV/saisies
    df = pd.read_csv(FICHIER_MODIF)
    df["Date_AVI"] = pd.to_datetime(df["Date_AVI"])
    df["Annee"] = df["Date_AVI"].dt.year
    df["Mois_num"] = df["Date_AVI"].dt.month
else:
    df = charger_donnees(fichier_importe)

    # on fusionne les dossiers saisis manuellement (page Saisie) : ils apparaissent
    # ainsi automatiquement partout (Registre, KPI, graphiques, Objectifs...)
    if os.path.exists(FICHIER_SAISIES):
        saisies = pd.read_csv(FICHIER_SAISIES)
        saisies["Date_AVI"] = pd.to_datetime(saisies["Date paiement AVI"])
        saisies["Annee"] = saisies["Date_AVI"].dt.year
        saisies["Mois_num"] = saisies["Date_AVI"].dt.month
        df = pd.concat([df, saisies], ignore_index=True)

# ══════════════════════════════════════════════════════════════════
# NAVIGATION — groupes + icônes, sans ronds (boutons plutôt que radio)
# ══════════════════════════════════════════════════════════════════
NAV = {
    "TABLEAUX DE BORD": [("▣", "Panorama", "direction"), ("◈", "Activité", "commercial")],
    "DONNÉES":          [("≡", "Registre", "dossiers"), ("◎", "Anticipation", "previsions"),
                         ("▤", "Saisie", "saisie")],
    "OUTILS":           [("⬢", "Objectifs", "objectifs"), ("⊞", "Réglages", "parametres")],
}
if "page" not in st.session_state:
    st.session_state.page = "direction"

st.sidebar.markdown("""
<div style="font-size:15px; font-weight:800; margin-top:-16px;">🎓 AviInsight</div>
<div style="font-size:10px; opacity:0.6; margin:2px 0 6px;">Système d'aide à la décision</div>
<hr style="margin:0 0 2px; border-color:rgba(255,255,255,0.15);">
""", unsafe_allow_html=True)

for groupe, items in NAV.items():
    st.sidebar.markdown(f"<div class='nav-label'>{groupe}</div>", unsafe_allow_html=True)
    for icone, label, cle in items:
        # Panorama ET Objectifs sont réservés au directeur ; le reste est partagé
        if cle in ("direction", "objectifs") and st.session_state.role != "directeur":
            continue
        actif = st.session_state.page == cle
        if st.sidebar.button(f"{icone}  {label}", key=f"nav_{cle}",
                              use_container_width=True,
                              type="primary" if actif else "secondary"):
            st.session_state.page = cle

st.sidebar.divider()
st.sidebar.markdown(f"**{st.session_state.role.capitalize()}**")
st.sidebar.caption("Avi Center Cameroun")
if st.sidebar.button("🚪 Déconnexion"):
    st.session_state.connecte = False
    st.rerun()

mascotte = logo_html("mascotte.png", "70px")
if mascotte:
    st.sidebar.markdown(f"<div style='margin-top:10px;'>{mascotte}</div>", unsafe_allow_html=True)

def kpi(col, label, valeur, sous_texte):
    col.markdown(f"""
    <div class="kpi-card">
        <div class="kpi-label">{label}</div>
        <div class="kpi-value">{valeur}</div>
        <div class="kpi-sub">{sous_texte}</div>
    </div>
    """, unsafe_allow_html=True)

def rapport(cle_fichier, titre_rapport, resume, kpis_table, sections, recommandations):
    """Rapport professionnel imprimable, structuré en 6 parties :
    1. Résumé exécutif   2. Tableau des indicateurs clés (KPI)
    3+. Sections d'analyse (CA, délais, saisonnalité...)   6. Recommandations
    - kpis_table : liste de tuples (indicateur, valeur, interprétation)
    - sections : liste de tuples (titre, texte)
    - recommandations : liste de phrases (actions concrètes)
    Le rapport est archivé dans le dossier 'rapports/' pour être retrouvé plus tard
    (page Panorama). Construit sans indentation (sinon Markdown l'affiche en texte brut)."""

    lignes_kpi = "".join(
        f'<tr><td style="padding:4px 8px; border-bottom:1px solid #eee;">{ind}</td>'
        f'<td style="padding:4px 8px; border-bottom:1px solid #eee; font-weight:700;">{val}</td>'
        f'<td style="padding:4px 8px; border-bottom:1px solid #eee; color:{C["gris_t"]};">{interp}</td></tr>'
        for ind, val, interp in kpis_table)

    lignes_sections = "".join(
        f'<div style="margin-top:10px;"><b style="font-size:12px; color:{C["bleu_c"]};">{titre.upper()}</b>'
        f'<p style="font-size:13px; color:{C["texte"]}; margin:2px 0 0; line-height:1.6;">{texte}</p></div>'
        for titre, texte in sections)

    lignes_reco = "".join(f'<li style="margin-bottom:4px;">{r}</li>' for r in recommandations)

    html = (
        f'<div class="chart-box zone-imprimable">'
        f'<div style="text-align:center; border-bottom:2px solid {C["bleu"]}; padding-bottom:10px; margin-bottom:10px;">'
        f'<div style="font-size:12px; color:{C["gris_t"]}; letter-spacing:1px;">AVI CENTER</div>'
        f'<div class="chart-title" style="font-size:18px; margin-top:4px;">{titre_rapport}</div>'
        f'<div style="font-size:11px; color:{C["gris_t"]};">{date_du_jour()}</div></div>'
        f'<b style="font-size:12px; color:{C["bleu_c"]};">RÉSUMÉ EXÉCUTIF</b>'
        f'<p style="font-size:13px; color:{C["texte"]}; line-height:1.6; margin:2px 0 10px;">{resume}</p>'
        f'<table style="width:100%; border-collapse:collapse; font-size:13px;">'
        f'<tr style="background:{C["gris_f"]};"><th style="text-align:left; padding:4px 8px;">Indicateur</th>'
        f'<th style="text-align:left; padding:4px 8px;">Valeur</th>'
        f'<th style="text-align:left; padding:4px 8px;">Interprétation</th></tr>{lignes_kpi}</table>'
        f'{lignes_sections}'
        f'<div style="border-left:3px solid {C["vert"]}; padding:6px 12px; margin-top:10px;">'
        f'<b style="font-size:11px; color:{C["vert"]};">RECOMMANDATIONS</b>'
        f'<ul style="font-size:13px; color:{C["texte"]}; margin:4px 0 0; padding-left:18px;">{lignes_reco}</ul></div>'
        f'</div>'
    )
    st.markdown(html, unsafe_allow_html=True)

    # ── archivage : on garde une trace de chaque rapport généré, pour le retrouver plus tard ──
    os.makedirs("rapports", exist_ok=True)
    with open(f"rapports/{cle_fichier}.html", "w", encoding="utf-8") as f:
        f.write(html)

    # bouton d'impression : components.html exécute vraiment le JavaScript
    # (st.markdown, lui, filtre les attributs onclick pour la sécurité)
    components.html(f"""
        <button onclick="window.parent.print()" style="background:{C['bleu']}; color:white; border:none;
        border-radius:8px; padding:8px 18px; font-weight:700; cursor:pointer; font-size:14px;">
        🖨️ Imprimer</button>
    """, height=50)

page = st.session_state.page

# ══════════════════════════════════════════════════════════════════
# PANORAMA (ex Vue Direction)
# ══════════════════════════════════════════════════════════════════
if page == "direction":
    titre_page("Panorama")

    # ── sélection du mois à afficher (les KPI et le rapport portent sur CE mois) ──
    combinaisons = (df[["Annee", "Mois_num"]].dropna().drop_duplicates()
                     .sort_values(["Annee", "Mois_num"], ascending=False))
    options_mois = [f"{MOIS[int(m)-1].capitalize()} {int(a)}" for a, m in
                    zip(combinaisons["Annee"], combinaisons["Mois_num"])]
    choix = st.selectbox("📅 Mois à afficher", options_mois, index=0)
    nom_mois_choisi, annee_choisie = choix.rsplit(" ", 1)
    annee_choisie = int(annee_choisie)
    mois_choisi = MOIS.index(nom_mois_choisi.lower()) + 1

    df_mois = df[(df["Annee"] == annee_choisie) & (df["Mois_num"] == mois_choisi)]

    # ── KPI du mois sélectionné (et non plus sur toute la période) ──
    c1, c2, c3, c4 = st.columns(4)
    kpi(c1, "Chiffre d'affaires du mois", f"{df_mois['Frais'].sum()/1e6:,.1f} M", "FCFA")
    kpi(c2, "Dossiers du mois", f"{len(df_mois):,}", f"{choix}")
    kpi(c3, "Délai moyen du mois",
        f"{df_mois['Delai_jours'].mean():.1f} j" if len(df_mois) else "—", "Ouverture → paiement AVI")
    top_ville_mois = df_mois["Ville"].value_counts().idxmax() if len(df_mois) else "—"
    kpi(c4, "Top ville du mois", top_ville_mois,
        f"{df_mois['Ville'].value_counts().max()} dossiers de {nom_mois_choisi}" if len(df_mois) else "Aucun dossier")

    st.markdown("<br>", unsafe_allow_html=True)

    # ── graphique 1 : évolution du CA sur toute la période (comme à l'origine) ──
    aujourd_hui = pd.Timestamp(date.today())
    ca_mois_tout = df.groupby(pd.Grouper(key="Date_AVI", freq="MS"))["Frais"].sum().reset_index()
    fig = px.line(ca_mois_tout, x="Date_AVI", y="Frais", title="Évolution du CA mensuel",
                  color_discrete_sequence=[C["bleu_c"]])
    fig.update_traces(fill="tozeroy", fillcolor="rgba(26,86,219,0.15)")
    fig.update_layout(plot_bgcolor="white", paper_bgcolor="white")
    st.plotly_chart(fig, use_container_width=True)

    col_a, col_b = st.columns(2)
    with col_a:
        # CA par année : reflète naturellement l'année en cours au fur et à mesure
        # qu'elle avance (elle ne contient que les mois déjà écoulés, pas plus)
        ca_an = df.groupby("Annee")["Frais"].sum().reset_index()
        st.plotly_chart(px.bar(ca_an, x="Annee", y="Frais", title="CA par année",
                                color_discrete_sequence=[C["bleu"]]), use_container_width=True)
    with col_b:
        # saisonnalité : uniquement l'année en cours, jusqu'au mois actuel (pas les mois futurs, vides)
        saison = (df[(df["Annee"] == aujourd_hui.year) & (df["Mois_num"] <= aujourd_hui.month)]
                  .groupby("Mois_num")["Frais"].sum().reset_index())
        st.plotly_chart(px.bar(saison, x="Mois_num", y="Frais",
                                title=f"Saisonnalité {aujourd_hui.year} (jusqu'au mois en cours)",
                                color_discrete_sequence=[C["rouge"]]), use_container_width=True)

    # ── option : données complètes des années antérieures ──
    with st.expander("📁 Voir les données des années antérieures"):
        annees_passees = sorted(df[df["Annee"] < aujourd_hui.year]["Annee"].dropna().unique(), reverse=True)
        if annees_passees:
            annee_hist = st.selectbox("Année", [int(a) for a in annees_passees], key="annee_historique")
            df_hist = df[df["Annee"] == annee_hist]
            ca_hist = df_hist.groupby("Mois_num")["Frais"].sum().reset_index()
            st.plotly_chart(px.bar(ca_hist, x="Mois_num", y="Frais", title=f"CA mensuel — {annee_hist}",
                                    color_discrete_sequence=[C["gris_t"]]), use_container_width=True)
            st.caption(f"CA total {annee_hist} : {df_hist['Frais'].sum()/1e6:.1f} M FCFA — {len(df_hist)} dossiers")
        else:
            st.caption("Pas encore d'année antérieure complète disponible. "
                       "Dès le 1er janvier prochain, l'année en cours basculera automatiquement ici.")

    # ── rapport mensuel imprimable : porte sur le mois sélectionné plus haut ──
    mois_prec_num = 12 if mois_choisi == 1 else mois_choisi - 1
    annee_prec = annee_choisie - 1 if mois_choisi == 1 else annee_choisie
    df_mois_prec = df[(df["Annee"] == annee_prec) & (df["Mois_num"] == mois_prec_num)]
    ca_prec = df_mois_prec["Frais"].sum()
    ca_courant = df_mois["Frais"].sum()
    variation = ((ca_courant - ca_prec) / ca_prec * 100) if ca_prec else 0
    delai_moyen = df_mois["Delai_jours"].mean() if len(df_mois) else 0

    # performance de chaque gestionnaire sur le mois sélectionné
    perf_gest = (df_mois.groupby("Gestionnaire").agg(Dossiers=("Frais", "count"), CA=("Frais", "sum"))
                 .reset_index().sort_values("CA", ascending=False))
    meilleur_gest = perf_gest.iloc[0]["Gestionnaire"] if len(perf_gest) else "—"

    # mois le plus / le moins actif de l'année en cours (pour la partie saisonnalité)
    mois_actif_num = int(saison.loc[saison["Frais"].idxmax(), "Mois_num"]) if len(saison) else mois_choisi
    mois_creux_num = int(saison.loc[saison["Frais"].idxmin(), "Mois_num"]) if len(saison) else mois_choisi
    mois_actif_nom = MOIS[mois_actif_num - 1].capitalize()
    mois_creux_nom = MOIS[mois_creux_num - 1].capitalize()
    six_derniers = ca_mois_tout.tail(6)

    # ville la moins active du mois (pour la recommandation de communication ciblée)
    ville_faible = (df_mois["Ville"].value_counts().idxmin() if len(df_mois) and df_mois["Ville"].nunique() > 1
                    else "—")

    # ── 1. Résumé exécutif ──
    resume = (f"Au cours de {choix}, AVI Center Cameroun a réalisé un chiffre d'affaires de "
              f"{ca_courant/1e6:.1f} millions FCFA grâce à {len(df_mois)} dossiers finalisés. Le délai moyen "
              f"entre l'ouverture du dossier et le paiement de l'AVI est de {delai_moyen:.1f} jours. La ville de "
              f"{top_ville_mois} a généré le plus grand nombre de dossiers. Le chiffre d'affaires "
              f"{'progresse' if variation >= 0 else 'recule'} de {abs(variation):.0f} % par rapport au mois "
              f"précédent." if len(df_mois) else f"Aucun dossier n'a été enregistré au cours de {choix}.")

    # ── 2. Tableau des indicateurs clés ──
    kpis_table = [
        ("Chiffre d'affaires du mois", f"{ca_courant/1e6:.1f} M FCFA", "Niveau de revenus générés"),
        ("Nombre de dossiers", f"{len(df_mois)}", "Volume d'activité"),
        ("Délai moyen", f"{delai_moyen:.1f} jours", "Rapidité du traitement"),
        ("Ville la plus performante", top_ville_mois, "Principal marché"),
        ("Gestionnaire le plus performant", meilleur_gest, "Meilleur contributeur"),
    ]

    # ── 3, 4, 5. Sections d'analyse ──
    sections = [
        ("Analyse du chiffre d'affaires",
         f"Le chiffre d'affaires {'connaît une hausse' if variation >= 0 else 'connaît un recul'} de "
         f"{abs(variation):.0f} % par rapport au mois précédent. Les pics de {mois_actif_nom} correspondent "
         "aux périodes de préparation des départs universitaires vers la France."),
        ("Analyse des délais",
         f"Le délai moyen est de {delai_moyen:.1f} jours. " +
         ("Une augmentation du délai peut entraîner une baisse de la satisfaction des étudiants et retarder "
          "les procédures administratives." if delai_moyen > 15 else
          "Ce délai reste sous le seuil de vigilance de 15 jours.")),
        ("Analyse de la saisonnalité",
         f"Sur les six derniers mois, le CA est passé de {six_derniers['Frais'].iloc[0]/1e6:.1f} M à "
         f"{six_derniers['Frais'].iloc[-1]/1e6:.1f} M FCFA. {mois_actif_nom} est le mois le plus actif de "
         f"{aujourd_hui.year}, {mois_creux_nom} le moins actif. Cette tendance, liée au calendrier universitaire "
         "français, se répète chaque année."),
    ]

    # ── 6. Recommandations, chacune reliée à une analyse ci-dessus ──
    recommandations = [f"Renforcer la prospection à {top_ville_mois}, principal marché du mois."]
    if ville_faible != "—":
        recommandations.append(f"Développer la communication à {ville_faible}, ville la moins active du mois.")
    recommandations.append("Fixer des objectifs individuels aux gestionnaires (voir la page Objectifs).")
    if delai_moyen > 15:
        recommandations.append(f"Réduire le délai moyen de traitement (actuellement {delai_moyen:.1f} j) à moins de 15 jours.")
    recommandations.append(f"Recruter du personnel temporaire durant {mois_actif_nom}, période de forte activité.")

    cle_fichier = f"panorama_{annee_choisie}_{mois_choisi:02d}"
    rapport(cle_fichier, "Rapport de Direction", resume, kpis_table, sections, recommandations)

    if len(perf_gest):
        st.markdown("**Performance par gestionnaire — mois sélectionné**")
        st.dataframe(perf_gest, use_container_width=True, hide_index=True)

    # ── archive : retrouver les anciens rapports générés ──
    with st.expander("🗂️ Anciens rapports (Panorama)"):
        if os.path.isdir("rapports"):
            fichiers = sorted([f for f in os.listdir("rapports") if f.startswith("panorama_")], reverse=True)
            for f in fichiers:
                with open(f"rapports/{f}", encoding="utf-8") as fichier:
                    st.download_button(f"⬇️ {f.replace('panorama_', '').replace('.html', '')}",
                                        fichier.read(), file_name=f, mime="text/html", key=f"dl_{f}")
        else:
            st.caption("Aucun rapport archivé pour l'instant.")

# ══════════════════════════════════════════════════════════════════
# ACTIVITÉ (ex Vue Commerciale)
# ══════════════════════════════════════════════════════════════════
elif page == "commercial":
    titre_page("Activité")

    c1, c2, c3, c4 = st.columns(4)
    top_ville = df["Ville"].value_counts().idxmax()
    kpi(c1, "Top ville", top_ville, "")
    kpi(c2, "Frais moyens", f"{df['Frais'].mean()/1000:,.0f} K", "FCFA par dossier")
    kpi(c3, "Gestionnaires actifs", f"{df['Gestionnaire'].nunique()}", "Sur la période")
    kpi(c4, "Écoles distinctes", f"{df['Ecole'].nunique()}", "Toutes destinations")

    st.markdown("<br>", unsafe_allow_html=True)
    col1, col2 = st.columns(2)
    with col1:
        top_v = df["Ville"].value_counts().head(4).reset_index()
        top_v.columns = ["Ville", "Nb"]
        st.plotly_chart(px.bar(top_v, x="Nb", y="Ville", orientation="h", title="Top 4 villes",
                                color_discrete_sequence=[C["bleu_c"]]), use_container_width=True)
    with col2:
        top_g = df.groupby("Gestionnaire")["Frais"].sum().sort_values(ascending=False).head(8).reset_index()
        st.plotly_chart(px.bar(top_g, x="Frais", y="Gestionnaire", orientation="h",
                                title="Top 8 gestionnaires", color_discrete_sequence=[C["rouge"]]),
                         use_container_width=True)

    # ── rapport professionnel imprimable ──
    part_top_ville = df["Ville"].value_counts(normalize=True).max() * 100
    ca_gest = df.groupby("Gestionnaire")["Frais"].sum()
    ecart_gest = ca_gest.max() / ca_gest.min() if ca_gest.min() > 0 else 0
    top_gest = ca_gest.idxmax()
    gest_faible = ca_gest.idxmin()

    resume = (f"{top_ville} reste le principal marché d'AVI Center, avec {part_top_ville:.0f} % des dossiers "
              f"traités sur l'ensemble de la période. {top_gest} est le gestionnaire le plus performant. "
              f"L'écart de chiffre d'affaires entre le meilleur et le moins performant des gestionnaires est "
              f"d'un facteur {ecart_gest:.1f}.")

    kpis_table = [
        ("Top ville", top_ville, "Principal marché"),
        ("Frais moyens", f"{df['Frais'].mean()/1000:,.0f} K FCFA/dossier", "Valeur moyenne d'un dossier"),
        ("Gestionnaires actifs", f"{df['Gestionnaire'].nunique()}", "Effectif commercial"),
        ("Écoles/universités distinctes", f"{df['Ecole'].nunique()}", "Diversité des destinations"),
    ]
    sections = [
        ("Analyse commerciale",
         f"{top_ville} concentre {part_top_ville:.0f} % des dossiers traités, ce qui traduit une forte "
         "dépendance géographique à surveiller."),
        ("Analyse des gestionnaires",
         f"{top_gest} génère le plus de chiffre d'affaires, contre {gest_faible} en retrait "
         f"(écart d'un facteur {ecart_gest:.1f}). " +
         ("Cet écart est significatif et mérite un accompagnement ciblé." if ecart_gest > 2 else
          "Cet écart reste dans une fourchette normale.")),
    ]
    recommandations = []
    if part_top_ville > 50:
        recommandations.append(f"Diversifier progressivement les villes prospectées pour réduire la dépendance à {top_ville}.")
    if ecart_gest > 2:
        recommandations.append(f"Organiser un partage de pratiques entre {top_gest} et {gest_faible}.")
    recommandations.append("Fixer des objectifs individuels par gestionnaire (voir la page Objectifs).")

    rapport(f"activite_{date.today().isoformat()}", "Rapport d'Activité Commerciale",
            resume, kpis_table, sections, recommandations)

# ══════════════════════════════════════════════════════════════════
# REGISTRE (ex Dossiers)
# ══════════════════════════════════════════════════════════════════
elif page == "dossiers":
    titre_page("Registre")

    nb_lignes = len(df)   # <- code qui compte le nombre d'entrées du dataset
    st.markdown(f"<p style='font-weight:600; color:{C['texte']};'>Base de données de {nb_lignes} entrées</p>",
                unsafe_allow_html=True)

    recherche = st.text_input("recherche", placeholder="Rechercher un étudiant, une ville, une école....",
                               label_visibility="collapsed")

    # ── filtres pour affiner la recherche ──
    fc1, fc2, fc3 = st.columns(3)
    ville_f = fc1.selectbox("Ville", ["Toutes"] + sorted(df["Ville"].dropna().unique().tolist()))
    gest_f = fc2.selectbox("Gestionnaire", ["Tous"] + sorted(df["Gestionnaire"].dropna().unique().tolist()))
    annee_f = fc3.selectbox("Année", ["Toutes"] + sorted(df["Annee"].dropna().unique().astype(int).tolist(), reverse=True))

    df_aff = df
    if recherche:
        masque = df.apply(lambda row: recherche.lower() in str(row).lower(), axis=1)
        df_aff = df_aff[masque]
    if ville_f != "Toutes":
        df_aff = df_aff[df_aff["Ville"] == ville_f]
    if gest_f != "Tous":
        df_aff = df_aff[df_aff["Gestionnaire"] == gest_f]
    if annee_f != "Toutes":
        df_aff = df_aff[df_aff["Annee"] == annee_f]

    st.caption("Vous pouvez modifier une cellule directement, ou supprimer une ligne avec l'icône 🗑️ à gauche.")
    edite = st.data_editor(df_aff, use_container_width=True, hide_index=True,
                            num_rows="dynamic", key="editeur_registre")

    if st.button("💾 Enregistrer les modifications"):
        # on retire du jeu complet les lignes affichées, puis on remet la version modifiée
        # (si une ligne a été supprimée dans l'éditeur, elle n'y est plus, donc elle disparaît bien)
        df_reste = df.drop(df_aff.index)
        df_final = pd.concat([df_reste, edite], ignore_index=True)
        df_final.to_csv("dossiers_modifies.csv", index=False)
        st.success("Modifications enregistrées — elles seront utilisées partout dans l'application.")
        st.rerun()

    # ── étudiants à relancer : paiement fait il y a environ 1 an (renouvellement AVI) ──
    # fenêtre de ±7 jours autour de la date exacte, sinon on risque de n'avoir aucun résultat la plupart des jours
    date_cible = pd.Timestamp(date.today()) - pd.DateOffset(years=1)
    a_relancer = df[(df["Date_AVI"] >= date_cible - pd.Timedelta(days=7)) &
                    (df["Date_AVI"] <= date_cible + pd.Timedelta(days=7))]

    st.markdown("<br>", unsafe_allow_html=True)
    st.markdown(f"**🔔 À relancer pour renouvellement** ({len(a_relancer)} étudiant(s), AVI payée il y a ~1 an)")
    if len(a_relancer) > 0:
        colonnes = [c for c in ["Noms et Prénoms de l'étudiant", "Ville", "Ecole", "Gestionnaire", "Date_AVI"]
                    if c in a_relancer.columns]
        st.dataframe(a_relancer[colonnes], use_container_width=True, hide_index=True)
        csv_relance = a_relancer[colonnes].to_csv(index=False).encode("utf-8")
        st.download_button("⬇️ Télécharger la liste (pour mailing)", csv_relance, "relances_avi.csv", "text/csv")
    else:
        st.caption("Aucun étudiant à relancer aujourd'hui.")

# ══════════════════════════════════════════════════════════════════
# ANTICIPATION (ex Prévisions)
# ══════════════════════════════════════════════════════════════════
elif page == "previsions":
    titre_page("Anticipation")

    serie = df.groupby(pd.Grouper(key="Date_AVI", freq="MS"))["Frais"].sum()
    serie_log = np.log(serie)
    sarima = SARIMAX(serie_log, order=(1, 1, 1), seasonal_order=(1, 1, 1, 12)).fit(disp=False)
    prev_reel = np.exp(sarima.forecast(6))
    dates_futures = pd.date_range(start=serie.index[-1] + pd.DateOffset(months=1), periods=6, freq="MS")

    fig = go.Figure()
    fig.add_scatter(x=serie.index, y=serie.values/1e6, name="CA réel", line=dict(color=C["bleu_c"]))
    fig.add_scatter(x=dates_futures, y=prev_reel.values/1e6, name="Prévision",
                     line=dict(color=C["rouge"], dash="dash"))
    fig.update_layout(title="CA réel vs CA prévu", yaxis_title="CA (Millions FCFA)",
                       plot_bgcolor="white", paper_bgcolor="white")
    st.plotly_chart(fig, use_container_width=True)

    valeurs = np.concatenate([[serie.values[-1]], prev_reel.values])
    tendances = [f"{'↑' if v > 0 else '↓'} {v:+.0f}%" for v in 100*np.diff(valeurs)/valeurs[:-1]]

    st.markdown("**PRÉVISIONS DÉTAILLÉES**")
    st.caption(f"{mois_annee_fr(dates_futures[0])} → {mois_annee_fr(dates_futures[-1])}")
    df_prev = pd.DataFrame({
        "Mois": [mois_annee_fr(d) for d in dates_futures],
        "CA estimé (FCFA)": [f"{v:,.0f}" for v in prev_reel.values],
        "Tendance": tendances
    })
    st.dataframe(df_prev, use_container_width=True, hide_index=True)

    # ── rapport professionnel imprimable ──
    variation_totale = (prev_reel.values[-1] - serie.values[-1]) / serie.values[-1] * 100
    mois_haut = dates_futures[np.argmax(prev_reel.values)]

    resume = (f"Le modèle de prévision projette un chiffre d'affaires de {prev_reel.values[-1]/1e6:.1f} M FCFA "
              f"pour {mois_annee_fr(dates_futures[-1])}, contre {serie.values[-1]/1e6:.1f} M FCFA sur le dernier "
              f"mois connu, soit une variation de {variation_totale:+.0f} %. Le pic est attendu en "
              f"{mois_annee_fr(mois_haut)}.")

    kpis_table = [
        ("CA du dernier mois connu", f"{serie.values[-1]/1e6:.1f} M FCFA", "Point de départ de la prévision"),
        (f"CA prévu ({mois_annee_fr(dates_futures[-1])})", f"{prev_reel.values[-1]/1e6:.1f} M FCFA", "Horizon 6 mois"),
        ("Variation prévue", f"{variation_totale:+.0f} %", "Tendance à 6 mois"),
        ("Pic prévu", mois_annee_fr(mois_haut), "Mois à préparer en priorité"),
    ]
    sections = [
        ("Analyse des prévisions",
         f"Le modèle SARIMA capte la saisonnalité annuelle liée au calendrier universitaire français. "
         f"La variation de {variation_totale:+.0f} % reflète cette dynamique plus qu'un changement structurel "
         "de l'activité."),
        ("Analyse de la saisonnalité",
         f"Le pic est attendu en {mois_annee_fr(mois_haut)}, avec {prev_reel.max()/1e6:.1f} M FCFA prévus. "
         "Cette tendance se répète chaque année et doit être anticipée en amont."),
    ]
    recommandations = []
    if variation_totale > 20:
        recommandations.append(f"Anticiper dès maintenant le personnel et la trésorerie avant {mois_annee_fr(mois_haut)}.")
    elif variation_totale < -20:
        recommandations.append("Préparer des actions commerciales ciblées pour limiter le recul attendu.")
    else:
        recommandations.append("Maintenir le suivi mensuel, aucune action urgente nécessaire.")
    recommandations.append("Réactualiser cette prévision chaque mois à mesure que de nouvelles données arrivent.")

    rapport(f"anticipation_{date.today().isoformat()}", "Rapport de Prévision", resume, kpis_table, sections, recommandations)

# ══════════════════════════════════════════════════════════════════
# SAISIE — le gestionnaire enregistre un nouveau dossier
# ══════════════════════════════════════════════════════════════════
elif page == "saisie":
    titre_page("Saisie d'un dossier")
    st.caption("Enregistrer un étudiant qui vient de souscrire à l'AVI")

    with st.form("form_saisie", clear_on_submit=True):
        nom = st.text_input("Noms et Prénoms de l'étudiant")
        c1, c2 = st.columns(2)
        ville = c1.selectbox("Ville", sorted(df["Ville"].unique().tolist()))
        ecole = c2.text_input("École de destination")
        gest = c1.selectbox("Gestionnaire", sorted(df["Gestionnaire"].unique().tolist()))
        montant_avi = c2.number_input("Montant de l'AVI", min_value=0, value=1000000, step=50000)
        date_paiement = st.date_input("Date de paiement de l'AVI", value=date.today())
        valider = st.form_submit_button("Enregistrer le dossier →", use_container_width=True)

    if valider:
        if not nom:
            st.error("Le nom de l'étudiant est obligatoire.")
        else:
            frais = montant_avi * 0.02   # les frais perçus par AVI Center = 2% du montant de l'AVI
            nouvelle_ligne = pd.DataFrame([{
                "Noms et Prénoms de l'étudiant": nom, "Ville": ville, "Ecole": ecole,
                "Gestionnaire": gest, "Frais": frais, "Date paiement AVI": date_paiement,
            }])
            # on ajoute la ligne au fichier des saisies (créé s'il n'existe pas encore)
            ancien = pd.read_csv(FICHIER_SAISIES) if os.path.exists(FICHIER_SAISIES) else pd.DataFrame()
            pd.concat([ancien, nouvelle_ligne], ignore_index=True).to_csv(FICHIER_SAISIES, index=False)
            st.success(f"Dossier de {nom} enregistré ({frais:,.0f} FCFA de frais) — visible dans le Registre.")
            st.rerun()   # recharge la page pour que le Registre affiche immédiatement ce nouveau dossier

# ══════════════════════════════════════════════════════════════════
# OBJECTIFS — le directeur assigne un objectif et suit la réalisation
# ══════════════════════════════════════════════════════════════════
elif page == "objectifs":
    titre_page("Objectifs")
    st.caption("Objectif assigné (gris) comparé à la réalisation réelle (bleu), par gestionnaire")

    FICHIER_OBJECTIFS = "objectifs.csv"
    colonnes_obj = ["Gestionnaire", "Annee", "Mois", "Nb_AVI_objectif", "Objectif_FCFA"]
    objectifs = pd.read_csv(FICHIER_OBJECTIFS) if os.path.exists(FICHIER_OBJECTIFS) else pd.DataFrame(columns=colonnes_obj)
    # si le fichier existant date d'avant l'ajout de la colonne Année, on la crée
    for col in colonnes_obj:
        if col not in objectifs.columns:
            objectifs[col] = date.today().year if col == "Annee" else None

    with st.expander("➕ Assigner un objectif"):
        g = st.selectbox("Gestionnaire", sorted(df["Gestionnaire"].unique().tolist()))
        annee = st.number_input("Année", min_value=2020, max_value=2100, value=date.today().year, step=1)
        m = st.selectbox("Mois", list(range(1, 13)), format_func=lambda i: MOIS[i - 1].capitalize(),
                          index=date.today().month - 1)
        nb_avi = st.number_input("Nombre d'AVI à vendre", min_value=0, value=10, step=1)
        objectif_fcfa = nb_avi * 310000   # 1 AVI vendu = 310 000 FCFA de frais
        st.caption(f"→ Montant total des frais visé : {objectif_fcfa:,.0f} FCFA")
        if st.button("Enregistrer l'objectif"):
            # un seul objectif par gestionnaire/année/mois : on remplace l'ancien s'il existe déjà,
            # pour que chaque objectif n'apparaisse qu'une seule fois sur le graphique
            objectifs = objectifs[~((objectifs["Gestionnaire"] == g) & (objectifs["Annee"] == annee)
                                     & (objectifs["Mois"] == m))]
            ligne = pd.DataFrame([{"Gestionnaire": g, "Annee": annee, "Mois": m,
                                    "Nb_AVI_objectif": nb_avi, "Objectif_FCFA": objectif_fcfa}])
            pd.concat([objectifs, ligne], ignore_index=True).to_csv(FICHIER_OBJECTIFS, index=False)
            st.success("Objectif enregistré.")
            st.rerun()

    if len(objectifs) == 0:
        st.info("Aucun objectif assigné pour l'instant.")
    else:
        annee_choisie = st.selectbox("Année à afficher", sorted(objectifs["Annee"].unique(), reverse=True))
        obj_annee = objectifs[objectifs["Annee"] == annee_choisie]

        # réalisation de l'année choisie (df contient déjà l'historique + les saisies manuelles)
        realisation = df[df["Annee"] == annee_choisie].groupby("Gestionnaire")["Frais"].sum().reset_index()
        objectif_total = obj_annee.groupby("Gestionnaire")[["Nb_AVI_objectif", "Objectif_FCFA"]].sum().reset_index()
        comparaison = objectif_total.merge(realisation, on="Gestionnaire", how="outer").fillna(0)

        fig = go.Figure()
        fig.add_bar(x=comparaison["Gestionnaire"], y=comparaison["Objectif_FCFA"],
                    name=f"Objectif {annee_choisie}", marker_color=C["gris_t"])
        fig.add_bar(x=comparaison["Gestionnaire"], y=comparaison["Frais"],
                    name=f"Réalisation {annee_choisie}", marker_color=C["bleu_c"])
        fig.update_layout(barmode="group", title=f"Objectifs vs Réalisation par gestionnaire — {annee_choisie}",
                           plot_bgcolor="white", paper_bgcolor="white")
        st.plotly_chart(fig, use_container_width=True)

        st.markdown("**Objectifs et réalisations**")
        # pour chaque ligne d'objectif, on va chercher le nombre réel d'AVI vendus
        # (dossiers réellement enregistrés) sur ce même gestionnaire / mois / année
        table = obj_annee.copy()

        def compter_realisations(ligne):
            dossiers_mois = df[(df["Gestionnaire"] == ligne["Gestionnaire"]) &
                                (df["Annee"] == ligne["Annee"]) & (df["Mois_num"] == ligne["Mois"])]
            return len(dossiers_mois)

        table["Realisations"] = table.apply(compter_realisations, axis=1)
        table["Montant_obtenu"] = table["Realisations"] * 310000   # 1 AVI vendu = 310 000 FCFA
        table["Periode"] = table["Mois"].apply(lambda m: f"{MOIS[m - 1].capitalize()} {annee_choisie}")

        table_aff = table[["Gestionnaire", "Periode", "Nb_AVI_objectif", "Realisations", "Montant_obtenu"]].copy()
        table_aff.columns = ["Gestionnaire", "Période", "Objectifs (AVI à vendre)",
                              "Réalisations (AVI vendus)", "Montant des frais obtenus (FCFA)"]
        st.dataframe(table_aff, use_container_width=True, hide_index=True)

        # ── rapport court, imprimable, sur les objectifs et réalisations ──
        total_objectif = int(table["Nb_AVI_objectif"].sum())
        total_realise = int(table["Realisations"].sum())
        taux = (total_realise / total_objectif * 100) if total_objectif else 0
        table["Taux"] = table["Realisations"] / table["Nb_AVI_objectif"].replace(0, np.nan)
        meilleur = table.loc[table["Taux"].idxmax(), "Gestionnaire"] if table["Taux"].notna().any() else "—"

        resume = (f"Pour l'année {annee_choisie}, {total_objectif} AVI ont été fixés comme objectif, "
                  f"contre {total_realise} réellement vendus, soit un taux de réalisation de {taux:.0f} %. "
                  f"{meilleur} est le gestionnaire le plus proche de ses objectifs, voire au-delà.")
        kpis_table = [
            ("Objectifs fixés", f"{total_objectif} AVI", "Cible globale de l'année"),
            ("AVI réellement vendus", f"{total_realise} AVI", "Résultat réel"),
            ("Taux de réalisation", f"{taux:.0f} %", "Performance globale des équipes"),
            ("Meilleur gestionnaire", meilleur, "Le plus proche de son objectif"),
        ]
        sections = [("Analyse des performances",
                      f"Le taux de réalisation global est de {taux:.0f} %. " +
                      ("Les objectifs fixés sont globalement atteints." if taux >= 90 else
                       "Un écart significatif subsiste entre les objectifs et les ventes réelles."))]
        recommandations = ["Revoir à la baisse ou à la hausse les objectifs des gestionnaires les plus éloignés de leur cible."]
        if taux < 90:
            recommandations.append("Identifier les freins commerciaux du mois pour les gestionnaires en sous-performance.")
        recommandations.append(f"Valoriser {meilleur}, gestionnaire le plus performant sur la période.")

        rapport(f"objectifs_{annee_choisie}", "Rapport des Objectifs", resume, kpis_table, sections, recommandations)

# ══════════════════════════════════════════════════════════════════
# RÉGLAGES (ex Paramètres)
# ══════════════════════════════════════════════════════════════════
elif page == "parametres":
    titre_page("Réglages")

    st.markdown("**Importer vos propres données**")
    st.caption("Le fichier doit contenir les mêmes colonnes que dossiers_propres.csv "
               "(Ville, Ecole, Gestionnaire, Frais, Delai_jours, Date paiement AVI...)")

    nouveau_fichier = st.file_uploader("Choisir un fichier CSV ou Excel", type=["csv", "xlsx"])
    if nouveau_fichier is not None:
        st.session_state.fichier_importe = nouveau_fichier
        st.success("Fichier importé : tous les tableaux de bord utilisent maintenant vos données.")
        st.rerun()

    if st.session_state.get("fichier_importe") is not None:
        if st.button("↺ Revenir aux données par défaut"):
            del st.session_state["fichier_importe"]
            st.rerun()

    st.divider()
    if st.button("📤 Exporter les données en CSV"):
        csv = df.to_csv(index=False).encode("utf-8")
        st.download_button("⬇️ Télécharger", csv, "export_aviinsight.csv", "text/csv")