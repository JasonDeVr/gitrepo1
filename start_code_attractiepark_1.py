# import modules
from pathlib import Path
import json
import pprint
from database_wrapper import Database

# Parameters voor connectie met de database
db = Database(host="localhost", gebruiker="user", wachtwoord="password", database="attractiepark")

# Gekozen personeelslid voor test
personeels_id = 1

# Haal het personeelslid op uit database
db.connect()
select_query = "SELECT * FROM personeelslid WHERE id = %s"
personeelslid = db.execute_query(select_query, (personeels_id,))
db.close()

if not personeelslid:
    print(f"Geen personeelslid gevonden met ID {personeels_id}.")
    exit()

persoon = personeelslid[0]
pprint.pp(persoon)

# FR4: bereken max fysieke belasting
if persoon['verlaagde_fysieke_belasting'] and persoon['verlaagde_fysieke_belasting'] > 0:
    max_fysieke_belasting = persoon['verlaagde_fysieke_belasting']
else:
    leeftijd = persoon['leeftijd']
    if leeftijd <= 24:
        max_fysieke_belasting = 25
    elif leeftijd <= 50:
        max_fysieke_belasting = 40
    else:
        max_fysieke_belasting = 20

# FR6 + FR7: bevoegdheden
rangorde = {"Stagiair": 1, "Junior": 2, "Medior": 3, "Senior": 4}
persoon_niveau = rangorde.get(persoon["bevoegdheid"], 0)

# Haal alle onafgeronden onderhoudstaken op
db.connect()
alle_taken = db.execute_query("SELECT * FROM onderhoudstaak WHERE afgerond = 0")
db.close()

# Filter taken op beroepstype, fysieke belasting en bevoegdheid
onderhoudstaken = []
for taak in alle_taken:
    taak_niveau = rangorde.get(taak["bevoegdheid"], 0)
    if taak["beroepstype"] != persoon["beroepstype"]:
        continue
    if taak["fysieke_belasting"] > max_fysieke_belasting:
        continue
    if taak_niveau > persoon_niveau:  # hogere bevoegdheid mag niet
        continue
    onderhoudstaken.append(taak)

# FR5: werktijd aanhouden
geselecteerde_taken = []
tijd = 0
for taak in onderhoudstaken:
    if tijd + taak['duur'] <= persoon['werktijd']:
        geselecteerde_taken.append(taak)
        tijd += taak['duur']
    else:
        break
onderhoudstaken = geselecteerde_taken
totale_duur = tijd

# FR8: prioriteit en specialist taken eerst
specialist_attracties = persoon['specialist_in_attracties'].split(',') if persoon['specialist_in_attracties'] else []
onderhoudstaken.sort(
    key=lambda t: (
        t['prioriteit'] != 'hoog',  # 'hoog' eerst
        t['attractie'] not in specialist_attracties  # specialistische attractie eerst
    )
)

# FR9: eindig planning met lage prioriteit taak onder 30 min
lage_korte = [t for t in onderhoudstaken if t['prioriteit'] == 'laag' and t['duur'] <= 30]
if lage_korte:
    laatste = lage_korte[0]
    onderhoudstaken = [t for t in onderhoudstaken if t != laatste] + [laatste]

# Maak dagtakenlijst
dagtakenlijst = {
    "personeelsgegevens": {
        "naam": persoon['naam'],
        "leeftijd": persoon['leeftijd'],
        "bevoegdheid": persoon['bevoegdheid'],
        "beroepstype": persoon['beroepstype'],
        "werktijd": persoon['werktijd'],
        "max_fysieke_belasting": max_fysieke_belasting,
        "specialist_in_attracties": persoon['specialist_in_attracties'],
        "pauze_opsplitsen": bool(persoon['pauze_opsplitsen'])
    },
    "weergegevens": {
        "temperatuur": 15,  # placeholder
        "neerslag": "droog"
    },
    "dagtaken": [
        {
            "id": taak["id"],
            "omschrijving": taak["omschrijving"],
            "fysieke_belasting": taak["fysieke_belasting"],
            "duur": taak["duur"],
            "attractie": taak["attractie"]
        } for taak in onderhoudstaken
    ],
    "totale_duur": totale_duur
}

# Schrijf JSON bestand weg
bestandsnaam = f"dagtakenlijst_personeelslid_{persoon['id']}.json"
with open(bestandsnaam, 'w', encoding='utf-8') as f:
    json.dump(dagtakenlijst, f, indent=4, ensure_ascii=False)

print(f"\nJSON-bestand '{bestandsnaam}' aangemaakt met {len(onderhoudstaken)} taken.")
pprint.pp(dagtakenlijst)