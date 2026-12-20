import csv
import html
import math
from pathlib import Path

import folium

BASE_DIR = Path(__file__).resolve().parents[1]
CSV_PATH = BASE_DIR / "data" / "processed" / "hospitals_map.csv"
OUTPUT = BASE_DIR / "outputs" / "nearest_hospitals.html"


def haversine(lat1, lon1, lat2, lon2):
    radius = 6371.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lon2 - lon1)

    a = (
        math.sin(dp / 2) ** 2
        + math.cos(p1) * math.cos(p2)
        * math.sin(dl / 2) ** 2
    )
    return 2 * radius * math.asin(math.sqrt(a))


def safe(value):
    return html.escape(str(value or "Unknown"))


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

    with CSV_PATH.open(encoding="utf-8-sig", newline="") as f:
        hospitals = list(csv.DictReader(f, delimiter="\t"))

    if len(hospitals) != 46:
        raise SystemExit(f"Expected 46 hospitals, found {len(hospitals)}")

    results = []

    for h in hospitals:
        if not h["latitude"].strip() or not h["longitude"].strip():
            continue

        lat = float(h["latitude"])
        lon = float(h["longitude"])

        if not (-90 <= lat <= 90 and -180 <= lon <= 180):
            raise SystemExit(f"Invalid coordinates: {h['hospital_id']}")

        results.append({
            **h,
            "_lat": lat,
            "_lon": lon,
            "distance_km": haversine(
                patient_lat, patient_lon, lat, lon
            )
        })

    results.sort(key=lambda h: h["distance_km"])
    nearest = results[:5]

    hospital_map = folium.Map(
        location=[patient_lat, patient_lon],
        zoom_start=13,
        control_scale=True,
        tiles=None
    )

    folium.TileLayer(
        tiles="https://server.arcgisonline.com/ArcGIS/rest/services/World_Street_Map/MapServer/tile/{z}/{y}/{x}",
        attr="Tiles &copy; Esri",
        name="Esri World Street Map",
        overlay=False,
        control=False,
        max_native_zoom=17,
        max_zoom=20
    ).add_to(hospital_map)

    folium.Marker(
        [patient_lat, patient_lon],
        tooltip="Patient Location",
        popup="Patient Location",
        icon=folium.Icon(color="red", icon="user", prefix="fa")
    ).add_to(hospital_map)

    colors = ["blue", "green", "purple", "orange", "darkred"]

    for index, h in enumerate(nearest, 1):
        popup_html = f"""
        <div style="width:260px;font-family:Arial,sans-serif">
          <h4>{safe(h['hospital_name'])}</h4>
          <b>Hospital ID:</b> {safe(h['hospital_id'])}<br>
          <b>Town:</b> {safe(h['town'])}<br>
          <b>Ownership:</b> {safe(h['ownership'])}<br>
          <b>Specialty:</b> {safe(h['category_specialty'])}<br>
          <b>Distance:</b> {h['distance_km']:.2f} km<br>
          <b>Phone:</b> {safe(h['phone'])}<br>
          <b>Emergency:</b> {safe(h['emergency_available'])}<br>
          <b>ICU:</b> {safe(h['icu_available'])}<br>
          <b>Beds:</b> {safe(h['bed_capacity'])}
        </div>
        """

        folium.Marker(
            [h["_lat"], h["_lon"]],
            tooltip=f"Rank {index}: {h['hospital_name']}",
            popup=folium.Popup(popup_html, max_width=320),
            icon=folium.DivIcon(
                html=f"""
                <div style="
                    background:{colors[index - 1]};
                    color:white;
                    border:2px solid white;
                    border-radius:50%;
                    width:28px;height:28px;
                    text-align:center;
                    line-height:24px;
                    font-weight:bold;
                    box-shadow:0 1px 4px #555;">
                    {index}
                </div>
                """
            )
        ).add_to(hospital_map)

    bounds = [[patient_lat, patient_lon]]
    bounds.extend([[h["_lat"], h["_lon"]] for h in nearest])
    hospital_map.fit_bounds(bounds, padding=(30, 30))

    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    hospital_map.save(str(OUTPUT))

    print("\nNEAREST HOSPITAL MAP CREATED")
    print("Output:", OUTPUT.resolve())
    print("Patient location:", patient_lat, patient_lon)
    print("Hospitals plotted:", len(nearest))
    for i, h in enumerate(nearest, 1):
        print(f"{i}. {h['hospital_name']} - {h['distance_km']:.2f} km")

    print("\nNote: Distances are straight-line estimates, not road distances.")


if __name__ == "__main__":
    main()
