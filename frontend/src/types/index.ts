export interface Device {
  device_id: string;
  name: string;
  device_type: "emulator" | "cloud";
  status: "offline" | "online" | "busy" | "error";
  adb_host?: string;
  avd_name?: string;
  created_at?: string;
  last_seen_at?: string;
}

export interface Task {
  id: number;
  name: string;
  description: string;
  status: "pending" | "running" | "paused" | "completed" | "failed" | "stopped";
  device_id?: string;
  app_package?: string;
  app_name?: string;
  max_steps: number;
  error_message?: string;
  created_at?: string;
  started_at?: string;
  completed_at?: string;
}

export interface TaskDetail {
  task: Task;
  step_count: number;
  data_count: number;
}

export interface TaskListResponse {
  items: Task[];
  total: number;
}

export interface TaskStep {
  id: number;
  task_id: number;
  step_number: number;
  action_type: string;
  action_params: string;
  ai_reasoning?: string;
  screenshot_path?: string;
  status: string;
  created_at?: string;
}

export interface ExtractedDataResponse {
  rows: Record<string, string | null>[];
  total: number;
}

export interface WSMessage {
  type: "step" | "status" | "error";
  step?: number;
  action?: { type: string; params: Record<string, unknown>; reasoning?: string };
  extracted_data_count?: number;
  screenshot_b64?: string;
  status?: string;
  summary?: string;
  error?: string;
}
