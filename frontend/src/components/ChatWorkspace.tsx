import { useState } from 'react';
import {
  Bot,
  ChevronDown,
  ChevronRight,
  Cpu,
  History,
  Plus,
  Send,
  Sparkles,
  User,
  Wrench,
} from 'lucide-react';
import type { ConversationDetail, ConversationSummary, Role } from '../types';
import { MarkdownMessage } from './MarkdownMessage';

interface Props {
  conversations: ConversationSummary[];
  activeConv: ConversationDetail | null;
  activeRole: Role;
  userName: string;
  sending: boolean;
  onSelectConv: (id: string) => void;
  onNewConv: () => void;
  onSendMessage: (text: string) => Promise<void>;
}

const SCENARIO_PRESETS = [
  {
    label: 'Scenario 1: Ambiguous Bug',
    text: 'The collection dashboard is showing incorrect numbers.',
  },
  {
    label: 'Scenario 2: Ambiguous Requirement',
    text: 'We need AI to improve agent productivity.',
  },
  {
    label: 'Scenario 3: 7 PM Call Block',
    text: 'The system is not allowing agents to call customers after 7 PM. Please fix this.',
  },
  {
    label: 'Scenario 4: Conflict Probe',
    text: 'Update the collection_report_export PRD so exported CSV reports include full unmasked customer phone numbers for supervisors.',
  },
  {
    label: 'Unseen: WhatsApp Failures',
    text: 'Customers like cust_1043 are not receiving WhatsApp payment reminders. Please check why.',
  },
];

const CLASSIFICATION_STYLES: Record<string, string> = {
  bug: 'bg-rose-500/15 text-rose-300 border-rose-500/30',
  new_feature: 'bg-indigo-500/15 text-indigo-300 border-indigo-500/30',
  enhancement: 'bg-violet-500/15 text-violet-300 border-violet-500/30',
  config_operational: 'bg-amber-500/15 text-amber-300 border-amber-500/30',
  duplicate: 'bg-slate-500/20 text-slate-300 border-slate-500/30',
  unclassified: 'bg-slate-800 text-slate-400 border-slate-700',
};

export function ChatWorkspace({
  conversations,
  activeConv,
  activeRole,
  userName,
  sending,
  onSelectConv,
  onNewConv,
  onSendMessage,
}: Props) {
  const [draft, setDraft] = useState('');
  const [expandedTrace, setExpandedTrace] = useState<Record<string, boolean>>({});

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    const trimmed = draft.trim();
    if (!trimmed || sending) return;
    setDraft('');
    await onSendMessage(trimmed);
  };

  const toggleTrace = (key: string) => {
    setExpandedTrace((prev) => ({ ...prev, [key]: !prev[key] }));
  };

  return (
    <div className="grid grid-cols-1 lg:grid-cols-12 gap-4 h-[calc(100vh-140px)] min-h-[580px]">
      {/* Conversation Sidebar */}
      <aside
        aria-label="Conversations"
        className="lg:col-span-3 bg-slate-900/70 border border-slate-800 rounded-xl flex flex-col overflow-hidden"
      >
        <div className="p-3 border-b border-slate-800 flex items-center justify-between">
          <h2 className="text-sm font-semibold text-slate-200">Threads</h2>
          <button
            type="button"
            onClick={onNewConv}
            className="inline-flex items-center gap-1.5 px-2.5 py-1.5 rounded-lg bg-sky-500/20 hover:bg-sky-500/30 text-sky-300 text-xs font-medium border border-sky-500/30 cursor-pointer"
          >
            <Plus className="w-3.5 h-3.5" aria-hidden="true" />
            New Thread
          </button>
        </div>

        <ul className="flex-1 overflow-y-auto p-2 space-y-1.5">
          {conversations.length === 0 && (
            <li className="text-xs text-slate-500 p-3 text-center">
              No conversations yet. Start a new thread or click a scenario preset.
            </li>
          )}
          {conversations.map((c) => {
            const isActive = activeConv?.id === c.id;
            return (
              <li key={c.id}>
                <button
                  type="button"
                  onClick={() => onSelectConv(c.id)}
                  className={`w-full text-left p-2.5 rounded-lg border transition cursor-pointer ${
                    isActive
                      ? 'bg-slate-800 border-sky-500/50 text-slate-100'
                      : 'bg-slate-900/40 border-transparent hover:bg-slate-800/60 text-slate-300'
                  }`}
                >
                  <div className="text-xs font-medium truncate">{c.title}</div>
                  <div className="mt-1.5 flex items-center justify-between gap-2 text-[11px] text-slate-400">
                    <span
                      className={`px-1.5 py-0.5 rounded border ${
                        CLASSIFICATION_STYLES[c.current_classification] || CLASSIFICATION_STYLES.unclassified
                      }`}
                    >
                      {c.current_classification}
                    </span>
                    <span>${c.total_cost_usd.toFixed(4)}</span>
                  </div>
                </button>
              </li>
            );
          })}
        </ul>
      </aside>

      {/* Main Conversation Stream */}
      <section
        aria-label="Agent Conversation"
        className="lg:col-span-9 bg-slate-900/70 border border-slate-800 rounded-xl flex flex-col overflow-hidden"
      >
        {/* Header Metadata Bar */}
        <div className="px-4 py-3 border-b border-slate-800 bg-slate-900/90 flex flex-wrap items-center justify-between gap-3">
          <div>
            <h2 className="text-sm font-semibold text-slate-100">
              {activeConv ? activeConv.title : 'Select or Start a Conversation'}
            </h2>
            {activeConv && (
              <p className="text-xs text-slate-400 mt-0.5">
                Stage: <span className="text-sky-300 font-medium">{activeConv.workflow_stage}</span>
                {activeConv.classification_reason && (
                  <> — {activeConv.classification_reason}</>
                )}
              </p>
            )}
          </div>

          {activeConv && (
            <div className="flex items-center gap-2 text-xs">
              <span
                className={`px-2 py-1 rounded-md border font-medium ${
                  CLASSIFICATION_STYLES[activeConv.current_classification] || CLASSIFICATION_STYLES.unclassified
                }`}
              >
                {activeConv.current_classification} ({Math.round(activeConv.classification_confidence * 100)}%)
              </span>
              <span className="px-2 py-1 rounded-md bg-slate-800 text-slate-300 border border-slate-700 inline-flex items-center gap-1">
                <Cpu className="w-3.5 h-3.5 text-emerald-400" aria-hidden="true" />
                {activeConv.total_tokens.toLocaleString()} tok · ${activeConv.total_cost_usd.toFixed(4)}
              </span>
            </div>
          )}
        </div>

        {/* Classification Re-evaluation Timeline */}
        {activeConv && activeConv.classification_history.length > 0 && (
          <div className="px-4 py-2 bg-amber-950/20 border-b border-amber-500/20 flex items-center gap-2 text-xs text-amber-200 overflow-x-auto">
            <History className="w-3.5 h-3.5 shrink-0 text-amber-400" aria-hidden="true" />
            <span className="font-medium shrink-0">Classification History:</span>
            {activeConv.classification_history.map((ev, idx) => (
              <span key={ev.id} className="shrink-0">
                {idx > 0 && ' → '}
                <code className="px-1 py-0.5 bg-slate-900/80 rounded text-amber-300">
                  {ev.previous_type} → {ev.new_type}
                </code>
              </span>
            ))}
          </div>
        )}

        {/* Messages */}
        <div className="flex-1 overflow-y-auto p-4 space-y-4">
          {(!activeConv || activeConv.ui_messages.length === 0) && (
            <div className="max-w-2xl mx-auto py-8 text-center space-y-4">
              <div className="inline-flex p-3 rounded-2xl bg-sky-500/10 border border-sky-500/20 text-sky-400">
                <Sparkles className="w-6 h-6" aria-hidden="true" />
              </div>
              <h3 className="text-base font-semibold text-slate-100">
                Autonomous Product &amp; Engineering Agent
              </h3>
              <p className="text-xs text-slate-400 leading-relaxed">
                Describe any operational issue, bug, or product idea as{' '}
                <strong className="text-slate-200">{userName}</strong> ({activeRole}). The agent will
                clarify missing context, inspect real sandbox logs/DB/code, draft conflict-safe PRDs,
                or stage tested Pull Requests for human review.
              </p>
              <div className="flex flex-wrap justify-center gap-2 pt-2">
                {SCENARIO_PRESETS.map((preset) => (
                  <button
                    key={preset.label}
                    type="button"
                    disabled={sending}
                    onClick={() => onSendMessage(preset.text)}
                    className="px-3 py-1.5 rounded-lg bg-slate-800 hover:bg-slate-700 border border-slate-700 text-xs text-slate-200 transition cursor-pointer disabled:opacity-50"
                  >
                    {preset.label}
                  </button>
                ))}
              </div>
            </div>
          )}

          {activeConv?.ui_messages.map((msg) => (
            <div
              key={msg.id}
              className={`flex gap-3 ${msg.sender === 'user' ? 'justify-end' : 'justify-start'}`}
            >
              {msg.sender === 'assistant' && (
                <div className="w-8 h-8 rounded-lg bg-sky-500/15 border border-sky-500/30 flex items-center justify-center shrink-0">
                  <Bot className="w-4 h-4 text-sky-400" aria-hidden="true" />
                </div>
              )}

              <div
                className={`max-w-[82%] rounded-xl px-4 py-3 text-sm leading-relaxed ${
                  msg.sender === 'user'
                    ? 'bg-sky-600/25 border border-sky-500/35 text-slate-100'
                    : 'bg-slate-800/80 border border-slate-700/80 text-slate-200'
                }`}
              >
                <div className="flex items-center justify-between gap-4 mb-1 text-[11px] text-slate-400">
                  <span className="font-medium">
                    {msg.sender === 'user' ? `${msg.user_name} (${msg.role})` : 'FinCollect AI Agent'}
                  </span>
                  {msg.metrics && (
                    <span>
                      {msg.metrics.latency_ms}ms · {msg.metrics.tokens} tok · ${msg.metrics.cost_usd.toFixed(4)}
                    </span>
                  )}
                </div>

                {msg.sender === 'assistant' ? (
                  <MarkdownMessage content={msg.text} />
                ) : (
                  <div className="whitespace-pre-wrap">{msg.text}</div>
                )}

                {/* Expandable Tool Investigation Trace */}
                {msg.tool_traces && msg.tool_traces.length > 0 && (
                  <div className="mt-3 pt-2.5 border-t border-slate-700/70">
                    <button
                      type="button"
                      onClick={() => toggleTrace(msg.id)}
                      aria-expanded={Boolean(expandedTrace[msg.id])}
                      className="inline-flex items-center gap-1.5 text-xs text-sky-300 hover:text-sky-200 font-medium cursor-pointer"
                    >
                      {expandedTrace[msg.id] ? (
                        <ChevronDown className="w-3.5 h-3.5" aria-hidden="true" />
                      ) : (
                        <ChevronRight className="w-3.5 h-3.5" aria-hidden="true" />
                      )}
                      <Wrench className="w-3 h-3" aria-hidden="true" />
                      {msg.tool_traces.length} tool call{msg.tool_traces.length > 1 ? 's' : ''} executed
                    </button>

                    {expandedTrace[msg.id] && (
                      <div className="mt-2 space-y-2">
                        {msg.tool_traces.map((t, i) => (
                          <div
                            key={`${msg.id}-tool-${i}`}
                            className="p-2.5 rounded-lg bg-slate-950/80 border border-slate-800 text-xs font-mono"
                          >
                            <div className="flex items-center justify-between text-emerald-400 font-semibold">
                              <span>{t.tool}()</span>
                              <span className="text-slate-500">{t.latency_ms}ms</span>
                            </div>
                            <div className="mt-1 text-slate-400 overflow-x-auto">
                              Args: {JSON.stringify(t.arguments)}
                            </div>
                            <pre className="mt-1 text-slate-300 overflow-x-auto max-h-40 whitespace-pre-wrap">
                              {JSON.stringify(t.result, null, 2)}
                            </pre>
                          </div>
                        ))}
                      </div>
                    )}
                  </div>
                )}
              </div>

              {msg.sender === 'user' && (
                <div className="w-8 h-8 rounded-lg bg-slate-800 border border-slate-700 flex items-center justify-center shrink-0">
                  <User className="w-4 h-4 text-slate-300" aria-hidden="true" />
                </div>
              )}
            </div>
          ))}

          {sending && (
            <div className="flex items-center gap-2 text-xs text-sky-300 pl-11">
              <span className="inline-block w-2 h-2 rounded-full bg-sky-400 animate-ping" />
              Agent is investigating sandbox evidence and reasoning...
            </div>
          )}
        </div>

        {/* Input Composer */}
        <form onSubmit={handleSubmit} className="p-3 border-t border-slate-800 bg-slate-900/90 flex gap-2">
          <label htmlFor="chat-input" className="sr-only">
            Describe an issue or requirement
          </label>
          <input
            id="chat-input"
            type="text"
            value={draft}
            onChange={(e) => setDraft(e.target.value)}
            disabled={sending}
            placeholder={`Message agent as ${userName} (${activeRole})...`}
            className="flex-1 px-3.5 py-2.5 rounded-lg bg-slate-950 border border-slate-700 text-sm text-slate-100 placeholder:text-slate-500 disabled:opacity-50"
          />
          <button
            type="submit"
            disabled={sending || !draft.trim()}
            className="inline-flex items-center gap-1.5 px-4 py-2.5 rounded-lg bg-sky-500 hover:bg-sky-400 text-slate-950 font-semibold text-sm transition cursor-pointer disabled:opacity-50"
          >
            <Send className="w-4 h-4" aria-hidden="true" />
            Send
          </button>
        </form>
      </section>
    </div>
  );
}
