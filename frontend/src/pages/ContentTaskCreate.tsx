import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { api } from "../services/api";

export default function ContentTaskCreate() {
  const navigate = useNavigate();
  const [form, setForm] = useState({
    name: "",
    source_url: "",
    source_type: "douyin_link",
    prompt_template_id: "doubao_video_understanding_v3_2",
    output_format: "markdown",
  });
  const [submitting, setSubmitting] = useState(false);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!form.name || !form.source_url) return;
    setSubmitting(true);
    try {
      const task = await api.createContentTask(form);
      navigate(`/content-tasks/${task.id}`);
    } catch (err) {
      alert("Failed to create content task: " + err);
    } finally {
      setSubmitting(false);
    }
  };

  const inputStyle: React.CSSProperties = {
    width: "100%",
    padding: "10px 12px",
    border: "1px solid #ddd",
    borderRadius: 8,
    fontSize: 14,
    boxSizing: "border-box",
  };

  return (
    <div style={{ maxWidth: 760, margin: "0 auto" }}>
      <h2 style={{ marginBottom: 24 }}>Create Content Understanding Task</h2>
      <form onSubmit={handleSubmit} style={{ background: "#fff", padding: 24, borderRadius: 12, boxShadow: "0 1px 3px rgba(0,0,0,0.1)" }}>
        <div style={{ marginBottom: 16 }}>
          <label style={{ display: "block", marginBottom: 4, fontWeight: 600 }}>Task Name *</label>
          <input style={inputStyle} value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} placeholder="e.g. Douyin benchmark material understanding" />
        </div>

        <div style={{ marginBottom: 16 }}>
          <label style={{ display: "block", marginBottom: 4, fontWeight: 600 }}>Douyin Link *</label>
          <input style={inputStyle} value={form.source_url} onChange={(e) => setForm({ ...form, source_url: e.target.value })} placeholder="https://v.douyin.com/..." />
          <span style={{ fontSize: 12, color: "#888", marginTop: 4, display: "block" }}>
            Paste a Douyin share link here. Links from the rules engine will appear as "auto:..." tasks.
          </span>
        </div>

        <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 16, marginBottom: 24 }}>
          <div>
            <label style={{ display: "block", marginBottom: 4, fontWeight: 600 }}>Source Type</label>
            <select style={inputStyle} value={form.source_type} onChange={(e) => setForm({ ...form, source_type: e.target.value })}>
              <option value="douyin_link">douyin_link</option>
            </select>
          </div>
          <div>
            <label style={{ display: "block", marginBottom: 4, fontWeight: 600 }}>Prompt Template</label>
            <select style={inputStyle} value={form.prompt_template_id} onChange={(e) => setForm({ ...form, prompt_template_id: e.target.value })}>
              <option value="doubao_video_understanding_v3_2">doubao_video_understanding_v3_2</option>
            </select>
          </div>
        </div>

        <button
          type="submit"
          disabled={submitting || !form.name || !form.source_url}
          style={{
            width: "100%",
            padding: "12px",
            background: submitting ? "#999" : "#1a1a2e",
            color: "#fff",
            border: "none",
            borderRadius: 8,
            fontSize: 16,
            cursor: submitting ? "not-allowed" : "pointer",
          }}
        >
          {submitting ? "Creating..." : "Create Content Task"}
        </button>
      </form>
    </div>
  );
}
