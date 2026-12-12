import { useEffect, useRef } from 'react';
import { useNavigate } from 'react-router-dom';
import { toast } from 'sonner';
import { useAuth } from '../../hooks/useAuth';
import { communicationService } from '../../services/communicationService';
import { notificationService } from '../../services/notificationService';

const ACTIVE_STATUSES = new Set(['PROPOSED', 'CONFIRMED', 'RESCHEDULE_REQUESTED']);
const FIVE_MIN_MS = 5 * 60 * 1000;
const FIFTEEN_MIN_MS = 15 * 60 * 1000;

function wasNotified(key) {
  try {
    return localStorage.getItem(key) === '1';
  } catch {
    return false;
  }
}

function markNotified(key) {
  try {
    localStorage.setItem(key, '1');
  } catch {
    /* ignore storage limits */
  }
}

export default function SessionReminderMonitor({ role }) {
  const { user } = useAuth();
  const nav = useNavigate();
  const eventsRef = useRef([]);

  useEffect(() => {
    if (!user || !['STUDENT', 'MENTOR'].includes(role)) return undefined;

    let cancelled = false;
    const relBase = role === 'MENTOR' ? '/mentor/mentees' : '/student/mentoring';

    const syncServerReminders = async () => {
      try {
        await notificationService.checkSessionReminders();
        if (!cancelled) window.dispatchEvent(new Event('rs:notifications-updated'));
      } catch {
        /* non-fatal background poll */
      }
    };

    const loadEvents = async () => {
      try {
        const list = await communicationService.calendarEvents();
        if (!cancelled) {
          eventsRef.current = (list || []).filter(
            (ev) => ev.kind === 'SESSION' && ACTIVE_STATUSES.has(ev.status)
          );
        }
      } catch {
        /* ignore transient fetch failure */
      }
    };

    const evaluateTimers = () => {
      const now = Date.now();
      for (const ev of eventsRef.current) {
        const startMs = new Date(ev.starts_at).getTime();
        const endMs = ev.ends_at ? new Date(ev.ends_at).getTime() : startMs + 3600000;
        if (Number.isNaN(startMs) || endMs < now) continue;

        const diffMs = startMs - now;
        const startTimeText = new Date(startMs).toLocaleTimeString([], {
          hour: '2-digit',
          minute: '2-digit',
        });

        const openAction = ev.meeting_url
          ? { label: 'Join Meet', onClick: () => window.open(ev.meeting_url, '_blank', 'noopener,noreferrer') }
          : ev.relationship_id
          ? { label: 'Open Workspace', onClick: () => nav(`${relBase}/${ev.relationship_id}`) }
          : undefined;

        if (diffMs > 0 && diffMs <= FIVE_MIN_MS) {
          const key = `rs.rem.5m.${user.id}.${ev.id}.${ev.starts_at}`;
          if (!wasNotified(key)) {
            markNotified(key);
            const mins = Math.max(1, Math.ceil(diffMs / 60000));
            toast.warning(`Starting in ${mins} min: "${ev.title}" (${startTimeText})`, {
              description: ev.subtitle,
              duration: 12000,
              action: openAction,
            });
            syncServerReminders();
          }
        } else if (diffMs <= 0 && diffMs >= -FIFTEEN_MIN_MS) {
          const key = `rs.rem.start.${user.id}.${ev.id}.${ev.starts_at}`;
          if (!wasNotified(key)) {
            markNotified(key);
            toast.success(`Starting now: "${ev.title}"`, {
              description: `${ev.subtitle} · scheduled for ${startTimeText}`,
              duration: 15000,
              action: openAction,
            });
            syncServerReminders();
          }
        }
      }
    };

    const refreshAll = async () => {
      await loadEvents();
      evaluateTimers();
      await syncServerReminders();
    };

    refreshAll();
    const fetchTimer = setInterval(refreshAll, 25000);
    const tickTimer = setInterval(evaluateTimers, 5000);
    const onSessionsUpdated = () => refreshAll();
    window.addEventListener('rs:sessions-updated', onSessionsUpdated);

    return () => {
      cancelled = true;
      clearInterval(fetchTimer);
      clearInterval(tickTimer);
      window.removeEventListener('rs:sessions-updated', onSessionsUpdated);
    };
  }, [user?.id, role, nav]); // eslint-disable-line react-hooks/exhaustive-deps

  return null;
}
