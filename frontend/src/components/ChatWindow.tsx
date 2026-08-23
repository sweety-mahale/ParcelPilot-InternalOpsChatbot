import React, { useState, useRef, useEffect, useCallback } from 'react';
import { Send, RotateCcw } from 'lucide-react';
import { v4 as uuidv4 } from 'uuid';
import type { Message, ToolEvent, ActionPreview, SSEEvent } from '../lib/types';
import { streamChat, confirmAction } from '../lib/api';
import { useAuth } from '../lib/auth.tsx';
import ToolBadge from './ToolBadge';
import SourceCard from './SourceCard';
import ConfirmModal from './ConfirmModal';

const SUGGESTED_QUERIES = [
  'Can Northstar cancel ORD-1001 without a cancellation fee?',
  'Show all open tickets and check for SLA breaches',
  'Is LumenWorks eligible for a service credit on ORD-2002?',
  'What are the P1 SLA terms for Axis Labs?',
  'Summarise TKT-505 and recommend next steps',
  'What is the correct response to a bulk upload failure on Growth plan?',
];

function parseBold(text: string): React.ReactNode {
  // Support **bold**, *italic*, and `code`
  const parts = text.split(/(\*\*.*?\*\*|\*.*?\*|`.*?`)/);
  return parts.map((part, index) => {
    if (part.startsWith('**') && part.endsWith('**')) {
      return <strong key={index} className="font-extrabold text-white">{part.slice(2, -2)}</strong>;
    }
    if (part.startsWith('*') && part.endsWith('*')) {
      return <strong key={index} className="font-bold text-white/90 italic">{part.slice(1, -1)}</strong>;
    }
    if (part.startsWith('`') && part.endsWith('`')) {
      return <code key={index} className="bg-surface-elevated text-brand-300 font-mono text-xs px-1.5 py-0.5 rounded border border-surface-border">{part.slice(1, -1)}</code>;
    }
    return part;
  });
}

function renderMarkdown(text: string): React.ReactNode {
  if (!text) return '';
  const lines = text.split('\n');
  return lines.map((line, index) => {
    const trimmedLine = line.trim();
    const leadingSpaces = line.length - line.trimStart().length;
    let element: React.ReactNode = line;

    if (trimmedLine === '') {
      element = <div className="h-1" />;
    } else if (trimmedLine.startsWith('### ')) {
      element = <h3 className="text-base font-bold mt-2 mb-0.5 text-slate-100">{parseBold(trimmedLine.slice(4))}</h3>;
    } else if (trimmedLine.startsWith('## ')) {
      element = <h2 className="text-lg font-bold mt-3 mb-1 text-slate-100">{parseBold(trimmedLine.slice(3))}</h2>;
    } else if (trimmedLine.startsWith('# ')) {
      element = <h1 className="text-xl font-bold mt-4 mb-1 text-slate-100">{parseBold(trimmedLine.slice(2))}</h1>;
    } else if (trimmedLine.startsWith('- ') || trimmedLine.startsWith('* ')) {
      const mlClass = leadingSpaces > 1 ? 'ml-8' : 'ml-4';
      element = <li className={`${mlClass} list-disc my-0.5 text-slate-300`}>{parseBold(trimmedLine.slice(2))}</li>;
    } else if (/^\d+\.\s/.test(trimmedLine)) {
      const content = trimmedLine.replace(/^\d+\.\s/, '');
      const mlClass = leadingSpaces > 1 ? 'ml-8' : 'ml-4';
      element = <li className={`${mlClass} list-decimal my-0.5 text-slate-300`}>{parseBold(content)}</li>;
    } else if (trimmedLine === '---') {
      element = <hr className="border-slate-800 my-2" />;
    } else {
      element = <p className="my-0.5 min-h-[1.25rem]">{parseBold(line)}</p>;
    }
    return <React.Fragment key={index}>{element}</React.Fragment>;
  });
}

interface MessageBubbleProps {
  message: Message;
  key?: React.Key;
}

function MessageBubble({ message }: MessageBubbleProps) {
  const isUser = message.role === 'user';
  return (
    <div className={`flex gap-3 animate-slide-up ${isUser ? 'flex-row-reverse' : ''}`}>
      {/* Avatar */}
      <div className={`w-7 h-7 rounded-full flex items-center justify-center text-xs font-bold flex-shrink-0 mt-0.5
        ${isUser ? 'bg-brand-500 text-white' : 'bg-surface-elevated border border-surface-border text-slate-300'}`}>
        {isUser ? 'S' : 'AI'}
      </div>

      <div className={`flex-1 max-w-[85%] ${isUser ? 'items-end' : 'items-start'} flex flex-col gap-1.5`}>
        {/* Tool events */}
        {!isUser && message.toolEvents && message.toolEvents.length > 0 && (
          <div className="flex flex-wrap gap-1.5">
            {message.toolEvents.map((ev, i) => (
              <ToolBadge event={ev} key={i} />
            ))}
          </div>
        )}

        {/* Content */}
        <div className={`px-4 py-3 rounded-2xl text-sm leading-relaxed whitespace-pre-wrap
          ${isUser
            ? 'bg-brand-500 text-white rounded-tr-sm'
            : 'bg-surface-card border border-surface-border text-slate-200 rounded-tl-sm'
          }`}>
          {message.content ? renderMarkdown(message.content) : (message.isStreaming ? (
            <span className="flex gap-1 items-center">
              <span className="w-1.5 h-1.5 bg-slate-400 rounded-full animate-bounce [animation-delay:0ms]" />
              <span className="w-1.5 h-1.5 bg-slate-400 rounded-full animate-bounce [animation-delay:150ms]" />
              <span className="w-1.5 h-1.5 bg-slate-400 rounded-full animate-bounce [animation-delay:300ms]" />
            </span>
          ) : '')}
        </div>

        {/* Sources */}
        {!isUser && message.sources && message.sources.length > 0 && (
          <SourceCard sources={message.sources} />
        )}

        <span className="text-slate-600 text-xs px-1">
          {message.timestamp.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })}
        </span>
      </div>
    </div>
  );
}

interface Props {
  prefillQuery?: string;
  onPrefillConsumed?: () => void;
}

export default function ChatWindow({ prefillQuery, onPrefillConsumed }: Props) {
  const { token } = useAuth();
  const [messages, setMessages] = useState<Message[]>([]);
  const [input, setInput] = useState('');
  const [isStreaming, setIsStreaming] = useState(false);
  const [threadId] = useState(() => uuidv4());
  const [pendingAction, setPendingAction] = useState<ActionPreview | null>(null);
  const [confirmLoading, setConfirmLoading] = useState(false);
  const bottomRef = useRef<HTMLDivElement>(null);
  const inputRef = useRef<HTMLInputElement>(null);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [messages]);

  // Handle prefill from IssuesFeed
  useEffect(() => {
    if (prefillQuery) {
      setInput(prefillQuery);
      inputRef.current?.focus();
      onPrefillConsumed?.();
    }
  }, [prefillQuery, onPrefillConsumed]);

  const sendMessage = useCallback(async (text?: string) => {
    const content = (text ?? input).trim();
    if (!content || isStreaming || !token) return;

    setInput('');

    const userMsg: Message = {
      id: uuidv4(), role: 'user', content,
      timestamp: new Date(),
    };
    const assistantMsg: Message = {
      id: uuidv4(), role: 'assistant', content: '',
      toolEvents: [], sources: [], isStreaming: true,
      timestamp: new Date(),
    };

    setMessages(prev => [...prev, userMsg, assistantMsg]);
    setIsStreaming(true);

    const history = messages.map(m => ({ role: m.role, content: m.content }));

    try {
      for await (const event of streamChat(token, content, history, threadId)) {
        handleSSEEvent(event, assistantMsg.id);
      }
    } catch (e) {
      updateMessage(assistantMsg.id, { content: '⚠️ Connection error. Please try again.', isStreaming: false });
    } finally {
      setIsStreaming(false);
    }
  }, [input, isStreaming, token, messages, threadId]);

  const handleSSEEvent = useCallback((event: SSEEvent, msgId: string) => {
    switch (event.type) {
      case 'token':
        setMessages(prev => prev.map(m =>
          m.id === msgId ? { ...m, content: m.content + (event.content ?? '') } : m
        ));
        break;

      case 'tool_start':
        setMessages(prev => prev.map(m =>
          m.id === msgId ? {
            ...m,
            toolEvents: [...(m.toolEvents ?? []), {
              type: 'tool_start', tool: event.tool!, input: event.input,
              timestamp: new Date(),
            }],
          } : m
        ));
        break;

      case 'tool_end':
        setMessages(prev => prev.map(m =>
          m.id === msgId ? {
            ...m,
            toolEvents: [...(m.toolEvents ?? []), {
              type: 'tool_end', tool: event.tool!, summary: event.summary,
              timestamp: new Date(),
            }],
          } : m
        ));
        break;

      case 'action_required':
        setPendingAction({
          thread_id: event.thread_id!,
          action_type: event.action_type!,
          params: event.params ?? {},
          preview: event.preview ?? '',
          message: event.message ?? '',
        });
        updateMessage(msgId, { isStreaming: false });
        break;

      case 'action_done':
        updateMessage(msgId, {
          content: (prev: string) => prev + `\n\n✅ Action recorded. Log ID: ${event.receipt?.id}`,
          isStreaming: false,
        });
        break;

      case 'done':
        updateMessage(msgId, { sources: event.sources ?? [], isStreaming: false });
        break;

      case 'error':
        updateMessage(msgId, { content: `⚠️ ${event.error || event.message || 'Error'}`, isStreaming: false });
        break;
    }
  }, []);

  const updateMessage = useCallback((id: string, updates: Partial<Message> & { content?: unknown }) => {
    setMessages(prev => prev.map(m => {
      if (m.id !== id) return m;
      if (typeof updates.content === 'function') {
        const fn = updates.content as (prev: string) => string;
        return { ...m, ...updates, content: fn(m.content) };
      }
      return { ...m, ...updates } as Message;
    }));
  }, []);

  const handleConfirm = async (confirmed: boolean) => {
    if (!pendingAction || !token) return;
    setConfirmLoading(true);
    const action = pendingAction;
    setPendingAction(null);

    const assistantMsg: Message = {
      id: uuidv4(), role: 'assistant', content: '',
      toolEvents: [], sources: [], isStreaming: true, timestamp: new Date(),
    };
    setMessages(prev => [...prev, assistantMsg]);
    setIsStreaming(true);

    try {
      for await (const event of confirmAction(token, action.thread_id, confirmed)) {
        handleSSEEvent(event, assistantMsg.id);
      }
    } finally {
      setConfirmLoading(false);
      setIsStreaming(false);
    }
  };

  const clearChat = () => {
    setMessages([]);
    setInput('');
  };

  return (
    <div className="flex flex-col h-full">
      {/* Header */}
      <div className="px-4 py-3 border-b border-surface-border flex items-center justify-between flex-shrink-0">
        <div>
          <h2 className="text-sm font-semibold text-white">Ops Assistant</h2>
        </div>
        <button onClick={clearChat} className="btn-ghost p-1.5" title="Clear chat">
          <RotateCcw className="w-4 h-4" />
        </button>
      </div>

      {/* Messages */}
      <div className="flex-1 overflow-y-auto p-4 space-y-4">
        {messages.length === 0 && (
          <div className="py-6 animate-fade-in">
            <p className="text-slate-500 text-sm text-center mb-4">
              Ask me anything about accounts, orders, tickets, or policies.
            </p>
            <div className="grid grid-cols-1 gap-2">
              {SUGGESTED_QUERIES.map(q => (
                <button
                  key={q}
                  onClick={() => sendMessage(q)}
                  className="text-left text-xs text-slate-400 hover:text-slate-200 bg-surface-elevated
                             hover:bg-surface-border border border-surface-border hover:border-brand-500/30
                             rounded-lg px-3 py-2 transition-all duration-200"
                >
                  "{q}"
                </button>
              ))}
            </div>
          </div>
        )}

        {messages.map(msg => <MessageBubble key={msg.id} message={msg} />)}
        <div ref={bottomRef} />
      </div>

      {/* Input */}
      <div className="p-4 border-t border-surface-border flex-shrink-0">
        <div className="flex gap-2">
          <input
            ref={inputRef}
            value={input}
            onChange={e => setInput(e.target.value)}
            onKeyDown={e => e.key === 'Enter' && !e.shiftKey && sendMessage()}
            placeholder="Ask about tickets, orders, policies, or request an action..."
            className="input-field flex-1 text-sm"
            disabled={isStreaming}
          />
          <button
            onClick={() => sendMessage()}
            disabled={isStreaming || !input.trim()}
            className="btn-primary px-4 flex items-center gap-2"
          >
            {isStreaming
              ? <span className="w-4 h-4 border-2 border-white/30 border-t-white rounded-full animate-spin" />
              : <Send className="w-4 h-4" />
            }
          </button>
        </div>
      </div>

      {/* Confirmation modal */}
      {pendingAction && (
        <ConfirmModal
          action={pendingAction}
          onConfirm={() => handleConfirm(true)}
          onCancel={() => handleConfirm(false)}
          loading={confirmLoading}
        />
      )}
    </div>
  );
}
