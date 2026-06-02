import { useState, useEffect } from "react";
import { useParams, Link } from "react-router-dom";
import { api } from "../services/api";
import { useWebSocket } from "../hooks/useWebSocket";
import type { Task, TaskStep, ExtractedDataResponse } from "../types";

export default function TaskDetail() {
  const { id } = useParams<{ id: string }>();
  const taskId = parseInt(id || "0");

  const [task, setTask] = useState<Task | null>(null);
  const [steps, setSteps] = useState<TaskStep[]>([]);
  const [data, setData] = useState<ExtractedDataResponse | null>(null);
  const [loading, setLoading] = useState(true);

  const { messages, connected, send, clearMessages } = useWebSocket(taskId);

  // Load task info
  useEffect(() => {
    if (!taskId) return;
    api.getTask(taskId).then((d) => {
      setTask(d.task);
      setLoading(false);
    });
    api.getSteps(taskId).then(setSteps);
    api.getData(taskId).then(setData);
  }, [taskId]);

  // Handle incoming WS messages
  const [liveScreenshot, setLiveScreenshot] = useState<string | null>(null);
  const [liveStatus, setLiveStatus] = useState<string | null>(null);

  useEffect(() => {
    const lastMsg = messages[messages.length - 1];
    if (!lastMsg) return;

    if (lastMsg.type === "step" && lastMsg.screenshot_b64) {
      setLiveScreenshot(lastMsg.screenshot_b64);
    }
    if (lastMsg.type === "status") {
      setLiveStatus(lastMsg.status || null);
      // Refresh task and steps
      api.getTask(taskId).then((d) => setTask(d.task));
      api.getSteps(taskId).then(setSteps);
      api.getData(taskId).then(setData);
    }
  }, [messages, taskId]);

  const handleStart = () => {
    clearMessages();
    setLiveScreenshot(null);
    setLiveStatus(null);
    send("start");
    setTask((prev) => prev ? { ...prev, status: "running" } : null);
  };

  const handleStop = () => send("stop");

  if (loading) return <p>Loading...</p>;
  if (!task) return <p>Task not found.</p>;

  const isRunning = task.status === "running";

  return (
    <div>
      <div style={{ display: "flex", alignItems: "center", gap: 16, marginBottom: 24 }}>
        <Link to="/" style={{ color: "#666", textDecoration: "none" }}>&larr; Back</Link>
        <h2 style={{ margin: 0, flex: 1 }}>{task.name}</h2>
        <span style={{
          padding: "4px 12px", borderRadius: 12, fontSize: 13, fontWeight: 600,
          background: isRunning ? "#e8f5e9" : task.status === "completed" ? "#e3f2fd" : task.status === "failed" ? "#ffebee" : "#f5f5f5",
          color: isRunning ? "#2e7d32" : task.status === "completed" ? "#1565c0" : task.status === "failed" ? "#c62828" : "#666",
        }}>
          {task.status}
          {connected && isRunning && " (live)"}
        </span>
      </div>

      <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 24, marginBottom: 24 }}>
        {/* Screenshot */}
        <div style={{ background: "#fff", borderRadius: 12, padding: 20, boxShadow: "0 1px 3px rgba(0,0,0,0.1)" }}>
          <h3 style={{ margin: "0 0 12px" }}>Live Screen</h3>
          <div style={{ background: "#000", borderRadius: 8, minHeight: 400, display: "flex", alignItems: "center", justifyContent: "center", overflow: "hidden" }}>
            {liveScreenshot ? (
              <img src={`data:image/jpeg;base64,${liveScreenshot}`} style={{ maxWidth: "100%", maxHeight: 500 }} alt="Screenshot" />
            ) : (
              <span style={{ color: "#666" }}>{isRunning ? "Waiting for first frame..." : "Task not running"}</span>
            )}
          </div>
        </div>

        {/* Controls & Info */}
        <div style={{ background: "#fff", borderRadius: 12, padding: 20, boxShadow: "0 1px 3px rgba(0,0,0,0.1)" }}>
          <h3 style={{ margin: "0 0 12px" }}>Controls</h3>
          <div style={{ display: "flex", gap: 8, marginBottom: 16 }}>
            {!isRunning && task.status !== "completed" && (
              <button onClick={handleStart} style={btnStyle("#4caf50")}>Start Task</button>
            )}
            {isRunning && (
              <button onClick={handleStop} style={btnStyle("#f44336")}>Stop Task</button>
            )}
          </div>

          <div style={{ marginBottom: 8 }}>
            <strong>Description:</strong> <span style={{ color: "#555" }}>{task.description}</span>
          </div>
          {task.app_name && <div style={{ marginBottom: 8 }}><strong>App:</strong> {task.app_name} ({task.app_package})</div>}
          <div style={{ marginBottom: 8 }}><strong>Max Steps:</strong> {task.max_steps}</div>
          <div style={{ marginBottom: 8 }}><strong>Steps Taken:</strong> {steps.length}</div>
          <div style={{ marginBottom: 8 }}><strong>Data Extracted:</strong> {data?.total || 0} values</div>
          {task.error_message && (
            <div style={{ padding: 8, background: "#ffebee", borderRadius: 6, color: "#c62828", marginTop: 8 }}>
              <strong>Error:</strong> {task.error_message}
            </div>
          )}
          {liveStatus && (
            <div style={{ padding: 8, background: "#e8f5e9", borderRadius: 6, color: "#2e7d32", marginTop: 8 }}>
              Status: {liveStatus}
            </div>
          )}
        </div>
      </div>

      {/* Steps log */}
      <div style={{ background: "#fff", borderRadius: 12, padding: 20, boxShadow: "0 1px 3px rgba(0,0,0,0.1)", marginBottom: 24 }}>
        <h3 style={{ margin: "0 0 12px" }}>Step History ({steps.length})</h3>
        <div style={{ maxHeight: 400, overflow: "auto" }}>
          {steps.map((s) => (
            <div key={s.id} style={{ padding: "8px 0", borderBottom: "1px solid #f0f0f0", fontSize: 13 }}>
              <span style={{ fontWeight: 600, marginRight: 8 }}>#{s.step_number}</span>
              <span style={{
                padding: "2px 6px", borderRadius: 4, fontSize: 11, marginRight: 8,
                background: s.action_type === "extract" ? "#e3f2fd" : s.action_type === "done" ? "#e8f5e9" : "#f5f5f5",
                color: s.action_type === "extract" ? "#1565c0" : s.action_type === "done" ? "#2e7d32" : "#333",
              }}>
                {s.action_type}
              </span>
              {s.ai_reasoning && <span style={{ color: "#666" }}>{s.ai_reasoning}</span>}
            </div>
          ))}
        </div>
      </div>

      {/* Extracted Data */}
      {data && data.rows.length > 0 && (
        <div style={{ background: "#fff", borderRadius: 12, padding: 20, boxShadow: "0 1px 3px rgba(0,0,0,0.1)" }}>
          <div style={{ display: "flex", alignItems: "center", gap: 16, marginBottom: 12 }}>
            <h3 style={{ margin: 0, flex: 1 }}>Extracted Data ({data.rows.length} rows)</h3>
            <a href={api.getExportUrl(taskId, "json")} download style={{ color: "#1565c0", fontSize: 13 }}>Export JSON</a>
            <a href={api.getExportUrl(taskId, "csv")} download style={{ color: "#1565c0", fontSize: 13 }}>Export CSV</a>
          </div>
          <div style={{ overflow: "auto", maxHeight: 400 }}>
            <table style={{ width: "100%", borderCollapse: "collapse", fontSize: 13 }}>
              <thead>
                <tr style={{ borderBottom: "2px solid #eee", textAlign: "left" }}>
                  {Object.keys(data.rows[0] || {}).map((k) => (
                    <th key={k} style={{ padding: "6px 10px", whiteSpace: "nowrap" }}>{k}</th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {data.rows.map((row, i) => (
                  <tr key={i} style={{ borderBottom: "1px solid #f0f0f0" }}>
                    {Object.values(row).map((v, j) => (
                      <td key={j} style={{ padding: "6px 10px" }}>{v ?? "-"}</td>
                    ))}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}
    </div>
  );
}

function btnStyle(bg: string): React.CSSProperties {
  return {
    padding: "10px 24px", background: bg, color: "#fff", border: "none", borderRadius: 8,
    fontSize: 14, fontWeight: 600, cursor: "pointer",
  };
}
