const BASE = "http://localhost:8000/api/v1";

async function request<T>(url: string, options?: RequestInit): Promise<T> {
  const res = await fetch(`${BASE}${url}`, {
    headers: { "Content-Type": "application/json", ...options?.headers },
    ...options,
  });
  if (!res.ok) {
    const text = await res.text();
    throw new Error(`${res.status}: ${text}`);
  }
  if (res.status === 204) return undefined as T;
  return res.json();
}

import type { Task, TaskDetail, TaskListResponse, TaskStep, ExtractedDataResponse, Device } from "../types";

export const api = {
  // Tasks
  createTask: (data: { name: string; description: string; app_package?: string; app_name?: string; max_steps?: number }) =>
    request<Task>("/tasks", { method: "POST", body: JSON.stringify(data) }),

  listTasks: (status?: string, page = 1) =>
    request<TaskListResponse>(`/tasks?status=${status || ""}&page=${page}&page_size=50`),

  getTask: (id: number) => request<TaskDetail>(`/tasks/${id}`),

  startTask: (id: number) => request<{ status: string }>(`/tasks/${id}/start`, { method: "POST" }),

  stopTask: (id: number) => request<{ status: string }>(`/tasks/${id}/stop`, { method: "POST" }),

  deleteTask: (id: number) => request<void>(`/tasks/${id}`, { method: "DELETE" }),

  getSteps: (id: number) => request<TaskStep[]>(`/tasks/${id}/steps`),

  getData: (id: number) => request<ExtractedDataResponse>(`/tasks/${id}/data`),

  getExportUrl: (id: number, format: "json" | "csv") => `${BASE}/tasks/${id}/export?format=${format}`,

  // Devices
  listDevices: () => request<Device[]>("/devices"),

  registerDevice: (data: { device_id: string; name: string; device_type: string; adb_host?: string; avd_name?: string }) =>
    request<Device>("/devices", { method: "POST", body: JSON.stringify(data) }),

  removeDevice: (id: string) => request<void>(`/devices/${id}`, { method: "DELETE" }),
};
