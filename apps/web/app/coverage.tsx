"use client";

import { useEffect, useState } from "react";

type Draft = {
  number?: number; regression_pair?: boolean; classification: string; reasons: string[]; duplicates: string[];
  evidence: { id: string; expected: string; steps: string[] }[];
  id: string; kind: string; scenario: string; steps: string[]; expected: string;
  risk: string; recommendation: string; sources: string[];
};
type Evidence = { id: string; title: string; expected: string; steps: string[] };
type Report = { status: string; method: string; existing: Evidence[]; drafts: Draft[] };

const labels: Record<string, string> = {
  evidence_supported: "Evidence-supported draft",
  potential_duplicate: "Potential duplicate",
  requires_clarification: "Requires clarification",
  unsupported_or_contradictory: "Unsupported or contradictory suggestion"
};

const messages: Record<string, string> = {
  no_gaps: "No additional scenarios proposed. This does not establish complete coverage.",
  insufficient_context: "Insufficient evidence to suggest new tests.",
  disabled: "AI drafts are disabled. Enable QA_ENABLE_CHAT on the API to generate suggestions.",
  provider_unavailable: "EURI could not generate drafts. Review the retrieved cases or retry.",
  invalid_response: "The proposed tests failed validation. No drafts were saved."
};

async function post(path: string, body: object) {
  const response = await fetch("/api/v1/" + path, {
    method: "POST", headers: { "Content-Type": "application/json", "X-QA-Review": "1" },
    body: JSON.stringify(body)
  });
  if (!response.ok) throw new Error();
  return response.json();
}

function TestDetails({ draft }: { draft: Draft }) {
  return <>
    <p className="text-xs font-semibold uppercase text-teal-800">{draft.kind} · {draft.risk} risk</p>
    {draft.regression_pair && <p className="mt-2 font-semibold">Paired regression check ? Reuses existing coverage</p>}
    <h4 className="mt-2 font-bold">{draft.scenario}</h4>
    <ol className="my-3 list-decimal pl-5">{draft.steps.map((step, i) => <li key={i}>{step}</li>)}</ol>
    <p><strong>Proposed result</strong> · {draft.expected}</p>
    <p className="my-3">{draft.recommendation}</p>
    <small>Related cases · {draft.sources.join(", ")}</small>
  </>;
}

export default function Coverage({ id, title }: { id: string; title: string }) {
  const [report, setReport] = useState<Report>();
  const [approved, setApproved] = useState<Draft[]>([]);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const path = "requirements/" + id + "/coverage";

  useEffect(() => {
    const controller = new AbortController();
    fetch("/api/v1/" + path, { signal: controller.signal, cache: "no-store" })
      .then(r => { if (!r.ok) throw new Error(); return r.json(); })
      .then(data => setApproved(data.approved))
      .catch(() => { if (!controller.signal.aborted) setError("Could not load approved cases."); });
    return () => controller.abort();
  }, [path]);

  async function run(draft?: Draft) {
    setBusy(true);
    setError("");
    try {
      if (!draft) {
        const result: Report = await post(path, {});
        setReport({ ...result, drafts: result.drafts.map((d, i) => ({ ...d, number: i + 1 })) });
      } else {
        const saved = await post("recommendations/" + draft.id + "/accept",
          { requirement_id: id, approved: true });
        setApproved(items => [{ ...draft, id: saved.id }, ...items.filter(i => i.id !== saved.id)]);
        setReport(previous => previous && ({ ...previous, drafts: previous.drafts.filter(d => d.id !== draft.id) }));
      }
    } catch {
      setError(draft ? "Could not save. The draft may have expired. Analyse again." : "Analysis unavailable. Please retry.");
    } finally { setBusy(false); }
  }

  return <div className="panel mt-6 p-6">
    <div className="flex flex-wrap items-center justify-between gap-4">
      <div>
        <h2 className="text-xl font-bold">Test Coverage Analysis</h2>
        <p className="mt-1 text-sm text-slate-600">{id} · {title}</p>
      </div>
      <button disabled={busy} onClick={() => run()} className="rounded-lg bg-teal-700 px-5 py-3 font-semibold text-white disabled:opacity-50">
        {busy ? "Working..." : "Analyse coverage"}
      </button>
    </div>
    <p className="mt-3 text-sm text-slate-600">Uses the selected requirement and up to five stored cases. EURI usage may apply. Review drafts before saving.</p>
    {error && <p role="alert" className="mt-3 text-red-800">{error}</p>}
    {report && <div aria-live="polite" className="mt-5">
      <h3 className="font-bold">Existing coverage · {report.method === "none" ? "No mapped cases" : report.method === "hybrid" ? "Hybrid Search" : "Keyword fallback"}</h3>
      {report.existing.map(c => <details key={c.id} className="mt-2 rounded-lg bg-slate-50 p-3">
        <summary className="cursor-pointer"><small>{c.id}</small> · {c.title}</summary>
        <p className="mt-2">{c.steps.join(" → ")}</p><p>Expected · {c.expected}</p>
      </details>)}
      {messages[report.status] && <p className="mt-4 text-amber-900">{messages[report.status]}</p>}
      {report.drafts.length > 0 && <>
        <h3 className="mt-6 font-bold">Possible gaps · AI-generated drafts</h3>
        <p className="text-sm text-slate-600">Only supported drafts can be approved. Check the evidence and run paired checks independently.</p>
        <div className="mt-3 grid gap-4 lg:grid-cols-3">
          {report.drafts.map((d, index) => <div key={d.id} className="flex flex-col items-start rounded-xl border border-amber-200 bg-amber-50 p-4 text-sm">
            <strong className="mb-2">Draft {d.number ?? index + 1} &middot; {labels[d.classification]}</strong>
            <TestDetails draft={d} />
            {d.duplicates.length > 0 && <p className="mt-3">Similar to {d.duplicates.join(", ")}</p>}
            {d.reasons.map(reason => <p key={reason} className="mt-2 text-amber-950">{reason}</p>)}
            <details className="mt-3">
              <summary className="cursor-pointer">Check cited evidence</summary>
              {d.evidence.map((e, i) => <p className="mt-2" key={i}>{e.id} &middot; {e.steps.join(" ? ")} &middot; {e.expected}</p>)}
            </details>
            {d.classification === "evidence_supported" ?
            <button disabled={busy} className="mt-5 rounded-lg bg-slate-900 px-4 py-2 text-white" onClick={() => run(d)}>Approve and save {d.kind} test</button> : <p className="mt-4 font-semibold">Approval blocked</p>}
          </div>)}
        </div>
      </>}
    </div>}
    {approved.length > 0 && <div className="mt-6">
      <h3 className="font-bold">Human-approved AI cases ({approved.length})</h3>
      {approved.map(d => <details key={d.id} className="my-2 rounded-lg bg-teal-50 p-4">
        <summary className="cursor-pointer">{d.scenario}</summary><TestDetails draft={d} />
      </details>)}
    </div>}
  </div>;
}
