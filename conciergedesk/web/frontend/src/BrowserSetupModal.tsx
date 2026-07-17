import { useEffect, useRef, useState } from "react";
import { api } from "./api";

type ActionStatus = "idle" | "running" | "done" | "error";

export default function BrowserSetupModal({ onClose }: { onClose: () => void }) {
  const [status, setStatus] = useState<ActionStatus>("idle");
  const [kind, setKind] = useState<string | null>(null);
  const [message, setMessage] = useState("");
  const pollRef = useRef<number | null>(null);

  function stopPolling() {
    if (pollRef.current !== null) {
      window.clearInterval(pollRef.current);
      pollRef.current = null;
    }
  }

  function startPolling() {
    stopPolling();
    pollRef.current = window.setInterval(async () => {
      const r = await api.browserStatus().catch(() => null);
      if (!r) return;
      setStatus(r.status as ActionStatus);
      setKind(r.kind);
      setMessage(r.message);
      if (r.status !== "running") stopPolling();
    }, 1000);
  }

  useEffect(() => stopPolling, []);

  async function login() {
    setStatus("running");
    setKind("login");
    setMessage("");
    try {
      await api.browserLogin();
      startPolling();
    } catch (e) {
      setStatus("error");
      setMessage(String(e));
    }
  }

  async function copyProfile() {
    setStatus("running");
    setKind("setup-profile");
    setMessage("");
    try {
      await api.browserSetupProfile();
      startPolling();
    } catch (e) {
      setStatus("error");
      setMessage(String(e));
    }
  }

  const busy = status === "running";

  return (
    <div className="modal-backdrop" onClick={onClose}>
      <div className="panel modal" onClick={(e) => e.stopPropagation()}>
        <h2 style={{ margin: 0 }}>Browser login setup</h2>
        <p>
          Staff that use browser tools need a logged-in Chrome session. Pick one:
        </p>

        <div className="browser-setup-option">
          <strong>Log in fresh (recommended)</strong>
          <p>
            Opens a real Chrome window under the agent's own dedicated profile — log
            into whatever sites you want, then close that window. Never touches your
            regular Chrome or its cookies.
          </p>
          <button className="primary-btn" onClick={login} disabled={busy}>
            {busy && kind === "login" ? "Chrome window open — log in, then close it…" : "Log in via Chrome"}
          </button>
        </div>

        <div className="browser-setup-option">
          <strong>Copy my existing Chrome login</strong>
          <p>
            Copies every cookie/login from your real, everyday Chrome profile into
            the agent's profile — faster, but the agent gets access to every site
            you're currently logged into there (email, banking, everything). Only use
            this if you're comfortable with that.
          </p>
          <button className="ghost-btn" onClick={copyProfile} disabled={busy}>
            {busy && kind === "setup-profile" ? "Copying…" : "Copy my Chrome profile"}
          </button>
        </div>

        {status === "done" && <p style={{ color: "#4a7a4a" }}>Done.</p>}
        {status === "error" && <p style={{ color: "#c0504d" }}>Failed: {message}</p>}

        <div className="modal-actions">
          <button className="ghost-btn" onClick={onClose} disabled={busy}>
            Close
          </button>
        </div>
      </div>
    </div>
  );
}
