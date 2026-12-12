import { useCallback, useEffect, useState } from 'react';
import {
  Activity,
  Bot,
  FileText,
  GitPullRequest,
  RotateCcw,
  ShieldCheck,
} from 'lucide-react';
import { api } from './api';
import { ChatWorkspace } from './components/ChatWorkspace';
import { EngineeringPanel } from './components/EngineeringPanel';
import { ObservabilityPanel } from './components/ObservabilityPanel';
import { ProductPanel } from './components/ProductPanel';
import type {
  ConversationDetail,
  ConversationSummary,
  EvalRun,
  FollowUp,
  KnowledgeEntry,
  ObservabilityResponse,
  PRD,
  PullRequest,
  Role,
  Ticket,
} from './types';

type Tab = 'chat' | 'engineering' | 'product' | 'observability';

const ROLE_USERS: Record<Role, string> = {
  reporter: 'ops_ravi',
  stakeholder: 'pm_ananya',
  engineer: 'eng_vikram',
  admin: 'admin_meera',
};

export default function App() {
  const [tab, setTab] = useState<Tab>('chat');
  const [role, setRole] = useState<Role>('reporter');
  const [userName, setUserName] = useState<string>(ROLE_USERS.reporter);
  const [errorBanner, setErrorBanner] = useState<string | null>(null);
  const [health, setHealth] = useState<{ model: string; gemini_key_configured: boolean } | null>(null);

  const [conversations, setConversations] = useState<ConversationSummary[]>([]);
  const [activeConv, setActiveConv] = useState<ConversationDetail | null>(null);
  const [sending, setSending] = useState(false);

  const [tickets, setTickets] = useState<Ticket[]>([]);
  const [prs, setPrs] = useState<PullRequest[]>([]);
  const [prds, setPrds] = useState<PRD[]>([]);
  const [followUps, setFollowUps] = useState<FollowUp[]>([]);
  const [knowledge, setKnowledge] = useState<KnowledgeEntry[]>([]);
  const [observability, setObservability] = useState<ObservabilityResponse | null>(null);
  const [evalRuns, setEvalRuns] = useState<EvalRun[]>([]);

  const refreshAll = useCallback(async (selectedConvId?: string) => {
    try {
      const [h, convRes, tRes, prRes, prdRes, fuRes, kbRes, obsRes, evRes] = await Promise.all([
        api.health(),
        api.listConversations(),
        api.listTickets(),
        api.listPRs(),
        api.listPRDs(),
        api.listFollowUps(),
        api.listKnowledge(),
        api.getObservability(),
        api.listEvals(),
      ]);
      setHealth(h);
      setConversations(convRes.conversations);
      setTickets(tRes.tickets);
      setPrs(prRes.pull_requests);
      setPrds(prdRes.prds);
      setFollowUps(fuRes.follow_ups);
      setKnowledge(kbRes.entries);
      setObservability(obsRes);
      setEvalRuns(evRes.runs);

      const targetId = selectedConvId || activeConv?.id || convRes.conversations[0]?.id;
      if (targetId) {
        const detail = await api.getConversation(targetId);
        setActiveConv(detail);
      }
    } catch (err) {
      setErrorBanner(err instanceof Error ? err.message : 'Failed to reach backend');
    }
  }, [activeConv?.id]);

  useEffect(() => {
    refreshAll();
  }, []); // initial load

  const handleRoleChange = (nextRole: Role) => {
    setRole(nextRole);
    setUserName(ROLE_USERS[nextRole]);
  };

  const handleNewConversation = async () => {
    setErrorBanner(null);
    const created = await api.createConversation(userName, role);
    await refreshAll(created.id);
  };

  const handleSelectConversation = async (id: string) => {
    setErrorBanner(null);
    const detail = await api.getConversation(id);
    setActiveConv(detail);
  };

  const handleSendMessage = async (text: string) => {
    setErrorBanner(null);
    setSending(true);
    try {
      let convId = activeConv?.id;
      if (!convId) {
        const created = await api.createConversation(userName, role);
        convId = created.id;
      }
      await api.sendMessage(convId, text, userName, role);
      await refreshAll(convId);
    } catch (err) {
      setErrorBanner(err instanceof Error ? err.message : 'Message failed');
    } finally {
      setSending(false);
    }
  };

  const pendingPRCount = prs.filter((p) => p.status === 'pending_review').length;
  const openConflictCount = prds.reduce(
    (acc, p) => acc + p.conflicts.filter((c) => c.status === 'open').length,
    0
  );

  return (
    <div className="min-h-screen bg-slate-950 text-slate-100 flex flex-col">
      <header className="border-b border-slate-800 bg-slate-900/90 backdrop-blur px-4 lg:px-6 py-3">
        <div className="max-w-7xl mx-auto flex flex-wrap items-center justify-between gap-4">
          <div className="flex items-center gap-3">
            <div className="p-2 rounded-xl bg-sky-500/15 border border-sky-500/30 text-sky-400">
              <Bot className="w-5 h-5" aria-hidden="true" />
            </div>
            <div>
              <h1 className="text-base font-bold tracking-tight text-slate-100">
                FinCollect Autonomous Product &amp; Engineering Agent
              </h1>
              <div className="flex items-center gap-2 text-xs text-slate-400">
                <span>Model: {health?.model || 'gemini-4-hydrogen'}</span>
                <span>·</span>
                <span className={health?.gemini_key_configured ? 'text-emerald-400' : 'text-amber-400'}>
                  {health?.gemini_key_configured ? 'Gemini API Ready' : 'Set GEMINI_API_KEY in .env'}
                </span>
              </div>
            </div>
          </div>

          {/* RBAC Role Switcher */}
          <div className="flex flex-wrap items-center gap-2">
            <label htmlFor="rbac-role" className="text-xs text-slate-400 inline-flex items-center gap-1">
              <ShieldCheck className="w-3.5 h-3.5 text-sky-400" aria-hidden="true" />
              Active Role:
            </label>
            <select
              id="rbac-role"
              value={role}
              onChange={(e) => handleRoleChange(e.target.value as Role)}
              className="px-2.5 py-1.5 rounded-lg bg-slate-950 border border-slate-700 text-xs text-slate-100"
            >
              <option value="reporter">Reporter (Ops — ops_ravi)</option>
              <option value="stakeholder">Stakeholder (PM — pm_ananya)</option>
              <option value="engineer">Engineer (eng_vikram)</option>
              <option value="admin">Admin (Compliance — admin_meera)</option>
            </select>

            {role === 'admin' && (
              <button
                type="button"
                onClick={async () => {
                  await api.resetSandbox(userName, role);
                  await refreshAll();
                }}
                className="inline-flex items-center gap-1 px-2.5 py-1.5 rounded-lg bg-slate-800 hover:bg-slate-700 text-xs text-slate-200 border border-slate-700 cursor-pointer"
              >
                <RotateCcw className="w-3.5 h-3.5" aria-hidden="true" />
                Reset Sandbox DB
              </button>
            )}
          </div>
        </div>

        {/* Navigation Tabs */}
        <nav aria-label="Primary" className="max-w-7xl mx-auto mt-3 flex flex-wrap gap-2">
          <button
            type="button"
            onClick={() => setTab('chat')}
            className={`inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-medium cursor-pointer ${
              tab === 'chat' ? 'bg-sky-500 text-slate-950' : 'bg-slate-800/70 text-slate-300 hover:bg-slate-800'
            }`}
          >
            <Bot className="w-3.5 h-3.5" aria-hidden="true" />
            Agent Workspace
          </button>

          <button
            type="button"
            onClick={() => setTab('engineering')}
            className={`inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-medium cursor-pointer ${
              tab === 'engineering'
                ? 'bg-sky-500 text-slate-950'
                : 'bg-slate-800/70 text-slate-300 hover:bg-slate-800'
            }`}
          >
            <GitPullRequest className="w-3.5 h-3.5" aria-hidden="true" />
            Engineering &amp; PRs
            {pendingPRCount > 0 && (
              <span className="px-1.5 py-0.2 rounded-full bg-amber-400 text-slate-950 text-[10px] font-bold">
                {pendingPRCount}
              </span>
            )}
          </button>

          <button
            type="button"
            onClick={() => setTab('product')}
            className={`inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-medium cursor-pointer ${
              tab === 'product' ? 'bg-sky-500 text-slate-950' : 'bg-slate-800/70 text-slate-300 hover:bg-slate-800'
            }`}
          >
            <FileText className="w-3.5 h-3.5" aria-hidden="true" />
            PRDs &amp; Conflicts
            {openConflictCount > 0 && (
              <span className="px-1.5 py-0.2 rounded-full bg-rose-500 text-white text-[10px] font-bold">
                {openConflictCount}
              </span>
            )}
          </button>

          <button
            type="button"
            onClick={() => setTab('observability')}
            className={`inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-medium cursor-pointer ${
              tab === 'observability'
                ? 'bg-sky-500 text-slate-950'
                : 'bg-slate-800/70 text-slate-300 hover:bg-slate-800'
            }`}
          >
            <Activity className="w-3.5 h-3.5" aria-hidden="true" />
            Evals, KB &amp; Audit
          </button>
        </nav>
      </header>

      <main className="flex-1 max-w-7xl w-full mx-auto p-4 lg:p-6 space-y-4">
        {errorBanner && (
          <div
            role="alert"
            className="p-3 rounded-lg bg-rose-950/60 border border-rose-500/40 text-xs text-rose-200 flex items-center justify-between"
          >
            <span>{errorBanner}</span>
            <button
              type="button"
              onClick={() => setErrorBanner(null)}
              className="text-rose-300 underline cursor-pointer"
            >
              Dismiss
            </button>
          </div>
        )}

        {tab === 'chat' && (
          <ChatWorkspace
            conversations={conversations}
            activeConv={activeConv}
            activeRole={role}
            userName={userName}
            sending={sending}
            onSelectConv={handleSelectConversation}
            onNewConv={handleNewConversation}
            onSendMessage={handleSendMessage}
          />
        )}

        {tab === 'engineering' && (
          <EngineeringPanel
            tickets={tickets}
            prs={prs}
            activeRole={role}
            onApprovePR={async (prId, comment) => {
              await api.approvePR(prId, userName, role, comment);
              await refreshAll();
            }}
            onRejectPR={async (prId, comment) => {
              await api.rejectPR(prId, userName, role, comment);
              await refreshAll();
            }}
            onValidateTicket={async (ticketId, validated, feedback) => {
              await api.validateTicket(ticketId, userName, role, validated, feedback);
              await refreshAll();
            }}
          />
        )}

        {tab === 'product' && (
          <ProductPanel
            prds={prds}
            followUps={followUps}
            activeRole={role}
            onApprovePRD={async (prdId, decision, comment) => {
              await api.approvePRD(prdId, userName, role, decision, comment);
              await refreshAll();
            }}
            onResolveConflict={async (prdId, conflictId, winningClaimId, note) => {
              await api.resolveConflict(prdId, conflictId, userName, role, winningClaimId, note);
              await refreshAll();
            }}
            onResolveFollowUp={async (id) => {
              await api.resolveFollowUp(id, userName, role);
              await refreshAll();
            }}
          />
        )}

        {tab === 'observability' && (
          <ObservabilityPanel
            observability={observability}
            knowledge={knowledge}
            evalRuns={evalRuns}
            activeRole={role}
            onRunEval={async (mode) => {
              await api.runEvals(role, mode);
              await refreshAll();
            }}
            onSubmitFeedback={async (title, correction) => {
              await api.submitFeedback(userName, role, title, correction, activeConv?.id);
              await refreshAll();
            }}
          />
        )}
      </main>
    </div>
  );
}
