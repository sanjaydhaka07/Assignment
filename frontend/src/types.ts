export type Role = 'reporter' | 'stakeholder' | 'engineer' | 'admin';

export interface ToolTrace {
  tool: string;
  arguments: Record<string, unknown>;
  result: Record<string, unknown>;
  latency_ms: number;
}

export interface UIMessage {
  id: string;
  sender: 'user' | 'assistant';
  user_name?: string;
  role?: Role;
  text: string;
  tool_traces?: ToolTrace[];
  metrics?: {
    model: string;
    tokens: number;
    cost_usd: number;
    latency_ms: number;
  };
  timestamp: string;
}

export interface ConversationSummary {
  id: string;
  title: string;
  created_by: string;
  role: Role;
  status: string;
  current_classification: string;
  classification_confidence: number;
  workflow_stage: string;
  total_tokens: number;
  total_cost_usd: number;
  updated_at: string;
}

export interface ClassificationEvent {
  id: number;
  previous_type: string;
  new_type: string;
  reason: string;
  created_at: string;
}

export interface ConversationDetail extends ConversationSummary {
  classification_reason: string;
  ui_messages: UIMessage[];
  classification_history: ClassificationEvent[];
  tickets: Ticket[];
  prds: PRD[];
  pull_requests: PullRequest[];
}

export interface Ticket {
  id: string;
  conversation_id: string;
  title: string;
  description: string;
  issue_type: string;
  status: string;
  priority: string;
  assignee_role: string;
  blockers: Array<{ note: string; at: string; by?: string }>;
  investigation_summary: string;
  root_cause: string;
  escalation_reason: string;
  validated_by_requester: number | null;
  created_by: string;
  created_at: string;
  updated_at: string;
}

export interface PullRequest {
  id: string;
  ticket_id: string | null;
  conversation_id: string;
  branch_name: string;
  title: string;
  summary: string;
  diff_text: string;
  test_command: string;
  test_passed: number;
  test_output: string;
  retry_count: number;
  status: string;
  reviewed_by: string | null;
  review_comment: string;
  created_at: string;
}

export interface PRDClaim {
  id: number;
  prd_id: string;
  topic: string;
  claim_text: string;
  author: string;
  author_role: string;
  status: 'proposed' | 'agreed' | 'disputed' | 'superseded';
  created_at: string;
}

export interface PRDConflict {
  id: number;
  prd_id: string;
  claim_a_id: number;
  claim_b_id: number;
  topic: string;
  description: string;
  status: 'open' | 'resolved';
  resolution_note: string;
  resolved_by: string | null;
  created_at: string;
}

export interface PRD {
  id: string;
  conversation_id: string;
  feature_key: string;
  title: string;
  version: number;
  status: string;
  problem_statement: string;
  affected_users: string;
  proposed_solution: string;
  alternatives: string[];
  edge_cases: string[];
  acceptance_criteria: string[];
  success_metrics: string[];
  approved_by: string | null;
  claims: PRDClaim[];
  conflicts: PRDConflict[];
  updated_at: string;
}

export interface FollowUp {
  id: number;
  ticket_id: string | null;
  prd_id: string | null;
  target_role: string;
  message: string;
  status: 'open' | 'resolved';
  created_at: string;
}

export interface KnowledgeEntry {
  id: string;
  doc_type: string;
  title: string;
  content: string;
  tags: string;
  source: string;
  created_at: string;
}

export interface AuditLogEntry {
  id: number;
  conversation_id: string | null;
  actor: string;
  actor_role: string;
  action_type: string;
  detail: Record<string, unknown>;
  model_used: string;
  input_tokens: number;
  output_tokens: number;
  thought_tokens: number;
  latency_ms: number;
  estimated_cost_usd: number;
  created_at: string;
}

export interface ObservabilityResponse {
  summary: {
    total_events: number;
    total_input_tokens: number;
    total_output_tokens: number;
    total_thought_tokens: number;
    avg_latency_ms: number;
    total_cost_usd: number;
  };
  logs: AuditLogEntry[];
}

export interface EvalCaseResult {
  id: string;
  name: string;
  passed: boolean;
  detail: string;
  latency_ms: number;
  cost_usd: number;
}

export interface EvalRun {
  id: string;
  model_used: string;
  total_cases: number;
  passed_cases: number;
  accuracy_pct: number;
  avg_latency_ms: number;
  total_cost_usd: number;
  results: EvalCaseResult[];
  created_at: string;
}
