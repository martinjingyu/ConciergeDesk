import { useState } from "react";
import { api } from "./api";

export default function NewStaffModal({
  onClose,
  onCreated,
}: {
  onClose: () => void;
  onCreated: (name: string) => void;
}) {
  const [name, setName] = useState("");
  const [description, setDescription] = useState("");
  const [purpose, setPurpose] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  async function create() {
    if (!name.trim() || !description.trim()) {
      setError("Name and description are required.");
      return;
    }
    setBusy(true);
    setError("");
    try {
      await api.updateStaff(name.trim(), { description: description.trim(), purpose: purpose.trim() || undefined });
      onCreated(name.trim());
    } catch (e) {
      setError(String(e));
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="modal-backdrop" onClick={onClose}>
      <div className="panel modal" onClick={(e) => e.stopPropagation()}>
        <h2 style={{ margin: 0 }}>New agent</h2>
        <label>Name (lowercase, e.g. "research")</label>
        <input value={name} onChange={(e) => setName(e.target.value)} placeholder="research" />
        <label>Description</label>
        <input value={description} onChange={(e) => setDescription(e.target.value)} placeholder="Helps with research tasks" />
        <label>Purpose (optional)</label>
        <textarea rows={3} value={purpose} onChange={(e) => setPurpose(e.target.value)} placeholder="What should this agent do?" />
        {error && <p style={{ color: "#c0504d" }}>{error}</p>}
        <div className="modal-actions">
          <button className="ghost-btn" onClick={onClose}>Cancel</button>
          <button className="primary-btn" onClick={create} disabled={busy}>
            {busy ? "Creating…" : "Create"}
          </button>
        </div>
      </div>
    </div>
  );
}
