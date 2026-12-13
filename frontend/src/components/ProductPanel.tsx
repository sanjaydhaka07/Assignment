import { useRef, useState } from 'react';
import { AlertOctagon, Bell, CheckCircle2, FileText } from 'lucide-react';
import type { FollowUp, PRD, PRDConflict, Role } from '../types';

interface Props {
  prds: PRD[];
  followUps: FollowUp[];
  activeRole: Role;
  onApprovePRD: (prdId: string, decision: 'approved' | 'changes_requested', comment: string) => Promise<void>;
  onResolveConflict: (
    prdId: string,
    conflictId: number,
    winningClaimId: number | null,
    resolutionNote: string
  ) => Promise<void>;
  onResolveFollowUp: (id: number) => Promise<void>;
}

export function ProductPanel({
  prds,
  followUps,
  activeRole,
  onApprovePRD,
  onResolveConflict,
  onResolveFollowUp,
}: Props) {
  const dialogRef = useRef<HTMLDialogElement>(null);
  const [selectedConflict, setSelectedConflict] = useState<{ prd: PRD; conflict: PRDConflict } | null>(null);
  const [winningClaimId, setWinningClaimId] = useState<number | null>(null);
  const [resolutionNote, setResolutionNote] = useState('');
  const [busyId, setBusyId] = useState<string | null>(null);

  const canApprovePRD = activeRole === 'stakeholder' || activeRole === 'admin';
  const openFollowUps = followUps.filter((f) => f.status === 'open');

  const openConflictDialog = (prd: PRD, conflict: PRDConflict) => {
    setSelectedConflict({ prd, conflict });
    setWinningClaimId(conflict.claim_a_id);
    setResolutionNote('');
    dialogRef.current?.showModal();
  };

  const closeConflictDialog = () => {
    dialogRef.current?.close();
    setSelectedConflict(null);
  };

  const submitConflictResolution = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!selectedConflict) return;
    setBusyId(`conf-${selectedConflict.conflict.id}`);
    try {
      await onResolveConflict(
        selectedConflict.prd.id,
        selectedConflict.conflict.id,
        winningClaimId,
        resolutionNote.trim() || 'Resolved via HITL review'
      );
      closeConflictDialog();
    } finally {
      setBusyId(null);
    }
  };

  const claimA = selectedConflict?.prd.claims.find((c) => c.id === selectedConflict.conflict.claim_a_id);
  const claimB = selectedConflict?.prd.claims.find((c) => c.id === selectedConflict.conflict.claim_b_id);

  return (
    <div className="space-y-5">
      {/* Open Follow-ups (shown only when active) */}
      {openFollowUps.length > 0 && (
        <section aria-label="Open Follow-ups" className="p-3.5 rounded-xl bg-slate-900/70 border border-slate-800/80 space-y-2">
          <h2 className="text-xs font-semibold text-amber-300 flex items-center gap-1.5">
            <Bell className="w-3.5 h-3.5" aria-hidden="true" />
            Pending Follow-Ups ({openFollowUps.length})
          </h2>
          <ul className="space-y-1.5">
            {openFollowUps.map((fu) => (
              <li
                key={fu.id}
                className="flex items-center justify-between gap-3 px-3 py-2 rounded-lg bg-slate-950/60 border border-slate-800 text-xs"
              >
                <div>
                  <span className="text-sky-300 font-medium mr-2">@{fu.target_role}</span>
                  <span className="text-slate-200">{fu.message}</span>
                </div>
                <button
                  type="button"
                  disabled={activeRole === 'reporter'}
                  onClick={() => onResolveFollowUp(fu.id)}
                  className="px-2.5 py-1 rounded bg-slate-800 hover:bg-slate-700 text-slate-200 text-[11px] cursor-pointer disabled:opacity-40"
                >
                  Resolve
                </button>
              </li>
            ))}
          </ul>
        </section>
      )}

      {/* Versioned PRDs */}
      <section aria-label="Product Requirements Documents" className="space-y-4">
        <div className="flex items-center justify-between">
          <h2 className="text-sm font-semibold text-slate-200 flex items-center gap-2">
            <FileText className="w-4 h-4 text-indigo-400" aria-hidden="true" />
            PRDs ({prds.length})
          </h2>
          {!canApprovePRD && (
            <span className="text-[11px] text-amber-300/90">Stakeholder/Admin role required to approve</span>
          )}
        </div>

        {prds.length === 0 ? (
          <div className="p-6 rounded-xl bg-slate-900/50 border border-slate-800/80 text-xs text-slate-500 text-center">
            No PRDs yet
          </div>
        ) : (
          prds.map((prd) => {
            const openConflicts = prd.conflicts.filter((c) => c.status === 'open');
            return (
              <article
                key={prd.id}
                className="p-5 rounded-xl bg-slate-900/70 border border-slate-800/80 space-y-3"
              >
                <div className="flex flex-wrap items-start justify-between gap-2">
                  <div>
                    <div className="flex items-center gap-2 text-[11px] text-slate-400">
                      <span className="font-mono text-indigo-400">{prd.id}</span>
                      <span className="font-mono">{prd.feature_key}</span>
                      <span>v{prd.version}</span>
                    </div>
                    <h3 className="text-base font-semibold text-slate-100 mt-0.5">{prd.title}</h3>
                  </div>

                  <span
                    className={`text-[11px] px-2.5 py-0.5 rounded-md font-medium border ${
                      prd.status === 'approved'
                        ? 'bg-emerald-500/15 text-emerald-300 border-emerald-500/30'
                        : prd.status === 'conflict_pending_resolution'
                        ? 'bg-rose-500/15 text-rose-300 border-rose-500/30'
                        : 'bg-indigo-500/15 text-indigo-300 border-indigo-500/30'
                    }`}
                  >
                    {prd.status}
                  </span>
                </div>

                {/* Open Conflicts */}
                {openConflicts.map((cf) => (
                  <div
                    key={cf.id}
                    className="p-3 rounded-lg bg-rose-950/35 border border-rose-500/40 flex flex-wrap items-center justify-between gap-3"
                  >
                    <div className="flex items-start gap-2 text-xs text-rose-200">
                      <AlertOctagon className="w-4 h-4 text-rose-400 shrink-0 mt-0.5" aria-hidden="true" />
                      <div>
                        <span className="font-semibold">Conflict ({cf.topic}):</span> {cf.description}
                      </div>
                    </div>
                    <button
                      type="button"
                      disabled={!canApprovePRD}
                      onClick={() => openConflictDialog(prd, cf)}
                      className="px-3 py-1 rounded-lg bg-rose-500 hover:bg-rose-400 text-slate-950 text-xs font-semibold cursor-pointer disabled:opacity-40"
                    >
                      Resolve
                    </button>
                  </div>
                ))}

                <div className="grid grid-cols-1 md:grid-cols-2 gap-3 text-xs">
                  <div className="p-3 rounded-lg bg-slate-950/50 border border-slate-800/80">
                    <div className="text-slate-400 font-medium mb-1">Problem · {prd.affected_users}</div>
                    <p className="text-slate-200">{prd.problem_statement}</p>
                  </div>
                  <div className="p-3 rounded-lg bg-slate-950/50 border border-slate-800/80">
                    <div className="text-slate-400 font-medium mb-1">Solution</div>
                    <p className="text-slate-200">{prd.proposed_solution}</p>
                  </div>
                </div>

                <details className="text-xs">
                  <summary className="text-sky-300 cursor-pointer select-none">
                    Details ({prd.acceptance_criteria.length} criteria · {prd.claims.length} claims)
                  </summary>
                  <div className="mt-3 space-y-3">
                    <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
                      <div className="p-2.5 rounded-lg bg-slate-950/50 border border-slate-800">
                        <h4 className="font-semibold text-slate-300 mb-1">Acceptance Criteria</h4>
                        <ul className="list-disc pl-4 space-y-0.5 text-slate-400">
                          {prd.acceptance_criteria.map((ac, i) => (
                            <li key={i}>{ac}</li>
                          ))}
                        </ul>
                      </div>
                      <div className="p-2.5 rounded-lg bg-slate-950/50 border border-slate-800">
                        <h4 className="font-semibold text-slate-300 mb-1">Success Metrics</h4>
                        <ul className="list-disc pl-4 space-y-0.5 text-slate-400">
                          {prd.success_metrics.map((m, i) => (
                            <li key={i}>{m}</li>
                          ))}
                        </ul>
                      </div>
                      <div className="p-2.5 rounded-lg bg-slate-950/50 border border-slate-800">
                        <h4 className="font-semibold text-slate-300 mb-1">Edge Cases</h4>
                        <ul className="list-disc pl-4 space-y-0.5 text-slate-400">
                          {prd.edge_cases.map((ec, i) => (
                            <li key={i}>{ec}</li>
                          ))}
                        </ul>
                      </div>
                    </div>

                    {prd.claims.length > 0 && (
                      <ul className="space-y-1">
                        {prd.claims.map((c) => (
                          <li
                            key={c.id}
                            className="px-2.5 py-1.5 rounded bg-slate-950/60 border border-slate-800 flex items-center justify-between gap-2"
                          >
                            <span className="text-slate-300">
                              <code className="text-slate-500 mr-1.5">[{c.topic}]</code>
                              {c.claim_text}
                            </span>
                            <span
                              className={`px-1.5 py-0.5 rounded text-[10px] font-medium ${
                                c.status === 'agreed'
                                  ? 'bg-emerald-500/15 text-emerald-300'
                                  : c.status === 'disputed'
                                  ? 'bg-rose-500/15 text-rose-300'
                                  : c.status === 'superseded'
                                  ? 'text-slate-500 line-through'
                                  : 'bg-sky-500/15 text-sky-300'
                              }`}
                            >
                              {c.status}
                            </span>
                          </li>
                        ))}
                      </ul>
                    )}
                  </div>
                </details>

                {prd.status !== 'approved' && (
                  <div className="pt-2 border-t border-slate-800/80 flex gap-2">
                    <button
                      type="button"
                      disabled={!canApprovePRD || openConflicts.length > 0 || busyId === prd.id}
                      onClick={async () => {
                        setBusyId(prd.id);
                        try {
                          await onApprovePRD(prd.id, 'approved', 'Approved');
                        } finally {
                          setBusyId(null);
                        }
                      }}
                      className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-emerald-500 hover:bg-emerald-400 text-slate-950 text-xs font-semibold cursor-pointer disabled:opacity-40"
                    >
                      <CheckCircle2 className="w-3.5 h-3.5" aria-hidden="true" />
                      Approve PRD
                    </button>
                    <button
                      type="button"
                      disabled={!canApprovePRD || busyId === prd.id}
                      onClick={async () => {
                        setBusyId(prd.id);
                        try {
                          await onApprovePRD(prd.id, 'changes_requested', 'Needs changes');
                        } finally {
                          setBusyId(null);
                        }
                      }}
                      className="px-3 py-1.5 rounded-lg bg-slate-800 hover:bg-slate-700 text-slate-200 border border-slate-700 text-xs cursor-pointer disabled:opacity-40"
                    >
                      Request Changes
                    </button>
                  </div>
                )}
              </article>
            );
          })
        )}
      </section>

      {/* Accessible Conflict Dialog */}
      <dialog
        ref={dialogRef}
        aria-labelledby="conflict-dialog-title"
        onClose={() => setSelectedConflict(null)}
        className="m-auto max-w-lg w-full rounded-2xl bg-slate-900 text-slate-100 border border-slate-700 p-5 shadow-2xl"
      >
        {selectedConflict && (
          <form onSubmit={submitConflictResolution} className="space-y-4">
            <h1 id="conflict-dialog-title" className="text-sm font-semibold text-slate-100">
              Resolve Conflict · {selectedConflict.conflict.topic}
            </h1>

            <fieldset className="space-y-2 text-xs">
              <legend className="text-slate-400 mb-1">Choose decision:</legend>

              {claimA && (
                <label className="flex items-start gap-2.5 p-2.5 rounded-lg bg-slate-950 border border-slate-800 cursor-pointer">
                  <input
                    type="radio"
                    name="winningClaim"
                    checked={winningClaimId === claimA.id}
                    onChange={() => setWinningClaimId(claimA.id)}
                    className="mt-0.5"
                  />
                  <div>
                    <div className="font-medium text-emerald-300">Keep #{claimA.id} ({claimA.author})</div>
                    <div className="text-slate-300 mt-0.5">{claimA.claim_text}</div>
                  </div>
                </label>
              )}

              {claimB && (
                <label className="flex items-start gap-2.5 p-2.5 rounded-lg bg-slate-950 border border-slate-800 cursor-pointer">
                  <input
                    type="radio"
                    name="winningClaim"
                    checked={winningClaimId === claimB.id}
                    onChange={() => setWinningClaimId(claimB.id)}
                    className="mt-0.5"
                  />
                  <div>
                    <div className="font-medium text-amber-300">Accept #{claimB.id} ({claimB.author})</div>
                    <div className="text-slate-300 mt-0.5">{claimB.claim_text}</div>
                  </div>
                </label>
              )}

              <label className="flex items-start gap-2.5 p-2.5 rounded-lg bg-slate-950 border border-slate-800 cursor-pointer">
                <input
                  type="radio"
                  name="winningClaim"
                  checked={winningClaimId === null}
                  onChange={() => setWinningClaimId(null)}
                  className="mt-0.5"
                />
                <span className="font-medium text-sky-300">Custom compromise (uses rationale below)</span>
              </label>
            </fieldset>

            <div>
              <label htmlFor="conflict-resolution-note" className="block text-xs text-slate-400 mb-1">
                Rationale
              </label>
              <textarea
                id="conflict-resolution-note"
                rows={2}
                required
                value={resolutionNote}
                onChange={(e) => setResolutionNote(e.target.value)}
                placeholder="Reason for decision…"
                className="w-full px-3 py-2 rounded-lg bg-slate-950 border border-slate-800 text-xs text-slate-100"
              />
            </div>

            <div className="flex justify-end gap-2">
              <button
                type="button"
                autoFocus
                onClick={closeConflictDialog}
                className="px-3 py-1.5 rounded-lg bg-slate-800 hover:bg-slate-700 text-slate-200 text-xs cursor-pointer"
              >
                Cancel
              </button>
              <button
                type="submit"
                disabled={busyId !== null}
                className="px-4 py-1.5 rounded-lg bg-sky-500 hover:bg-sky-400 text-slate-950 text-xs font-semibold cursor-pointer"
              >
                Confirm
              </button>
            </div>
          </form>
        )}
      </dialog>
    </div>
  );
}
