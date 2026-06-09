import { useState, useEffect } from "react";
import { Link } from "react-router-dom";
import { api } from "../services/api";
import type { Task, Device, ContentTask } from "../types";

export default function Dashboard() {
  const [tasks, setTasks] = useState<Task[]>([]);
  const [contentTasks, setContentTasks] = useState<ContentTask[]>([]);
  const [devices, setDevices] = useState<Device[]>([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    Promise.all([api.listTasks(), api.listDevices(), api.listContentTasks()]).then(([t, d, c]) => {
      setTasks(t.items);
      setDevices(d);
      setContentTasks(c.items);
      setLoading(false);
    });
  }, []);

  if (loading) return <p>Loading...</p>;

  const statusColor = (s: string) => {
    switch (s) {
      case "running": return "#4caf50";
      case "completed": return "#2196f3";
      case "failed": return "#f44336";
      case "stopped": return "#ff9800";
      case "online": return "#4caf50";
      case "offline": return "#9e9e9e";
      case "busy": return "#ff9800";
      default: return "#9e9e9e";
    }
  };

  return (
    <div>
      <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 24, marginBottom: 32 }}>
        <div style={{ background: "#fff", borderRadius: 12, padding: 20, boxShadow: "0 1px 3px rgba(0,0,0,0.1)" }}>
          <h3 style={{ margin: "0 0 12px" }}>Devices ({devices.length})</h3>
          {devices.map((d) => (
            <div key={d.device_id} style={{ display: "flex", alignItems: "center", gap: 8, padding: "6px 0", borderBottom: "1px solid #eee" }}>
              <span style={{ width: 10, height: 10, borderRadius: "50%", background: statusColor(d.status), display: "inline-block" }} />
              <span style={{ flex: 1 }}>{d.name}</span>
              <span style={{ fontSize: 12, color: "#888" }}>{d.status}</span>
            </div>
          ))}
          {devices.length === 0 && <p style={{ color: "#999" }}>No devices registered</p>}
        </div>

        <div style={{ background: "#fff", borderRadius: 12, padding: 20, boxShadow: "0 1px 3px rgba(0,0,0,0.1)" }}>
          <h3 style={{ margin: "0 0 12px" }}>Quick Actions</h3>
          <Link to="/tasks/new" style={{ display: "block", padding: "10px 16px", background: "#1a1a2e", color: "#fff", borderRadius: 8, textDecoration: "none", textAlign: "center", marginBottom: 8 }}>
            + Create New Task
          </Link>
          <Link to="/content-tasks/new" style={{ display: "block", padding: "10px 16px", background: "#263238", color: "#fff", borderRadius: 8, textDecoration: "none", textAlign: "center", marginBottom: 8 }}>
            + Create Content Task
          </Link>
          <Link to="/devices" style={{ display: "block", padding: "10px 16px", background: "#e0e0e0", color: "#333", borderRadius: 8, textDecoration: "none", textAlign: "center" }}>
            Manage Devices
          </Link>
        </div>
      </div>

      <div style={{ background: "#fff", borderRadius: 12, padding: 20, boxShadow: "0 1px 3px rgba(0,0,0,0.1)" }}>
        <h3 style={{ margin: "0 0 12px" }}>Recent Tasks</h3>
        <table style={{ width: "100%", borderCollapse: "collapse" }}>
          <thead>
            <tr style={{ borderBottom: "2px solid #eee", textAlign: "left" }}>
              <th style={{ padding: "8px 12px" }}>ID</th>
              <th style={{ padding: "8px 12px" }}>Name</th>
              <th style={{ padding: "8px 12px" }}>Status</th>
              <th style={{ padding: "8px 12px" }}>App</th>
              <th style={{ padding: "8px 12px" }}>Created</th>
            </tr>
          </thead>
          <tbody>
            {tasks.map((t) => (
              <tr key={t.id} style={{ borderBottom: "1px solid #eee" }}>
                <td style={{ padding: "8px 12px" }}>
                  <Link to={`/tasks/${t.id}`}>{t.id}</Link>
                </td>
                <td style={{ padding: "8px 12px" }}>{t.name}</td>
                <td style={{ padding: "8px 12px" }}>
                  <span style={{ color: statusColor(t.status), fontWeight: 600 }}>{t.status}</span>
                </td>
                <td style={{ padding: "8px 12px" }}>{t.app_name || "-"}</td>
                <td style={{ padding: "8px 12px", fontSize: 13, color: "#888" }}>
                  {t.created_at ? new Date(t.created_at).toLocaleString() : "-"}
                </td>
              </tr>
            ))}
            {tasks.length === 0 && (
              <tr><td colSpan={5} style={{ padding: 24, textAlign: "center", color: "#999" }}>No tasks yet</td></tr>
            )}
          </tbody>
        </table>
      </div>

      <div style={{ background: "#fff", borderRadius: 12, padding: 20, boxShadow: "0 1px 3px rgba(0,0,0,0.1)", marginTop: 24 }}>
        <h3 style={{ margin: "0 0 12px" }}>Recent Content Tasks</h3>
        <table style={{ width: "100%", borderCollapse: "collapse" }}>
          <thead>
            <tr style={{ borderBottom: "2px solid #eee", textAlign: "left" }}>
              <th style={{ padding: "8px 12px" }}>ID</th>
              <th style={{ padding: "8px 12px" }}>Name</th>
              <th style={{ padding: "8px 12px" }}>Status</th>
              <th style={{ padding: "8px 12px" }}>Source</th>
              <th style={{ padding: "8px 12px" }}>Created</th>
            </tr>
          </thead>
          <tbody>
            {contentTasks.map((t) => (
              <tr key={t.id} style={{ borderBottom: "1px solid #eee" }}>
                <td style={{ padding: "8px 12px" }}>
                  <Link to={`/content-tasks/${t.id}`}>{t.id}</Link>
                </td>
                <td style={{ padding: "8px 12px" }}>{t.name}</td>
                <td style={{ padding: "8px 12px" }}>
                  <span style={{ color: statusColor(t.status), fontWeight: 600 }}>{t.status}</span>
                </td>
                <td style={{ padding: "8px 12px", maxWidth: 320, overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap" }}>{t.source_url}</td>
                <td style={{ padding: "8px 12px", fontSize: 13, color: "#888" }}>
                  {t.created_at ? new Date(t.created_at).toLocaleString() : "-"}
                </td>
              </tr>
            ))}
            {contentTasks.length === 0 && (
              <tr><td colSpan={5} style={{ padding: 24, textAlign: "center", color: "#999" }}>No content tasks yet</td></tr>
            )}
          </tbody>
        </table>
      </div>
    </div>
  );
}
