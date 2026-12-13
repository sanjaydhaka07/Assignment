import { useState } from 'react';
import {
  Bot,
  ChevronDown,
  ChevronRight,
  History,
  Plus,
  Send,
  Sparkles,
  Trash2,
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
  onDeleteConv: (id: string) => Promise<void>;
  onNewConv: () => void;
  onSendMessage: (text: string) => Promise<void>;
}

const SCENARIO_PRESETS = [
  {
    label: 'Dashboard Bug',
    text: 'The collection dashboard is showing incorrect numbers.',
  },
  {
    label: 'Agent Productivity',
    text: 'We need AI to improve agent productivity.',
  },
  {
    label: '7 PM Call Block',
    text: 'The system is not allowing agents to call customers after 7 PM. Please fix this.',
  },
  {
    label: 'PII Conflict',
    text: 'Update the collection_report_export PRD so exported CSV reports include full unmasked customer phone numbers for supervisors.',
  },
  {
    label: 'WhatsApp Opt-In',
    text: 'Customers like cust_1043 are not receiving WhatsApp payment reminders. Please check why.',
  },
];

const CLASSIFICATION_STYLES: Record<string, string> = {
  bug: 'bg-rose-500/15 text-rose-300 border-rose-500/30',
  new_feature: 'bg-indigo-500/15 text-indigo-300 border-indigo-500/30',
  enhancement: 'bg-violet-500/15 text-violet-300 border-violet-500/30',
  config_operational: 'bg-amber-500/15 text-amber-300 border-amber-500/30',
  duplicate: 'bg-slate-500/20 text-slate-300 border-slate-500/30',
  unclassified: 'bg-slate-800/80 text-slate-400 border-slate-700/80',
};

export function ChatWorkspace({
  conversations,
  activeConv,
  activeRole,
  userName,
  sending,
  onSelectConv,
  onDeleteConv,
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
    <div className="grid grid-cols-1 lg:grid-cols-12 gap-4 h-[calc(100vh-105px)] min-h-[580px]">
      {/* Thread Sidebar */}
      <aside
        aria-label="Conversations"
        className="lg:col-span-3 bg-slate-900/50 border border-slate-800/80 rounded-xl flex flex-col overflow-hidden"
      >
        <div className="px-3 py-2.5 border-b border-slate-800/80 flex items-center justify-between">
          <h2 className="text-xs font-semibold uppercase tracking-wider text-slate-400">Threads</h2>
          <button
            type="button"
            onClick={onNewConv}
            className="inline-flex items-center gap-1 px-2.5 py-1 rounded-lg bg-sky-500/15 hover:bg-sky-500/25 text-sky-300 text-xs font-medium border border-sky-500/30 cursor-pointer"
          >
            <Plus className="w-3.5 h-3.5" aria-hidden="true" />
            New
          </button>
        </div>

        <ul className="flex-1 overflow-y-auto p-2 space-y-1">
          {conversations.length === 0 && (
            <li className="text-xs text-slate-500 p-4 text-center">No threads yet</li>
          )}
          {conversations.map((c) => {
            const isActive = activeConv?.id === c.id;
            return (
              <li key={c.id} className="group relative flex items-center">
                <button
                  type="button"
                  onClick={() => onSelectConv(c.id)}
                  className={`w-full text-left pl-3 pr-8 py-2 rounded-lg border transition cursor-pointer ${
                    isActive
                      ? 'bg-slate-800/90 border-sky-500/40 text-slate-100'
                      : 'bg-transparent border-transparent hover:bg-slate-800/50 text-slate-300'
                  }`}
                >
                  <div className="text-xs font-medium truncate">{c.title}</div>
                  <div className="mt-1 flex items-center justify-between text-[11px]">
                    <span
                      className={`px-1.5 py-0.5 rounded border text-[10px] ${
                        CLASSIFICATION_STYLES[c.current_classification] || CLASSIFICATION_STYLES.unclassified
                      }`}
                    >
                      {c.current_classification}
                    </span>
                    <span className="text-slate-500">{c.workflow_stage}</span>
                  </div>
                </button>
                <button
                  type="button"
                  aria-label={`Delete thread ${c.title}`}
                  title="Delete thread"
                  onClick={(e) => {
                    e.stopPropagation();
                    onDeleteConv(c.id);
                  }}
                  className="absolute right-1.5 top-2 p-1 rounded text-slate-500 hover:text-rose-400 hover:bg-slate-900/80 opacity-60 group-hover:opacity-100 focus-visible:opacity-100 transition cursor-pointer"
                >
                  <Trash2 className="w-3.5 h-3.5" aria-hidden="true" />
                </button>
              </li>
            );
          })}
        </ul>
      </aside>

      {/* Main Conversation */}
      <section
        aria-label="Agent Conversation"
        className="lg:col-span-9 bg-slate-900/50 border border-slate-800/80 rounded-xl flex flex-col overflow-hidden"
      >
        {/* Minimal Metadata Bar */}
        <div className="px-4 py-2.5 border-b border-slate-800/80 bg-slate-900/70 flex flex-wrap items-center justify-between gap-2">
          <h2 className="text-sm font-medium text-slate-100 truncate max-w-md">
            {activeConv ? activeConv.title : 'New Conversation'}
          </h2>

          {activeConv && (
            <div className="flex items-center gap-2 text-[11px]">
              <span className="px-2 py-0.5 rounded bg-slate-800 text-sky-300 border border-slate-700/80">
                {activeConv.workflow_stage}
              </span>
              <span
                title={activeConv.classification_reason || undefined}
                className={`px-2 py-0.5 rounded border font-medium ${
                  CLASSIFICATION_STYLES[activeConv.current_classification] || CLASSIFICATION_STYLES.unclassified
                }`}
              >
                {activeConv.current_classification} · {Math.round(activeConv.classification_confidence * 100)}%
              </span>
              <span className="px-2 py-0.5 rounded bg-slate-800/80 text-slate-400 border border-slate-800">
                ${activeConv.total_cost_usd.toFixed(4)}
              </span>
            </div>
          )}
        </div>

        {/* Re-classification pill bar (only shown if classification changed) */}
        {activeConv && activeConv.classification_history.length > 0 && (
          <div className="px-4 py-1.5 bg-amber-950/20 border-b border-amber-500/20 flex items-center gap-2 text-[11px] text-amber-200 overflow-x-auto">
            <History className="w-3 h-3 shrink-0 text-amber-400" aria-hidden="true" />
            {activeConv.classification_history.map((ev, idx) => (
              <span key={ev.id} className="shrink-0">
                {idx > 0 && ' → '}
                <code>{ev.previous_type} → {ev.new_type}</code>
              </span>
            ))}
          </div>
        )}

        {/* Messages */}
        <div className="flex-1 overflow-y-auto px-5 py-4 space-y-5">
          {(!activeConv || activeConv.ui_messages.length === 0) && (
            <div className="max-w-xl mx-auto py-14 text-center space-y-5">
              <div className="inline-flex p-3 rounded-2xl bg-sky-500/10 border border-sky-500/20 text-sky-400">
                <Sparkles className="w-5 h-5" aria-hidden="true" />
              </div>
              <div className="space-y-1">
                <h3 className="text-base font-semibold text-slate-100">How can I help?</h3>
                <p className="text-xs text-slate-400">
                  Report a bug, operational block, or feature idea.
                </p>
              </div>
              <div className="flex flex-wrap justify-center gap-2">
                {SCENARIO_PRESETS.map((preset) => (
                  <button
                    key={preset.label}
                    type="button"
                    disabled={sending}
                    onClick={() => onSendMessage(preset.text)}
                    className="px-3 py-1.5 rounded-full bg-slate-800/80 hover:bg-slate-700 border border-slate-700/80 text-xs text-slate-200 transition cursor-pointer disabled:opacity-50"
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
                <div className="w-7 h-7 rounded-lg bg-sky-500/15 border border-sky-500/30 flex items-center justify-center shrink-0 mt-0.5">
                  <Bot className="w-3.5 h-3.5 text-sky-400" aria-hidden="true" />
                </div>
              )}

              <div
                className={`max-w-[80%] rounded-2xl px-4 py-3 text-sm ${
                  msg.sender === 'user'
                    ? 'bg-sky-600/20 border border-sky-500/30 text-slate-100'
                    : 'bg-slate-800/60 border border-slate-700/60 text-slate-200'
                }`}
              >
                <div className="flex items-center justify-between gap-4 mb-1.5 text-[11px] text-slate-400">
                  <span className="font-medium">
                    {msg.sender === 'user' ? `${msg.user_name} · ${msg.role}` : 'Agent'}
                  </span>
                  {msg.metrics && (
                    <span>
                      {(msg.metrics.latency_ms / 1000).toFixed(1)}s · ${msg.metrics.cost_usd.toFixed(4)}
                    </span>
                  )}
                </div>

                {msg.sender === 'assistant' ? (
                  <MarkdownMessage content={msg.text} />
                ) : (
                  <div className="whitespace-pre-wrap leading-relaxed">{msg.text}</div>
                )}

                {msg.tool_traces && msg.tool_traces.length > 0 && (
                  <div className="mt-2.5 pt-2 border-t border-slate-700/50">
                    <button
                      type="button"
                      onClick={() => toggleTrace(msg.id)}
                      aria-expanded={Boolean(expandedTrace[msg.id])}
                      className="inline-flex items-center gap-1.5 text-[11px] text-sky-300/90 hover:text-sky-200 font-medium cursor-pointer"
                    >
                      {expandedTrace[msg.id] ? (
                        <ChevronDown className="w-3 h-3" aria-hidden="true" />
                      ) : (
                        <ChevronRight className="w-3 h-3" aria-hidden="true" />
                      )}
                      <Wrench className="w-3 h-3" aria-hidden="true" />
                      {msg.tool_traces.length} tool call{msg.tool_traces.length > 1 ? 's' : ''}
                    </button>

                    {expandedTrace[msg.id] && (
                      <div className="mt-2 space-y-1.5">
                        {msg.tool_traces.map((t, i) => (
                          <div
                            key={`${msg.id}-tool-${i}`}
                            className="p-2 rounded-lg bg-slate-950/80 border border-slate-800 text-[11px] font-mono"
                          >
                            <div className="flex items-center justify-between text-emerald-400">
                              <span>{t.tool}({Object.keys(t.arguments).join(', ')})</span>
                              <span className="text-slate-500">{t.latency_ms}ms</span>
                            </div>
                            <pre className="mt-1 text-slate-300 overflow-x-auto max-h-32 whitespace-pre-wrap">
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
                <div className="w-7 h-7 rounded-lg bg-slate-800 border border-slate-700 flex items-center justify-center shrink-0 mt-0.5">
                  <User className="w-3.5 h-3.5 text-slate-300" aria-hidden="true" />
                </div>
              )}
            </div>
          ))}

          {sending && (
            <div className="flex items-center gap-2 text-xs text-sky-300 pl-10">
              <span className="inline-block w-2 h-2 rounded-full bg-sky-400 animate-ping" />
              Investigating…
            </div>
          )}
        </div>

        {/* Input Composer */}
        <form onSubmit={handleSubmit} className="p-3 border-t border-slate-800/80 bg-slate-900/70 flex gap-2">
          <label htmlFor="chat-input" className="sr-only">
            Message
          </label>
          <input
            id="chat-input"
            type="text"
            value={draft}
            onChange={(e) => setDraft(e.target.value)}
            disabled={sending}
            placeholder={`Ask or report as ${userName} (${activeRole})…`}
            className="flex-1 px-3.5 py-2 rounded-xl bg-slate-950 border border-slate-800 text-sm text-slate-100 placeholder:text-slate-500 disabled:opacity-50"
          />
          <button
            type="submit"
            disabled={sending || !draft.trim()}
            className="inline-flex items-center gap-1.5 px-4 py-2 rounded-xl bg-sky-500 hover:bg-sky-400 text-slate-950 font-semibold text-sm transition cursor-pointer disabled:opacity-40"
          >
            <Send className="w-3.5 h-3.5" aria-hidden="true" />
            Send
          </button>
        </form>
      </section>
    </div>
  );
}
