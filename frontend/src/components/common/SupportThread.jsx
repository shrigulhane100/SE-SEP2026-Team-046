import { useRef, useState } from 'react';
import { ChevronDown, ChevronUp, ExternalLink, FileText, Link2, MessageSquare, Paperclip, Send, X } from 'lucide-react';
import { toast } from 'sonner';
import { Button, Card, Input } from '../ui';
import { StatusBadge } from './Cards';
import { openProtectedFile } from '../../api/client';
import { communicationService } from '../../services/communicationService';
import { act, ago, label } from '../../lib/utils';

export function AttachmentChip({ url, label }) {
  if (!url) return null;
  const text = label || 'View attachment';
  if (url.startsWith('/api/')) {
    return (
      <button
        type="button"
        onClick={() => act(() => openProtectedFile(url, text))}
        className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-lg bg-white border border-black/10 text-xs font-medium text-brand hover:bg-pale transition"
      >
        <FileText size={12} /> {text} <ExternalLink size={11} />
      </button>
    );
  }
  return (
    <a
      href={url}
      target="_blank"
      rel="noopener noreferrer"
      className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-lg bg-white border border-black/10 text-xs font-medium text-brand hover:bg-pale transition"
    >
      <Link2 size={12} /> {text} <ExternalLink size={11} />
    </a>
  );
}

export function SupportAttachmentPicker({ attachment, onChange }) {
  const fileRef = useRef(null);
  const [uploading, setUploading] = useState(false);
  const [linkMode, setLinkMode] = useState(false);
  const [linkUrl, setLinkUrl] = useState('');

  const pickFile = async (e) => {
    const file = e.target.files?.[0];
    e.target.value = '';
    if (!file) return;
    if (file.size > 5 * 1024 * 1024) {
      toast.error('Attachment must be 5 MB or smaller.');
      return;
    }
    setUploading(true);
    try {
      const res = await communicationService.uploadSupportAttachment(file);
      onChange({ url: res.url, label: res.filename });
      toast.success('Attachment uploaded');
    } catch (err) {
      toast.error(err.message);
    } finally {
      setUploading(false);
    }
  };

  const applyLink = () => {
    const clean = linkUrl.trim();
    if (!/^https?:\/\/.+/i.test(clean)) {
      toast.error('Enter a valid URL starting with https:// or http://');
      return;
    }
    onChange({ url: clean, label: clean.replace(/^https?:\/\//i, '').slice(0, 40) });
    setLinkUrl('');
    setLinkMode(false);
  };

  return (
    <div className="grid gap-2">
      <input
        ref={fileRef}
        type="file"
        accept="image/png,image/jpeg,image/webp,application/pdf,.pdf"
        className="hidden"
        onChange={pickFile}
      />
      <div className="flex flex-wrap items-center gap-2">
        <Button type="button" size="sm" variant="outline" loading={uploading} onClick={() => fileRef.current?.click()}>
          <Paperclip size={13} /> Attach image / PDF
        </Button>
        <Button type="button" size="sm" variant="ghost" onClick={() => setLinkMode(!linkMode)}>
          <Link2 size={13} /> {linkMode ? 'Cancel link' : 'Attach URL'}
        </Button>
        {attachment?.url && (
          <div className="inline-flex items-center gap-1">
            <AttachmentChip url={attachment.url} label={attachment.label} />
            <button
              type="button"
              onClick={() => onChange(null)}
              className="p-1 rounded-lg text-gray-400 hover:text-red-600"
              aria-label="Remove attachment"
            >
              <X size={13} />
            </button>
          </div>
        )}
      </div>
      {linkMode && (
        <div className="flex gap-2">
          <Input value={linkUrl} onChange={(e) => setLinkUrl(e.target.value)} placeholder="https://..." />
          <Button type="button" size="sm" variant="outline" onClick={applyLink}>Add</Button>
        </div>
      )}
    </div>
  );
}

export function SupportThread({ item, myUserId, onReplied }) {
  const [body, setBody] = useState('');
  const [attachment, setAttachment] = useState(null);
  const [busy, setBusy] = useState(false);

  const send = async (e) => {
    e.preventDefault();
    const clean = body.trim();
    if (!clean && !attachment?.url) {
      toast.error('Write a reply or attach a screenshot/PDF first.');
      return;
    }
    setBusy(true);
    try {
      await communicationService.replyQuery(item.id, {
        body: clean,
        attachment_url: attachment?.url || null,
        attachment_label: attachment?.label || null,
      });
      setBody('');
      setAttachment(null);
      onReplied();
    } catch (err) {
      toast.error(err.message);
    } finally {
      setBusy(false);
    }
  };

  const msgs = item.messages || [];
  return (
    <div className="grid gap-3 pt-2 border-t border-black/5">
      {item.attachment_url && (
        <div>
          <AttachmentChip url={item.attachment_url} label={item.attachment_label || 'Query attachment'} />
        </div>
      )}

      {msgs.length > 0 && (
        <div className="grid gap-2 max-h-64 overflow-y-auto pr-1">
          {msgs.map((m, idx) => {
            const mine = m.sender_id === myUserId;
            const isAdmin = m.sender_role === 'ADMIN';
            return (
              <div
                key={`${m.id}-${idx}`}
                className={`p-3 rounded-xl text-sm ${
                  isAdmin ? 'bg-pale/70 border border-brand/10' : 'bg-ivory border border-black/5'
                }`}
              >
                <div className="flex flex-wrap items-center justify-between gap-2 text-xs mb-1">
                  <span className={`font-semibold ${isAdmin ? 'text-brand' : 'text-gray-800'}`}>
                    {mine ? 'You' : m.sender_name} · {isAdmin ? 'Admin' : m.sender_role.toLowerCase()}
                  </span>
                  <span className="text-gray-400">{ago(m.created_at)}</span>
                </div>
                {m.body && <p className="text-gray-700 whitespace-pre-line">{m.body}</p>}
                {m.attachment_url && (
                  <div className="mt-2">
                    <AttachmentChip url={m.attachment_url} label={m.attachment_label} />
                  </div>
                )}
              </div>
            );
          })}
        </div>
      )}

      {item.status === 'CLOSED' ? (
        <div className="rounded-xl bg-gray-100 text-gray-600 text-xs px-3 py-2.5">
          This query is closed. Please raise a new query if you need further assistance.
        </div>
      ) : (
        <form onSubmit={send} className="grid gap-2">
          <div className="flex gap-2">
            <Input
              value={body}
              onChange={(e) => setBody(e.target.value)}
              placeholder="Write a reply to continue the discussion..."
              aria-label="Reply to support query"
            />
            <Button type="submit" size="sm" loading={busy}>
              <Send size={13} /> Reply
            </Button>
          </div>
          <SupportAttachmentPicker attachment={attachment} onChange={setAttachment} />
        </form>
      )}
    </div>
  );
}

export function SupportQueryCard({ item, myUserId, onReplied, isAdmin = false, actions = null, expanded, onToggle }) {
  const replyCount = item.messages?.length || 0;
  return (
    <Card className="grid gap-2.5">
      <div className="flex flex-wrap items-start justify-between gap-2">
        <button
          type="button"
          onClick={onToggle}
          aria-expanded={expanded}
          className="flex-1 min-w-52 text-left group flex items-start gap-2.5"
        >
          <span className="mt-0.5 p-1 rounded-lg bg-pale/70 text-brand group-hover:bg-pale shrink-0">
            {expanded ? <ChevronUp size={15} /> : <ChevronDown size={15} />}
          </span>
          <div className="min-w-0 flex-1">
            <div className="flex flex-wrap items-center gap-2">
              <span className="font-bold text-sm group-hover:text-brand transition">#{item.id} · {item.subject}</span>
              <StatusBadge status={item.status} />
              <span className="px-2 py-0.5 rounded-full bg-gray-100 text-xs font-medium">{label(item.category)}</span>
              {replyCount > 0 && (
                <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full bg-pale text-brand text-xs font-semibold">
                  <MessageSquare size={11} /> {replyCount}
                </span>
              )}
            </div>
            <div className="text-xs text-gray-500 mt-1">
              {isAdmin ? (
                <>
                  Raised by <b>{item.user_name}</b> ({item.user_role.toLowerCase()} · {item.user_email}) · {ago(item.created_at)}
                  {item.page_url && <> · route <code className="bg-gray-100 px-1 rounded">{item.page_url}</code></>}
                </>
              ) : (
                <>Raised {ago(item.created_at)}{!expanded && item.description ? ` · ${item.description.slice(0, 75)}${item.description.length > 75 ? '…' : ''}` : ''}</>
              )}
            </div>
          </div>
        </button>
        {actions && <div className="shrink-0">{actions}</div>}
      </div>

      {expanded && (
        <div className="grid gap-3 pt-1">
          <p className="text-sm text-gray-700 whitespace-pre-line">{item.description}</p>
          <SupportThread item={item} myUserId={myUserId} onReplied={onReplied} />
        </div>
      )}
    </Card>
  );
}
