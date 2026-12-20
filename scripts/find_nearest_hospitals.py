import csv
import math
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parents[1]
CSV_PATH = BASE_DIR / "data" / "processed" / "hospitals_map.csv"

def haversine(lat1, lon1, lat2, lon2):
    radius = 6371.0

    p1 = math.radians(lat1)
    p2 = math.radians(lat2)

    dp = math.radians(lat2 - lat1)
    dl = math.radians(lon2 - lon1)

    a = (
        math.sin(dp / 2) ** 2
        + math.cos(p1) * math.cos(p2)
        * math.sin(dl / 2) ** 2
    )

    return 2 * radius * math.asin(math.sqrt(a))


def main():
    try:
        patient_lat = float(input("Patient latitude: ").strip())
        patient_lon = float(input("Patient longitude: ").strip())
    except ValueError:
        raise SystemExit("Please enter valid numeric coordinates.")

    if not -90 <= patient_lat <= 90:
        raise SystemExit("Invalid latitude.")
    if not -180 <= patient_lon <= 180:
        raise SystemExit("Invalid longitude.")

    with open(CSV_PATH, encoding="utf-8-sig", newline="") as f:
        hospitals = list(csv.DictReader(f, delimiter="\t"))

    if len(hospitals) != 46:
        raise SystemExit(f"Expected 46 hospitals, found {len(hospitals)}")

    results = []

    for h in hospitals:
        if not h["latitude"].strip() or not h["longitude"].strip():
            continue

        lat = float(h["latitude"])
        lon = float(h["longitude"])

        distance = haversine(patient_lat, patient_lon, lat, lon)

        results.append({
            **h,
            "distance_km": distance
        })

    results.sort(key=lambda x: x["distance_km"])
    nearest = results[:5]

    print("\n===== 5 NEAREST HOSPITALS =====")

    for i, h in enumerate(nearest, 1):
        print(f"\n{i}. {h['hospital_name']} ({h['hospital_id']})")
        print(f"   Town: {h['town']}")
        print(f"   Ownership: {h['ownership']}")
        print(f"   Specialty: {h['category_specialty']}")
        print(f"   Distance: {h['distance_km']:.2f} km")
        print(f"   Phone: {h['phone'] or 'Not available'}")
        print(f"   Emergency: {h['emergency_available'] or 'Unknown'}")
        print(f"   ICU: {h['icu_available'] or 'Unknown'}")
        print(f"   Beds: {h['bed_capacity'] or 'Unknown'}")
        print(
            "   Map: "
            f"https://www.google.com/maps/search/?api=1"
            f"&query={h['latitude']},{h['longitude']}"
        )

    print("\nNote: Distances are straight-line estimates, not road distances.")


if __name__ == "__main__":
    main()
