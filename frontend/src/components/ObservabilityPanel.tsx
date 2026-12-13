import { useState } from 'react';
import { Activity, BookOpen, CheckCircle2, FlaskConical, MessageSquarePlus, XCircle } from 'lucide-react';
import type { EvalRun, KnowledgeEntry, ObservabilityResponse, Role } from '../types';

interface Props {
  observability: ObservabilityResponse | null;
  knowledge: KnowledgeEntry[];
  evalRuns: EvalRun[];
  activeRole: Role;
  onRunEval: (mode: 'deterministic' | 'llm') => Promise<void>;
  onSubmitFeedback: (title: string, correction: string) => Promise<void>;
}

export function ObservabilityPanel({
  observability,
  knowledge,
  evalRuns,
  activeRole,
  onRunEval,
  onSubmitFeedback,
}: Props) {
  const [fbTitle, setFbTitle] = useState('');
  const [fbBody, setFbBody] = useState('');
  const [runningEval, setRunningEval] = useState(false);

  const canRunEval = activeRole === 'engineer' || activeRole === 'admin';
  const canFeedback = activeRole !== 'reporter';

  const handleEval = async (mode: 'deterministic' | 'llm') => {
    setRunningEval(true);
    try {
      await onRunEval(mode);
    } finally {
      setRunningEval(false);
    }
  };

  const handleFeedback = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!fbTitle.trim() || !fbBody.trim()) return;
    await onSubmitFeedback(fbTitle.trim(), fbBody.trim());
    setFbTitle('');
    setFbBody('');
  };

  const summary = observability?.summary;
  const totalTokens =
    (summary?.total_input_tokens ?? 0) +
    (summary?.total_output_tokens ?? 0) +
    (summary?.total_thought_tokens ?? 0);

  return (
    <div className="space-y-5">
      {/* KPI Strip */}
      <section aria-label="Telemetry Summary" className="grid grid-cols-2 lg:grid-cols-4 gap-3">
        <div className="p-3.5 rounded-xl bg-slate-900/70 border border-slate-800/80">
          <div className="text-[11px] text-slate-400">Events</div>
          <div className="text-xl font-bold text-slate-100 mt-0.5">{summary?.total_events ?? 0}</div>
        </div>
        <div className="p-3.5 rounded-xl bg-slate-900/70 border border-slate-800/80">
          <div className="text-[11px] text-slate-400">Total Tokens</div>
          <div className="text-xl font-bold text-sky-300 mt-0.5">{totalTokens.toLocaleString()}</div>
        </div>
        <div className="p-3.5 rounded-xl bg-slate-900/70 border border-slate-800/80">
          <div className="text-[11px] text-slate-400">LLM Cost</div>
          <div className="text-xl font-bold text-emerald-300 mt-0.5">
            ${(summary?.total_cost_usd ?? 0).toFixed(4)}
          </div>
        </div>
        <div className="p-3.5 rounded-xl bg-slate-900/70 border border-slate-800/80">
          <div className="text-[11px] text-slate-400">Avg Latency</div>
          <div className="text-xl font-bold text-amber-300 mt-0.5">
            {Math.round(summary?.avg_latency_ms ?? 0)} ms
          </div>
        </div>
      </section>

      {/* AI Evaluations */}
      <section aria-label="AI Evaluation Framework" className="p-4 rounded-xl bg-slate-900/70 border border-slate-800/80 space-y-3">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h2 className="text-sm font-semibold text-slate-100 flex items-center gap-2">
            <FlaskConical className="w-4 h-4 text-emerald-400" aria-hidden="true" />
            AI Evaluations
          </h2>
          <div className="flex gap-2">
            <button
              type="button"
              disabled={!canRunEval || runningEval}
              onClick={() => handleEval('deterministic')}
              className="px-3 py-1 rounded-lg bg-emerald-500 hover:bg-emerald-400 text-slate-950 text-xs font-semibold cursor-pointer disabled:opacity-40"
            >
              Run Invariants
            </button>
            <button
              type="button"
              disabled={!canRunEval || runningEval}
              onClick={() => handleEval('llm')}
              className="px-3 py-1 rounded-lg bg-sky-500/15 hover:bg-sky-500/25 text-sky-300 border border-sky-500/30 text-xs font-semibold cursor-pointer disabled:opacity-40"
            >
              {runningEval ? 'Running…' : 'Run Live Evals'}
            </button>
          </div>
        </div>

        {evalRuns.length > 0 && (
          <div className="space-y-2.5">
            <div className="text-xs text-slate-400 flex flex-wrap gap-3">
              <span>{evalRuns[0].id} · {evalRuns[0].model_used}</span>
              <span className="text-emerald-300 font-semibold">
                {evalRuns[0].passed_cases}/{evalRuns[0].total_cases} ({evalRuns[0].accuracy_pct}%)
              </span>
              <span>${evalRuns[0].total_cost_usd.toFixed(4)}</span>
            </div>

            <div className="overflow-x-auto">
              <table className="w-full text-left text-xs border-collapse">
                <caption className="sr-only">Evaluation results</caption>
                <thead>
                  <tr className="border-b border-slate-800 text-slate-500">
                    <th scope="col" className="py-1.5 pr-3">ID</th>
                    <th scope="col" className="py-1.5 pr-3">Scenario</th>
                    <th scope="col" className="py-1.5 pr-3">Status</th>
                    <th scope="col" className="py-1.5 text-right">Latency</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-800/60">
                  {evalRuns[0].results.map((r) => (
                    <tr key={r.id}>
                      <td className="py-1.5 pr-3 font-mono text-slate-400">{r.id}</td>
                      <td className="py-1.5 pr-3 text-slate-200">{r.name}</td>
                      <td className="py-1.5 pr-3">
                        {r.passed ? (
                          <span className="inline-flex items-center gap-1 text-emerald-400 font-medium">
                            <CheckCircle2 className="w-3.5 h-3.5" aria-hidden="true" /> PASS
                          </span>
                        ) : (
                          <span className="inline-flex items-center gap-1 text-rose-400 font-medium">
                            <XCircle className="w-3.5 h-3.5" aria-hidden="true" /> FAIL
                          </span>
                        )}
                      </td>
                      <td className="py-1.5 text-right text-slate-400">{(r.latency_ms / 1000).toFixed(1)}s</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        )}
      </section>

      {/* Knowledge & Feedback */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-5">
        <section aria-label="Knowledge Base" className="p-4 rounded-xl bg-slate-900/70 border border-slate-800/80 space-y-2.5">
          <h2 className="text-sm font-semibold text-slate-100 flex items-center gap-2">
            <BookOpen className="w-4 h-4 text-sky-400" aria-hidden="true" />
            Knowledge Base ({knowledge.length})
          </h2>
          <ul className="space-y-1.5 max-h-64 overflow-y-auto pr-1">
            {knowledge.map((k) => (
              <li key={k.id} className="p-2.5 rounded-lg bg-slate-950/60 border border-slate-800 text-xs">
                <details>
                  <summary className="flex items-center justify-between gap-2 cursor-pointer select-none">
                    <span className="font-medium text-slate-200 truncate">{k.title}</span>
                    <span className="px-1.5 py-0.5 rounded bg-slate-800 text-sky-300 font-mono text-[10px] shrink-0">
                      {k.doc_type}
                    </span>
                  </summary>
                  <p className="mt-1.5 text-slate-400 whitespace-pre-wrap">{k.content}</p>
                </details>
              </li>
            ))}
          </ul>
        </section>

        <section aria-label="Human Feedback Correction" className="p-4 rounded-xl bg-slate-900/70 border border-slate-800/80 space-y-2.5">
          <h2 className="text-sm font-semibold text-slate-100 flex items-center gap-2">
            <MessageSquarePlus className="w-4 h-4 text-amber-400" aria-hidden="true" />
            Feedback Correction
          </h2>
          <form onSubmit={handleFeedback} className="space-y-2.5 text-xs">
            <div>
              <label htmlFor="fb-title" className="sr-only">
                Rule summary
              </label>
              <input
                id="fb-title"
                type="text"
                required
                value={fbTitle}
                onChange={(e) => setFbTitle(e.target.value)}
                placeholder="Rule summary…"
                className="w-full px-3 py-1.5 rounded-lg bg-slate-950 border border-slate-800 text-slate-100"
              />
            </div>
            <div>
              <label htmlFor="fb-body" className="sr-only">
                Correction guidance
              </label>
              <textarea
                id="fb-body"
                rows={3}
                required
                value={fbBody}
                onChange={(e) => setFbBody(e.target.value)}
                placeholder="Guidance for future runs…"
                className="w-full px-3 py-1.5 rounded-lg bg-slate-950 border border-slate-800 text-slate-100"
              />
            </div>
            <button
              type="submit"
              disabled={!canFeedback}
              className="px-3.5 py-1.5 rounded-lg bg-amber-500 hover:bg-amber-400 text-slate-950 font-semibold cursor-pointer disabled:opacity-40"
            >
              Save to KB
            </button>
          </form>
        </section>
      </div>

      {/* Audit Log */}
      <section aria-label="Audit Trail" className="p-4 rounded-xl bg-slate-900/70 border border-slate-800/80 space-y-2.5">
        <h2 className="text-sm font-semibold text-slate-100 flex items-center gap-2">
          <Activity className="w-4 h-4 text-emerald-400" aria-hidden="true" />
          Audit Log
        </h2>
        <div className="overflow-x-auto max-h-64 overflow-y-auto">
          <table className="w-full text-left text-xs border-collapse">
            <caption className="sr-only">Audit events</caption>
            <thead>
              <tr className="border-b border-slate-800 text-slate-500">
                <th scope="col" className="py-1.5 pr-3">Actor</th>
                <th scope="col" className="py-1.5 pr-3">Action</th>
                <th scope="col" className="py-1.5 pr-3">Tokens</th>
                <th scope="col" className="py-1.5 pr-3">Latency</th>
                <th scope="col" className="py-1.5 text-right">Cost</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-800/50">
              {(observability?.logs ?? []).slice(0, 25).map((log) => (
                <tr key={log.id}>
                  <td className="py-1.5 pr-3 text-slate-300">{log.actor}</td>
                  <td className="py-1.5 pr-3 font-mono text-sky-300">{log.action_type}</td>
                  <td className="py-1.5 pr-3 text-slate-400">
                    {log.input_tokens + log.output_tokens + log.thought_tokens}
                  </td>
                  <td className="py-1.5 pr-3 text-slate-400">{log.latency_ms}ms</td>
                  <td className="py-1.5 text-right text-emerald-400">${log.estimated_cost_usd.toFixed(5)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>
    </div>
  );
}
