"""Does the search put the right guideline page in the top three?"""
from intake import retrieval

# symptoms as the app words them -> page that should be found
QUERIES = {
    "Cough Coughing up blood Night sweats Tuberculosis": "tb",
    "Fever Skin rash": "measles",
    "Chest pain Breathlessness Coronary heart disease": ("heart-attack", "coronary"),
    "Possible stroke signs": "stroke",
    "Cough Breathlessness COPD": "copd",
    "Coughing up blood Unexplained weight loss Lung cancer": "lung-cancer",
    "Unusual thirst Urinary problem Diabetes": ("diabetes", "diabetes-type-2"),
    "Mouth ulcer or patch Oral cancer": "oral-cancer",
    "Gum problem Gum disease": "gum-disease",
    "Genital or sexual health concern Sexually transmitted infections": "sti",
}


def main():
    index = retrieval.load()
    if not index.passages:
        raise SystemExit("No guideline text yet. Run: python ingest.py")
    hits = 0
    for query, wanted in QUERIES.items():
        wanted = (wanted,) if isinstance(wanted, str) else wanted
        found = [p["id"].rsplit("-", 1)[0] for p in index.search(query, limit=3)]
        hit = bool(set(wanted) & set(found))
        hits += hit
        if not hit:
            print(f"  MISS {query!r}: got {found}")
    print(f"Right page in the top 3: {hits}/{len(QUERIES)}")


if __name__ == "__main__":
    main()
