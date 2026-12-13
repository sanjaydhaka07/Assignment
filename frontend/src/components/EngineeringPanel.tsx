import { useState } from 'react';
import { AlertTriangle, CheckCircle2, GitPullRequest, RefreshCw, ShieldAlert, XCircle } from 'lucide-react';
import type { PullRequest, Role, Ticket } from '../types';

interface Props {
  tickets: Ticket[];
  prs: PullRequest[];
  activeRole: Role;
  onApprovePR: (prId: string, comment: string) => Promise<void>;
  onRejectPR: (prId: string, comment: string) => Promise<void>;
  onValidateTicket: (ticketId: string, validated: boolean, feedback: string) => Promise<void>;
}

export function EngineeringPanel({
  tickets,
  prs,
  activeRole,
  onApprovePR,
  onRejectPR,
  onValidateTicket,
}: Props) {
  const [commentMap, setCommentMap] = useState<Record<string, string>>({});
  const [busyId, setBusyId] = useState<string | null>(null);

  const canReviewPR = activeRole === 'engineer' || activeRole === 'admin';

  const handleAction = async (id: string, fn: () => Promise<void>) => {
    setBusyId(id);
    try {
      await fn();
    } finally {
      setBusyId(null);
    }
  };

  return (
    <div className="grid grid-cols-1 lg:grid-cols-2 gap-5">
      {/* Pull Requests */}
      <section aria-label="Pull Requests" className="space-y-3">
        <div className="flex items-center justify-between">
          <h2 className="text-sm font-semibold text-slate-200 flex items-center gap-2">
            <GitPullRequest className="w-4 h-4 text-emerald-400" aria-hidden="true" />
            Pull Requests ({prs.length})
          </h2>
          {!canReviewPR && (
            <span className="text-[11px] text-amber-300/90">Engineer role required to merge</span>
          )}
        </div>

        {prs.length === 0 ? (
          <div className="p-6 rounded-xl bg-slate-900/50 border border-slate-800/80 text-xs text-slate-500 text-center">
            No Pull Requests yet
          </div>
        ) : (
          prs.map((pr) => (
            <article
              key={pr.id}
              className="p-4 rounded-xl bg-slate-900/70 border border-slate-800/80 space-y-3"
            >
              <div className="flex items-start justify-between gap-3">
                <div>
                  <div className="flex items-center gap-2 text-[11px]">
                    <span className="font-mono text-sky-400">{pr.id}</span>
                    <span className="font-mono text-slate-400">{pr.branch_name}</span>
                  </div>
                  <h3 className="text-sm font-medium text-slate-100 mt-0.5">{pr.title}</h3>
                </div>
                <span
                  className={`text-[11px] px-2 py-0.5 rounded-md font-medium border ${
                    pr.status === 'approved_merged'
                      ? 'bg-emerald-500/15 text-emerald-300 border-emerald-500/30'
                      : pr.status === 'pending_review'
                      ? 'bg-sky-500/15 text-sky-300 border-sky-500/30'
                      : 'bg-rose-500/15 text-rose-300 border-rose-500/30'
                  }`}
                >
                  {pr.status}
                </span>
              </div>

              <p className="text-xs text-slate-400">{pr.summary}</p>

              <details className="group">
                <summary className="text-xs text-sky-300 cursor-pointer select-none flex items-center gap-1.5">
                  {pr.test_passed ? (
                    <CheckCircle2 className="w-3.5 h-3.5 text-emerald-400" aria-hidden="true" />
                  ) : (
                    <XCircle className="w-3.5 h-3.5 text-rose-400" aria-hidden="true" />
                  )}
                  View diff &amp; test output ({pr.test_passed ? 'pytest passed' : `failed · retry #${pr.retry_count}`})
                </summary>
                <div className="mt-2 space-y-2">
                  <pre className="p-2.5 rounded-lg bg-slate-950 border border-slate-800 text-[11px] font-mono text-emerald-300 overflow-x-auto max-h-44">
                    {pr.diff_text}
                  </pre>
                  <pre className="p-2.5 rounded-lg bg-slate-950 border border-slate-800 text-[11px] font-mono text-slate-300 overflow-x-auto max-h-32">
                    {pr.test_output}
                  </pre>
                </div>
              </details>

              {pr.status === 'pending_review' && (
                <div className="pt-2 border-t border-slate-800/80 flex flex-wrap gap-2">
                  <label htmlFor={`pr-comment-${pr.id}`} className="sr-only">
                    Review comment for {pr.id}
                  </label>
                  <input
                    id={`pr-comment-${pr.id}`}
                    type="text"
                    placeholder="Comment (optional)…"
                    value={commentMap[pr.id] || ''}
                    onChange={(e) => setCommentMap((prev) => ({ ...prev, [pr.id]: e.target.value }))}
                    className="flex-1 min-w-40 px-2.5 py-1 rounded-lg bg-slate-950 border border-slate-800 text-xs text-slate-100"
                  />
                  <button
                    type="button"
                    disabled={!canReviewPR || busyId === pr.id}
                    onClick={() =>
                      handleAction(pr.id, () => onApprovePR(pr.id, commentMap[pr.id] || 'Approved'))
                    }
                    className="px-3 py-1.5 rounded-lg bg-emerald-500 hover:bg-emerald-400 text-slate-950 text-xs font-semibold cursor-pointer disabled:opacity-40"
                  >
                    Approve &amp; Merge
                  </button>
                  <button
                    type="button"
                    disabled={!canReviewPR || busyId === pr.id}
                    onClick={() =>
                      handleAction(pr.id, () => onRejectPR(pr.id, commentMap[pr.id] || 'Rejected'))
                    }
                    className="px-3 py-1.5 rounded-lg bg-rose-500/15 hover:bg-rose-500/25 text-rose-300 border border-rose-500/30 text-xs font-medium cursor-pointer disabled:opacity-40"
                  >
                    Reject
                  </button>
                </div>
              )}
            </article>
          ))
        )}
      </section>

      {/* Tickets */}
      <section aria-label="Engineering Tickets" className="space-y-3">
        <h2 className="text-sm font-semibold text-slate-200 flex items-center gap-2">
          <ShieldAlert className="w-4 h-4 text-sky-400" aria-hidden="true" />
          Tickets ({tickets.length})
        </h2>

        {tickets.length === 0 ? (
          <div className="p-6 rounded-xl bg-slate-900/50 border border-slate-800/80 text-xs text-slate-500 text-center">
            No tickets yet
          </div>
        ) : (
          tickets.map((t) => (
            <article
              key={t.id}
              className="p-4 rounded-xl bg-slate-900/70 border border-slate-800/80 space-y-2"
            >
              <div className="flex items-start justify-between gap-2">
                <div>
                  <div className="flex items-center gap-2 text-[11px] text-slate-400">
                    <span className="font-mono text-sky-400">{t.id}</span>
                    <span>{t.issue_type}</span>
                    <span>→ {t.assignee_role}</span>
                  </div>
                  <h3 className="text-sm font-medium text-slate-100 mt-0.5">{t.title}</h3>
                </div>
                <span
                  className={`text-[11px] px-2 py-0.5 rounded-md font-medium border ${
                    t.status === 'closed'
                      ? 'bg-emerald-500/15 text-emerald-300 border-emerald-500/30'
                      : t.status === 'escalated' || t.status === 'reopened'
                      ? 'bg-rose-500/15 text-rose-300 border-rose-500/30'
                      : 'bg-amber-500/15 text-amber-300 border-amber-500/30'
                  }`}
                >
                  {t.status}
                </span>
              </div>

              <p className="text-xs text-slate-400">{t.description}</p>

              {t.root_cause && (
                <div className="text-xs text-slate-300 bg-slate-950/60 px-2.5 py-1.5 rounded border border-slate-800">
                  <span className="text-slate-400">Root cause:</span> {t.root_cause}
                </div>
              )}

              {t.escalation_reason && (
                <div className="text-xs bg-rose-950/30 px-2.5 py-1.5 rounded border border-rose-500/30 text-rose-200 flex items-start gap-2">
                  <AlertTriangle className="w-3.5 h-3.5 shrink-0 text-rose-400 mt-0.5" aria-hidden="true" />
                  <span>{t.escalation_reason}</span>
                </div>
              )}

              {t.status === 'resolved_pending_validation' && (
                <div className="pt-2 border-t border-slate-800/80 flex items-center gap-2">
                  <button
                    type="button"
                    disabled={busyId === t.id}
                    onClick={() =>
                      handleAction(t.id, () => onValidateTicket(t.id, true, 'Verified fixed'))
                    }
                    className="px-3 py-1 rounded-lg bg-emerald-500 hover:bg-emerald-400 text-slate-950 text-xs font-semibold cursor-pointer"
                  >
                    Validate &amp; Close
                  </button>
                  <button
                    type="button"
                    disabled={busyId === t.id}
                    onClick={() =>
                      handleAction(t.id, () => onValidateTicket(t.id, false, 'Still reproduces'))
                    }
                    className="inline-flex items-center gap-1 px-3 py-1 rounded-lg bg-rose-500/15 hover:bg-rose-500/25 text-rose-300 border border-rose-500/30 text-xs font-medium cursor-pointer"
                  >
                    <RefreshCw className="w-3 h-3" aria-hidden="true" />
                    Reopen
                  </button>
                </div>
              )}
            </article>
          ))
        )}
      </section>
    </div>
  );
}
