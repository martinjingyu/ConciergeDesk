import { useEffect, useState } from "react";
import { api, type RoleSummary } from "./api";
import ChatPanel from "./ChatPanel";
import AgentDetail from "./AgentDetail";
import NewRoleModal from "./NewRoleModal";

const AVATARS = ["🦊", "🐻", "🐰", "🦉", "🐿️", "🦔", "🐢", "🐨"];
function avatarFor(name: string): string {
  let h = 0;
  for (const c of name) h = (h * 31 + c.charCodeAt(0)) >>> 0;
  return AVATARS[h % AVATARS.length];
}

export default function App() {
  const [roles, setRoles] = useState<RoleSummary[]>([]);
  const [selected, setSelected] = useState<string | null>(null); // null => chief
  const [showNewRole, setShowNewRole] = useState(false);

  function refreshRoles() {
    api.listRoles().then((r) => setRoles(r.roles.filter((x) => x.name !== "chief")));
  }
  useEffect(refreshRoles, []);

  const isChief = selected === null;
  const currentDescription = roles.find((r) => r.name === selected)?.description;
  const activeRoleName = isChief ? "chief" : selected!;

  return (
    <div className="app-shell">
      <div className="panel sidebar">
        <h1>🏡 ConciergeDesk</h1>

        <button
          className={`agent-btn chief ${isChief ? "active" : ""}`}
          onClick={() => setSelected(null)}
        >
          <span className="avatar">🎩</span>
          <div>
            <div>Chief Concierge</div>
            <div style={{ fontSize: "0.75rem", color: "var(--ink-soft)" }}>plans &amp; dispatches</div>
          </div>
        </button>

        {roles.map((r) => (
          <button
            key={r.name}
            className={`agent-btn ${selected === r.name ? "active" : ""}`}
            onClick={() => setSelected(r.name)}
          >
            <span className="avatar">{avatarFor(r.name)}</span>
            <div>
              <div>{r.name}</div>
              <div style={{ fontSize: "0.75rem", color: "var(--ink-soft)" }}>
                {(r.description || "").slice(0, 40)}
              </div>
            </div>
          </button>
        ))}

        <button className="new-role-btn" onClick={() => setShowNewRole(true)}>
          + New agent
        </button>
      </div>

      <div className="main">
        {isChief ? (
          <ChatPanel
            title="Chief Concierge"
            subtitle="Plans your work and dispatches your agents"
            avatar="🎩"
            reloadKey="chief"
            loadHistory={api.chiefChatHistory}
            send={api.sendChiefChat}
          />
        ) : (
          <ChatPanel
            title={selected!}
            subtitle={currentDescription}
            avatar={avatarFor(selected!)}
            reloadKey={selected!}
            loadHistory={() => api.roleChatHistory(selected!)}
            send={(msg) => api.sendRoleChat(selected!, msg)}
          />
        )}
        <AgentDetail roleName={activeRoleName} key={activeRoleName} />
      </div>

      {showNewRole && (
        <NewRoleModal
          onClose={() => setShowNewRole(false)}
          onCreated={(name) => {
            setShowNewRole(false);
            refreshRoles();
            setSelected(name);
          }}
        />
      )}
    </div>
  );
}
