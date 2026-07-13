import { useEffect, useState } from "react";
import { api, type RoleDetail } from "./api";

export default function AgentDetail({ roleName }: { roleName: string }) {
  const [detail, setDetail] = useState<RoleDetail | null>(null);

  useEffect(() => {
    setDetail(null);
    api.getRole(roleName).then(setDetail).catch(() => setDetail(null));
  }, [roleName]);

  if (!detail) {
    return (
      <div className="panel detail-col">
        <div className="empty-state">Loading…</div>
      </div>
    );
  }

  const fm = detail.frontmatter || {};

  return (
    <div className="panel detail-col">
      <div className="detail-section">
        <h3>Description</h3>
        <p>{detail.description || "—"}</p>
      </div>

      {typeof fm.persona === "string" && fm.persona && (
        <div className="detail-section">
          <h3>Persona</h3>
          <p>{fm.persona as string}</p>
        </div>
      )}
      {typeof fm.purpose === "string" && fm.purpose && (
        <div className="detail-section">
          <h3>Purpose</h3>
          <p>{fm.purpose as string}</p>
        </div>
      )}

      <div className="detail-section">
        <h3>Skills</h3>
        {detail.skills.length === 0 ? (
          <p className="empty-state" style={{ margin: 0 }}>None assigned</p>
        ) : (
          <div className="chip-row">
            {detail.skills.map((s) => (
              <span className="chip" key={s}>{s}</span>
            ))}
          </div>
        )}
      </div>

      <div className="detail-section">
        <h3>Tools</h3>
        {detail.tools === null ? (
          <p className="empty-state" style={{ margin: 0 }}>Full default toolset (no restriction)</p>
        ) : (
          <div className="chip-row">
            {detail.tools.map((t) => (
              <span className="chip" key={t}>{t}</span>
            ))}
          </div>
        )}
      </div>

      <div className="detail-section">
        <h3>Memory</h3>
        {detail.memory_entries.length === 0 ? (
          <p className="empty-state" style={{ margin: 0 }}>Nothing remembered yet</p>
        ) : (
          <ul className="memory-list">
            {detail.memory_entries.map((e, i) => (
              <li key={i}>{e}</li>
            ))}
          </ul>
        )}
      </div>

      <div className="detail-section">
        <h3>Model</h3>
        <p>{detail.model || "default"} {detail.provider ? `(${detail.provider})` : ""}</p>
      </div>
    </div>
  );
}
