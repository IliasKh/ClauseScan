# 📄 ClauseScan

> Pipeline OCR + LLM + RAG qui lit des contrats d'assurance (PDF, y compris scannés), en extrait les clauses dans un tableau structuré, et répond aux questions **avec citation de l'article et de la page**.

---

## Le problème

Un contrat d'assurance fait des dizaines de pages de texte juridique. Retrouver « mon téléphone volé dans la voiture est-il remboursé ? » demande de trouver le bon article, puis de repérer les exceptions dans un autre. Un LLM seul peut inventer une réponse, sans preuve, et ne sait pas lire un scan.

**ClauseScan** répond à ce problème de deux façons :

1. **Extraction structurée** : transformer chaque contrat en un tableau de clauses (garanties, exclusions, franchises, plafonds, délais), avec l'article et la page d'origine.
2. **Questions-réponses sourcées** : répondre en langage naturel uniquement à partir des passages retrouvés, avec citation de la source, et dire « Information non trouvée » quand le contrat ne contient pas la réponse.

## Architecture

```mermaid
flowchart LR
    A["PDF<br/>(texte ou scan)"] --> B["Lecture + OCR<br/>PyMuPDF / Tesseract"]
    B --> C["Découpage<br/>par article"]
    C --> D["Extraction LLM<br/>+ validation Pydantic"]
    D --> E[("DuckDB<br/>Parquet")]
    C --> F["Embeddings<br/>multilingual-e5 + FAISS"]
    Q["Question"] --> F
    F --> G["Top-k passages<br/>+ seuil de similarité"]
    G --> H["LLM : réponse<br/>avec citations"]
    E --> I["Streamlit<br/>tableau des clauses"]
    H --> J["Streamlit<br/>questions-réponses"]
```

| Étape | Rôle | Fichier | Technologies |
|---|---|---|---|
| 1. Lecture / OCR | Texte natif si disponible, sinon OCR page par page | `src/ingest.py` | PyMuPDF, Tesseract (français) |
| 2. Découpage | Un chunk par article, avec document, article, page | `src/chunking.py` | regex, repli par page |
| 3. Schéma | Format standard d'une clause, avec validation | `src/schema.py` | Pydantic |
| 4. Extraction | Le LLM remplit les fiches JSON ; rejets journalisés | `src/extraction.py`, `src/llm.py` | Groq (Llama 3.3 70B) |
| 5. Stockage | Table de clauses interrogeable | `src/store.py` | DuckDB, Parquet |
| 6. Recherche | Index sémantique des chunks | `src/rag.py` | multilingual-e5-small, FAISS |
| 7. Réponse | Réponse limitée aux extraits, avec citations | `src/rag.py` | seuil `MIN_SCORE` + prompt strict |
| 8. Interface | Upload de PDF, questions, tableau | `app/streamlit_app.py` | Streamlit |


## Choix de conception

- **Traçabilité** : chaque clause et chaque réponse garde le document, l'article et la page d'origine, pour pouvoir vérifier à la source.
- **Abstention** : double garde-fou contre les réponses inventées : un seuil de similarité (en dessous, le LLM n'est même pas appelé) et un prompt qui impose « Information non trouvée » quand le contexte ne contient pas la réponse.
- **Sorties validées** : le LLM produit du JSON, validé par Pydantic ; les clauses invalides sont rejetées et consignées dans `data/processed/extraction_failures.log`.
- **Pipeline incrémental** : l'ajout d'un contrat depuis l'interface relance toutes les étapes pour ce seul document, sans doublons si on le retraite.

## Installation (Windows, PowerShell)

Prérequis : Python 3.10+ et [Tesseract OCR](https://github.com/UB-Mannheim/tesseract/wiki) avec le **pack de langue français** coché à l'installation.

```powershell
git clone https://github.com/<TON_PSEUDO>/clausescan.git
cd clausescan
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env
```

Puis ouvre `.env` et renseigne ta clé [Groq](https://console.groq.com/) :

```
GROQ_API_KEY=ta_cle_ici
```

Si Tesseract n'est pas dans `C:\Program Files\Tesseract-OCR\`, adapte `TESSERACT_CMD` dans `src/config.py`.

<details>
<summary>Linux / macOS</summary>

```bash
sudo apt install tesseract-ocr tesseract-ocr-fra   # ou : brew install tesseract tesseract-lang
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
```
</details>

## Utilisation

### Option 1 : depuis l'application (recommandé)

```powershell
streamlit run app\streamlit_app.py
```

1. Onglet **📥 Ajouter un contrat** : choisis un ou plusieurs PDF, clique sur *Traiter les PDF* (option « mode rapide » : décocher l'extraction des clauses pour n'avoir que les questions-réponses).
2. Onglet **💬 Poser une question** : pose ta question, lis la réponse et déplie les sources.
3. Onglet **📊 Tableau des clauses** : filtre par contrat ou type de clause, exporte en CSV.

### Option 2 : en ligne de commande

```powershell
python -m src.pipeline data\raw\mon_contrat.pdf        # tout en une commande
```

ou étape par étape (tous les PDF de `data\raw\`) :

```powershell
python -m src.ingest
python -m src.chunking
python -m src.extraction --limit 5     # test rapide sur 5 chunks
python -m src.extraction
python -m src.store
python -m src.rag "Le vol de téléphone est-il couvert ?"
```

## Structure du projet

```
clausescan/
├── app/streamlit_app.py     # interface
├── src/
│   ├── config.py            # chemins, modèles, seuils
│   ├── ingest.py            # lecture PDF + OCR
│   ├── chunking.py          # découpage par article
│   ├── schema.py            # schéma Pydantic des clauses
│   ├── llm.py               # appel au LLM (Groq)
│   ├── extraction.py        # extraction structurée
│   ├── store.py             # DuckDB / Parquet
│   ├── rag.py               # embeddings, FAISS, réponse avec citations
│   ├── pipeline.py          # pipeline complet pour un PDF
├── tests/                   # tests unitaires (pytest)
├── data/
│   ├── raw/                 # PDF (non versionnés)
│   ├── processed/           # sorties intermédiaires
├── requirements.txt
└── .env.example
```

Tests : `python -m pytest tests`

## Limites et pistes d'amélioration

- **OCR** : la qualité dépend du scan ; un chiffre mal lu (ex. « 3 000 » lu comme « 3 OOO ») peut passer inaperçu.
- **Tableaux complexes** : ils sont aplatis en texte ; pistes : pdfplumber ou un modèle de détection de mise en page.
- **Découpage** : repose sur la numérotation « Article N » ; il faut adapter `ARTICLE_RE` (`src/chunking.py`) à d'autres formats.
- **Erreurs du LLM** : l'extraction peut rater ou mal résumer une clause ; d'où la traçabilité et l'évaluation.
- **Versionnage** : pas de gestion des avenants ni des versions successives d'un contrat.
- **Confidentialité** : les extraits sont envoyés à une API externe ; en contexte réel, utiliser un LLM local (par exemple via Ollama).
- **Pistes** : reranking des passages, recherche hybride (mots-clés + sémantique), extension à d'autres documents réglementaires (fonds OPCI, FPCT…), comparaison automatique entre contrats.

## Licence

MIT, voir [LICENSE](LICENSE).

## Auteur

- **Ilias Khalifi** — élève ingénieur, ENIAD Berkane (Intelligence Artificielle et Digital).
- **LinkedIn:** https://www.linkedin.com/in/ilias-khalifi-b274a4269/
- **Email:** khalias2004@gmail.com
