import csv
import html
import json
import math
import time
import urllib.parse
import urllib.request
from pathlib import Path

import folium

BASE_DIR = Path(__file__).resolve().parents[1]
CSV_PATH = BASE_DIR / "data" / "processed" / "hospitals_map.csv"
OUTPUT = BASE_DIR / "outputs" / "nearest_hospitals.html"

OSRM_BASE = "https://router.project-osrm.org"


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


def osrm_request(service, coordinates, params=None):
    coordinate_text = ";".join(
        f"{lon},{lat}" for lat, lon in coordinates
    )
    query = urllib.parse.urlencode(params or {})
    url = f"{OSRM_BASE}/{service}/v1/driving/{coordinate_text}"
    if query:
        url += f"?{query}"

    request = urllib.request.Request(
        url,
        headers={"User-Agent": "RamanathapuramAmbulanceSystem/1.0"}
    )

    with urllib.request.urlopen(request, timeout=45) as response:
        return json.loads(response.read().decode("utf-8"))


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

    # Get road distance and duration for all five hospitals.
    road_results = []
    try:
        coordinates = [(patient_lat, patient_lon)] + [
            (h["_lat"], h["_lon"]) for h in nearest
        ]

        table = osrm_request(
            "table",
            coordinates,
            {"annotations": "distance,duration"}
        )

        if table.get("code") != "Ok":
            raise RuntimeError(table.get("message", "OSRM table error"))

        distances = table["distances"][0][1:]
        durations = table["durations"][0][1:]

        for h, distance, duration in zip(nearest, distances, durations):
            if distance is None or duration is None:
                raise RuntimeError(
                    f"No road route available for {h['hospital_id']}"
                )

            h["road_distance_km"] = distance / 1000
            h["travel_minutes"] = duration / 60
            road_results.append(h)

        print("\nRoad distances and travel times calculated.")

    except Exception as exc:
        raise SystemExit(
            f"Unable to calculate road routes: {exc}\n"
            "Please check your internet connection and try again."
        )

    # Select the hospital with the shortest road travel time.
    best = min(road_results, key=lambda h: h["travel_minutes"])

    # Get actual road geometry for the selected hospital.
    route = osrm_request(
        "route",
        [
            (patient_lat, patient_lon),
            (best["_lat"], best["_lon"])
        ],
        {"overview": "full", "geometries": "geojson", "steps": "false"}
    )

    if route.get("code") != "Ok" or not route.get("routes"):
        raise SystemExit("Unable to retrieve the selected hospital road route.")

    route_data = route["routes"][0]
    route_coordinates = [
        [lat, lon]
        for lon, lat in route_data["geometry"]["coordinates"]
    ]

    # Use route service values for the selected hospital.
    best["road_distance_km"] = route_data["distance"] / 1000
    best["travel_minutes"] = route_data["duration"] / 60

    hospital_map = folium.Map(
        location=[patient_lat, patient_lon],
        zoom_start=11,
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

    # Draw the selected hospital's road route.
    folium.PolyLine(
        route_coordinates,
        color="#0066ff",
        weight=6,
        opacity=0.85,
        tooltip=(
            f"Fastest estimated route: {best['road_distance_km']:.2f} km, "
            f"{best['travel_minutes']:.1f} minutes"
        )
    ).add_to(hospital_map)

    folium.Marker(
        [patient_lat, patient_lon],
        tooltip="Patient Location",
        popup="Patient Location",
        icon=folium.Icon(color="red", icon="user", prefix="fa")
    ).add_to(hospital_map)

    colors = ["blue", "green", "purple", "orange", "darkred"]

    for index, h in enumerate(nearest, 1):
        selected_label = (
            "<br><b>Recommended by shortest road time:</b> Yes"
            if h["hospital_id"] == best["hospital_id"] else ""
        )

        popup_html = f"""
        <div style="width:280px;font-family:Arial,sans-serif">
          <h4>{safe(h['hospital_name'])}</h4>
          <b>Hospital ID:</b> {safe(h['hospital_id'])}<br>
          <b>Town:</b> {safe(h['town'])}<br>
          <b>Ownership:</b> {safe(h['ownership'])}<br>
          <b>Specialty:</b> {safe(h['category_specialty'])}<br>
          <hr>
          <b>Straight-line distance:</b> {h['distance_km']:.2f} km<br>
          <b>Road distance:</b> {h['road_distance_km']:.2f} km<br>
          <b>Estimated travel time:</b> {h['travel_minutes']:.1f} minutes
          {selected_label}
          <hr>
          <b>Phone:</b> {safe(h['phone'])}<br>
          <b>Emergency:</b> {safe(h['emergency_available'])}<br>
          <b>ICU:</b> {safe(h['icu_available'])}<br>
          <b>Beds:</b> {safe(h['bed_capacity'])}
        </div>
        """

        folium.Marker(
            [h["_lat"], h["_lon"]],
            tooltip=f"Rank {index}: {h['hospital_name']}",
            popup=folium.Popup(popup_html, max_width=340),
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

    print("\nNEAREST HOSPITAL ROAD ROUTE MAP CREATED")
    print("Output:", OUTPUT.resolve())
    print("Patient location:", patient_lat, patient_lon)
    print("\nNEAREST 5 HOSPITALS - ROAD COMPARISON")

    for i, h in enumerate(nearest, 1):
        recommended = "  <-- SHORTEST ROAD TIME" if h["hospital_id"] == best["hospital_id"] else ""
        print(
            f"{i}. {h['hospital_name']} ({h['hospital_id']})\n"
            f"   Straight-line: {h['distance_km']:.2f} km | "
            f"Road: {h['road_distance_km']:.2f} km | "
            f"Time: {h['travel_minutes']:.1f} min"
            f"{recommended}"
        )

    print("\nSelected route:", best["hospital_name"])
    print("Route line displayed in blue on the map.")
    print("\nNote: OSRM estimates use road-network data, not live traffic.")
    print("This is not an ambulance-specific or guaranteed emergency ETA.")


if __name__ == "__main__":
    main()
