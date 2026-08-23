// Shared TypeScript types for ParcelPilot Ops Agent

export interface User {
  email: string;
  name: string;
  role: 'support_agent' | 'operations' | 'admin' | 'ops_staff';
}

export interface Message {
  id: string;
  role: 'user' | 'assistant';
  content: string;
  sources?: Source[];
  toolEvents?: ToolEvent[];
  pendingAction?: ActionPreview;
  isStreaming?: boolean;
  timestamp: Date;
}

export interface Source {
  file: string;
  rank: number;
  label: string;
  status: string;
  excerpt: string;
}

export interface ToolEvent {
  type: 'tool_start' | 'tool_end';
  tool: string;
  input?: string;
  summary?: string;
  timestamp: Date;
}

export interface ActionPreview {
  thread_id: string;
  action_type: string;
  params: Record<string, unknown>;
  preview: string;
  message: string;
}

export interface Issue {
  id: string;
  priority: 'critical' | 'high' | 'medium';
  title: string;
  description: string;
  affected_accounts: string[];
  account_names: string[];
  related_tickets: string[];
  csm?: string;
  recommended_action: string;
  suggested_query: string;
  age_minutes?: number;
}

export interface SSEEvent {
  type:
    | 'tool_start'
    | 'tool_end'
    | 'token'
    | 'action_required'
    | 'action_done'
    | 'done'
    | 'error';
  // tool events
  tool?: string;
  input?: string;
  summary?: string;
  // token
  content?: string;
  // action_required
  thread_id?: string;
  action_type?: string;
  params?: Record<string, unknown>;
  preview?: string;
  message?: string;
  // action_done
  receipt?: { id: number; created_at: string; executed_by: string };
  // done
  sources?: Source[];
  // error
  error?: string;
}

export interface Stats {
  total_tickets: number;
  open_tickets: number;
  total_orders: number;
  executed_actions: number;
}
