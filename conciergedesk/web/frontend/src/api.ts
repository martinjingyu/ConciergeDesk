export interface RoleSummary {
  name: string;
  description: string;
}

export interface RoleDetail {
  name: string;
  description: string;
  frontmatter: Record<string, unknown>;
  body: string;
  skills: string[];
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
  listRoles: () => req<{ roles: RoleSummary[] }>("/api/roles"),
  getRole: (name: string) => req<RoleDetail>(`/api/roles/${encodeURIComponent(name)}`),
  updateRole: (name: string, body: Record<string, unknown>) =>
    req<{ ok: boolean; name: string }>(`/api/roles/${encodeURIComponent(name)}`, {
      method: "PUT",
      body: JSON.stringify(body),
    }),
  roleChatHistory: (name: string) =>
    req<{ role: string; messages: ChatMessage[] }>(`/api/roles/${encodeURIComponent(name)}/chat/history`),
  sendRoleChat: (name: string, message: string) =>
    req<{ role: string; final: string }>(`/api/roles/${encodeURIComponent(name)}/chat`, {
      method: "POST",
      body: JSON.stringify({ message }),
    }),
  chiefChatHistory: () => req<{ role: string; messages: ChatMessage[] }>("/api/chief/chat/history"),
  sendChiefChat: (message: string) =>
    req<{ role: string; final: string }>("/api/chief/chat", {
      method: "POST",
      body: JSON.stringify({ message }),
    }),
  kanbanBoards: () => req<Array<Record<string, unknown>>>("/api/kanban"),
  kanbanBoardDetail: (name: string) =>
    req<{ tasks: Array<Record<string, unknown>> }>(`/api/kanban/${encodeURIComponent(name)}`),
  roleFiles: (name: string) =>
    req<{ role: string; root: string; tree: FileNode[] }>(`/api/roles/${encodeURIComponent(name)}/files`),
  roleFileContent: (name: string, path: string) =>
    req<FileContent>(`/api/roles/${encodeURIComponent(name)}/files/content?path=${encodeURIComponent(path)}`),
};
