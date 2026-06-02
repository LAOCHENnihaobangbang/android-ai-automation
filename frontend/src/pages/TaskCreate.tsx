import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { api } from "../services/api";

export default function TaskCreate() {
  const navigate = useNavigate();
  const [form, setForm] = useState({
    name: "",
    description: "",
    app_package: "",
    app_name: "",
    max_steps: 50,
  });
  const [submitting, setSubmitting] = useState(false);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!form.name || !form.description) return;
    setSubmitting(true);
    try {
      const task = await api.createTask(form);
      navigate(`/tasks/${task.id}`);
    } catch (err) {
      alert("Failed to create task: " + err);
    } finally {
      setSubmitting(false);
    }
  };

  const inputStyle: React.CSSProperties = {
    width: "100%", padding: "10px 12px", border: "1px solid #ddd", borderRadius: 8, fontSize: 14, boxSizing: "border-box",
  };

  return (
    <div style={{ maxWidth: 640, margin: "0 auto" }}>
      <h2 style={{ marginBottom: 24 }}>Create New Task</h2>
      <form onSubmit={handleSubmit} style={{ background: "#fff", padding: 24, borderRadius: 12, boxShadow: "0 1px 3px rgba(0,0,0,0.1)" }}>
        <div style={{ marginBottom: 16 }}>
          <label style={{ display: "block", marginBottom: 4, fontWeight: 600 }}>Task Name *</label>
          <input style={inputStyle} value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} placeholder="e.g. Search restaurants on Meituan" />
        </div>

        <div style={{ marginBottom: 16 }}>
          <label style={{ display: "block", marginBottom: 4, fontWeight: 600 }}>Task Description (Natural Language) *</label>
          <textarea
            style={{ ...inputStyle, minHeight: 120, resize: "vertical" } as React.CSSProperties}
            value={form.description}
            onChange={(e) => setForm({ ...form, description: e.target.value })}
            placeholder="Describe what you want the AI to do, e.g.:
Open the Meituan app, search for 'hotpot' near my location, browse the first 20 results, and extract: restaurant name, rating, average price per person, address, and monthly sales."
          />
        </div>

        <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 16, marginBottom: 16 }}>
          <div>
            <label style={{ display: "block", marginBottom: 4, fontWeight: 600 }}>App Name</label>
            <input style={inputStyle} value={form.app_name} onChange={(e) => setForm({ ...form, app_name: e.target.value })} placeholder="e.g. Meituan" />
          </div>
          <div>
            <label style={{ display: "block", marginBottom: 4, fontWeight: 600 }}>App Package</label>
            <input style={inputStyle} value={form.app_package} onChange={(e) => setForm({ ...form, app_package: e.target.value })} placeholder="e.g. com.sankuai.meituan" />
          </div>
        </div>

        <div style={{ marginBottom: 24 }}>
          <label style={{ display: "block", marginBottom: 4, fontWeight: 600 }}>Max Steps</label>
          <input style={{ ...inputStyle, width: 120 }} type="number" min={1} max={200} value={form.max_steps} onChange={(e) => setForm({ ...form, max_steps: parseInt(e.target.value) || 50 })} />
        </div>

        <button
          type="submit"
          disabled={submitting || !form.name || !form.description}
          style={{
            width: "100%", padding: "12px", background: submitting ? "#999" : "#1a1a2e", color: "#fff",
            border: "none", borderRadius: 8, fontSize: 16, cursor: submitting ? "not-allowed" : "pointer",
          }}
        >
          {submitting ? "Creating..." : "Create Task"}
        </button>
      </form>
    </div>
  );
}
