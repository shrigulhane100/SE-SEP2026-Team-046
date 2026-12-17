import { useEffect, useRef, useState } from 'react';
import { Link, useLocation, useNavigate } from 'react-router-dom';
import { Bell } from 'lucide-react';
import { notificationService } from '../../services/notificationService';
import { useAsync } from '../../hooks/useAsync';
import { ago } from '../../lib/utils';

export function notificationTarget(n, role) {
  const base = role === 'ADMIN' ? '/admin' : role === 'MENTOR' ? '/mentor' : '/student';
  if (n.reference_type === 'REQUEST') return `${base}/requests`;
  if (n.reference_type === 'RELATIONSHIP') {
    return role === 'MENTOR' ? `/mentor/mentees/${n.reference_id}` : `/student/mentoring/${n.reference_id}`;
  }
  if (n.reference_type === 'SESSION') return `${base}/calendar`;
  if (n.reference_type === 'SUPPORT_QUERY') return `${base}/support`;
  if (n.reference_type === 'ANNOUNCEMENT') return `${base}/notifications`;
  return `${base}/notifications`;
}

export default function NotificationBell({ role }) {
  const [open, setOpen] = useState(false);
  const ref = useRef();
  const loc = useLocation();
  const nav = useNavigate();
  const q = useAsync(notificationService.list, []);
  useEffect(() => { const t = setInterval(q.reload, 20000); return () => clearInterval(t); }, [q.reload]);
  useEffect(() => {
    const onRefresh = () => q.reload();
    window.addEventListener('rs:notifications-updated', onRefresh);
    return () => window.removeEventListener('rs:notifications-updated', onRefresh);
  }, [q.reload]);
  useEffect(() => { q.reload(); setOpen(false); }, [loc.pathname]); // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(() => { const h = (e) => ref.current && !ref.current.contains(e.target) && setOpen(false); document.addEventListener('mousedown', h); return () => document.removeEventListener('mousedown', h); }, []);
  const items = q.data?.items.slice(0, 6) || [];
  const unread = q.data?.unread || 0;

  const openNotification = async (n) => {
    setOpen(false);
    if (!n.is_read) {
      await notificationService.read(n.id).catch(() => {});
      q.reload();
    }
    nav(notificationTarget(n, role));
  };

  return (
    <div className="relative" ref={ref}>
      <button onClick={() => setOpen(!open)} aria-label={`Notifications${unread ? `, ${unread} unread` : ''}`} className="relative p-2 rounded-xl hover:bg-pale">
        <Bell size={20} />
        {unread > 0 && <span className="absolute top-0.5 right-0.5 min-w-4 h-4 px-1 bg-peach text-white text-[10px] font-bold rounded-full flex items-center justify-center">{unread}</span>}
      </button>
      {open && (
        <div className="absolute right-0 mt-2 w-80 max-w-[85vw] bg-white rounded-card shadow-2xl border border-black/5 z-40">
          <div className="flex items-center justify-between px-4 py-3 border-b">
            <b className="text-sm">Notifications</b>
            {unread > 0 && <button className="text-xs text-brand font-semibold" onClick={async () => { await notificationService.readAll(); q.reload(); }}>Mark all read</button>}
          </div>
          {items.length === 0 ? (
            <p className="p-4 text-sm text-gray-500">You&apos;re all caught up.</p>
          ) : (
            items.map((n) => (
              <button
                key={n.id}
                onClick={() => openNotification(n)}
                className={`w-full text-left px-4 py-3 text-sm border-b last:border-0 hover:bg-pale/40 transition ${n.is_read ? '' : 'bg-pale/50 font-medium'}`}
              >
                <div>{n.message}</div>
                <div className="text-xs text-gray-400 mt-0.5">{ago(n.created_at)}</div>
              </button>
            ))
          )}
          <Link to={`/${role.toLowerCase()}/notifications`} className="block text-center text-sm font-semibold text-brand py-3">View all</Link>
        </div>
      )}
    </div>
  );
}
