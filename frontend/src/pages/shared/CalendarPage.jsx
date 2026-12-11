import { useMemo, useState } from 'react';
import { Link } from 'react-router-dom';
import { Calendar as CalIcon, ChevronLeft, ChevronRight, Download, ExternalLink, Video } from 'lucide-react';
import { toast } from 'sonner';
import { Button, Card, Tabs } from '../../components/ui';
import { StatusBadge } from '../../components/common/Cards';
import { PageHeader } from '../../components/common/PageHeader';
import { EmptyState, Load } from '../../components/common/States';
import { useAsync } from '../../hooks/useAsync';
import { useAuth } from '../../hooks/useAuth';
import { communicationService } from '../../services/communicationService';
import { fmtDate } from '../../lib/utils';

const DAYS = ['Sun', 'Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat'];
const KIND_COLOR = {
  SESSION: 'bg-violet-100 text-violet-800 hover:bg-violet-200',
  GOAL: 'bg-amber-100 text-amber-800 hover:bg-amber-200',
  REQUEST_EXPIRY: 'bg-rose-100 text-rose-800 hover:bg-rose-200',
  ACTIVITY: 'bg-emerald-100 text-emerald-800 hover:bg-emerald-200',
};
const FINISHED_STATUSES = new Set(['CANCELLED', 'COMPLETED', 'DONE', 'LOGGED']);

function localDayKey(input) {
  const d = input instanceof Date ? input : new Date(input);
  if (Number.isNaN(d.getTime())) return '';
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`;
}

function eventTarget(ev, relBase, reqBase) {
  if (ev.relationship_id) return `${relBase}/${ev.relationship_id}`;
  if (ev.request_id) return reqBase;
  return null;
}

export default function CalendarPage() {
  const { user } = useAuth();
  const q = useAsync(communicationService.calendarEvents, []);
  const [tab, setTab] = useState('upcoming');
  const [cursor, setCursor] = useState(() => {
    const d = new Date();
    return new Date(d.getFullYear(), d.getMonth(), 1);
  });

  const relBase = user.role === 'MENTOR' ? '/mentor/mentees' : '/student/mentoring';
  const reqBase = `/${user.role.toLowerCase()}/requests`;

  const monthGrid = useMemo(() => {
    const y = cursor.getFullYear();
    const m = cursor.getMonth();
    const firstDay = new Date(y, m, 1).getDay();
    const totalDays = new Date(y, m + 1, 0).getDate();
    const cells = [];
    for (let i = 0; i < firstDay; i += 1) cells.push(null);
    for (let d = 1; d <= totalDays; d += 1) cells.push(new Date(y, m, d));
    return cells;
  }, [cursor]);

  const monthTitle = cursor.toLocaleDateString('en-IN', { month: 'long', year: 'numeric' });

  const downloadIcs = async (eventId) => {
    const sessionId = Number(String(eventId).replace('session-', ''));
    if (!sessionId) return;
    try {
      await communicationService.downloadIcs(sessionId);
      toast.success('Calendar invite (.ics) downloaded');
    } catch (err) {
      toast.error(err.message);
    }
  };

  return (
    <>
      <PageHeader
        title="Calendar & Tasks"
        sub="Track upcoming meets, goal deadlines, request expiries, and completed sessions."
      />
      <Load q={q} rows={3} className="h-24">
        {(events) => {
          const nowMs = Date.now();
          const upcomingEvents = events.filter(
            (e) => !FINISHED_STATUSES.has(e.status) && new Date(e.ends_at || e.starts_at).getTime() >= nowMs
          );
          const sessionEvents = events.filter((e) => e.kind === 'SESSION');
          const pastEvents = events.filter(
            (e) => FINISHED_STATUSES.has(e.status) || new Date(e.ends_at || e.starts_at).getTime() < nowMs
          );
          const filtered =
            tab === 'upcoming'
              ? upcomingEvents
              : tab === 'sessions'
              ? sessionEvents
              : tab === 'past'
              ? pastEvents
              : events;
          const todayKey = localDayKey(new Date());

          return (
            <div className="grid gap-6">
              <div className="flex flex-wrap items-center justify-between gap-3">
                <Tabs
                  value={tab}
                  onChange={setTab}
                  tabs={[
                    { id: 'upcoming', label: 'Upcoming & Deadlines', count: upcomingEvents.length },
                    { id: 'sessions', label: 'Meets & Sessions', count: sessionEvents.length },
                    { id: 'past', label: 'Past & Completed', count: pastEvents.length },
                    { id: 'all', label: 'All History', count: events.length },
                  ]}
                />
                <div className="flex items-center gap-2">
                  <Button size="sm" variant="outline" onClick={() => setCursor(new Date(cursor.getFullYear(), cursor.getMonth() - 1, 1))}>
                    <ChevronLeft size={15} />
                  </Button>
                  <span className="text-sm font-bold min-w-36 text-center">{monthTitle}</span>
                  <Button size="sm" variant="outline" onClick={() => setCursor(new Date(cursor.getFullYear(), cursor.getMonth() + 1, 1))}>
                    <ChevronRight size={15} />
                  </Button>
                </div>
              </div>

              <Card className="!p-4 overflow-x-auto">
                <div className="grid grid-cols-7 gap-2 min-w-[640px] text-center text-xs font-semibold text-gray-500 mb-2">
                  {DAYS.map((d) => <div key={d}>{d}</div>)}
                </div>
                <div className="grid grid-cols-7 gap-2 min-w-[640px]">
                  {monthGrid.map((dateObj, idx) => {
                    if (!dateObj) return <div key={`empty-${idx}`} className="min-h-20 rounded-xl bg-gray-50/50" />;
                    const isoDay = localDayKey(dateObj);
                    const dayEvents = filtered.filter((e) => localDayKey(e.starts_at) === isoDay);
                    const isToday = isoDay === todayKey;
                    return (
                      <div key={isoDay} className={`min-h-24 p-2 rounded-xl border text-left flex flex-col gap-1 ${isToday ? 'border-brand bg-pale/40' : 'border-black/5 bg-white'}`}>
                        <div className={`text-xs font-bold ${isToday ? 'text-brand' : 'text-gray-600'}`}>{dateObj.getDate()}</div>
                        {dayEvents.slice(0, 3).map((ev) => {
                          const target = eventTarget(ev, relBase, reqBase);
                          const pillClass = `block text-[10px] px-1.5 py-0.5 rounded font-medium truncate transition ${KIND_COLOR[ev.kind] || 'bg-gray-100 hover:bg-gray-200'}`;
                          return target ? (
                            <Link key={ev.id} to={target} className={pillClass} title={`${ev.title} — click to open`}>
                              {ev.title}
                            </Link>
                          ) : (
                            <div key={ev.id} className={pillClass} title={ev.title}>
                              {ev.title}
                            </div>
                          );
                        })}
                        {dayEvents.length > 3 && <div className="text-[10px] text-gray-400">+{dayEvents.length - 3} more</div>}
                      </div>
                    );
                  })}
                </div>
              </Card>

              <div className="grid gap-3">
                {filtered.length === 0 ? (
                  <EmptyState icon={CalIcon} title="No events in this tab" text="Switch tabs or propose a session inside an active mentoring workspace." />
                ) : (
                  filtered.map((ev) => {
                    const target = eventTarget(ev, relBase, reqBase);
                    return (
                    <Card key={ev.id} className="flex flex-wrap items-center justify-between gap-4 hover:shadow-md transition-shadow">
                      <div className="min-w-0 flex-1">
                        <div className="flex flex-wrap items-center gap-2 mb-1">
                          <span className={`px-2 py-0.5 rounded-full text-[11px] font-semibold ${KIND_COLOR[ev.kind] || 'bg-gray-100'}`}>
                            {ev.kind.replace('_', ' ')}
                          </span>
                          <StatusBadge status={ev.status} />
                          <span className="text-xs text-gray-500">
                            {fmtDate(ev.starts_at)} · {new Date(ev.starts_at).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })}
                          </span>
                        </div>
                        {target ? (
                          <Link to={target} className="font-bold text-sm text-indigo2 hover:text-brand hover:underline block truncate">
                            {ev.title}
                          </Link>
                        ) : (
                          <div className="font-bold text-sm">{ev.title}</div>
                        )}
                        <div className="text-xs text-gray-500">{ev.subtitle}</div>
                      </div>
                      <div className="flex flex-wrap gap-2">
                        {ev.meeting_url && (
                          <a href={ev.meeting_url} target="_blank" rel="noreferrer">
                            <Button size="sm" variant="accent"><Video size={14} /> Join Meet</Button>
                          </a>
                        )}
                        {ev.google_calendar_url && (
                          <a href={ev.google_calendar_url} target="_blank" rel="noreferrer">
                            <Button size="sm" variant="outline"><ExternalLink size={14} /> Google Calendar</Button>
                          </a>
                        )}
                        {ev.kind === 'SESSION' && (
                          <Button size="sm" variant="ghost" onClick={() => downloadIcs(ev.id)} title="Download .ics invite">
                            <Download size={14} /> .ics
                          </Button>
                        )}
                        {ev.relationship_id && (
                          <Link to={`${relBase}/${ev.relationship_id}`}>
                            <Button size="sm" variant="outline">Open workspace</Button>
                          </Link>
                        )}
                        {ev.request_id && (
                          <Link to={reqBase}>
                            <Button size="sm" variant="outline">View request</Button>
                          </Link>
                        )}
                      </div>
                    </Card>
                    );
                  })
                )}
              </div>
            </div>
          );
        }}
      </Load>
    </>
  );
}
