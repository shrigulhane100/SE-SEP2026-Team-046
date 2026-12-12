import { useEffect, useMemo, useRef, useState } from 'react';
import {
  ExternalLink,
  Link2,
  Maximize2,
  MessageSquare,
  Minimize2,
  Send,
  Tag,
  X,
} from 'lucide-react';
import { toast } from 'sonner';
import { Avatar, Button, Input, Select, cn } from '../ui';
import { useAuth } from '../../hooks/useAuth';
import { communicationService } from '../../services/communicationService';
import { relationshipService } from '../../services/relationshipService';
import { ago } from '../../lib/utils';

const AGENDA_RE = /^\[Agenda:\s*([^\]]+)\]\s*(?:\r?\n)?([\s\S]*)$/;

export function parseAgendaMessage(body = '') {
  const m = String(body).match(AGENDA_RE);
  if (!m) return { agenda: '', text: String(body) };
  return { agenda: m[1].trim(), text: m[2] };
}

export function formatAgendaMessage(agenda, text) {
  const cleanAgenda = (agenda || '').trim();
  const cleanText = (text || '').trim();
  if (!cleanAgenda || cleanAgenda === 'General') return cleanText;
  return `[Agenda: ${cleanAgenda}]\n${cleanText}`;
}

export function openAgendaChat({ relationshipId, agenda = 'General' } = {}) {
  window.dispatchEvent(
    new CustomEvent('rs:open-chat', {
      detail: { relationshipId: relationshipId ? Number(relationshipId) : null, agenda },
    })
  );
}

export default function AgendaChatPopup({ role }) {
  const { user } = useAuth();
  const [relationships, setRelationships] = useState([]);
  const [selectedRelId, setSelectedRelId] = useState(null);
  const [open, setOpen] = useState(false);
  const [minimized, setMinimized] = useState(false);
  const [expanded, setExpanded] = useState(false);

  const [agenda, setAgenda] = useState('General');
  const [customAgenda, setCustomAgenda] = useState('');
  const [filterByAgenda, setFilterByAgenda] = useState(false);

  const [messages, setMessages] = useState([]);
  const [sessions, setSessions] = useState([]);
  const [loadingMsgs, setLoadingMsgs] = useState(false);
  const [body, setBody] = useState('');
  const [showLinkInput, setShowLinkInput] = useState(false);
  const [linkUrl, setLinkUrl] = useState('');
  const [sending, setSending] = useState(false);

  const bottomRef = useRef(null);

  const loadRelationships = async () => {
    if (!['STUDENT', 'MENTOR'].includes(role)) return;
    try {
      const all = await relationshipService.list();
      const activeOrOpen = (all || []).filter((r) => ['ACTIVE', 'PAUSED'].includes(r.status));
      const list = activeOrOpen.length ? activeOrOpen : all || [];
      setRelationships(list);
      setSelectedRelId((prev) => {
        if (prev && (all || []).some((r) => r.id === prev)) return prev;
        return list[0]?.id || null;
      });
    } catch {
      /* ignore */
    }
  };

  useEffect(() => {
    loadRelationships();
    const t = setInterval(loadRelationships, 45000);
    return () => clearInterval(t);
  }, [role]); // eslint-disable-line react-hooks/exhaustive-deps

  const activeRel = useMemo(
    () => relationships.find((r) => r.id === selectedRelId) || relationships[0] || null,
    [relationships, selectedRelId]
  );

  const fetchThread = async (relId, silent = false) => {
    if (!relId) return;
    if (!silent) setLoadingMsgs(true);
    try {
      const [msgs, sess] = await Promise.all([
        communicationService.messages(relId),
        communicationService.sessions(relId).catch(() => []),
      ]);
      setMessages(msgs || []);
      setSessions(sess || []);
    } catch {
      /* ignore transient fetch failure */
    } finally {
      if (!silent) setLoadingMsgs(false);
    }
  };

  useEffect(() => {
    if (!open || !selectedRelId) return undefined;
    fetchThread(selectedRelId);
    const t = setInterval(() => fetchThread(selectedRelId, true), 6000);
    const onChatSync = () => fetchThread(selectedRelId, true);
    window.addEventListener('rs:chat-updated', onChatSync);
    return () => {
      clearInterval(t);
      window.removeEventListener('rs:chat-updated', onChatSync);
    };
  }, [open, selectedRelId]);

  useEffect(() => {
    const onOpen = (e) => {
      const detail = e.detail || {};
      loadRelationships();
      if (detail.relationshipId) setSelectedRelId(detail.relationshipId);
      if (detail.agenda) {
        setAgenda(detail.agenda);
        if (detail.agenda !== 'General') setCustomAgenda('');
      }
      setOpen(true);
      setMinimized(false);
    };
    window.addEventListener('rs:open-chat', onOpen);
    return () => window.removeEventListener('rs:open-chat', onOpen);
  }, [role]); // eslint-disable-line react-hooks/exhaustive-deps

  useEffect(() => {
    if (open && !minimized) {
      bottomRef.current?.scrollIntoView({ behavior: 'smooth' });
    }
  }, [messages.length, open, minimized, filterByAgenda, agenda]);

  const agendaOptions = useMemo(() => {
    const opts = new Set(['General']);
    sessions.forEach((s) => {
      if (s.title) opts.add(`Session: ${s.title}`);
    });
    (activeRel?.goals || []).forEach((g) => {
      if (g.title) opts.add(`Goal: ${g.title}`);
    });
    messages.forEach((m) => {
      const parsed = parseAgendaMessage(m.body);
      if (parsed.agenda) opts.add(parsed.agenda);
    });
    if (agenda && agenda !== '__CUSTOM__') opts.add(agenda);
    return Array.from(opts);
  }, [sessions, activeRel, messages, agenda]);

  const effectiveAgenda = agenda === '__CUSTOM__' ? customAgenda.trim() || 'General' : agenda;

  const displayedMessages = useMemo(() => {
    if (!filterByAgenda || effectiveAgenda === 'General') return messages;
    return messages.filter((m) => {
      const parsed = parseAgendaMessage(m.body);
      return parsed.agenda.toLowerCase() === effectiveAgenda.toLowerCase();
    });
  }, [messages, filterByAgenda, effectiveAgenda]);

  if (!['STUDENT', 'MENTOR'].includes(role) || relationships.length === 0) {
    return null;
  }

  const partner = activeRel
    ? role === 'STUDENT'
      ? activeRel.mentor
      : activeRel.student
    : null;
  const relOpen = activeRel && ['ACTIVE', 'PAUSED'].includes(activeRel.status);

  const send = async (e) => {
    e.preventDefault();
    if (!body.trim() || !activeRel) return;
    setSending(true);
    try {
      await communicationService.sendMessage(activeRel.id, {
        body: formatAgendaMessage(effectiveAgenda, body),
        attachment_url: linkUrl.trim() || null,
        attachment_label: linkUrl.trim() ? 'Shared link' : null,
      });
      setBody('');
      setLinkUrl('');
      setShowLinkInput(false);
      await fetchThread(activeRel.id, true);
      window.dispatchEvent(new Event('rs:chat-updated'));
    } catch (err) {
      toast.error(err.message);
    } finally {
      setSending(false);
    }
  };

  if (!open) {
    return (
      <button
        type="button"
        onClick={() => {
          setOpen(true);
          setMinimized(false);
        }}
        className="fixed bottom-5 right-5 z-40 inline-flex items-center gap-2.5 rounded-full bg-brand text-white px-4 py-3 shadow-2xl hover:bg-brand/95 hover:-translate-y-0.5 transition-all text-sm font-semibold"
        aria-label="Open mentoring agenda chat"
      >
        <MessageSquare size={18} />
        <span>Mentoring Chat</span>
        {partner && (
          <span className="text-xs bg-white/20 px-2 py-0.5 rounded-full max-w-28 truncate">
            {partner.name.split(' ')[0]}
          </span>
        )}
      </button>
    );
  }

  return (
    <div
      className={cn(
        'fixed bottom-4 right-4 z-50 bg-white rounded-2xl shadow-2xl border border-black/10 flex flex-col overflow-hidden transition-all',
        minimized
          ? 'w-80 h-auto'
          : expanded
          ? 'w-[min(95vw,660px)] h-[min(86vh,680px)]'
          : 'w-[min(94vw,420px)] h-[min(78vh,560px)]'
      )}
      role="dialog"
      aria-label="Mentoring Agenda Chat Popup"
    >
      {/* Popup Header */}
      <div className="bg-brand text-white px-4 py-3 flex items-center justify-between gap-2 shrink-0">
        <div className="flex items-center gap-2.5 min-w-0">
          {partner && <Avatar name={partner.name} src={partner.avatar_url} size={32} />}
          <div className="min-w-0">
            <div className="text-sm font-bold truncate">
              {partner ? `Chat with ${partner.name}` : 'Mentoring Chat'}
            </div>
            <div className="text-[11px] text-white/80 truncate">
              {activeRel ? `${activeRel.area} · Agenda Discussion` : 'Select relationship'}
            </div>
          </div>
        </div>
        <div className="flex items-center gap-1 shrink-0">
          <button
            type="button"
            onClick={() => {
              setExpanded((v) => !v);
              setMinimized(false);
            }}
            className="p-1.5 rounded-lg hover:bg-white/15"
            aria-label={expanded ? 'Restore size' : 'Expand chat window'}
            title={expanded ? 'Restore size' : 'Expand window'}
          >
            {expanded ? <Minimize2 size={15} /> : <Maximize2 size={15} />}
          </button>
          <button
            type="button"
            onClick={() => setMinimized((v) => !v)}
            className="p-1.5 rounded-lg hover:bg-white/15 text-xs font-bold px-2"
            aria-label={minimized ? 'Restore chat' : 'Minimize chat'}
            title={minimized ? 'Restore' : 'Minimize'}
          >
            {minimized ? '▲' : '—'}
          </button>
          <button
            type="button"
            onClick={() => setOpen(false)}
            className="p-1.5 rounded-lg hover:bg-white/15"
            aria-label="Close chat popup"
            title="Close"
          >
            <X size={16} />
          </button>
        </div>
      </div>

      {!minimized && (
        <>
          {/* Relationship & Agenda Selector */}
          <div className="p-3 bg-ivory border-b border-black/5 grid gap-2 shrink-0">
            {relationships.length > 1 && (
              <Select
                className="!h-9 text-xs"
                value={activeRel?.id || ''}
                onChange={(e) => setSelectedRelId(Number(e.target.value))}
                aria-label="Select mentoring partner"
              >
                {relationships.map((rel) => {
                  const p = role === 'STUDENT' ? rel.mentor : rel.student;
                  return (
                    <option key={rel.id} value={rel.id}>
                      {p.name} ({rel.area} · {rel.status})
                    </option>
                  );
                })}
              </Select>
            )}
            <div className="flex items-center gap-2">
              <Tag size={14} className="text-brand shrink-0" />
              <Select
                className="!h-9 text-xs flex-1"
                value={agenda}
                onChange={(e) => setAgenda(e.target.value)}
                aria-label="Discussion agenda"
              >
                {agendaOptions.map((opt) => (
                  <option key={opt} value={opt}>
                    Agenda: {opt}
                  </option>
                ))}
                <option value="__CUSTOM__">+ Custom agenda topic...</option>
              </Select>
              {effectiveAgenda !== 'General' && (
                <button
                  type="button"
                  onClick={() => setFilterByAgenda((v) => !v)}
                  className={cn(
                    'text-[11px] font-semibold px-2.5 h-9 rounded-xl border transition shrink-0',
                    filterByAgenda
                      ? 'bg-brand text-white border-brand'
                      : 'bg-white text-gray-600 border-black/10 hover:border-brand'
                  )}
                  title="Show only messages tagged with this agenda"
                >
                  {filterByAgenda ? 'Filtered' : 'Filter'}
                </button>
              )}
            </div>
            {agenda === '__CUSTOM__' && (
              <Input
                className="!h-9 text-xs"
                placeholder="Type your agenda topic (e.g. Resume review, Mock call)..."
                value={customAgenda}
                onChange={(e) => setCustomAgenda(e.target.value)}
              />
            )}
          </div>

          {/* Messages */}
          <div className="flex-1 overflow-y-auto p-3.5 grid gap-2.5 content-start bg-white">
            {loadingMsgs && messages.length === 0 ? (
              <p className="text-xs text-gray-400 text-center py-8">Loading messages...</p>
            ) : displayedMessages.length === 0 ? (
              <p className="text-xs text-gray-500 text-center py-10 px-4">
                {filterByAgenda
                  ? `No messages tagged under "${effectiveAgenda}" yet. Send one below or switch off the filter.`
                  : 'Start chatting here — choose any session, goal, or custom agenda topic above.'}
              </p>
            ) : (
              displayedMessages.map((m) => {
                const mineMsg = m.sender_id === user.id;
                const parsed = parseAgendaMessage(m.body);
                return (
                  <div
                    key={m.id}
                    className={cn(
                      'max-w-[85%] rounded-2xl px-3.5 py-2.5 text-sm',
                      mineMsg
                        ? 'justify-self-end bg-brand text-white'
                        : 'justify-self-start bg-ivory border border-black/5'
                    )}
                  >
                    {!mineMsg && (
                      <div className="text-[11px] font-bold text-brand mb-0.5">{m.sender_name}</div>
                    )}
                    {parsed.agenda && (
                      <div
                        className={cn(
                          'inline-flex items-center gap-1 text-[10px] font-semibold px-2 py-0.5 rounded-full mb-1',
                          mineMsg ? 'bg-white/20 text-white' : 'bg-pale text-brand'
                        )}
                      >
                        <Tag size={10} /> {parsed.agenda}
                      </div>
                    )}
                    <div className="whitespace-pre-wrap break-words text-[13px]">{parsed.text}</div>
                    {m.attachment_url && (
                      <a
                        href={m.attachment_url}
                        target="_blank"
                        rel="noreferrer"
                        className={cn(
                          'inline-flex items-center gap-1 text-xs underline mt-1',
                          mineMsg ? 'text-white/90' : 'text-brand'
                        )}
                      >
                        <ExternalLink size={11} /> {m.attachment_label || m.attachment_url}
                      </a>
                    )}
                    <div
                      className={cn(
                        'text-[10px] mt-1',
                        mineMsg ? 'text-white/75 text-right' : 'text-gray-400'
                      )}
                    >
                      {ago(m.created_at)}
                    </div>
                  </div>
                );
              })
            )}
            <div ref={bottomRef} />
          </div>

          {/* Compose Box */}
          {relOpen ? (
            <form onSubmit={send} className="p-3 border-t border-black/5 bg-ivory grid gap-2 shrink-0">
              {showLinkInput && (
                <Input
                  className="!h-9 text-xs"
                  placeholder="Optional link attachment (https://...)"
                  value={linkUrl}
                  onChange={(e) => setLinkUrl(e.target.value)}
                />
              )}
              <div className="flex gap-2 items-center">
                <button
                  type="button"
                  onClick={() => setShowLinkInput((v) => !v)}
                  className={cn(
                    'p-2 rounded-xl border transition shrink-0',
                    showLinkInput || linkUrl
                      ? 'bg-pale border-brand text-brand'
                      : 'bg-white border-black/10 text-gray-500 hover:text-brand'
                  )}
                  title="Attach a link"
                  aria-label="Toggle link attachment"
                >
                  <Link2 size={16} />
                </button>
                <Input
                  className="!h-10 text-sm"
                  placeholder={`Message about ${effectiveAgenda}...`}
                  value={body}
                  onChange={(e) => setBody(e.target.value)}
                  aria-label="Popup chat message"
                />
                <Button type="submit" size="sm" loading={sending} disabled={!body.trim()}>
                  <Send size={14} />
                </Button>
              </div>
            </form>
          ) : (
            <div className="p-3 border-t border-black/5 text-xs text-gray-500 text-center bg-ivory">
              This mentoring relationship is {activeRel?.status?.toLowerCase()}. Chat history is read-only.
            </div>
          )}
        </>
      )}
    </div>
  );
}
