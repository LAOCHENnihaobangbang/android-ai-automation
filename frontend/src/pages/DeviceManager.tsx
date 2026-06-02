import { useState, useEffect } from "react";
import { api } from "../services/api";
import type { Device } from "../types";

export default function DeviceManager() {
  const [devices, setDevices] = useState<Device[]>([]);
  const [loading, setLoading] = useState(true);
  const [showForm, setShowForm] = useState(false);
  const [form, setForm] = useState({
    device_id: "",
    name: "",
    device_type: "emulator" as "emulator" | "cloud",
    adb_host: "",
    avd_name: "",
  });

  const loadDevices = () => {
    api.listDevices().then((d) => {
      setDevices(d);
      setLoading(false);
    });
  };

  useEffect(loadDevices, []);

  const handleRegister = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      await api.registerDevice(form);
      setShowForm(false);
      setForm({ device_id: "", name: "", device_type: "emulator", adb_host: "", avd_name: "" });
      loadDevices();
    } catch (err) {
      alert("Failed to register: " + err);
    }
  };

  const handleRemove = async (id: string) => {
    if (!confirm("Remove this device?")) return;
    await api.removeDevice(id);
    loadDevices();
  };

  const inputStyle: React.CSSProperties = {
    width: "100%", padding: "8px 12px", border: "1px solid #ddd", borderRadius: 6, fontSize: 14, boxSizing: "border-box",
  };

  const statusColor = (s: string) => {
    switch (s) {
      case "online": return "#4caf50";
      case "offline": return "#9e9e9e";
      case "busy": return "#ff9800";
      case "error": return "#f44336";
      default: return "#9e9e9e";
    }
  };

  return (
    <div style={{ maxWidth: 800, margin: "0 auto" }}>
      <div style={{ display: "flex", alignItems: "center", marginBottom: 24 }}>
        <h2 style={{ margin: 0, flex: 1 }}>Device Manager</h2>
        <button onClick={() => setShowForm(!showForm)} style={{
          padding: "8px 16px", background: "#1a1a2e", color: "#fff", border: "none", borderRadius: 8, cursor: "pointer",
        }}>
          {showForm ? "Cancel" : "+ Add Device"}
        </button>
      </div>

      {showForm && (
        <form onSubmit={handleRegister} style={{ background: "#fff", padding: 20, borderRadius: 12, marginBottom: 24, boxShadow: "0 1px 3px rgba(0,0,0,0.1)" }}>
          <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 16 }}>
            <div>
              <label style={{ display: "block", marginBottom: 4, fontWeight: 600, fontSize: 13 }}>Device ID / Serial *</label>
              <input style={inputStyle} value={form.device_id} onChange={(e) => setForm({ ...form, device_id: e.target.value })} placeholder="e.g. emulator-5554" required />
            </div>
            <div>
              <label style={{ display: "block", marginBottom: 4, fontWeight: 600, fontSize: 13 }}>Name *</label>
              <input style={inputStyle} value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} placeholder="e.g. Pixel 6 Emulator" required />
            </div>
            <div>
              <label style={{ display: "block", marginBottom: 4, fontWeight: 600, fontSize: 13 }}>Type</label>
              <select style={inputStyle} value={form.device_type} onChange={(e) => setForm({ ...form, device_type: e.target.value as "emulator" | "cloud" })}>
                <option value="emulator">Emulator</option>
                <option value="cloud">Cloud Phone</option>
              </select>
            </div>
            <div>
              <label style={{ display: "block", marginBottom: 4, fontWeight: 600, fontSize: 13 }}>ADB Host (optional)</label>
              <input style={inputStyle} value={form.adb_host} onChange={(e) => setForm({ ...form, adb_host: e.target.value })} placeholder="e.g. 192.168.1.100:5555" />
            </div>
            <div>
              <label style={{ display: "block", marginBottom: 4, fontWeight: 600, fontSize: 13 }}>AVD Name (emulator only)</label>
              <input style={inputStyle} value={form.avd_name} onChange={(e) => setForm({ ...form, avd_name: e.target.value })} placeholder="e.g. Pixel_6_API_33" />
            </div>
          </div>
          <button type="submit" style={{ marginTop: 16, padding: "10px 24px", background: "#4caf50", color: "#fff", border: "none", borderRadius: 8, cursor: "pointer" }}>
            Register Device
          </button>
        </form>
      )}

      {loading ? <p>Loading...</p> : (
        <div style={{ display: "grid", gap: 12 }}>
          {devices.map((d) => (
            <div key={d.device_id} style={{ background: "#fff", padding: 16, borderRadius: 12, boxShadow: "0 1px 3px rgba(0,0,0,0.1)", display: "flex", alignItems: "center", gap: 12 }}>
              <span style={{ width: 12, height: 12, borderRadius: "50%", background: statusColor(d.status), flexShrink: 0 }} />
              <div style={{ flex: 1 }}>
                <div style={{ fontWeight: 600 }}>{d.name}</div>
                <div style={{ fontSize: 12, color: "#888" }}>{d.device_id} &middot; {d.device_type} &middot; {d.status}</div>
              </div>
              <button onClick={() => handleRemove(d.device_id)} style={{
                padding: "4px 12px", background: "none", border: "1px solid #f44336", color: "#f44336", borderRadius: 6, cursor: "pointer", fontSize: 12,
              }}>
                Remove
              </button>
            </div>
          ))}
          {devices.length === 0 && <p style={{ color: "#999", textAlign: "center" }}>No devices. Add one to get started.</p>}
        </div>
      )}
    </div>
  );
}
