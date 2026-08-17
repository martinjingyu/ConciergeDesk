import { useEffect, useState } from "react";
import { api, type StaffDetail } from "./api";
import FileBrowser from "./FileBrowser";
import QuestBoard from "./QuestBoard";
import ScheduleBoard from "./ScheduleBoard";
import { avatarFor } from "./VillageMap";

type Tab = "stats" | "abilities" | "journal" | "quests" | "schedules";

export default function CharacterSheet({ staffName, isChief }: { staffName: string; isChief: boolean }) {
  const [detail, setDetail] = useState<StaffDetail | null>(null);
  const [tab, setTab] = useState<Tab>("stats");

  useEffect(() => {
    setDetail(null);
    setTab("stats");
    api.getStaff(staffName).then(setDetail).catch(() => setDetail(null));
  }, [staffName]);

  async function handleDeleteMemory(index: number) {
    if (!detail) return;
    try {
      await api.deleteStaffMemory(staffName, index);
      setDetail((prev) =>
        prev ? { ...prev, memory_entries: prev.memory_entries.filter((_, i) => i !== index) } : prev
      );
    } catch {
      // ignore -- entry stays, user can retry
    }
  }

  if (!detail) {
    return (
      <div className="panel sheet-col">
        <div className="empty-state">Loading character sheet…</div>
      </div>
    );
  }

  const fm = detail.frontmatter || {};
  const tabs: Tab[] = isChief
    ? ["stats", "abilities", "journal", "quests", "schedules"]
    : ["stats", "abilities", "journal", "schedules"];

  return (
    <div className="panel sheet-col">
      <div className="sheet-header">
        <span className="dialogue-portrait">{isChief ? "🎩" : avatarFor(staffName)}</span>
        <div>
          <h2>{isChief ? "Chief Concierge" : staffName}</h2>
          <p>{detail.description || "—"}</p>
        </div>
      </div>

      <div className="detail-tabs">
        {tabs.map((t) => (
          <button key={t} className={`tab-btn ${tab === t ? "active" : ""}`} onClick={() => setTab(t)}>
            {t === "stats" && "Stats"}
            {t === "abilities" && "Abilities"}
            {t === "journal" && `Journal${detail.memory_entries.length ? ` (${detail.memory_entries.length})` : ""}`}
            {t === "quests" && "Quests"}
            {t === "schedules" && "Schedules"}
          </button>
        ))}
      </div>

      <div className="detail-tab-body">
        {tab === "stats" && (
          <>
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

        {tab === "abilities" && (
          <>
            <div className="detail-section">
              <h3>Assigned skills</h3>
              {detail.skills.length === 0 ? (
                <p className="empty-state" style={{ margin: 0 }}>None assigned from the shared library</p>
              ) : (
                <div className="chip-row">
                  {detail.skills.map((s) => <span className="chip" key={s}>{s}</span>)}
                </div>
              )}
            </div>
            <div className="detail-section">
              <h3>Private skills</h3>
              {detail.private_skills.length === 0 ? (
                <p className="empty-state" style={{ margin: 0 }}>None learned yet</p>
              ) : (
                <ul className="memory-list" style={{ margin: 0 }}>
                  {detail.private_skills.map((s) => (
                    <li key={s.name}><strong>{s.name}</strong>{s.description ? ` — ${s.description}` : ""}</li>
                  ))}
                </ul>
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

        {tab === "journal" && (
          <>
            <h3>Diary entries</h3>
            {detail.memory_entries.length === 0 ? (
              <p className="empty-state" style={{ margin: "0 0 10px" }}>Nothing remembered yet</p>
            ) : (
              <ul className="memory-list memory-list-deletable" style={{ marginBottom: 10 }}>
                {detail.memory_entries.map((e, i) => (
                  <li key={i}>
                    <span>{e}</span>
                    <button className="memory-delete-btn" title="Forget this" onClick={() => handleDeleteMemory(i)}>×</button>
                  </li>
                ))}
              </ul>
            )}
            <hr className="journal-divider" />
            <h3>Pages &amp; notes</h3>
            <div style={{ height: 320, marginTop: 8 }}>
              <FileBrowser staffName={staffName} />
            </div>
          </>
        )}

        {tab === "quests" && <QuestBoard />}
        {tab === "schedules" && <ScheduleBoard staffName={staffName} isChief={isChief} />}
      </div>
    </div>
  );
}
