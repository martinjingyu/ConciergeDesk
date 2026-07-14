import { useEffect, useState } from "react";
import { api, type StaffDetail } from "./api";
import FileBrowser from "./FileBrowser";

type Tab = "overview" | "capabilities" | "memory" | "files";

export default function AgentDetail({ staffName }: { staffName: string }) {
  const [detail, setDetail] = useState<StaffDetail | null>(null);
  const [tab, setTab] = useState<Tab>("overview");

  useEffect(() => {
    setDetail(null);
    setTab("overview");
    api.getStaff(staffName).then(setDetail).catch(() => setDetail(null));
  }, [staffName]);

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
      <div className="detail-tabs">
        {(["overview", "capabilities", "memory", "files"] as Tab[]).map((t) => (
          <button key={t} className={`tab-btn ${tab === t ? "active" : ""}`} onClick={() => setTab(t)}>
            {t === "overview" && "Overview"}
            {t === "capabilities" && "Skills & Tools"}
            {t === "memory" && `Memory${detail.memory_entries.length ? ` (${detail.memory_entries.length})` : ""}`}
            {t === "files" && "Files"}
          </button>
        ))}
      </div>

      <div className="detail-tab-body">
        {tab === "overview" && (
          <>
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
            {typeof fm.output_contract === "string" && fm.output_contract && (
              <div className="detail-section">
                <h3>Output contract</h3>
                <p>{fm.output_contract as string}</p>
              </div>
            )}
            <div className="detail-section">
              <h3>Model</h3>
              <p>{detail.model || "default"} {detail.provider ? `(${detail.provider})` : ""}</p>
            </div>
          </>
        )}

        {tab === "capabilities" && (
          <>
            <div className="detail-section">
              <h3>Skills</h3>
              {detail.skills.length === 0 ? (
                <p className="empty-state" style={{ margin: 0 }}>None assigned</p>
              ) : (
                <div className="chip-row">
                  {detail.skills.map((s) => <span className="chip" key={s}>{s}</span>)}
                </div>
              )}
            </div>
            <div className="detail-section">
              <h3>Tools</h3>
              {detail.tools === null ? (
                <p className="empty-state" style={{ margin: 0 }}>Full default toolset (no restriction)</p>
              ) : (
                <div className="chip-row">
                  {detail.tools.map((t) => <span className="chip" key={t}>{t}</span>)}
                </div>
              )}
            </div>
          </>
        )}

        {tab === "memory" && (
          detail.memory_entries.length === 0 ? (
            <div className="empty-state">Nothing remembered yet</div>
          ) : (
            <ul className="memory-list">
              {detail.memory_entries.map((e, i) => <li key={i}>{e}</li>)}
            </ul>
          )
        )}

        {tab === "files" && <FileBrowser staffName={staffName} />}
      </div>
    </div>
  );
}
