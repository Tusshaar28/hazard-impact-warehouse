import { useEffect, useState } from "react";
import {
  ResponsiveContainer,
  LineChart,
  Line,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  Legend,
} from "recharts";
import { MapContainer, TileLayer, CircleMarker, Popup } from "react-leaflet";
import "leaflet/dist/leaflet.css";
import "./App.css";

const API_BASE = "http://127.0.0.1:8000";

function formatMetric(value, decimals = 0) {
  if (value === null || value === undefined) return "—";
  if (typeof value !== "number") return String(value);

  return new Intl.NumberFormat("en-US", {
    minimumFractionDigits: decimals,
    maximumFractionDigits: decimals,
  }).format(value);
}

function KpiCard({ label, value }) {
  return (
    <div
      style={{
        border: "1px solid #444",
        borderRadius: "8px",
        padding: "12px 16px",
        minWidth: "160px",
        textAlign: "left",
      }}
    >
      <div style={{ fontSize: "0.85rem", opacity: 0.75 }}>{label}</div>
      <div style={{ fontSize: "1.6rem", fontWeight: "bold", marginTop: "4px" }}>
        {value}
      </div>
    </div>
  );
}

function FilterBar({ category, oncategoryChange, agency, onAgencyChange }) {
  return (
    <div style={{ display: "flex", gap: "16px", alignItems: "center", flexWrap: "wrap" }}>
      <div>
        <label htmlFor="hazard-category">Hazard Type: </label>
        <select
          id="hazard-category"
          value={category}
          onChange={(e) => oncategoryChange(e.target.value)}
        >
          <option value="">All Hazards</option>
          <option value="Earthquake">Earthquake</option>
          <option value="Floods">Floods</option>
          <option value="Severe Storms">Severe Storms</option>
          <option value="Volcanoes">Volcanoes</option>
          <option value="Wildfires">Wildfires</option>
          <option value="Sea and Lake Ice">Sea and Lake Ice</option>
        </select>
      </div>

      <div>
        <label htmlFor="source-agency">Agency: </label>
        <select
          id="source-agency"
          value={agency}
          onChange={(e) => onAgencyChange(e.target.value)}
        >
          <option value="">All Agencies</option>
          <option value="USGS">USGS</option>
          <option value="NASA EONET">NASA EONET</option>
        </select>
      </div>
    </div>
  );
}

function AnomalyChart({ rows }) {
  if (!rows || rows.length === 0) {
    return <p>No daily anomaly points for this selection.</p>;
  }

  return (
    <div style={{ width: "100%", height: "320px" }}>
      <ResponsiveContainer width="100%" height="100%">
        <LineChart data={rows} margin={{ top: 10, right: 20, left: 0, bottom: 10 }}>
          <CartesianGrid strokeDasharray="3 3" />
          <XAxis dataKey="event_date" />
          <YAxis />
          <Tooltip />
          <Legend />
          <Line
            type="monotone"
            dataKey="event_count"
            name="Daily Events"
            stroke="#38bdf8"
            dot={false}
          />
          <Line
            type="monotone"
            dataKey="rolling_30d_avg_events"
            name="30-Day Rolling Avg"
            stroke="#f59e0b"
            dot={false}
          />
        </LineChart>
      </ResponsiveContainer>
    </div>
  );
}

function HazardMap({ events }) {
  const validEvents = (events || []).filter(
    (ev) => typeof ev.latitude === "number" && typeof ev.longitude === "number"
  );

  return (
    <div style={{ height: "420px", width: "100%", borderRadius: "8px", overflow: "hidden" }}>
      <MapContainer center={[20, 0]} zoom={2} style={{ height: "100%", width: "100%" }}>
        <TileLayer
          attribution="&copy; OpenStreetMap contributors"
          url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png"
        />

        {validEvents.map((ev, idx) => (
          <CircleMarker
            key={ev.hazard_event_sk ?? ev.source_event_id ?? idx}
            center={[ev.latitude, ev.longitude]}
            radius={ev.magnitude ? Math.max(4, Math.min(14, ev.magnitude * 1.8)) : 6}
          >
            <Popup>
              <strong>{ev.event_title || "Hazard Event"}</strong>
              <br />
              Magnitude: {ev.magnitude ?? "—"} | Depth: {ev.depth_km ?? "—"} km
            </Popup>
          </CircleMarker>
        ))}
      </MapContainer>
    </div>
  );
}

function App() {
  const [data, setData] = useState(null);
  const [anomalies, setAnomalies] = useState([]);
  const [mapEvents, setMapEvents] = useState([]);
  const [error, setError] = useState("");
  const [category, setcategory] = useState("");
  const [agency, setAgency] = useState("");

  useEffect(() => {
    async function fetchDashboard() {
      try {
        setError("");

        const params = new URLSearchParams();
        if (category) {
          params.set("category", category);
        }
        if (agency) {
          params.set("agency", agency);
        }

        const query = params.toString();
        const suffix = query ? `?${query}` : "";

        // Update route paths if your FastAPI routes use different names (e.g., /api/anomaly or /api/map-events)
        const [kpiRes, anomRes, eventsRes] = await Promise.all([
          fetch(`${API_BASE}/api/kpis${suffix}`),
          fetch(`${API_BASE}/api/anomalies${suffix}`),
          fetch(`${API_BASE}/api/events${suffix}`),
        ]);

        if (!kpiRes.ok) {
          throw new Error(`HTTP ${kpiRes.status}`);
        }

        const kpiJson = await kpiRes.json();
        setData(kpiJson);

        if (anomRes.ok) {
          const anomJson = await anomRes.json();
          setAnomalies(Array.isArray(anomJson) ? anomJson : anomJson.items ?? []);
        }

        if (eventsRes.ok) {
          const eventsJson = await eventsRes.json();
          setMapEvents(Array.isArray(eventsJson) ? eventsJson : eventsJson.items ?? []);
        }
      } catch (err) {
        setError(err.message);
      }
    }

    fetchDashboard();
  }, [category, agency]);

  return (
    <main style={{ maxWidth: "1100px", margin: "0 auto", padding: "32px 24px", textAlign: "left" }}>
      <h1 style={{ marginTop: 0 }}>Hazard Impact Warehouse</h1>

      {error && <p>Error: {error}</p>}
      {!error && !data && <p>Loading from FastAPI...</p>}

      <FilterBar
        category={category}
        oncategoryChange={setcategory}
        agency={agency}
        onAgencyChange={setAgency}
      />

      {data && (
        <section style={{ display: "flex", gap: "12px", flexWrap: "wrap", marginTop: "20px" }}>
          <KpiCard label="Total Events" value={formatMetric(data.total_events, 0)} />
          <KpiCard label="Avg Significance" value={formatMetric(data.avg_significance, 2)} />
          <KpiCard label="Max Magnitude" value={formatMetric(data.max_magnitude, 1)} />
          <KpiCard label="Tsunami Alerts" value={formatMetric(data.tsunami_alerts, 0)} />
          <KpiCard label="Total Felt Reports" value={formatMetric(data.total_felt_reports, 0)} />
        </section>
      )}

      <section style={{ marginTop: "32px" }}>
        <h2>Daily Hazard Anomaly Timeline</h2>
        <AnomalyChart rows={anomalies} />
      </section>

      <section style={{ marginTop: "32px" }}>
        <h2>Global Hazard Event Map</h2>
        <HazardMap events={mapEvents} />
      </section>
    </main>
  );
}

export default App;