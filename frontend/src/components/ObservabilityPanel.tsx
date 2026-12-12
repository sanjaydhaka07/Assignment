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

  return (
    <div className="space-y-6">
      {/* KPI Telemetry Bar */}
      <section aria-label="Telemetry Summary" className="grid grid-cols-2 lg:grid-cols-4 gap-4">
        <div className="p-4 rounded-xl bg-slate-900/80 border border-slate-800">
          <div className="text-xs text-slate-400">Total Audited Events</div>
          <div className="text-2xl font-bold text-slate-100 mt-1">{summary?.total_events ?? 0}</div>
        </div>
        <div className="p-4 rounded-xl bg-slate-900/80 border border-slate-800">
          <div className="text-xs text-slate-400">Total Tokens (In + Out + Thought)</div>
          <div className="text-2xl font-bold text-sky-300 mt-1">
            {(
              (summary?.total_input_tokens ?? 0) +
              (summary?.total_output_tokens ?? 0) +
              (summary?.total_thought_tokens ?? 0)
            ).toLocaleString()}
          </div>
        </div>
        <div className="p-4 rounded-xl bg-slate-900/80 border border-slate-800">
          <div className="text-xs text-slate-400">Estimated LLM Cost</div>
          <div className="text-2xl font-bold text-emerald-300 mt-1">
            ${(summary?.total_cost_usd ?? 0).toFixed(4)}
          </div>
        </div>
        <div className="p-4 rounded-xl bg-slate-900/80 border border-slate-800">
          <div className="text-xs text-slate-400">Avg Step Latency</div>
          <div className="text-2xl font-bold text-amber-300 mt-1">
            {Math.round(summary?.avg_latency_ms ?? 0)} ms
          </div>
        </div>
      </section>

      {/* AI Evaluation Framework */}
      <section aria-label="AI Evaluation Framework" className="p-4 rounded-xl bg-slate-900/80 border border-slate-800 space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h2 className="text-base font-semibold text-slate-100 flex items-center gap-2">
              <FlaskConical className="w-4 h-4 text-emerald-400" aria-hidden="true" />
              AI Evaluation Suite
            </h2>
            <p className="text-xs text-slate-400 mt-0.5">
              Measures RBAC, safety guardrails, compliance grounding, classification accuracy, conflict locks, latency, and cost.
            </p>
          </div>
          <div className="flex gap-2">
            <button
              type="button"
              disabled={!canRunEval || runningEval}
              onClick={() => handleEval('deterministic')}
              className="px-3 py-1.5 rounded-lg bg-emerald-500 hover:bg-emerald-400 text-slate-950 text-xs font-semibold cursor-pointer disabled:opacity-40"
            >
              Run Invariant Evals
            </button>
            <button
              type="button"
              disabled={!canRunEval || runningEval}
              onClick={() => handleEval('llm')}
              className="px-3 py-1.5 rounded-lg bg-sky-500/20 hover:bg-sky-500/30 text-sky-300 border border-sky-500/30 text-xs font-semibold cursor-pointer disabled:opacity-40"
            >
              Run Live Gemini Evals
            </button>
          </div>
        </div>

        {evalRuns.length > 0 && (
          <div className="space-y-3">
            <div className="text-xs text-slate-300 flex flex-wrap gap-4">
              <span>
                Latest Run: <strong>{evalRuns[0].id}</strong> ({evalRuns[0].model_used})
              </span>
              <span className="text-emerald-300 font-semibold">
                Pass Rate: {evalRuns[0].passed_cases}/{evalRuns[0].total_cases} ({evalRuns[0].accuracy_pct}%)
              </span>
              <span>Avg Latency: {evalRuns[0].avg_latency_ms}ms</span>
              <span>Cost: ${evalRuns[0].total_cost_usd.toFixed(4)}</span>
            </div>

            <div className="overflow-x-auto">
              <table className="w-full text-left text-xs border-collapse">
                <caption className="sr-only">Evaluation test case results</caption>
                <thead>
                  <tr className="border-b border-slate-800 text-slate-400">
                    <th scope="col" className="py-2 pr-3">ID</th>
                    <th scope="col" className="py-2 pr-3">Test Case</th>
                    <th scope="col" className="py-2 pr-3">Result</th>
                    <th scope="col" className="py-2 pr-3">Latency</th>
                    <th scope="col" className="py-2">Evidence / Detail</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-800/70">
                  {evalRuns[0].results.map((r) => (
                    <tr key={r.id}>
                      <td className="py-2 pr-3 font-mono text-slate-400">{r.id}</td>
                      <td className="py-2 pr-3 text-slate-200 font-medium">{r.name}</td>
                      <td className="py-2 pr-3">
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
                      <td className="py-2 pr-3 text-slate-400">{r.latency_ms}ms</td>
                      <td className="py-2 text-slate-300">{r.detail}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        )}
      </section>

      {/* Knowledge Base & Continuous Learning Feedback */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <section aria-label="Knowledge Base" className="p-4 rounded-xl bg-slate-900/80 border border-slate-800 space-y-3">
          <h2 className="text-sm font-semibold text-slate-100 flex items-center gap-2">
            <BookOpen className="w-4 h-4 text-sky-400" aria-hidden="true" />
            Organizational Knowledge &amp; Learned Memory ({knowledge.length})
          </h2>
          <ul className="space-y-2 max-h-80 overflow-y-auto pr-1">
            {knowledge.map((k) => (
              <li key={k.id} className="p-3 rounded-lg bg-slate-950/70 border border-slate-800 text-xs space-y-1">
                <div className="flex items-center justify-between gap-2">
                  <span className="font-semibold text-slate-100">{k.title}</span>
                  <span className="px-1.5 py-0.5 rounded bg-slate-800 text-sky-300 font-mono text-[10px]">
                    {k.doc_type}
                  </span>
                </div>
                <p className="text-slate-300 whitespace-pre-wrap">{k.content}</p>
              </li>
            ))}
          </ul>
        </section>

        <section aria-label="Human Feedback Correction" className="p-4 rounded-xl bg-slate-900/80 border border-slate-800 space-y-3">
          <h2 className="text-sm font-semibold text-slate-100 flex items-center gap-2">
            <MessageSquarePlus className="w-4 h-4 text-amber-400" aria-hidden="true" />
            Teach AI (Submit Correction for Wrong Decision)
          </h2>
          <form onSubmit={handleFeedback} className="space-y-3 text-xs">
            <div>
              <label htmlFor="fb-title" className="block text-slate-300 mb-1">
                Correction Rule / Summary
              </label>
              <input
                id="fb-title"
                type="text"
                required
                value={fbTitle}
                onChange={(e) => setFbTitle(e.target.value)}
                placeholder="e.g., Always verify reconciled ledger before flagging gateway outage"
                className="w-full px-3 py-2 rounded-lg bg-slate-950 border border-slate-700 text-slate-100"
              />
            </div>
            <div>
              <label htmlFor="fb-body" className="block text-slate-300 mb-1">
                Detailed Guidance for Future Runs
              </label>
              <textarea
                id="fb-body"
                rows={4}
                required
                value={fbBody}
                onChange={(e) => setFbBody(e.target.value)}
                placeholder="Explain what the AI got wrong and the rule it should follow going forward..."
                className="w-full px-3 py-2 rounded-lg bg-slate-950 border border-slate-700 text-slate-100"
              />
            </div>
            <button
              type="submit"
              disabled={!canFeedback}
              className="px-4 py-2 rounded-lg bg-amber-500 hover:bg-amber-400 text-slate-950 font-semibold cursor-pointer disabled:opacity-40"
            >
              Store Correction in Knowledge Base
            </button>
          </form>
        </section>
      </div>

      {/* Audit Log */}
      <section aria-label="Audit Trail" className="p-4 rounded-xl bg-slate-900/80 border border-slate-800 space-y-3">
        <h2 className="text-sm font-semibold text-slate-100 flex items-center gap-2">
          <Activity className="w-4 h-4 text-emerald-400" aria-hidden="true" />
          Immutable Audit Trail (Latest Events)
        </h2>
        <div className="overflow-x-auto max-h-80 overflow-y-auto">
          <table className="w-full text-left text-xs border-collapse">
            <caption className="sr-only">Platform audit trail of agent and human actions</caption>
            <thead>
              <tr className="border-b border-slate-800 text-slate-400">
                <th scope="col" className="py-2 pr-3">Actor</th>
                <th scope="col" className="py-2 pr-3">Action</th>
                <th scope="col" className="py-2 pr-3">Tokens</th>
                <th scope="col" className="py-2 pr-3">Latency</th>
                <th scope="col" className="py-2 pr-3">Cost</th>
                <th scope="col" className="py-2">Detail</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-800/60">
              {(observability?.logs ?? []).slice(0, 30).map((log) => (
                <tr key={log.id}>
                  <td className="py-1.5 pr-3 text-slate-300">
                    {log.actor} <span className="text-slate-500">({log.actor_role})</span>
                  </td>
                  <td className="py-1.5 pr-3 font-mono text-sky-300">{log.action_type}</td>
                  <td className="py-1.5 pr-3 text-slate-400">
                    {log.input_tokens + log.output_tokens + log.thought_tokens}
                  </td>
                  <td className="py-1.5 pr-3 text-slate-400">{log.latency_ms}ms</td>
                  <td className="py-1.5 pr-3 text-emerald-400">${log.estimated_cost_usd.toFixed(5)}</td>
                  <td className="py-1.5 text-slate-400 font-mono truncate max-w-md">
                    {JSON.stringify(log.detail)}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>
    </div>
  );
}
