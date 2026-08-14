import { useEffect, useState } from "react";
import { api, type StaffSummary } from "./api";
import VillageMap, { avatarFor } from "./VillageMap";
import DialogueBox from "./DialogueBox";
import CharacterSheet from "./CharacterSheet";
import NewStaffModal from "./NewStaffModal";
import BrowserSetupModal from "./BrowserSetupModal";

// Matches Python's datetime.now().isoformat(timespec="seconds") -- server and browser
// run on the same machine for this desktop app, so plain lexical string comparison
// against last_proactive_at works without any timezone conversion.
function nowLocalIso(): string {
  const d = new Date();
  const pad = (n: number) => String(n).padStart(2, "0");
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}T${pad(d.getHours())}:${pad(d.getMinutes())}:${pad(d.getSeconds())}`;
}

function lastSeenKey(name: string): string {
  return `conciergedesk_last_seen_${name}`;
}

function markSeen(name: string): void {
  try {
    localStorage.setItem(lastSeenKey(name), nowLocalIso());
  } catch {
    // localStorage unavailable -- badge just won't clear, not fatal
  }
}

export function hasProactiveBadge(name: string, lastProactiveAt: string | null): boolean {
  if (!lastProactiveAt) return false;
  let seen: string | null = null;
  try {
    seen = localStorage.getItem(lastSeenKey(name));
  } catch {
    seen = null;
  }
  return !seen || lastProactiveAt > seen;
}

const ROSTER_POLL_MS = 4000;

export default function App() {
  const [allStaff, setAllStaff] = useState<StaffSummary[]>([]);
  const [selected, setSelected] = useState<string | null>(null); // null => chief
  const [showNewStaff, setShowNewStaff] = useState(false);
  const [showBrowserSetup, setShowBrowserSetup] = useState(false);

  function refreshStaff() {
    api.listStaff().then((r) => setAllStaff(r.staff));
  }
  useEffect(() => {
    refreshStaff();
    const id = setInterval(refreshStaff, ROSTER_POLL_MS);
    return () => clearInterval(id);
  }, []);

  const staff = allStaff.filter((x) => x.name !== "chief");
  const chiefSummary = allStaff.find((x) => x.name === "chief");

  const isChief = selected === null;
  const currentDescription = staff.find((r) => r.name === selected)?.description;
  const activeStaffName = isChief ? "chief" : selected!;

  // Mark whichever staff's dialogue box is currently open as "seen" -- clears its
  // village-map badge the moment the user looks at it.
  useEffect(() => {
    markSeen(activeStaffName);
  }, [activeStaffName]);

  return (
    <div className="app-shell">
      <VillageMap
        staff={staff}
        chiefLastProactiveAt={chiefSummary?.last_proactive_at ?? null}
        chiefRunning={chiefSummary?.running ?? false}
        selected={selected}
        onSelect={setSelected}
        onNewStaff={() => setShowNewStaff(true)}
        onBrowserSetup={() => setShowBrowserSetup(true)}
      />

      <div className="stage">
        {isChief ? (
          <DialogueBox
            title="Chief Concierge"
            subtitle="plans & dispatches"
            avatar="🎩"
            reloadKey="chief"
            loadHistory={api.chiefChatHistory}
            send={(msg, liveId) => api.sendChiefChat(msg, liveId)}
            loadLive={api.chiefChatLive}
            running={chiefSummary?.running ?? false}
            loadRunning={api.chiefChatRunning}
            onCancel={api.chiefChatCancel}
          />
        ) : (
          <DialogueBox
            title={selected!}
            subtitle={currentDescription}
            avatar={avatarFor(selected!)}
            reloadKey={selected!}
            loadHistory={() => api.staffChatHistory(selected!)}
            send={(msg, liveId) => api.sendStaffChat(selected!, msg, liveId)}
            loadLive={(liveId) => api.staffChatLive(selected!, liveId)}
            running={staff.find((r) => r.name === selected)?.running ?? false}
            loadRunning={() => api.staffChatRunning(selected!)}
            onCancel={() => api.staffChatCancel(selected!)}
          />
        )}
        <CharacterSheet staffName={activeStaffName} isChief={isChief} key={activeStaffName} />
      </div>

      {showNewStaff && (
        <NewStaffModal
          onClose={() => setShowNewStaff(false)}
          onCreated={(name) => {
            setShowNewStaff(false);
            refreshStaff();
            setSelected(name);
          }}
        />
      )}

      {showBrowserSetup && <BrowserSetupModal onClose={() => setShowBrowserSetup(false)} />}
    </div>
  );
}
