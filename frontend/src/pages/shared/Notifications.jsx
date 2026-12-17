import { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { ArrowRight, Bell, CheckCheck, Megaphone, Send } from 'lucide-react';
import { toast } from 'sonner';
import { Button, Card, Field, Input, Select, Tabs, Textarea } from '../../components/ui';
import { PageHeader } from '../../components/common/PageHeader';
import { EmptyState, Load } from '../../components/common/States';
import { notificationTarget } from '../../components/common/NotificationBell';
import { useAsync } from '../../hooks/useAsync';
import { useAuth } from '../../hooks/useAuth';
import { notificationService } from '../../services/notificationService';
import { ago } from '../../lib/utils';

export default function Notifications() {
  const { user } = useAuth();
  const nav = useNavigate();
  const q = useAsync(notificationService.list, []);
  const [tab, setTab] = useState('all');

  const [showComposer, setShowComposer] = useState(false);
  const [title, setTitle] = useState('');
  const [message, setMessage] = useState('');
  const [targetRole, setTargetRole] = useState('ALL');
  const [sendEmail, setSendEmail] = useState(false);
  const [sending, setSending] = useState(false);

  const handleOpen = async (n) => {
    if (!n.is_read) {
      await notificationService.read(n.id).catch(() => {});
    }
    if (n.reference_type === 'ANNOUNCEMENT') {
      q.reload();
      return;
    }
    nav(notificationTarget(n, user.role));
  };

  const sendAnnouncement = async (e) => {
    e.preventDefault();
    if (title.trim().length < 3) {
      toast.error('Enter an announcement title (at least 3 characters).');
      return;
    }
    if (message.trim().length < 5) {
      toast.error('Enter an announcement message (at least 5 characters).');
      return;
    }
    setSending(true);
    try {
      const res = await notificationService.broadcast({
        title: title.trim(),
        message: message.trim(),
        target_role: targetRole,
        send_email: sendEmail,
      });
      toast.success(`Announcement sent to ${res.sent_count} active user(s).`);
      setTitle('');
      setMessage('');
      setShowComposer(false);
      q.reload();
      window.dispatchEvent(new Event('rs:notifications-updated'));
    } catch (err) {
      toast.error(err.message);
    } finally {
      setSending(false);
    }
  };

  return (
    <>
      <PageHeader
        title="Notifications"
        sub="Click any alert to open the corresponding request, mentoring workspace, calendar event, or query."
        actions={
          <div className="flex flex-wrap gap-2">
            {user?.role === 'ADMIN' && (
              <Button variant="accent" size="sm" onClick={() => setShowComposer(!showComposer)}>
                <Megaphone size={15} /> {showComposer ? 'Close Announcement' : 'Broadcast Announcement'}
              </Button>
            )}
            <Button variant="outline" size="sm" onClick={async () => { await notificationService.readAll(); q.reload(); }}>
              <CheckCheck size={15} /> Mark all read
            </Button>
          </div>
        }
      />

      {user?.role === 'ADMIN' && showComposer && (
        <Card className="mb-6 border-brand/20 bg-ivory">
          <form onSubmit={sendAnnouncement} className="grid gap-3">
            <div className="flex items-center gap-2 font-bold text-brand text-sm">
              <Megaphone size={16} /> Send Platform Update or Announcement
            </div>
            <div className="grid sm:grid-cols-3 gap-3">
              <Field label="Title" className="sm:col-span-2">
                <Input
                  placeholder="e.g. Placement Mock Interview Week Registration Open"
                  value={title}
                  onChange={(e) => setTitle(e.target.value)}
                  maxLength={120}
                />
              </Field>
              <Field label="Audience">
                <Select value={targetRole} onChange={(e) => setTargetRole(e.target.value)}>
                  <option value="ALL">All active users</option>
                  <option value="STUDENT">Students only</option>
                  <option value="MENTOR">Mentors only</option>
                </Select>
              </Field>
            </div>
            <Field label="Message">
              <Textarea
                className="!h-20"
                placeholder="Write the update or announcement to deliver to users..."
                value={message}
                onChange={(e) => setMessage(e.target.value)}
                maxLength={1000}
              />
            </Field>
            <div className="flex flex-wrap items-center justify-between gap-3">
              <label className="inline-flex items-center gap-2 text-xs text-gray-600 cursor-pointer">
                <input
                  type="checkbox"
                  checked={sendEmail}
                  onChange={(e) => setSendEmail(e.target.checked)}
                />
                Also email active recipients (when SMTP is enabled)
              </label>
              <Button type="submit" size="sm" variant="accent" loading={sending}>
                <Send size={14} /> Send Announcement
              </Button>
            </div>
          </form>
        </Card>
      )}

      <Load q={q} rows={4} className="h-14">
        {({ items, unread }) => {
          const list = tab === 'unread' ? items.filter((n) => !n.is_read) : items;
          return (
            <>
              <Tabs tabs={[{ id: 'all', label: 'All', count: items.length }, { id: 'unread', label: 'Unread', count: unread }]} value={tab} onChange={setTab} />
              <div className="mt-4">
                {list.length ? (
                  <Card className="!p-0 divide-y">
                    {list.map((n) => (
                      <button
                        key={n.id}
                        onClick={() => handleOpen(n)}
                        className={`w-full text-left px-5 py-4 flex gap-3 items-center hover:bg-pale/40 transition ${n.is_read ? '' : 'bg-pale/40'}`}
                      >
                        <span className={`w-2 h-2 rounded-full shrink-0 ${n.is_read ? 'bg-gray-300' : 'bg-accent'}`} />
                        <span className="flex-1 text-sm flex flex-wrap items-center gap-2">
                          {n.type === 'ANNOUNCEMENT' && (
                            <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-[11px] font-semibold bg-brand/10 text-brand">
                              <Megaphone size={11} /> Announcement
                            </span>
                          )}
                          <span>{n.message}</span>
                        </span>
                        <span className="text-xs text-gray-400 whitespace-nowrap">{ago(n.created_at)}</span>
                        <ArrowRight size={14} className="text-gray-400 shrink-0" />
                      </button>
                    ))}
                  </Card>
                ) : (
                  <EmptyState icon={Bell} title="You're all caught up" />
                )}
              </div>
            </>
          );
        }}
      </Load>
    </>
  );
}
