const BASE = "/api";

export async function chat(message: string) {
  const r = await fetch(`${BASE}/chat`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ message }),
  });
  return (await r.json()).data;
}

export async function listCompanies(limit = 25) {
  const r = await fetch(`${BASE}/companies?limit=${limit}`);
  if (!r.ok) throw new Error(`API ${r.status}`);
  return (await r.json()).data as any[];
}

export async function health() {
  return (await fetch(`${BASE}/health`)).json();
}
