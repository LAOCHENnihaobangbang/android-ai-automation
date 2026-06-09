import { useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { api } from "../services/api";
import type { ContentTaskDetail } from "../types";

export default function ContentTaskDetailPage() {
  const { id } = useParams<{ id: string }>();
  const taskId = parseInt(id || "0");

  const [detail, setDetail] = useState<ContentTaskDetail | null>(null);
  const [loading, setLoading] = useState(true);
  const [starting, setStarting] = useState(false);

  const loadTask = async () => {
    if (!taskId) return;
    const data = await api.getContentTask(taskId);
    setDetail(data);
    setLoading(false);
  };

  useEffect(() => {
    loadTask();
  }, [taskId]);

  useEffect(() => {
    if (!detail) return;
    if (!["pending", "running"].includes(detail.task.status)) return;

    const timer = window.setInterval(() => {
      loadTask();
    }, 2000);
    return () => window.clearInterval(timer);
  }, [detail, taskId]);

  const handleStart = async () => {
    setStarting(true);
    try {
      await api.startContentTask(taskId);
      await loadTask();
    } catch (err) {
      alert("Failed to start content task: " + err);
    } finally {
      setStarting(false);
    }
  };

  if (loading) return <p>Loading...</p>;
  if (!detail) return <p>Content task not found.</p>;

  const task = detail.task;
  const canStart = !["running", "completed"].includes(task.status);

  return (
    <div>
      <div style={{ display: "flex", alignItems: "center", gap: 16, marginBottom: 24 }}>
        <Link to="/" style={{ color: "#666", textDecoration: "none" }}>&larr; Back</Link>
        <h2 style={{ margin: 0, flex: 1 }}>{task.name}</h2>
        <span style={{
          padding: "4px 12px",
          borderRadius: 12,
          fontSize: 13,
          fontWeight: 600,
          background: task.status === "running" ? "#e8f5e9" : task.status === "completed" ? "#e3f2fd" : task.status === "failed" ? "#ffebee" : "#f5f5f5",
          color: task.status === "running" ? "#2e7d32" : task.status === "completed" ? "#1565c0" : task.status === "failed" ? "#c62828" : "#666",
        }}>
          {task.status}
        </span>
      </div>

      <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 24 }}>
        <div style={{ background: "#fff", borderRadius: 12, padding: 20, boxShadow: "0 1px 3px rgba(0,0,0,0.1)" }}>
          <h3 style={{ margin: "0 0 12px" }}>Task Info</h3>
          <div style={{ marginBottom: 8 }}><strong>Source URL:</strong> <span style={{ color: "#555", wordBreak: "break-all" }}>{task.source_url}</span></div>
          <div style={{ marginBottom: 8 }}><strong>Pipeline Stage:</strong> {task.pipeline_stage}</div>
          <div style={{ marginBottom: 8 }}><strong>Prompt Template:</strong> {task.prompt_template_id}</div>
          <div style={{ marginBottom: 8 }}><strong>Output Format:</strong> {task.output_format}</div>
          <div style={{ marginBottom: 8 }}><strong>Next Stage Ready:</strong> {task.next_stage_ready ? "Yes" : "No"}</div>
          {task.error_message && (
            <div style={{ padding: 8, background: "#ffebee", borderRadius: 6, color: "#c62828", marginTop: 8 }}>
              <strong>Error:</strong> {task.error_message}
            </div>
          )}
        </div>

        <div style={{ background: "#fff", borderRadius: 12, padding: 20, boxShadow: "0 1px 3px rgba(0,0,0,0.1)" }}>
          <h3 style={{ margin: "0 0 12px" }}>Artifacts</h3>
          <div style={{ display: "flex", gap: 8, marginBottom: 16 }}>
            {canStart && (
              <button onClick={handleStart} disabled={starting} style={btnStyle("#4caf50")}>
                {starting ? "Starting..." : "Start Understanding"}
              </button>
            )}
            <button disabled style={btnStyle("#999")}>Promote To Plan (Later)</button>
          </div>
          <div style={{ display: "flex", flexDirection: "column", gap: 8 }}>
            <a href={api.getContentTaskArtifactUrl(taskId, "report")} style={linkStyle}>Open Markdown Report</a>
            <a href={api.getContentTaskArtifactUrl(taskId, "raw")} style={linkStyle}>Open Raw Model Output</a>
            <a href={api.getContentTaskArtifactUrl(taskId, "meta")} style={linkStyle}>Open Task Metadata</a>
          </div>
        </div>
      </div>

      <div style={{ background: "#fff", borderRadius: 12, padding: 20, boxShadow: "0 1px 3px rgba(0,0,0,0.1)", marginTop: 24 }}>
        <h3 style={{ margin: "0 0 12px" }}>Resolved Source Metadata</h3>
        <pre style={{ margin: 0, background: "#f7f7f7", padding: 16, borderRadius: 8, overflow: "auto", fontSize: 13 }}>
          {JSON.stringify(detail.source_metadata, null, 2)}
        </pre>
      </div>
    </div>
  );
}

function btnStyle(bg: string): React.CSSProperties {
  return {
    padding: "10px 24px",
    background: bg,
    color: "#fff",
    border: "none",
    borderRadius: 8,
    fontSize: 14,
    fontWeight: 600,
    cursor: "pointer",
  };
}

const linkStyle: React.CSSProperties = {
  color: "#1565c0",
  textDecoration: "none",
  fontSize: 14,
};
