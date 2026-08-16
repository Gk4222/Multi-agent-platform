import { useEffect, useState } from "react";
import { chat, listCompanies, health } from "./api";

type Tab = "chat" | "companies";

export default function App() {
  const [tab, setTab] = useState<Tab>("chat");
  const [status, setStatus] = useState<string>("checking…");

  useEffect(() => {
    health()
      .then((h) => setStatus(h?.status === "ok" ? "backend: ok" : "backend: degraded"))
      .catch(() => setStatus("backend: offline"));
  }, []);

  return (
    <div className="min-h-screen">
      <header className="border-b border-neutral-800 px-6 py-4 flex items-center justify-between">
        <h1 className="text-lg font-semibold tracking-tight">Placement Intelligence</h1>
        <span className="text-xs text-neutral-500">{status}</span>
      </header>

      <nav className="flex gap-1 px-6 py-3">
        {(["chat", "companies"] as Tab[]).map((t) => (
          <button
            key={t}
            onClick={() => setTab(t)}
            className={`px-3 py-1.5 rounded-md text-sm capitalize transition ${
              tab === t ? "bg-neutral-800 text-white" : "text-neutral-400 hover:text-white"
            }`}
          >
            {t}
          </button>
        ))}
      </nav>

      <main className="px-6 py-4 max-w-4xl">
        {tab === "chat" ? <ChatView /> : <CompaniesView />}
      </main>
    </div>
  );
}

function ChatView() {
  const [msg, setMsg] = useState("");
  const [log, setLog] = useState<{ role: string; text: string }[]>([]);
  const [busy, setBusy] = useState(false);

  async function send() {
    if (!msg.trim()) return;
    const q = msg;
    setLog((l) => [...l, { role: "you", text: q }]);
    setMsg("");
    setBusy(true);
    try {
      const res = await chat(q);
      setLog((l) => [...l, { role: "ai", text: res.response }]);
    } catch {
      setLog((l) => [...l, { role: "ai", text: "Request failed." }]);
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="space-y-4">
      <div className="space-y-3 min-h-[300px]">
        {log.map((m, i) => (
          <div key={i} className={m.role === "you" ? "text-right" : ""}>
            <span className="text-xs text-neutral-500 block mb-1">{m.role}</span>
            <div className="inline-block rounded-lg bg-neutral-900 border border-neutral-800 px-3 py-2 text-sm">
              {m.text}
            </div>
          </div>
        ))}
      </div>
      <div className="flex gap-2">
        <input
          value={msg}
          onChange={(e) => setMsg(e.target.value)}
          onKeyDown={(e) => e.key === "Enter" && send()}
          placeholder="e.g. compare Rubrik and Microsoft"
          className="flex-1 rounded-md bg-neutral-900 border border-neutral-800 px-3 py-2 text-sm outline-none focus:border-neutral-600"
        />
        <button
          onClick={send}
          disabled={busy}
          className="rounded-md bg-white text-black px-4 py-2 text-sm font-medium disabled:opacity-50"
        >
          {busy ? "…" : "Send"}
        </button>
      </div>
    </div>
  );
}

function CompaniesView() {
  const [rows, setRows] = useState<any[]>([]);
  const [err, setErr] = useState<string>("");

  useEffect(() => {
    listCompanies().then(setRows).catch((e) => setErr(String(e)));
  }, []);

  if (err) return <p className="text-sm text-amber-500">Could not load companies ({err}). Is the DB configured?</p>;
  if (!rows.length) return <p className="text-sm text-neutral-500">No companies yet.</p>;

  return (
    <div className="grid gap-2">
      {rows.map((c) => (
        <div key={c.id} className="rounded-lg border border-neutral-800 bg-neutral-900 px-4 py-3">
          <div className="flex justify-between">
            <span className="font-medium">{c.company_name}</span>
            <span className="text-sm text-neutral-400">{c.ctc ?? "—"} CTC</span>
          </div>
          <p className="text-xs text-neutral-500 mt-1">
            {c.role ?? "role n/a"} · {(c.required_skills || []).slice(0, 6).join(", ")}
          </p>
        </div>
      ))}
    </div>
  );
}
