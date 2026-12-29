import csv
import json
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parents[1]
CSV_PATH = BASE_DIR / "data" / "processed" / "hospitals_map.csv"
OUTPUT = BASE_DIR / "outputs" / "live_gps_patient_location.html"


def main():
    with CSV_PATH.open(encoding="utf-8-sig", newline="") as file:
        rows = list(csv.DictReader(file, delimiter="\t"))

    hospitals = []

    for row in rows:
        if not row["latitude"].strip() or not row["longitude"].strip():
            continue

        hospitals.append({
            "id": row["hospital_id"],
            "name": row["hospital_name"],
            "town": row["town"],
            "ownership": row["ownership"],
            "specialty": row["category_specialty"],
            "phone": row["phone"],
            "emergency": row["emergency_available"],
            "icu": row["icu_available"],
            "beds": row["bed_capacity"],
            "lat": float(row["latitude"]),
            "lon": float(row["longitude"])
        })

    if len(hospitals) != 46:
        raise SystemExit(f"Expected 46 hospitals, found {len(hospitals)}")

    hospital_json = json.dumps(hospitals, ensure_ascii=False).replace("<", "\\u003c")

    page = r"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>Live GPS Patient Location | Ramanathapuram Ambulance System</title>

<link rel="stylesheet"
 href="https://unpkg.com/leaflet@1.9.4/dist/leaflet.css">

<style>
* { box-sizing: border-box; }
body {
    margin: 0;
    font-family: Arial, sans-serif;
    background: #f3f6fa;
    color: #1f2937;
}
header {
    background: #12345a;
    color: white;
    padding: 20px;
}
header h2 { margin: 0 0 7px; }
header p { margin: 0; color: #dbeafe; }
.container { max-width: 1100px; margin: auto; padding: 18px; }
.panel {
    background: white;
    padding: 18px;
    border-radius: 10px;
    margin-bottom: 16px;
    box-shadow: 0 2px 8px #00000012;
}
button {
    border: 0;
    padding: 12px 17px;
    border-radius: 6px;
    background: #087443;
    color: white;
    font-weight: bold;
    cursor: pointer;
    margin: 5px 5px 5px 0;
}
button.secondary { background: #245a91; }
button:disabled { opacity: .6; cursor: wait; }
input {
    padding: 10px;
    width: 180px;
    max-width: 100%;
    border: 1px solid #cbd5e1;
    border-radius: 5px;
    margin: 5px;
}
#status {
    padding: 12px;
    background: #eff6ff;
    border-radius: 6px;
    margin-top: 10px;
    line-height: 1.5;
}
#map { height: 480px; border-radius: 9px; }
.hospital {
    border: 1px solid #dbe3ed;
    border-radius: 8px;
    padding: 14px;
    margin: 10px 0;
    background: #fff;
}
.hospital.best { border: 2px solid #087443; background: #f0fdf4; }
.hospital h3 { margin: 0 0 8px; }
.small { color: #64748b; font-size: 13px; line-height: 1.6; }
.warning { color: #92400e; background: #fffbeb; padding: 12px; border-radius: 6px; }
.coverage-ok { color: #166534; background: #f0fdf4; padding: 10px; border-radius: 6px; margin-bottom: 10px; }
</style>
</head>

<body>
<header>
  <h2>Ramanathapuram Ambulance System</h2>
  <p>Live GPS Patient Location & Nearest Hospital Identification</p>
</header>

<main class="container">
  <section class="panel">
    <h3>1. Detect Patient Location</h3>
    <p>Allow browser location permission to automatically detect the patient's GPS coordinates.</p>
    <button id="gpsButton" onclick="detectLocation()">Detect My Location</button>

    <h4>Manual Location (Fallback)</h4>
    <input id="latitude" type="number" step="any" placeholder="Latitude">
    <input id="longitude" type="number" step="any" placeholder="Longitude">
    <button class="secondary" onclick="useManualLocation()">Use Manual Location</button>

    <div id="status">Waiting for patient location.</div>
  </section>

  <section class="panel">
    <h3>2. Patient and Hospital Route Map</h3>
    <div id="map"></div>
  </section>

  <section class="panel">
    <h3>3. Nearest Five Hospitals</h3>
    <div id="coverageNotice"></div>
  <div id="results">Patient location is required to calculate nearest hospitals.</div>
  </section>

  <p class="warning">
    Important: Road distance and travel time are estimates from the OSRM road network.
    They do not include live traffic or ambulance-specific conditions and are not
    guaranteed emergency response times. For emergencies, contact local emergency services.
  </p>
</main>

<script src="https://unpkg.com/leaflet@1.9.4/dist/leaflet.js"></script>
<script>
const hospitals = __HOSPITAL_DATA__;
const COVERAGE_LIMIT_KM = 50;

const map = L.map("map").setView([9.3633, 78.8564], 10);

L.tileLayer(
  "https://server.arcgisonline.com/ArcGIS/rest/services/World_Street_Map/MapServer/tile/{z}/{y}/{x}",
  { attribution: "Tiles &copy; Esri", maxZoom: 19 }
).addTo(map);

let patientMarker = null;
let hospitalMarkers = [];
let routeLine = null;

function distanceKm(lat1, lon1, lat2, lon2) {
  const rad = value => value * Math.PI / 180;
  const dLat = rad(lat2 - lat1);
  const dLon = rad(lon2 - lon1);
  const a = Math.sin(dLat / 2) ** 2 +
    Math.cos(rad(lat1)) * Math.cos(rad(lat2)) *
    Math.sin(dLon / 2) ** 2;
  return 6371 * 2 * Math.atan2(Math.sqrt(a), Math.sqrt(1 - a));
}

function detectLocation() {
  if (!navigator.geolocation) {
    setStatus("This browser does not support GPS location. Please enter coordinates manually.");
    return;
  }

  const button = document.getElementById("gpsButton");
  button.disabled = true;
  setStatus("Requesting GPS location permission...");

  navigator.geolocation.getCurrentPosition(
    position => {
      button.disabled = false;
      const lat = position.coords.latitude;
      const lon = position.coords.longitude;
      document.getElementById("latitude").value = lat;
      document.getElementById("longitude").value = lon;
      calculateHospitals(lat, lon, "GPS location detected successfully.");
    },
    error => {
      button.disabled = false;
      const messages = {
        1: "Location permission denied. Allow location access or enter coordinates manually.",
        2: "Unable to determine location. Please try again or enter coordinates manually.",
        3: "GPS request timed out. Please try again or enter coordinates manually."
      };
      setStatus(messages[error.code] || "GPS location detection failed.");
    },
    { enableHighAccuracy: true, timeout: 20000, maximumAge: 0 }
  );
}

function useManualLocation() {
  const lat = Number(document.getElementById("latitude").value);
  const lon = Number(document.getElementById("longitude").value);

  if (!Number.isFinite(lat) || !Number.isFinite(lon) ||
      lat < -90 || lat > 90 || lon < -180 || lon > 180) {
    setStatus("Please enter valid latitude and longitude values.");
    return;
  }

  calculateHospitals(lat, lon, "Manual patient location entered.");
}

function setStatus(message) {
  document.getElementById("status").textContent = message;
}

async function calculateHospitals(patientLat, patientLon, message) {
  setStatus(message + " Calculating nearest hospitals and road routes...");
  document.getElementById("results").textContent = "Loading hospital route information...";

  if (patientMarker) map.removeLayer(patientMarker);
  hospitalMarkers.forEach(marker => map.removeLayer(marker));
  hospitalMarkers = [];
  if (routeLine) map.removeLayer(routeLine);

  patientMarker = L.marker([patientLat, patientLon])
    .addTo(map).bindPopup("Patient Location").openPopup();

  const nearest = hospitals.map(h => ({
    ...h,
    straightDistance: distanceKm(patientLat, patientLon, h.lat, h.lon)
  })).sort((a, b) => a.straightDistance - b.straightDistance).slice(0, 5);

  const outsideCoverage =
    nearest.length > 0 && nearest[0].straightDistance > COVERAGE_LIMIT_KM;

  const coverageNotice = document.getElementById("coverageNotice");

  if (outsideCoverage) {
    coverageNotice.innerHTML =
      `<div class="warning"><b>Outside Ramanathapuram service coverage.</b><br>` +
      `The nearest listed hospital is ${nearest[0].straightDistance.toFixed(2)} km away ` +
      `in straight-line distance. Do not treat the distant hospital as a normal local recommendation.</div>`;
  } else {
    coverageNotice.innerHTML =
      '<div class="coverage-ok">Patient location is within the configured 50 km hospital coverage threshold.</div>';
  }

  try {
    const coordinates = [[patientLon, patientLat],
      ...nearest.map(h => [h.lon, h.lat])];

    const coordinateText = coordinates.map(c => c.join(",")).join(";");
    const tableUrl =
      "https://router.project-osrm.org/table/v1/driving/" +
      coordinateText + "?annotations=distance,duration";

    const tableResponse = await fetch(tableUrl);
    if (!tableResponse.ok) throw new Error("OSRM table request failed.");

    const table = await tableResponse.json();
    if (table.code !== "Ok") throw new Error(table.message || "Road route unavailable.");

    nearest.forEach((h, i) => {
      h.roadDistance = table.distances[0][i + 1] / 1000;
      h.travelMinutes = table.durations[0][i + 1] / 60;
    });

    if (nearest.some(h => !Number.isFinite(h.roadDistance) ||
                          !Number.isFinite(h.travelMinutes))) {
      throw new Error("A road route could not be calculated for one or more hospitals.");
    }

    nearest.sort((a, b) => a.travelMinutes - b.travelMinutes);
    const best = nearest[0];

    const routeUrl =
      "https://router.project-osrm.org/route/v1/driving/" +
      `${patientLon},${patientLat};${best.lon},${best.lat}` +
      "?overview=full&geometries=geojson";

    const routeResponse = await fetch(routeUrl);
    if (!routeResponse.ok) throw new Error("Selected hospital route request failed.");

    const routeData = await routeResponse.json();
    if (routeData.code !== "Ok" || !routeData.routes.length) {
      throw new Error("Unable to retrieve selected hospital route.");
    }

    const routeCoordinates = routeData.routes[0].geometry.coordinates
      .map(point => [point[1], point[0]]);

    routeLine = L.polyline(routeCoordinates, {
      color: "#0066ff", weight: 6, opacity: 0.85
    }).addTo(map);

    nearest.forEach((h, i) => {
      const marker = L.marker([h.lat, h.lon])
        .addTo(map)
        .bindPopup(
          `<b>${i + 1}. ${escapeHtml(h.name)}</b><br>` +
          `ID: ${escapeHtml(h.id)}<br>` +
          `Road: ${h.roadDistance.toFixed(2)} km<br>` +
          `Estimated time: ${h.travelMinutes.toFixed(1)} min`
        );
      hospitalMarkers.push(marker);
    });

    const bounds = L.latLngBounds([
      [patientLat, patientLon],
      ...nearest.map(h => [h.lat, h.lon])
    ]);
    map.fitBounds(bounds, {padding: [25, 25]});

    document.getElementById("results").innerHTML = nearest.map((h, i) => `
      <div class="hospital ${i === 0 && !outsideCoverage ? "best" : ""}">
        <h3>${i + 1}. ${escapeHtml(h.name)}</h3>
        ${i === 0 && !outsideCoverage ? "<b>Recommended: Shortest estimated road travel time</b><br><br>" : ""}
        <b>Hospital ID:</b> ${escapeHtml(h.id)}<br>
        <b>Town:</b> ${escapeHtml(h.town)}<br>
        <b>Ownership:</b> ${escapeHtml(h.ownership)}<br>
        <b>Straight-line distance:</b> ${h.straightDistance.toFixed(2)} km<br>
        <b>Road distance:</b> ${h.roadDistance.toFixed(2)} km<br>
        <b>Estimated travel time:</b> ${h.travelMinutes.toFixed(1)} minutes<br>
        <b>Phone:</b> ${h.phone
          ? `<a href="tel:${h.phone.replace(/[^\d+]/g, "")}">${escapeHtml(h.phone)}</a>`
          : "Unknown"}<br>
        <br>
        <a href="https://www.google.com/maps/dir/?api=1&origin=${patientLat},${patientLon}&destination=${h.lat},${h.lon}&travelmode=driving"
           target="_blank" rel="noopener noreferrer">
          Navigate to Hospital
        </a><br>
        <b>Emergency:</b> ${escapeHtml(h.emergency || "Unknown")}<br>
        <b>ICU:</b> ${escapeHtml(h.icu || "Unknown")}<br>
        <b>Beds:</b> ${escapeHtml(h.beds || "Unknown")}
      </div>
    `).join("");

    setStatus(
      `${message} Coordinates: ${patientLat.toFixed(6)}, ${patientLon.toFixed(6)}. ` +
      `Nearest five hospitals and road routes loaded.` +
      (outsideCoverage ? " Warning: patient is outside the configured service coverage." : "")
    );

  } catch (error) {
    document.getElementById("results").textContent =
      "Unable to calculate road routes: " + error.message +
      ". Please check your internet connection and try again.";
    setStatus("Patient location detected, but road route calculation failed.");
  }
}

function escapeHtml(value) {
  return String(value ?? "Unknown").replace(/[&<>"']/g, char => ({
    "&": "&amp;", "<": "&lt;", ">": "&gt;",
    '"': "&quot;", "'": "&#39;"
  })[char]);
}
</script>
</body>
</html>
"""

    page = page.replace("__HOSPITAL_DATA__", hospital_json)

    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT.write_text(page, encoding="utf-8")

    print("LIVE GPS PATIENT LOCATION PAGE CREATED")
    print("Hospitals loaded:", len(hospitals))
    print("Output:", OUTPUT.resolve())


if __name__ == "__main__":
    main()
