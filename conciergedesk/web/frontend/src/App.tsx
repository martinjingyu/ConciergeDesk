import { useEffect, useState } from "react";
import { api, type StaffSummary } from "./api";
import VillageMap, { avatarFor } from "./VillageMap";
import DialogueBox from "./DialogueBox";
import CharacterSheet from "./CharacterSheet";
import NewStaffModal from "./NewStaffModal";

export default function App() {
  const [staff, setStaff] = useState<StaffSummary[]>([]);
  const [selected, setSelected] = useState<string | null>(null); // null => chief
  const [showNewStaff, setShowNewStaff] = useState(false);

  function refreshStaff() {
    api.listStaff().then((r) => setStaff(r.staff.filter((x) => x.name !== "chief")));
  }
  useEffect(refreshStaff, []);

  const isChief = selected === null;
  const currentDescription = staff.find((r) => r.name === selected)?.description;
  const activeStaffName = isChief ? "chief" : selected!;

  return (
    <div className="app-shell">
      <VillageMap staff={staff} selected={selected} onSelect={setSelected} onNewStaff={() => setShowNewStaff(true)} />

      <div className="stage">
        {isChief ? (
          <DialogueBox
            title="Chief Concierge"
            subtitle="plans & dispatches"
            avatar="🎩"
            reloadKey="chief"
            loadHistory={api.chiefChatHistory}
            send={api.sendChiefChat}
          />
        ) : (
          <DialogueBox
            title={selected!}
            subtitle={currentDescription}
            avatar={avatarFor(selected!)}
            reloadKey={selected!}
            loadHistory={() => api.staffChatHistory(selected!)}
            send={(msg) => api.sendStaffChat(selected!, msg)}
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
    </div>
  );
}
