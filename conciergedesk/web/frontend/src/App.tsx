import { useEffect, useState } from "react";
import { api, type RoleSummary } from "./api";
import VillageMap, { avatarFor } from "./VillageMap";
import DialogueBox from "./DialogueBox";
import CharacterSheet from "./CharacterSheet";
import NewRoleModal from "./NewRoleModal";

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
      <VillageMap roles={roles} selected={selected} onSelect={setSelected} onNewRole={() => setShowNewRole(true)} />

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
            loadHistory={() => api.roleChatHistory(selected!)}
            send={(msg) => api.sendRoleChat(selected!, msg)}
          />
        )}
        <CharacterSheet roleName={activeRoleName} isChief={isChief} key={activeRoleName} />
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
