export interface StaffSummary {
  name: string;
  description: string;
  last_proactive_at: string | null;
  running: boolean;
}

export interface RunningTurn {
  running: boolean;
  status: string;
  messages: ChatMessage[];
}

export interface SendResult {
  staff: string;
  // true: a turn was already running for this staff, so the message was queued for
  // it to pick up mid-loop instead of starting a separate turn -- `final` is null,
  // the eventual result will show up once that already-running turn finishes (poll
  // `running`/loadRunning, same as any other in-progress turn).
  // false: no turn was running, so this ran as a normal new turn -- `final` is its result.
  injected: boolean;
  final: string | null;
}

export interface Schedule {
  id: string;
  staff: string;
  prompt: string;
  title: string;
  run_at: string;
  rrule: string | null;
  active: boolean;
  created_at: string;
  last_fired_at: string | null;
}

export interface PrivateSkill {
  name: string;
  description: string;
}

export interface StaffDetail {
  name: string;
  description: string;
  frontmatter: Record<string, unknown>;
  body: string;
  skills: string[];
  private_skills: PrivateSkill[];
  tools: string[] | null;
  model: string | null;
  provider: string | null;
  max_iterations: number;
  memory_entries: string[];
}

export interface ChatMessage {
  role: string;
  content: string | null;
  [key: string]: unknown;
}

export type FileKind = "markdown" | "html" | "text" | "binary";

export interface FileNode {
  name: string;
  path: string;
  type: "file" | "dir";
  kind?: FileKind;
  size?: number;
  modified?: string;
  children?: FileNode[];
}

export interface FileContent {
  path: string;
  kind: FileKind;
  size: number;
  content: string | null;
  truncated: boolean;
}

async function req<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(path, {
    ...init,
    headers: { "Content-Type": "application/json", ...(init?.headers || {}) },
  });
  if (!res.ok) {
    const text = await res.text().catch(() => res.statusText);
    throw new Error(`${res.status}: ${text}`);
  }
  return res.json();
}

export const api = {
  listStaff: () => req<{ staff: StaffSummary[] }>("/api/staff"),
  getStaff: (name: string) => req<StaffDetail>(`/api/staff/${encodeURIComponent(name)}`),
  updateStaff: (name: string, body: Record<string, unknown>) =>
    req<{ ok: boolean; name: string }>(`/api/staff/${encodeURIComponent(name)}`, {
      method: "PUT",
      body: JSON.stringify(body),
    }),
  deleteStaffMemory: (name: string, index: number) =>
    req<{ ok: boolean }>(`/api/staff/${encodeURIComponent(name)}/memory/${index}`, { method: "DELETE" }),
  staffChatHistory: (name: string) =>
    req<{ staff: string; messages: ChatMessage[] }>(`/api/staff/${encodeURIComponent(name)}/chat/history`),
  sendStaffChat: (name: string, message: string, liveId?: string) =>
    req<SendResult>(`/api/staff/${encodeURIComponent(name)}/chat`, {
      method: "POST",
      body: JSON.stringify({ message, live_id: liveId }),
    }),
  staffChatLive: (name: string, liveId: string) =>
    req<{ status: string; messages: ChatMessage[] }>(
      `/api/staff/${encodeURIComponent(name)}/chat/live/${encodeURIComponent(liveId)}`
    ),
  staffChatRunning: (name: string) =>
    req<RunningTurn>(`/api/staff/${encodeURIComponent(name)}/chat/running`),
  staffChatCancel: (name: string) =>
    req<{ ok: boolean }>(`/api/staff/${encodeURIComponent(name)}/chat/cancel`, { method: "POST" }),
  chiefChatHistory: () => req<{ staff: string; messages: ChatMessage[] }>("/api/chief/chat/history"),
  sendChiefChat: (message: string, liveId?: string) =>
    req<SendResult>("/api/chief/chat", {
      method: "POST",
      body: JSON.stringify({ message, live_id: liveId }),
    }),
  chiefChatLive: (liveId: string) =>
    req<{ status: string; messages: ChatMessage[] }>(`/api/chief/chat/live/${encodeURIComponent(liveId)}`),
  chiefChatRunning: () => req<RunningTurn>("/api/chief/chat/running"),
  chiefChatCancel: () => req<{ ok: boolean }>("/api/chief/chat/cancel", { method: "POST" }),
  kanbanBoards: () => req<Array<Record<string, unknown>>>("/api/kanban"),
  kanbanBoardDetail: (name: string) =>
    req<{ tasks: Array<Record<string, unknown>> }>(`/api/kanban/${encodeURIComponent(name)}`),
  clearDoneKanbanTasks: (boardName: string) =>
    req<{ ok: boolean; removed: number }>(`/api/kanban/${encodeURIComponent(boardName)}/clear-done`, {
      method: "POST",
    }),
  staffFiles: (name: string) =>
    req<{ staff: string; root: string; tree: FileNode[] }>(`/api/staff/${encodeURIComponent(name)}/files`),
  staffFileContent: (name: string, path: string) =>
    req<FileContent>(`/api/staff/${encodeURIComponent(name)}/files/content?path=${encodeURIComponent(path)}`),
  openStaffFiles: (name: string, path: string = "") =>
    req<{ ok: boolean; path: string }>(
      `/api/staff/${encodeURIComponent(name)}/files/open?path=${encodeURIComponent(path)}`,
      { method: "POST" }
    ),
  browserStatus: () => req<{ kind: string | null; status: string; message: string }>("/api/browser/status"),
  browserLogin: () => req<{ ok: boolean; status: string }>("/api/browser/login", { method: "POST" }),
  browserSetupProfile: (profileName?: string) =>
    req<{ ok: boolean; status: string }>("/api/browser/setup-profile", {
      method: "POST",
      body: JSON.stringify(profileName ? { profile_name: profileName } : {}),
    }),
  listSchedules: () => req<{ schedules: Schedule[] }>("/api/schedules"),
  cancelSchedule: (staffName: string, scheduleId: string) =>
    req<{ ok: boolean }>(
      `/api/schedules/${encodeURIComponent(staffName)}/${encodeURIComponent(scheduleId)}/cancel`,
      { method: "POST" }
    ),
  deleteSchedule: (staffName: string, scheduleId: string) =>
    req<{ ok: boolean }>(
      `/api/schedules/${encodeURIComponent(staffName)}/${encodeURIComponent(scheduleId)}`,
      { method: "DELETE" }
    ),
};
