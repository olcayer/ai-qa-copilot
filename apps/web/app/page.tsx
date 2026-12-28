"use client";

import { useEffect, useState } from "react";

type Requirement = { id: string; title: string; description: string; area: string };
type Case = {
  id: string; title: string; area: string; revision: number;
  steps: string[]; expected: string; score: number;
};

async function api(path: string, body?: object) {
  const response = await fetch("/api/v1/" + path, body ? {
    method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body)
  } : {});
  if (!response.ok) throw new Error("Request failed");
  return response.json();
}

export default function Dashboard() {
  const [requirements, setRequirements] = useState<Requirement[]>([]);
  const [id, setId] = useState("");
  const [query, setQuery] = useState("");
  const [results, setResults] = useState<Case[] | null>(null);
  const [selected, select] = useState(0);
  const [busy, setBusy] = useState(true);
  const [error, setError] = useState(false);
  const current = requirements.find(r => r.id === id);
  const detail = results?.[selected];

  async function search(requirement_id: string, query: string) {
    setBusy(true);
    setError(false);
    setResults(null);
    try {
      const data = await api("recommendations", { requirement_id, query });
      select(0);
      setResults(data.matches);
    } catch { setError(true); }
    finally { setBusy(false); }
  }

  useEffect(() => {
    let active = true;
    api("requirements").then(({ items }) => {
      if (!active) return;
      setRequirements(items);
      setId(items[0].id);
      search(items[0].id, "");
    }).catch(() => { if (active) { setBusy(false); setError(true); } });
    return () => { active = false; };
  }, []);

  return <>
    <header className="bg-slate-950 text-white">
      <div className="wrap flex items-center gap-3 py-5">
        <span className="grid size-9 place-items-center rounded-xl bg-teal-300 text-slate-950">
          <svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.3" aria-hidden="true"><path d="M4 12l5 5L20 6M4 5h6M14 19h6"/></svg>
        </span>
        <strong className="text-lg tracking-tight">AI QA Copilot</strong>
        <span className="ml-auto text-xs text-slate-300">Local · Synthetic data</span>
      </div>
    </header>
    <main className="wrap py-10">
      <h1 className="text-3xl font-bold tracking-tight">Test case explorer</h1>
      <p className="mt-2 mb-6 text-slate-600">Find existing tests for a requirement and review their expected behavior.</p>
      <form className="panel mb-6 p-6" onSubmit={event => { event.preventDefault(); search(id, query); }}>
        <fieldset disabled={busy || !id} className="grid items-end gap-4 md:grid-cols-[1.3fr_1fr_auto]">
          <label>Requirement
            <select value={id} onChange={e => { setId(e.target.value); setQuery(""); setResults(null); }}>
              {requirements.map(r => <option key={r.id} value={r.id}>{r.id} · {r.title}</option>)}
            </select>
          </label>
          <label>Keywords <span className="font-normal text-slate-500">(optional)</span>
            <input type="search" placeholder="Filter by words in a case" maxLength={80} value={query}
              onChange={e => { setQuery(e.target.value); setResults(null); }}/>
          </label>
          <button className="h-11 rounded-lg bg-teal-700 px-6 font-semibold text-white hover:bg-teal-800">Search cases</button>
        </fieldset>
        {current && <p className="mt-4 text-sm text-slate-600"><strong>{current.area}</strong> · {current.description}</p>}
      </form>
      <div role="status">
        {busy ? "Searching…" : error ? <p>Catalog unavailable. Check the API and database, then <button className="underline" onClick={() => location.reload()}>reload</button>.</p>
          : !results ? "Select Search cases to update the results." : !results.length ? "No matching test cases. Try another requirement or remove keywords." : null}
      </div>
      {detail && results && <div className="grid items-start gap-5 md:grid-cols-[2fr_3fr]">
        <section className="panel overflow-hidden">
          <h2 className="flex items-center justify-between px-5 py-4 font-bold">Top matches ({results.length})<span className="text-xs font-normal text-slate-500">Keyword score</span></h2>
          {results.map((item, i) => <button key={item.id} aria-pressed={i === selected} onClick={() => select(i)}
            className="flex w-full items-center justify-between gap-3 border-t border-slate-200 px-5 py-4 text-left hover:bg-slate-50 aria-pressed:bg-teal-50 aria-pressed:shadow-[inset_3px_0_0_#0f766e]">
            <span><small>{item.id}</small><span className="block font-semibold">{item.title}</span></span>
            <span className="rounded-md border border-slate-200 bg-white px-2 py-1 text-xs">{item.score}</span>
          </button>)}
        </section>
        <article className="panel p-7">
          <small>{detail.id} · {detail.area} · Rev {detail.revision}</small>
          <h2 className="mt-2 text-2xl font-bold tracking-tight">{detail.title}</h2>
          <h3 className="mt-7 mb-4 font-bold">Test steps</h3>
          <ol className="space-y-4">{detail.steps.map((step, i) => <li key={i} className="flex items-center gap-3">
            <span className="grid size-7 shrink-0 place-items-center rounded-full bg-slate-100 text-sm">{i+1}</span>{step}</li>)}</ol>
          <div className="mt-7 rounded-xl bg-teal-50 p-5 text-teal-950"><h3 className="mb-1 font-bold">Expected result</h3>{detail.expected}</div>
        </article>
      </div>}
    </main>
  </>;
}
