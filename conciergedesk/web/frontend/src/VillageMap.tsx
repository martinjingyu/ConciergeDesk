import type { StaffSummary } from "./api";
import { hasProactiveBadge } from "./App";

const AVATARS = ["🦊", "🐻", "🐰", "🦉", "🐿️", "🦔", "🐢", "🐨"];
export function avatarFor(name: string): string {
  let h = 0;
  for (const c of name) h = (h * 31 + c.charCodeAt(0)) >>> 0;
  return AVATARS[h % AVATARS.length];
}

interface Props {
  staff: StaffSummary[];
  chiefLastProactiveAt: string | null;
  chiefRunning: boolean;
  selected: string | null; // null => chief
  onSelect: (name: string | null) => void;
  onNewStaff: () => void;
  onBrowserSetup: () => void;
}

export default function VillageMap({ staff, chiefLastProactiveAt, chiefRunning, selected, onSelect, onNewStaff, onBrowserSetup }: Props) {
  return (
    <div className="village-map">
      <span className="village-title">🏡 ConciergeDesk</span>

      <button className={`tile-btn chief ${selected === null ? "active" : ""}`} onClick={() => onSelect(null)}>
        <span className="tile-icon">🏛️</span>
        <span className="tile-label">Town Hall</span>
        {chiefRunning && <span className="tile-running" title="Currently running" />}
        {hasProactiveBadge("chief", chiefLastProactiveAt) && <span className="tile-badge" />}
      </button>

      {staff.map((r) => (
        <button
          key={r.name}
          className={`tile-btn ${selected === r.name ? "active" : ""}`}
          onClick={() => onSelect(r.name)}
          title={r.description}
        >
          <span className="tile-icon">{avatarFor(r.name)}</span>
          <span className="tile-label">{r.name}</span>
          {r.running && <span className="tile-running" title="Currently running" />}
          {hasProactiveBadge(r.name, r.last_proactive_at) && <span className="tile-badge" />}
        </button>
      ))}

      <button className="tile-btn new-tile" onClick={onNewStaff}>
        <span className="tile-icon">➕</span>
        <span className="tile-label">Recruit</span>
      </button>

      <button className="tile-btn new-tile" onClick={onBrowserSetup} title="Set up browser login for staff that browse the web">
        <span className="tile-icon">🌐</span>
        <span className="tile-label">Browser Login</span>
      </button>
    </div>
  );
}
