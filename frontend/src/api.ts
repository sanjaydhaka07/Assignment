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

async function request<T>(url: string, options?: RequestInit): Promise<T> {
  const res = await fetch(url, {
    headers: { 'Content-Type': 'application/json' },
    ...options,
  });
  if (!res.ok) {
    let msg = `HTTP ${res.status}`;
    try {
      const err = await res.json();
      msg = err.detail || msg;
    } catch {
      // ignore json parse failure
    }
    throw new Error(msg);
  }
  return res.json() as Promise<T>;
}

export const api = {
  health: () => request<{ status: string; model: string; gemini_key_configured: boolean }>('/api/health'),

  listConversations: () => request<{ conversations: ConversationSummary[] }>('/api/conversations'),

  createConversation: (userName: string, role: Role, title?: string) =>
    request<{ id: string; title: string }>('/api/conversations', {
      method: 'POST',
      body: JSON.stringify({ user_name: userName, role, title }),
    }),

  getConversation: (id: string) => request<ConversationDetail>(`/api/conversations/${id}`),

  deleteConversation: (id: string, userName: string, role: Role) =>
    request<{ deleted: boolean; id: string }>(
      `/api/conversations/${id}?user_name=${encodeURIComponent(userName)}&role=${role}`,
      { method: 'DELETE' }
    ),

  sendMessage: (id: string, message: string, userName: string, role: Role) =>
    request<{
      conversation_id: string;
      reply: string;
      classification: string;
      workflow_stage: string;
    }>(`/api/conversations/${id}/messages`, {
      method: 'POST',
      body: JSON.stringify({ message, user_name: userName, role }),
    }),

  listTickets: () => request<{ tickets: Ticket[] }>('/api/tickets'),

  validateTicket: (ticketId: string, userName: string, role: Role, validated: boolean, feedback: string) =>
    request(`/api/tickets/${ticketId}/validate`, {
      method: 'POST',
      body: JSON.stringify({ user_name: userName, role, validated, feedback }),
    }),

  listPRs: () => request<{ pull_requests: PullRequest[] }>('/api/prs'),

  approvePR: (prId: string, reviewerName: string, role: Role, comment: string) =>
    request(`/api/prs/${prId}/approve`, {
      method: 'POST',
      body: JSON.stringify({ reviewer_name: reviewerName, role, comment }),
    }),

  rejectPR: (prId: string, reviewerName: string, role: Role, comment: string) =>
    request(`/api/prs/${prId}/reject`, {
      method: 'POST',
      body: JSON.stringify({ reviewer_name: reviewerName, role, comment }),
    }),

  listPRDs: () => request<{ prds: PRD[] }>('/api/prds'),

  approvePRD: (prdId: string, approverName: string, role: Role, decision: 'approved' | 'changes_requested', comment: string) =>
    request(`/api/prds/${prdId}/approve`, {
      method: 'POST',
      body: JSON.stringify({ approver_name: approverName, role, decision, comment }),
    }),

  resolveConflict: (
    prdId: string,
    conflictId: number,
    resolverName: string,
    role: Role,
    winningClaimId: number | null,
    resolutionNote: string
  ) =>
    request(`/api/prds/${prdId}/conflicts/${conflictId}/resolve`, {
      method: 'POST',
      body: JSON.stringify({
        resolver_name: resolverName,
        role,
        winning_claim_id: winningClaimId,
        resolution_note: resolutionNote,
      }),
    }),

  listFollowUps: () => request<{ follow_ups: FollowUp[] }>('/api/follow-ups'),

  resolveFollowUp: (id: number, userName: string, role: Role) =>
    request(`/api/follow-ups/${id}/resolve?user_name=${encodeURIComponent(userName)}&role=${role}`, {
      method: 'POST',
    }),

  listKnowledge: () => request<{ entries: KnowledgeEntry[] }>('/api/knowledge'),

  submitFeedback: (userName: string, role: Role, title: string, correction: string, conversationId?: string) =>
    request('/api/feedback', {
      method: 'POST',
      body: JSON.stringify({
        user_name: userName,
        role,
        title,
        correction,
        conversation_id: conversationId,
      }),
    }),

  getObservability: () => request<ObservabilityResponse>('/api/observability'),

  listEvals: () => request<{ runs: EvalRun[] }>('/api/evals'),

  runEvals: (role: Role, mode: 'deterministic' | 'llm') =>
    request<EvalRun>(`/api/evals/run?role=${role}&mode=${mode}`, { method: 'POST' }),

  resetSandbox: (userName: string, role: Role) =>
    request(`/api/sandbox/reset?user_name=${encodeURIComponent(userName)}&role=${role}`, {
      method: 'POST',
    }),
};
