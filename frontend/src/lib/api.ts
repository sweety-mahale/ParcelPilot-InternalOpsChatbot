import type { SSEEvent, Issue, Stats } from './types';

const API_URL = import.meta.env.VITE_API_URL || 'http://localhost:8000';

function authHeaders(token: string) {
  return { Authorization: `Bearer ${token}`, 'Content-Type': 'application/json' };
}

function checkAuthStatus(res: Response) {
  if (res.status === 401) {
    window.dispatchEvent(new Event('pp_unauthorized'));
  }
}

// ── Chat streaming ─────────────────────────────────────────────────────────

export async function* streamChat(
  token: string,
  message: string,
  history: { role: string; content: string }[],
  threadId: string,
): AsyncGenerator<SSEEvent> {
  const res = await fetch(`${API_URL}/api/v1/chat/stream`, {
    method: 'POST',
    headers: authHeaders(token),
    body: JSON.stringify({ message, history, thread_id: threadId }),
  });

  checkAuthStatus(res);

  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: 'Stream failed' }));
    yield { type: 'error', error: err.detail };
    return;
  }

  const reader = res.body!.getReader();
  const decoder = new TextDecoder();
  let buffer = '';

  while (true) {
    const { done, value } = await reader.read();
    if (done) break;
    buffer += decoder.decode(value, { stream: true });

    const lines = buffer.split('\n');
    buffer = lines.pop() ?? '';

    for (const line of lines) {
      if (line.startsWith('data: ')) {
        try {
          yield JSON.parse(line.slice(6)) as SSEEvent;
        } catch {
          // skip malformed
        }
      }
    }
  }
}

export async function* confirmAction(
  token: string,
  threadId: string,
  confirmed: boolean,
): AsyncGenerator<SSEEvent> {
  const res = await fetch(`${API_URL}/api/v1/chat/confirm`, {
    method: 'POST',
    headers: authHeaders(token),
    body: JSON.stringify({ thread_id: threadId, confirmed }),
  });

  checkAuthStatus(res);

  if (!res.ok) {
    yield { type: 'error', error: 'Confirm failed' };
    return;
  }

  const reader = res.body!.getReader();
  const decoder = new TextDecoder();
  let buffer = '';

  while (true) {
    const { done, value } = await reader.read();
    if (done) break;
    buffer += decoder.decode(value, { stream: true });
    const lines = buffer.split('\n');
    buffer = lines.pop() ?? '';
    for (const line of lines) {
      if (line.startsWith('data: ')) {
        try {
          yield JSON.parse(line.slice(6)) as SSEEvent;
        } catch { /**/ }
      }
    }
  }
}

// ── Ops endpoints ──────────────────────────────────────────────────────────

export async function fetchIssues(token: string): Promise<{ issues: Issue[]; total: number; critical: number; high: number; medium: number }> {
  const res = await fetch(`${API_URL}/api/v1/ops/issues`, { headers: authHeaders(token) });
  checkAuthStatus(res);
  if (!res.ok) throw new Error('Failed to fetch issues');
  return res.json();
}

export async function fetchStats(token: string): Promise<Stats> {
  const res = await fetch(`${API_URL}/api/v1/ops/stats`, { headers: authHeaders(token) });
  checkAuthStatus(res);
  if (!res.ok) throw new Error('Failed to fetch stats');
  return res.json();
}

export async function fetchTickets(token: string, params?: { status?: string; account_id?: string }) {
  const qs = new URLSearchParams(params as Record<string, string>).toString();
  const res = await fetch(`${API_URL}/api/v1/ops/tickets${qs ? `?${qs}` : ''}`, { headers: authHeaders(token) });
  checkAuthStatus(res);
  if (!res.ok) throw new Error('Failed to fetch tickets');
  return res.json();
}
