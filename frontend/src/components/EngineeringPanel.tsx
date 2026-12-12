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
    <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
      {/* Pull Requests & Autonomous Bug Fixes */}
      <section aria-label="Pull Requests" className="space-y-4">
        <div className="flex items-center justify-between">
          <h2 className="text-base font-semibold text-slate-100 flex items-center gap-2">
            <GitPullRequest className="w-4 h-4 text-emerald-400" aria-hidden="true" />
            AI Pull Requests &amp; Test Verification ({prs.length})
          </h2>
          {!canReviewPR && (
            <span className="text-xs text-amber-300 bg-amber-500/10 border border-amber-500/25 px-2 py-1 rounded">
              Switch to Engineer/Admin to merge PRs
            </span>
          )}
        </div>

        {prs.length === 0 ? (
          <div className="p-6 rounded-xl bg-slate-900/60 border border-slate-800 text-sm text-slate-400">
            No Pull Requests staged yet. Trigger Scenario 1 to see the agent inspect logs, patch SQL, run pytest, and stage a PR.
          </div>
        ) : (
          prs.map((pr) => (
            <article
              key={pr.id}
              className="p-4 rounded-xl bg-slate-900/80 border border-slate-800 space-y-3"
            >
              <div className="flex items-start justify-between gap-3">
                <div>
                  <div className="flex items-center gap-2">
                    <span className="text-xs font-mono text-sky-400">{pr.id}</span>
                    <span className="text-xs px-2 py-0.5 rounded bg-slate-800 text-slate-300 font-mono">
                      {pr.branch_name}
                    </span>
                  </div>
                  <h3 className="text-sm font-semibold text-slate-100 mt-1">{pr.title}</h3>
                </div>
                <span
                  className={`text-xs px-2 py-1 rounded-md font-medium border ${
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

              <p className="text-xs text-slate-300">{pr.summary}</p>

              <div>
                <div className="text-[11px] font-medium text-slate-400 mb-1">Unified Diff</div>
                <pre className="p-2.5 rounded-lg bg-slate-950 border border-slate-800 text-xs font-mono text-emerald-300 overflow-x-auto max-h-48">
                  {pr.diff_text}
                </pre>
              </div>

              <div>
                <div className="text-[11px] font-medium text-slate-400 mb-1 flex items-center gap-1.5">
                  {pr.test_passed ? (
                    <CheckCircle2 className="w-3.5 h-3.5 text-emerald-400" aria-hidden="true" />
                  ) : (
                    <XCircle className="w-3.5 h-3.5 text-rose-400" aria-hidden="true" />
                  )}
                  Pytest Output ({pr.test_passed ? 'PASSED' : `FAILED · retry #${pr.retry_count}`})
                </div>
                <pre className="p-2.5 rounded-lg bg-slate-950 border border-slate-800 text-[11px] font-mono text-slate-300 overflow-x-auto max-h-36">
                  {pr.test_output}
                </pre>
              </div>

              {pr.status === 'pending_review' && (
                <div className="pt-2 border-t border-slate-800 space-y-2">
                  <label htmlFor={`pr-comment-${pr.id}`} className="sr-only">
                    Review comment for {pr.id}
                  </label>
                  <input
                    id={`pr-comment-${pr.id}`}
                    type="text"
                    placeholder="Optional review comment / rejection feedback..."
                    value={commentMap[pr.id] || ''}
                    onChange={(e) => setCommentMap((prev) => ({ ...prev, [pr.id]: e.target.value }))}
                    className="w-full px-3 py-1.5 rounded-lg bg-slate-950 border border-slate-700 text-xs text-slate-100"
                  />
                  <div className="flex gap-2">
                    <button
                      type="button"
                      disabled={!canReviewPR || busyId === pr.id}
                      onClick={() =>
                        handleAction(pr.id, () => onApprovePR(pr.id, commentMap[pr.id] || 'Approved via HITL'))
                      }
                      className="px-3 py-1.5 rounded-lg bg-emerald-500 hover:bg-emerald-400 text-slate-950 text-xs font-semibold cursor-pointer disabled:opacity-40"
                    >
                      Approve &amp; Merge PR
                    </button>
                    <button
                      type="button"
                      disabled={!canReviewPR || busyId === pr.id}
                      onClick={() =>
                        handleAction(pr.id, () =>
                          onRejectPR(pr.id, commentMap[pr.id] || 'Fix rejected during engineering review')
                        )
                      }
                      className="px-3 py-1.5 rounded-lg bg-rose-500/20 hover:bg-rose-500/30 text-rose-300 border border-rose-500/30 text-xs font-semibold cursor-pointer disabled:opacity-40"
                    >
                      Reject (Log Feedback)
                    </button>
                  </div>
                </div>
              )}

              {pr.reviewed_by && (
                <p className="text-xs text-slate-400">
                  Reviewed by <strong className="text-slate-200">{pr.reviewed_by}</strong>: {pr.review_comment}
                </p>
              )}
            </article>
          ))
        )}
      </section>

      {/* Tickets & Ownership Validation */}
      <section aria-label="Engineering Tickets" className="space-y-4">
        <h2 className="text-base font-semibold text-slate-100 flex items-center gap-2">
          <ShieldAlert className="w-4 h-4 text-sky-400" aria-hidden="true" />
          Tickets, Escalations &amp; Closure Validation ({tickets.length})
        </h2>

        {tickets.length === 0 ? (
          <div className="p-6 rounded-xl bg-slate-900/60 border border-slate-800 text-sm text-slate-400">
            No tickets yet. Notice the agent avoids creating tickets lazily until investigation, escalation, or PRD approval requires one.
          </div>
        ) : (
          tickets.map((t) => (
            <article
              key={t.id}
              className="p-4 rounded-xl bg-slate-900/80 border border-slate-800 space-y-2.5"
            >
              <div className="flex items-start justify-between gap-2">
                <div>
                  <div className="flex items-center gap-2 text-xs">
                    <span className="font-mono text-sky-400">{t.id}</span>
                    <span className="px-1.5 py-0.5 rounded bg-slate-800 text-slate-300">{t.issue_type}</span>
                    <span className="text-slate-400">Assignee: {t.assignee_role}</span>
                  </div>
                  <h3 className="text-sm font-semibold text-slate-100 mt-1">{t.title}</h3>
                </div>
                <span
                  className={`text-xs px-2 py-1 rounded-md font-medium border ${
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

              <p className="text-xs text-slate-300">{t.description}</p>

              {t.root_cause && (
                <div className="text-xs bg-slate-950/70 p-2 rounded border border-slate-800">
                  <strong className="text-slate-200">Root Cause:</strong>{' '}
                  <span className="text-slate-300">{t.root_cause}</span>
                </div>
              )}

              {t.escalation_reason && (
                <div className="text-xs bg-rose-950/30 p-2 rounded border border-rose-500/30 text-rose-200 flex items-start gap-2">
                  <AlertTriangle className="w-4 h-4 shrink-0 text-rose-400 mt-0.5" aria-hidden="true" />
                  <span>{t.escalation_reason}</span>
                </div>
              )}

              {t.status === 'resolved_pending_validation' && (
                <div className="pt-2 border-t border-slate-800 space-y-2">
                  <p className="text-xs text-amber-200">
                    Ownership Check: Does the delivered fix resolve the original issue?
                  </p>
                  <div className="flex gap-2">
                    <button
                      type="button"
                      disabled={busyId === t.id}
                      onClick={() =>
                        handleAction(t.id, () => onValidateTicket(t.id, true, 'Verified fixed in sandbox'))
                      }
                      className="px-3 py-1.5 rounded-lg bg-emerald-500 hover:bg-emerald-400 text-slate-950 text-xs font-semibold cursor-pointer"
                    >
                      Validate &amp; Close
                    </button>
                    <button
                      type="button"
                      disabled={busyId === t.id}
                      onClick={() =>
                        handleAction(t.id, () =>
                          onValidateTicket(t.id, false, 'Issue still reproduces on dashboard')
                        )
                      }
                      className="inline-flex items-center gap-1 px-3 py-1.5 rounded-lg bg-rose-500/20 hover:bg-rose-500/30 text-rose-300 border border-rose-500/30 text-xs font-semibold cursor-pointer"
                    >
                      <RefreshCw className="w-3 h-3" aria-hidden="true" />
                      Reopen Issue
                    </button>
                  </div>
                </div>
              )}
            </article>
          ))
        )}
      </section>
    </div>
  );
}
