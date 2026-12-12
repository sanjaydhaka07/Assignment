import { useRef, useState } from 'react';
import { AlertOctagon, Bell, CheckCircle2, FileText, GitCommitHorizontal } from 'lucide-react';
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
        resolutionNote.trim() || 'Resolved via Stakeholder HITL review'
      );
      closeConflictDialog();
    } finally {
      setBusyId(null);
    }
  };

  const claimA = selectedConflict?.prd.claims.find((c) => c.id === selectedConflict.conflict.claim_a_id);
  const claimB = selectedConflict?.prd.claims.find((c) => c.id === selectedConflict.conflict.claim_b_id);

  return (
    <div className="space-y-6">
      {/* Follow-ups & Ownership Queue */}
      <section aria-label="Ownership Follow-ups" className="p-4 rounded-xl bg-slate-900/70 border border-slate-800">
        <h2 className="text-sm font-semibold text-slate-100 flex items-center gap-2 mb-3">
          <Bell className="w-4 h-4 text-amber-400" aria-hidden="true" />
          Autonomous Ownership &amp; Follow-Up Queue ({followUps.filter((f) => f.status === 'open').length} open)
        </h2>
        {followUps.length === 0 ? (
          <p className="text-xs text-slate-400">No follow-ups recorded yet.</p>
        ) : (
          <ul className="space-y-2">
            {followUps.slice(0, 8).map((fu) => (
              <li
                key={fu.id}
                className="flex flex-wrap items-center justify-between gap-2 p-2.5 rounded-lg bg-slate-950/70 border border-slate-800 text-xs"
              >
                <div className="space-y-0.5">
                  <span className="px-1.5 py-0.5 rounded bg-slate-800 text-sky-300 font-medium mr-2">
                    → {fu.target_role}
                  </span>
                  <span className={fu.status === 'resolved' ? 'line-through text-slate-500' : 'text-slate-200'}>
                    {fu.message}
                  </span>
                </div>
                {fu.status === 'open' ? (
                  <button
                    type="button"
                    disabled={activeRole === 'reporter'}
                    onClick={() => onResolveFollowUp(fu.id)}
                    className="px-2.5 py-1 rounded bg-slate-800 hover:bg-slate-700 text-slate-200 border border-slate-700 cursor-pointer disabled:opacity-40"
                  >
                    Mark Resolved
                  </button>
                ) : (
                  <span className="text-emerald-400 font-medium">Resolved</span>
                )}
              </li>
            ))}
          </ul>
        )}
      </section>

      {/* Versioned PRDs & Claims Ledger */}
      <section aria-label="Product Requirements Documents" className="space-y-4">
        <div className="flex items-center justify-between">
          <h2 className="text-base font-semibold text-slate-100 flex items-center gap-2">
            <FileText className="w-4 h-4 text-indigo-400" aria-hidden="true" />
            Versioned PRDs &amp; Requirement Claims ({prds.length})
          </h2>
          {!canApprovePRD && (
            <span className="text-xs text-amber-300 bg-amber-500/10 border border-amber-500/25 px-2 py-1 rounded">
              Switch to Stakeholder/Admin to approve PRDs or resolve conflicts
            </span>
          )}
        </div>

        {prds.length === 0 ? (
          <div className="p-6 rounded-xl bg-slate-900/60 border border-slate-800 text-sm text-slate-400">
            No PRDs created yet. Try Scenario 2 or Scenario 4 in the Chat tab.
          </div>
        ) : (
          prds.map((prd) => {
            const openConflicts = prd.conflicts.filter((c) => c.status === 'open');
            return (
              <article
                key={prd.id}
                className="p-5 rounded-xl bg-slate-900/80 border border-slate-800 space-y-4"
              >
                <div className="flex flex-wrap items-start justify-between gap-3">
                  <div>
                    <div className="flex items-center gap-2 text-xs">
                      <span className="font-mono text-indigo-400">{prd.id}</span>
                      <span className="px-1.5 py-0.5 rounded bg-slate-800 text-slate-300 font-mono">
                        {prd.feature_key}
                      </span>
                      <span className="inline-flex items-center gap-1 text-slate-400">
                        <GitCommitHorizontal className="w-3.5 h-3.5" aria-hidden="true" />v{prd.version}
                      </span>
                    </div>
                    <h3 className="text-base font-semibold text-slate-100 mt-1">{prd.title}</h3>
                  </div>

                  <span
                    className={`text-xs px-2.5 py-1 rounded-md font-medium border ${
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

                {/* Open Stakeholder Conflicts Banner */}
                {openConflicts.map((cf) => (
                  <div
                    key={cf.id}
                    className="p-3.5 rounded-lg bg-rose-950/35 border border-rose-500/40 flex flex-wrap items-center justify-between gap-3"
                  >
                    <div className="flex items-start gap-2.5 text-xs text-rose-200">
                      <AlertOctagon className="w-4 h-4 text-rose-400 shrink-0 mt-0.5" aria-hidden="true" />
                      <div>
                        <div className="font-semibold">
                          Stakeholder Conflict #{cf.id} ({cf.topic})
                        </div>
                        <p className="text-rose-300 mt-0.5">{cf.description}</p>
                      </div>
                    </div>
                    <button
                      type="button"
                      disabled={!canApprovePRD}
                      onClick={() => openConflictDialog(prd, cf)}
                      className="px-3 py-1.5 rounded-lg bg-rose-500 hover:bg-rose-400 text-slate-950 text-xs font-semibold cursor-pointer disabled:opacity-40"
                    >
                      Resolve Conflict
                    </button>
                  </div>
                ))}

                <div className="grid grid-cols-1 md:grid-cols-2 gap-4 text-xs">
                  <div className="p-3 rounded-lg bg-slate-950/60 border border-slate-800 space-y-1.5">
                    <h4 className="font-semibold text-slate-200">Problem &amp; Affected Users</h4>
                    <p className="text-slate-300">{prd.problem_statement}</p>
                    <p className="text-slate-400">
                      <strong>Users:</strong> {prd.affected_users}
                    </p>
                  </div>
                  <div className="p-3 rounded-lg bg-slate-950/60 border border-slate-800 space-y-1.5">
                    <h4 className="font-semibold text-slate-200">Proposed Solution</h4>
                    <p className="text-slate-300">{prd.proposed_solution}</p>
                  </div>
                </div>

                <div className="grid grid-cols-1 md:grid-cols-3 gap-3 text-xs">
                  <div className="p-3 rounded-lg bg-slate-950/50 border border-slate-800">
                    <h4 className="font-semibold text-slate-200 mb-1.5">Acceptance Criteria</h4>
                    <ul className="list-disc pl-4 space-y-1 text-slate-300">
                      {prd.acceptance_criteria.map((ac, i) => (
                        <li key={i}>{ac}</li>
                      ))}
                    </ul>
                  </div>
                  <div className="p-3 rounded-lg bg-slate-950/50 border border-slate-800">
                    <h4 className="font-semibold text-slate-200 mb-1.5">Success Metrics</h4>
                    <ul className="list-disc pl-4 space-y-1 text-slate-300">
                      {prd.success_metrics.map((m, i) => (
                        <li key={i}>{m}</li>
                      ))}
                    </ul>
                  </div>
                  <div className="p-3 rounded-lg bg-slate-950/50 border border-slate-800">
                    <h4 className="font-semibold text-slate-200 mb-1.5">Edge Cases &amp; Alternatives</h4>
                    <ul className="list-disc pl-4 space-y-1 text-slate-300">
                      {prd.edge_cases.map((ec, i) => (
                        <li key={`ec-${i}`}>{ec}</li>
                      ))}
                      {prd.alternatives.map((alt, i) => (
                        <li key={`alt-${i}`} className="text-slate-400">
                          Alt: {alt}
                        </li>
                      ))}
                    </ul>
                  </div>
                </div>

                {/* Claims Ledger */}
                {prd.claims.length > 0 && (
                  <div className="space-y-1.5">
                    <h4 className="text-xs font-semibold text-slate-300">Requirement Claims Ledger</h4>
                    <ul className="space-y-1.5">
                      {prd.claims.map((c) => (
                        <li
                          key={c.id}
                          className="p-2 rounded bg-slate-950/70 border border-slate-800 text-xs flex flex-wrap items-center justify-between gap-2"
                        >
                          <div>
                            <span className="font-mono text-slate-400 mr-2">[{c.topic}]</span>
                            <span className="text-slate-200">{c.claim_text}</span>
                            <span className="text-slate-500 ml-2">
                              — {c.author} ({c.author_role})
                            </span>
                          </div>
                          <span
                            className={`px-1.5 py-0.5 rounded text-[11px] font-medium ${
                              c.status === 'agreed'
                                ? 'bg-emerald-500/15 text-emerald-300'
                                : c.status === 'disputed'
                                ? 'bg-rose-500/15 text-rose-300'
                                : c.status === 'superseded'
                                ? 'bg-slate-800 text-slate-500 line-through'
                                : 'bg-sky-500/15 text-sky-300'
                            }`}
                          >
                            {c.status}
                          </span>
                        </li>
                      ))}
                    </ul>
                  </div>
                )}

                {/* Stakeholder Approval Actions */}
                {prd.status !== 'approved' && (
                  <div className="pt-3 border-t border-slate-800 flex flex-wrap items-center gap-2">
                    <button
                      type="button"
                      disabled={!canApprovePRD || openConflicts.length > 0 || busyId === prd.id}
                      onClick={async () => {
                        setBusyId(prd.id);
                        try {
                          await onApprovePRD(prd.id, 'approved', 'Approved for engineering execution');
                        } finally {
                          setBusyId(null);
                        }
                      }}
                      className="inline-flex items-center gap-1.5 px-3.5 py-1.5 rounded-lg bg-emerald-500 hover:bg-emerald-400 text-slate-950 text-xs font-semibold cursor-pointer disabled:opacity-40"
                    >
                      <CheckCircle2 className="w-3.5 h-3.5" aria-hidden="true" />
                      Approve PRD &amp; Create Ticket
                    </button>
                    <button
                      type="button"
                      disabled={!canApprovePRD || busyId === prd.id}
                      onClick={async () => {
                        setBusyId(prd.id);
                        try {
                          await onApprovePRD(prd.id, 'changes_requested', 'Needs further refinement');
                        } finally {
                          setBusyId(null);
                        }
                      }}
                      className="px-3 py-1.5 rounded-lg bg-slate-800 hover:bg-slate-700 text-slate-200 border border-slate-700 text-xs font-medium cursor-pointer disabled:opacity-40"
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

      {/* Native Accessible Modal <dialog> for Conflict Resolution */}
      <dialog
        ref={dialogRef}
        aria-labelledby="conflict-dialog-title"
        onClose={() => setSelectedConflict(null)}
        className="m-auto max-w-xl w-full rounded-2xl bg-slate-900 text-slate-100 border border-slate-700 p-6 shadow-2xl"
      >
        {selectedConflict && (
          <form onSubmit={submitConflictResolution} className="space-y-4">
            <h1 id="conflict-dialog-title" className="text-base font-semibold text-slate-100">
              Resolve Stakeholder Conflict ({selectedConflict.conflict.topic})
            </h1>
            <p className="text-xs text-slate-300">{selectedConflict.conflict.description}</p>

            <fieldset className="space-y-2">
              <legend className="text-xs font-medium text-slate-300 mb-1">
                Select which requirement should remain agreed:
              </legend>

              {claimA && (
                <label className="flex items-start gap-2.5 p-3 rounded-lg bg-slate-950 border border-slate-800 cursor-pointer text-xs">
                  <input
                    type="radio"
                    name="winningClaim"
                    checked={winningClaimId === claimA.id}
                    onChange={() => setWinningClaimId(claimA.id)}
                    className="mt-0.5"
                  />
                  <div>
                    <div className="font-semibold text-emerald-300">
                      Keep Existing Claim #{claimA.id} ({claimA.author})
                    </div>
                    <div className="text-slate-200 mt-0.5">{claimA.claim_text}</div>
                  </div>
                </label>
              )}

              {claimB && (
                <label className="flex items-start gap-2.5 p-3 rounded-lg bg-slate-950 border border-slate-800 cursor-pointer text-xs">
                  <input
                    type="radio"
                    name="winningClaim"
                    checked={winningClaimId === claimB.id}
                    onChange={() => setWinningClaimId(claimB.id)}
                    className="mt-0.5"
                  />
                  <div>
                    <div className="font-semibold text-amber-300">
                      Adopt New Claim #{claimB.id} ({claimB.author})
                    </div>
                    <div className="text-slate-200 mt-0.5">{claimB.claim_text}</div>
                  </div>
                </label>
              )}

              <label className="flex items-start gap-2.5 p-3 rounded-lg bg-slate-950 border border-slate-800 cursor-pointer text-xs">
                <input
                  type="radio"
                  name="winningClaim"
                  checked={winningClaimId === null}
                  onChange={() => setWinningClaimId(null)}
                  className="mt-0.5"
                />
                <div>
                  <div className="font-semibold text-sky-300">Custom Compromise Requirement</div>
                  <div className="text-slate-400 mt-0.5">Supersedes both with your resolution note below.</div>
                </div>
              </label>
            </fieldset>

            <div>
              <label htmlFor="conflict-resolution-note" className="block text-xs font-medium text-slate-300 mb-1">
                Resolution Rationale
              </label>
              <textarea
                id="conflict-resolution-note"
                rows={2}
                required
                value={resolutionNote}
                onChange={(e) => setResolutionNote(e.target.value)}
                placeholder="Explain the stakeholder decision for the audit log..."
                className="w-full px-3 py-2 rounded-lg bg-slate-950 border border-slate-700 text-xs text-slate-100"
              />
            </div>

            <div className="flex justify-end gap-2 pt-2">
              <button
                type="button"
                autoFocus
                onClick={closeConflictDialog}
                className="px-3 py-1.5 rounded-lg bg-slate-800 hover:bg-slate-700 text-slate-200 text-xs font-medium cursor-pointer"
              >
                Cancel
              </button>
              <button
                type="submit"
                disabled={busyId !== null}
                className="px-4 py-1.5 rounded-lg bg-sky-500 hover:bg-sky-400 text-slate-950 text-xs font-semibold cursor-pointer"
              >
                Confirm Decision
              </button>
            </div>
          </form>
        )}
      </dialog>
    </div>
  );
}
