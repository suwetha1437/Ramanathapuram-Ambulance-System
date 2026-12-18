import csv
import html
from pathlib import Path

import folium
from folium.plugins import MarkerCluster

INPUT = Path("data/processed/hospitals_map.csv")
OUTPUT = Path("outputs/hospital_map.html")

with INPUT.open("r", encoding="utf-8-sig", newline="") as f:
    reader = csv.DictReader(f, delimiter="\t")
    hospitals = list(reader)

if len(hospitals) != 46:
    raise SystemExit(f"Expected 46 hospitals, found {len(hospitals)}")

mapped = []
pending = []

for hospital in hospitals:
    lat = hospital["latitude"].strip()
    lon = hospital["longitude"].strip()

    if lat and lon:
        try:
            lat, lon = float(lat), float(lon)
            if not (-90 <= lat <= 90 and -180 <= lon <= 180):
                raise ValueError("Coordinate outside valid range")
            hospital["_lat"] = lat
            hospital["_lon"] = lon
            mapped.append(hospital)
        except ValueError as exc:
            raise SystemExit(
                f"Invalid coordinates for {hospital['hospital_id']}: {exc}"
            )
    elif not lat and not lon:
        pending.append(hospital)
    else:
        raise SystemExit(
            f"Partial coordinates found for {hospital['hospital_id']}"
        )

if len(mapped) != 46 or len(pending) != 0:
    raise SystemExit(
        f"Unexpected counts: {len(mapped)} mapped, {len(pending)} pending"
    )

# Create map and automatically fit all verified hospital locations.
hospital_map = folium.Map(
    location=[9.36, 78.83],
    zoom_start=10,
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

cluster = MarkerCluster(name="Verified hospitals").add_to(hospital_map)

for h in mapped:
    ownership = h["ownership"].strip().lower()

    if "government" in ownership:
        color = "green"
    elif "private" in ownership:
        color = "blue"
    else:
        color = "cadetblue"

    def safe(value):
        return html.escape(str(value or "Not available"))

    popup_html = f"""
    <div style="width:260px;font-family:Arial,sans-serif">
      <h4>{safe(h['hospital_name'])}</h4>
      <b>Hospital ID:</b> {safe(h['hospital_id'])}<br>
      <b>Ownership:</b> {safe(h['ownership'])}<br>
      <b>Category:</b> {safe(h['category_specialty'])}<br>
      <b>Town:</b> {safe(h['town'])}<br>
      <b>Address:</b> {safe(h['address'])}<br>
      <b>Phone:</b> {safe(h['phone'])}<br>
      <b>Emergency:</b> {safe(h['emergency_available'])}<br>
      <b>ICU:</b> {safe(h['icu_available'])}<br>
      <b>Bed capacity:</b> {safe(h['bed_capacity'])}<br>
      <b>Status:</b> {safe(h['location_verification_status'])}
    </div>
    """

    folium.Marker(
        location=[h["_lat"], h["_lon"]],
        tooltip=f"{h['hospital_id']} - {h['hospital_name']}",
        popup=folium.Popup(popup_html, max_width=320),
        icon=folium.Icon(color=color, icon="plus-sign", prefix="glyphicon")
    ).add_to(cluster)

# Fit map to all 46 verified locations.
bounds = [[h["_lat"], h["_lon"]] for h in mapped]
hospital_map.fit_bounds(bounds)

# Separate pending-verification panel. No map markers for these hospitals.
pending_items = "".join(
    f"<li><b>{safe(h['hospital_id'])}</b> - "
    f"{safe(h['hospital_name'])}</li>"
    for h in pending
)

panel = f"""
<div style="
 position:fixed; top:12px; right:12px; z-index:9999;
 background:white; padding:12px 16px; border-radius:8px;
 box-shadow:0 2px 8px rgba(0,0,0,.25);
 max-width:310px; max-height:45vh; overflow-y:auto;
 font-family:Arial,sans-serif; font-size:13px;">
 <h3 style="margin:0 0 8px">Hospital Map</h3>
 <div><b>Verified locations:</b> {len(mapped)}</div>
 <div><b>Pending verification:</b> {len(pending)}</div>
 <hr>
 <b>Pending hospitals (not plotted)</b>
 <ul style="padding-left:20px;margin-bottom:8px">
 {pending_items}
 </ul>
 <hr>
 <div>&#128994; Government</div>
 <div>&#128309; Private</div>
 <div>&#128205; Markers represent recorded coordinates</div>
</div>
"""

hospital_map.get_root().html.add_child(folium.Element(panel))
folium.LayerControl().add_to(hospital_map)

OUTPUT.parent.mkdir(parents=True, exist_ok=True)
hospital_map.save(str(OUTPUT))

print("MAP CREATED SUCCESSFULLY")
print("Output:", OUTPUT.resolve())
print("Total hospitals:", len(hospitals))
print("Mapped markers:", len(mapped))
print("Pending (not plotted):", len(pending))
print("Pending IDs:", ", ".join(h["hospital_id"] for h in pending))
