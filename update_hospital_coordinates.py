import csv
from pathlib import Path

path = Path("data/processed/hospitals_map.csv")

coordinates = {
    "H012": ("9.362363", "78.832763"),
    "H013": ("9.365141", "78.823794"),
    "H014": ("9.369828", "78.832781"),
    "H015": ("9.365243", "78.819732"),
    "H016": ("9.361519004921721", "78.85356248650754"),
    "H017": ("9.371794583984554", "78.83880237116414"),
    "H018": ("9.363954289241832", "78.83335767301507"),
    "H019": ("9.364652588773776", "78.83320123068678"),
    "H020": ("9.36761013995628", "78.83614696474174"),
    "H021": ("9.369768299555428", "78.83626931534339"),
    "H022": ("9.367947815052215", "78.82968338465662"),
    "H023": ("9.363839447787486", "78.83271403122272"),
    "H024": ("9.361799062574569", "78.83391562883584"),
    "H025": ("9.369258728536336", "78.83751411534337"),
    "H026": ("9.364285384882765", "78.83877223854215"),
    "H027": ("9.365769873847809", "78.82377417116415"),
    "H028": ("9.36192450466234", "78.83239028650753"),
    "H029": ("9.363116061611729", "78.84756186931322"),
    "H030": ("9.367196958627384", "78.83373931349244"),
    "H031": ("9.369763128154327", "78.83695327116415"),
    "H032": ("9.370106199426543", "78.83424667116415"),
    "H033": ("9.540142559667824", "78.59152972689662"),
    "H034": ("9.543933665749414", "78.59162001534338"),
    "H035": ("9.55106410234464", "78.5868837423283"),
    "H036": ("9.549595323090076", "78.58895791625855"),
    "H037": ("9.547307442033699", "78.59980831459374"),
    "H038": ("9.550519743096661", "78.5858253576717"),
    "H041": ("9.232211056658008", "78.78391956931321"),
    "H042": ("9.230669038492774", "78.78799825767169"),
    "H043": ("9.348895408644788", "78.51437791534339"),
    "H044": ("9.416492438879292", "78.36599042221455"),
    "H045": ("9.415329795947704", "78.36729302883586"),
    "H046": ("9.787184264549861", "78.91217546163568"),
}

with path.open("r", encoding="utf-8-sig", newline="") as f:
    reader = csv.DictReader(f, delimiter="\t")
    fields = reader.fieldnames
    rows = list(reader)

if len(rows) != 46 or len(coordinates) != 33:
    raise SystemExit("STOP: Unexpected hospital or coordinate count.")

by_id = {row["hospital_id"]: row for row in rows}

if len(by_id) != 46 or not set(coordinates).issubset(by_id):
    raise SystemExit("STOP: Hospital IDs do not match.")

for hospital_id in coordinates:
    row = by_id[hospital_id]
    if row["latitude"].strip() or row["longitude"].strip():
        raise SystemExit(f"STOP: {hospital_id} already has coordinates. No changes made.")

for hospital_id, (lat, lon) in coordinates.items():
    row = by_id[hospital_id]
    row["latitude"] = lat
    row["longitude"] = lon
    row["location_verification_status"] = "Coordinates recorded from Google Maps pin"
    row["verification_source"] = "Google Maps pin coordinates"

with path.open("w", encoding="utf-8-sig", newline="") as f:
    writer = csv.DictWriter(f, fieldnames=fields, delimiter="\t", lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)

mapped = sum(1 for r in rows if r["latitude"].strip() and r["longitude"].strip())
pending = [r["hospital_id"] for r in rows if not r["latitude"].strip() or not r["longitude"].strip()]

print("UPDATED COORDINATES:", len(coordinates))
print("TOTAL HOSPITALS:", len(rows))
print("HOSPITALS WITH COORDINATES:", mapped)
print("PENDING COORDINATES:", pending)
