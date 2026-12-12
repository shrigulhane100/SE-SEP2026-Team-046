import { useEffect, useState } from 'react';
import { Link, useParams } from 'react-router-dom';
import {
  ArrowLeft,
  Calendar,
  CheckCheck,
  Download,
  ExternalLink,
  Flag,
  Info,
  LogOut,
  Mail,
  Maximize2,
  MessageSquare,
  Pause,
  Play,
  Plus,
  Send,
  Star,
  StickyNote,
  Tag,
  Video,
  XCircle,
} from 'lucide-react';
import { toast } from 'sonner';
import { Avatar, Button, Card, ConfirmationDialog, Dialog, Field, Input, Progress, Select, Textarea, cn } from '../../components/ui';
import { StatusBadge } from '../../components/common/Cards';
import { AttachmentsView } from '../../components/common/ProfileMedia';
import { openAgendaChat, parseAgendaMessage } from '../../components/common/AgendaChatPopup';
import { EmptyState, Load } from '../../components/common/States';
import { useAsync } from '../../hooks/useAsync';
import { useAuth } from '../../hooks/useAuth';
import { relationshipService as svc } from '../../services/relationshipService';
import { communicationService } from '../../services/communicationService';
import { profileService } from '../../services/profileService';
import { act, ago, fmtDate, label } from '../../lib/utils';

const ACT = ['MEETING', 'RESUME_REVIEW', 'MOCK_INTERVIEW', 'CHECK_IN', 'OTHER'];
const GOAL_STATES = [
  { value: 'TODO', label: 'To Do', active: 'bg-slate-700 text-white border-slate-700' },
  { value: 'IN_PROGRESS', label: 'In Progress', active: 'bg-amber-500 text-white border-amber-500' },
  { value: 'DONE', label: 'Done', active: 'bg-emerald-600 text-white border-emerald-600' },
];
const Stars = ({ value, onChange }) => (
  <div className="flex gap-1" role="radiogroup" aria-label="Rating">
    {[1, 2, 3, 4, 5].map((n) => (
      <button
        key={n}
        type="button"
        role="radio"
        aria-checked={value === n}
        aria-label={`${n} star${n > 1 ? 's' : ''}`}
        onClick={() => onChange?.(n)}
        className={n <= value ? 'text-amber-400' : 'text-gray-300'}
      >
        <Star size={22} fill="currentColor" />
      </button>
    ))}
  </div>
);

export default function RelationshipPage() {
  const { id } = useParams();
  const { user } = useAuth();
  const role = user.role;
  const base = role === 'STUDENT' ? '/student/mentoring' : '/mentor/mentees';

  const q = useAsync(() => svc.get(id), [id]);
  const msgQ = useAsync(() => communicationService.messages(id), [id]);
  const sessQ = useAsync(() => communicationService.sessions(id), [id]);

  const [goal, setGoal] = useState('');
  const [goalDate, setGoalDate] = useState('');
  const [a, setA] = useState({ activity_type: 'MEETING', notes: '', activity_date: new Date().toISOString().slice(0, 10) });
  const [confirm, setConfirm] = useState(null);
  const [report, setReport] = useState(false);
  const [reason, setReason] = useState('');
  const [fb, setFb] = useState({ rating: 0, comments: '' });

  const [chatText, setChatText] = useState('');
  const [chatLink, setChatLink] = useState('');
  const [sendingMsg, setSendingMsg] = useState(false);

  const [showSchedule, setShowSchedule] = useState(false);
  const [sched, setSched] = useState({
    title: '',
    date: new Date(Date.now() + 86400000).toISOString().slice(0, 10),
    time: '18:00',
    durationMins: 45,
    mode: 'VIDEO',
    agenda: '',
    custom_meeting_url: '',
  });
  const [activeNoteSession, setActiveNoteSession] = useState(null);
  const [noteDraft, setNoteDraft] = useState('');
  const [noteGoalDraft, setNoteGoalDraft] = useState('');
  const [exporting, setExporting] = useState(false);

  useEffect(() => {
    const m = q.data?.feedback.find((f) => f.given_by === user.id);
    if (m) setFb({ rating: m.rating, comments: m.comments });
  }, [q.data?.id]); // eslint-disable-line react-hooks/exhaustive-deps

  // Lightweight polling & popup sync for chat & session updates while workspace is open
  useEffect(() => {
    const timer = setInterval(() => {
      msgQ.reload();
      sessQ.reload();
    }, 12000);
    const onChatSync = () => msgQ.reload();
    window.addEventListener('rs:chat-updated', onChatSync);
    return () => {
      clearInterval(timer);
      window.removeEventListener('rs:chat-updated', onChatSync);
    };
  }, [msgQ.reload, sessQ.reload]);

  const run = async (fn, ok) => { if (await act(fn, ok)) q.reload(); };

  const sendMessage = async (e) => {
    e.preventDefault();
    if (!chatText.trim()) return;
    setSendingMsg(true);
    try {
      await communicationService.sendMessage(id, {
        body: chatText.trim(),
        attachment_url: chatLink.trim() || null,
        attachment_label: chatLink.trim() ? 'Shared resource' : null,
      });
      setChatText('');
      setChatLink('');
      msgQ.reload();
      window.dispatchEvent(new Event('rs:chat-updated'));
    } catch (err) {
      toast.error(err.message);
    } finally {
      setSendingMsg(false);
    }
  };

  const proposeSession = async (e) => {
    e.preventDefault();
    if (sched.title.trim().length < 3) {
      toast.error('Please enter a session title (at least 3 characters).');
      return;
    }
    const starts = new Date(`${sched.date}T${sched.time}:00`);
    const ends = new Date(starts.getTime() + Number(sched.durationMins) * 60000);
    const created = await act(
      () =>
        communicationService.createSession(id, {
          title: sched.title.trim(),
          agenda: sched.agenda.trim(),
          mode: sched.mode,
          starts_at: starts.toISOString(),
          ends_at: ends.toISOString(),
          custom_meeting_url: sched.custom_meeting_url.trim() || null,
          sync_google_calendar: true,
        }),
      'Session scheduled and invite dispatched!'
    );
    if (created) {
      setShowSchedule(false);
      setSched({ ...sched, title: '', agenda: '', custom_meeting_url: '' });
      sessQ.reload();
      window.dispatchEvent(new Event('rs:sessions-updated'));
    }
  };

  const sessionAction = async (sessionId, action, extra = {}, okMsg = 'Session updated') => {
    const res = await act(() => communicationService.updateSession(sessionId, { action, ...extra }), okMsg);
    if (res) {
      sessQ.reload();
      q.reload();
      window.dispatchEvent(new Event('rs:sessions-updated'));
    }
  };

  const saveSessionNotes = async (e) => {
    e.preventDefault();
    if (!activeNoteSession) return;
    await sessionAction(
      activeNoteSession.id,
      'update_notes',
      {
        notes: noteDraft,
        create_goal_title: noteGoalDraft.trim() || null,
      },
      noteGoalDraft.trim() ? 'Notes saved and action goal added!' : 'Session notes saved'
    );
    setActiveNoteSession(null);
    setNoteGoalDraft('');
  };

  const exportCsv = async () => {
    setExporting(true);
    try {
      await profileService.exportMentoring();
      toast.success('Mentoring summary CSV exported.');
    } catch (err) {
      toast.error(err.message);
    } finally {
      setExporting(false);
    }
  };

  return (
    <>
      <Link to={base} className="inline-flex items-center gap-1 text-sm text-brand font-semibold mb-4">
        <ArrowLeft size={14} /> Back
      </Link>
      <Load q={q} rows={2} className="h-64">
        {(r) => {
          const who = role === 'STUDENT' ? r.mentor : r.student;
          const open = ['ACTIVE', 'PAUSED'].includes(r.status);
          const mine = r.feedback.find((f) => f.given_by === user.id);

          return (
            <div className="grid gap-6">
              <Card className="grid gap-4">
                <div className="flex flex-wrap items-center gap-4 justify-between">
                  <div className="flex items-center gap-4">
                    <Avatar name={who.name} src={who.avatar_url} size={60} />
                    <div>
                      <h1 className="text-xl font-extrabold">{who.name}</h1>
                      <p className="text-sm text-gray-500">
                        {role === 'STUDENT' ? `${who.current_role || 'Mentor'} · ${who.organisation || ''}` : `${who.education || 'Student'} · ${who.roll_number || ''}`}
                      </p>
                      <div className="flex flex-wrap items-center gap-2 mt-2 text-xs">
                        <StatusBadge status={r.status} />
                        <span className="px-2.5 py-1 rounded-full bg-pale text-brand font-medium">{r.area}</span>
                        <span className="text-gray-500">{label(r.type)} · started {fmtDate(r.started_at)}</span>
                        {who.email && (
                          <a href={`mailto:${who.email}`} className="inline-flex items-center gap-1 text-brand font-medium hover:underline">
                            <Mail size={12} /> {who.email}
                          </a>
                        )}
                      </div>
                    </div>
                  </div>
                  <div className="flex flex-wrap gap-2">
                    <Button variant="outline" size="sm" onClick={() => openAgendaChat({ relationshipId: r.id })}>
                      <MessageSquare size={14} /> Agenda Chat Popup
                    </Button>
                    <Button variant="outline" size="sm" loading={exporting} onClick={exportCsv}>
                      <Download size={14} /> Export CSV
                    </Button>
                    {open && (
                      <>
                        {r.status === 'ACTIVE' ? (
                          <Button variant="outline" size="sm" onClick={() => setConfirm({ s: 'PAUSED', t: 'Pause this mentoring?', x: 'Pausing keeps the relationship on hold. You can resume any time.' })}>
                            <Pause size={15} /> Pause
                          </Button>
                        ) : (
                          <Button variant="outline" size="sm" onClick={() => run(() => svc.setStatus(r.id, 'ACTIVE'), 'Mentoring resumed')}>
                            <Play size={15} /> Resume
                          </Button>
                        )}
                        {role === 'MENTOR' ? (
                          <>
                            <Button variant="success" size="sm" onClick={() => setConfirm({ s: 'COMPLETED', t: 'Mark mentoring as completed?', x: 'Completing records a successful mentoring milestone. You can both still share feedback afterwards.' })}>
                              <CheckCheck size={15} /> Complete
                            </Button>
                            <Button variant="dangerOutline" size="sm" onClick={() => setConfirm({ s: 'CLOSED', t: 'Close this relationship?', x: 'Use this if mentoring cannot continue. It frees up your capacity.', d: true })}>
                              <XCircle size={15} /> Close
                            </Button>
                          </>
                        ) : (
                          <Button variant="dangerOutline" size="sm" onClick={() => setConfirm({ s: 'CLOSED', t: 'Leave this mentoring relationship?', x: 'Ending early lets you choose another mentor later. You can still share feedback afterwards.', d: true })}>
                            <LogOut size={15} /> Leave mentoring
                          </Button>
                        )}
                      </>
                    )}
                  </div>
                </div>
                {(who.resume_url || (who.links && who.links.length > 0)) && (
                  <div className="pt-3 border-t border-black/5">
                    <AttachmentsView resumeUrl={who.resume_url} resumeFilename={who.resume_filename} links={who.links} />
                  </div>
                )}
              </Card>

              {r.type === 'ONE_TIME' && (
                <div className="rounded-xl border border-sky-200 bg-sky-50 px-4 py-3 text-xs text-sky-950 flex items-center gap-2">
                  <Info size={15} className="text-sky-700 shrink-0" />
                  <span>
                    <b>One-time conversation:</b> Focused on your scheduled Meet, Agenda Chat, and Feedback. Completing your first session will automatically mark this mentoring completed and doesn&apos;t occupy long-term mentor capacity.
                  </span>
                </div>
              )}

              <div className="grid lg:grid-cols-2 gap-6">
                {/* Scheduled Meets & Calendar */}
                <Card className="flex flex-col gap-4">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div>
                      <h2 className="font-bold flex items-center gap-2"><Calendar size={17} /> Meets &amp; Sessions</h2>
                      {role === 'STUDENT' && (
                        <p className="text-[11px] text-gray-400">Meets are scheduled by your mentor.</p>
                      )}
                    </div>
                    {open && role === 'MENTOR' && (
                      <Button size="sm" variant="accent" onClick={() => setShowSchedule(!showSchedule)}>
                        <Plus size={14} /> {showSchedule ? 'Hide form' : 'Schedule meet'}
                      </Button>
                    )}
                  </div>

                  {showSchedule && open && role === 'MENTOR' && (
                    <form onSubmit={proposeSession} className="grid gap-3 p-3.5 rounded-xl bg-ivory border border-black/5">
                      <Field label="Session topic">
                        <Input value={sched.title} onChange={(e) => setSched({ ...sched, title: e.target.value })} placeholder="e.g. Resume review & mock questions" />
                      </Field>
                      <div className="grid grid-cols-3 gap-2">
                        <Field label="Date"><Input type="date" value={sched.date} onChange={(e) => setSched({ ...sched, date: e.target.value })} /></Field>
                        <Field label="Time"><Input type="time" value={sched.time} onChange={(e) => setSched({ ...sched, time: e.target.value })} /></Field>
                        <Field label="Duration">
                          <Select value={sched.durationMins} onChange={(e) => setSched({ ...sched, durationMins: e.target.value })}>
                            <option value={30}>30 min</option>
                            <option value={45}>45 min</option>
                            <option value={60}>60 min</option>
                          </Select>
                        </Field>
                      </div>
                      <div className="grid grid-cols-2 gap-2">
                        <Field label="Mode">
                          <Select value={sched.mode} onChange={(e) => setSched({ ...sched, mode: e.target.value })}>
                            <option value="VIDEO">Video Meet (Google/Jitsi)</option>
                            <option value="CALL">Voice Call</option>
                            <option value="CHAT">Async Chat Review</option>
                          </Select>
                        </Field>
                        <Field label="Custom meet link (optional)">
                          <Input value={sched.custom_meeting_url} onChange={(e) => setSched({ ...sched, custom_meeting_url: e.target.value })} placeholder="Auto Meet link if blank" />
                        </Field>
                      </div>
                      <Field label="Agenda (optional)">
                        <Textarea className="!h-16" value={sched.agenda} onChange={(e) => setSched({ ...sched, agenda: e.target.value })} placeholder="Key points to cover" />
                      </Field>
                      <Button type="submit" size="sm">Send session invite</Button>
                    </form>
                  )}

                  <Load q={sessQ} rows={2} className="h-20">
                    {(sessions) => sessions.length === 0 ? (
                      <EmptyState icon={Calendar} title="No sessions scheduled" text="Propose a video call or check-in to get a calendar invite & meeting link." />
                    ) : (
                      <div className="grid gap-3 max-h-[380px] overflow-y-auto pr-1">
                        {sessions.map((s) => {
                          const startMs = new Date(s.starts_at).getTime();
                          const endMs = new Date(s.ends_at).getTime();
                          const nowMs = Date.now();
                          const isFinished = ['CANCELLED', 'COMPLETED'].includes(s.status) || endMs < nowMs;
                          const minsToStart = Math.round((startMs - nowMs) / 60000);
                          const timingTag = !isFinished && startMs <= nowMs
                            ? 'Live now'
                            : !isFinished && minsToStart <= 5
                            ? `In ${Math.max(1, minsToStart)} min`
                            : !isFinished
                            ? 'Upcoming'
                            : 'Past';
                          return (
                          <div key={s.id} className={cn('p-3 rounded-xl border grid gap-2 text-sm', !isFinished && minsToStart <= 5 ? 'bg-amber-50/70 border-amber-300' : 'bg-ivory border-black/5')}>
                            <div className="flex flex-wrap items-center justify-between gap-2">
                              <div className="flex items-center gap-2 min-w-0">
                                <b className="truncate">{s.title}</b>
                                <span className={cn('text-[10px] font-bold px-2 py-0.5 rounded-full uppercase tracking-wide', timingTag === 'Live now' ? 'bg-emerald-600 text-white' : timingTag.startsWith('In ') ? 'bg-amber-500 text-white' : timingTag === 'Upcoming' ? 'bg-pale text-brand' : 'bg-gray-200 text-gray-600')}>
                                  {timingTag}
                                </span>
                              </div>
                              <StatusBadge status={s.status} />
                            </div>
                            <div className="text-xs text-gray-500">
                              {fmtDate(s.starts_at)} · {new Date(s.starts_at).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })} – {new Date(s.ends_at).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })} · {label(s.mode)}
                            </div>
                            {s.agenda && <p className="text-xs text-gray-600">{s.agenda}</p>}
                            {s.notes && (
                              <div className="text-xs bg-white rounded-lg p-2 border border-black/5">
                                <span className="font-semibold text-brand">Session Notes:</span> {s.notes}
                              </div>
                            )}
                            <div className="flex flex-wrap gap-1.5 pt-1">
                              {s.meeting_url && s.status !== 'CANCELLED' && (
                                <a href={s.meeting_url} target="_blank" rel="noreferrer">
                                  <Button size="sm" variant="accent"><Video size={13} /> Join Meet</Button>
                                </a>
                              )}
                              <a href={s.google_calendar_url} target="_blank" rel="noreferrer">
                                <Button size="sm" variant="outline"><ExternalLink size={13} /> Google Cal</Button>
                              </a>
                              <Button size="sm" variant="ghost" onClick={() => act(() => communicationService.downloadIcs(s.id), 'Downloaded .ics invite')}>
                                <Download size={13} /> .ics
                              </Button>
                              {s.status === 'PROPOSED' && s.proposed_by !== user.id && (
                                <Button size="sm" variant="success" onClick={() => sessionAction(s.id, 'confirm', {}, 'Session confirmed!')}>Confirm</Button>
                              )}
                              {['PROPOSED', 'CONFIRMED', 'RESCHEDULE_REQUESTED'].includes(s.status) && (
                                <>
                                  <Button size="sm" variant="outline" onClick={() => sessionAction(s.id, 'complete', {}, r.type === 'ONE_TIME' ? 'Session completed — this one-time conversation is now marked completed!' : 'Session completed & logged to activities!')}>Complete</Button>
                                  <Button size="sm" variant="dangerOutline" onClick={() => sessionAction(s.id, 'cancel', {}, 'Session cancelled')}>Cancel</Button>
                                </>
                              )}
                              <Button size="sm" variant="ghost" onClick={() => { setActiveNoteSession(s); setNoteDraft(s.notes || ''); }}>
                                <StickyNote size={13} /> Notes
                              </Button>
                              <Button size="sm" variant="ghost" onClick={() => openAgendaChat({ relationshipId: r.id, agenda: `Session: ${s.title}` })}>
                                <MessageSquare size={13} /> Discuss
                              </Button>
                            </div>
                          </div>
                          );
                        })}
                      </div>
                    )}
                  </Load>
                </Card>

                {/* In-app Chat Discussion */}
                <Card className="flex flex-col gap-4">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <h2 className="font-bold flex items-center gap-2"><MessageSquare size={17} /> Discussion Chat</h2>
                    <Button size="sm" variant="outline" onClick={() => openAgendaChat({ relationshipId: r.id })}>
                      <Maximize2 size={13} /> Pop out window
                    </Button>
                  </div>
                  <Load q={msgQ} rows={2} className="h-24">
                    {(messages) => (
                      <div className="flex-1 max-h-[340px] min-h-[200px] overflow-y-auto grid gap-2.5 content-start pr-1">
                        {messages.length === 0 ? (
                          <p className="text-sm text-gray-500 text-center py-8">Start the conversation here or pop out the Agenda Chat window.</p>
                        ) : (
                          messages.map((m) => {
                            const mineMsg = m.sender_id === user.id;
                            const parsed = parseAgendaMessage(m.body);
                            return (
                              <div key={m.id} className={cn('max-w-[85%] rounded-2xl px-3.5 py-2.5 text-sm', mineMsg ? 'justify-self-end bg-brand text-white' : 'justify-self-start bg-ivory border border-black/5')}>
                                {!mineMsg && <div className="text-[11px] font-bold text-brand mb-0.5">{m.sender_name}</div>}
                                {parsed.agenda && (
                                  <div className={cn('inline-flex items-center gap-1 text-[10px] font-semibold px-2 py-0.5 rounded-full mb-1', mineMsg ? 'bg-white/20 text-white' : 'bg-pale text-brand')}>
                                    <Tag size={10} /> {parsed.agenda}
                                  </div>
                                )}
                                <div className="whitespace-pre-wrap break-words">{parsed.text}</div>
                                {m.attachment_url && (
                                  <a
                                    href={m.attachment_url}
                                    target="_blank"
                                    rel="noreferrer"
                                    className={cn('inline-flex items-center gap-1 text-xs underline mt-1', mineMsg ? 'text-white/90' : 'text-brand')}
                                  >
                                    <ExternalLink size={11} /> {m.attachment_label || m.attachment_url}
                                  </a>
                                )}
                                <div className={cn('text-[10px] mt-1', mineMsg ? 'text-white/75 text-right' : 'text-gray-400')}>
                                  {ago(m.created_at)}
                                </div>
                              </div>
                            );
                          })
                        )}
                      </div>
                    )}
                  </Load>
                  {open && role === 'MENTOR' && (
                    <form onSubmit={sendMessage} className="grid gap-2 pt-2 border-t border-black/5">
                      <Input
                        placeholder="Optional link attachment (https://...)"
                        value={chatLink}
                        onChange={(e) => setChatLink(e.target.value)}
                      />
                      <div className="flex gap-2">
                        <Input
                          placeholder="Write a message..."
                          value={chatText}
                          onChange={(e) => setChatText(e.target.value)}
                          aria-label="Chat message"
                        />
                        <Button type="submit" loading={sendingMsg} disabled={!chatText.trim()}>
                          <Send size={15} /> Send
                        </Button>
                      </div>
                    </form>
                  )}
                </Card>
              </div>

              <div className={cn('grid gap-6', (r.type !== 'ONE_TIME' || r.goals.length > 0) && 'lg:grid-cols-2')}>
                {(r.type !== 'ONE_TIME' || r.goals.length > 0) && (
                <Card>
                  <div className="flex flex-wrap justify-between items-center gap-2 mb-2">
                    <div>
                      <h2 className="font-bold">Goals</h2>
                      {role === 'STUDENT' && (
                        <p className="text-[11px] text-gray-400">Goals &amp; tasks are scheduled and updated by your mentor.</p>
                      )}
                    </div>
                    <span className="text-sm text-gray-500">{r.progress}% complete</span>
                  </div>
                  <Progress value={r.progress} className="mb-4" />
                  {r.goals.length === 0 && <p className="text-sm text-gray-500 mb-3">No goals yet. Add the first one together.</p>}
                  <ul className="grid gap-2 mb-4">
                    {r.goals.map((g) => (
                      <li key={g.id} className="flex flex-wrap items-center justify-between gap-3 p-3 rounded-xl bg-ivory">
                        <div className="min-w-0 flex-1">
                          <div className={cn('text-sm font-medium', g.status === 'DONE' && 'line-through text-gray-400')}>{g.title}</div>
                          <div className="text-xs text-gray-400">
                            by {g.created_by_name}{g.target_date ? ` · target ${fmtDate(g.target_date)}` : ''}
                          </div>
                        </div>
                        {role === 'MENTOR' && open ? (
                          <div className="inline-flex rounded-xl bg-white border border-black/10 p-0.5 gap-0.5 shrink-0" role="group" aria-label={`Status for ${g.title}`}>
                            {GOAL_STATES.map((st) => {
                              const active = g.status === st.value;
                              return (
                                <button
                                  key={st.value}
                                  type="button"
                                  aria-pressed={active}
                                  disabled={active}
                                  onClick={() => run(() => svc.setGoalStatus(g.id, st.value), `Goal marked as ${st.label}`)}
                                  className={cn(
                                    'px-2.5 py-1 rounded-lg text-[11px] font-semibold transition',
                                    active ? `${st.active} shadow-sm` : 'text-gray-600 hover:bg-pale'
                                  )}
                                >
                                  {st.label}
                                </button>
                              );
                            })}
                          </div>
                        ) : (
                          <StatusBadge status={g.status} />
                        )}
                      </li>
                    ))}
                  </ul>
                  {open && role === 'MENTOR' && (
                    <form
                      className="flex flex-wrap gap-2"
                      onSubmit={async (e) => {
                        e.preventDefault();
                        if (goal.trim() && await act(() => svc.addGoal(r.id, goal, goalDate || null), 'Goal added')) {
                          setGoal('');
                          setGoalDate('');
                          q.reload();
                        }
                      }}
                    >
                      <Input className="flex-1 min-w-44" placeholder="Add a goal" value={goal} onChange={(e) => setGoal(e.target.value)} aria-label="New goal" />
                      <Input className="w-40" type="date" value={goalDate} onChange={(e) => setGoalDate(e.target.value)} aria-label="Target date" title="Optional target date (shows on Calendar)" />
                      <Button type="submit" variant="accent"><Plus size={16} /> Add</Button>
                    </form>
                  )}
                </Card>
                )}

                <Card>
                  <h2 className="font-bold mb-4">Activity log</h2>
                  {open && role === 'MENTOR' && (
                    <form
                      className="grid gap-2 mb-4 p-3 rounded-xl bg-ivory"
                      onSubmit={async (e) => {
                        e.preventDefault();
                        if (a.notes.trim().length < 3) return;
                        if (await act(() => svc.addActivity(r.id, a), 'Activity logged')) {
                          setA({ ...a, notes: '' });
                          q.reload();
                        }
                      }}
                    >
                      <div className="grid grid-cols-2 gap-2">
                        <Select value={a.activity_type} onChange={(e) => setA({ ...a, activity_type: e.target.value })} aria-label="Activity type">
                          {ACT.map((t) => <option key={t} value={t}>{label(t)}</option>)}
                        </Select>
                        <Input type="date" value={a.activity_date} max={new Date().toISOString().slice(0, 10)} onChange={(e) => setA({ ...a, activity_date: e.target.value })} aria-label="Date" />
                      </div>
                      <Textarea className="!h-20" placeholder="Notes (visible to you and your counterpart only)" value={a.notes} onChange={(e) => setA({ ...a, notes: e.target.value })} />
                      <Button type="submit" size="sm" variant="accent" className="justify-self-end">Log activity</Button>
                    </form>
                  )}
                  {r.activities.length === 0 ? (
                    <EmptyState title="No activities yet" />
                  ) : (
                    <ol className="grid gap-3">
                      {r.activities.map((x) => (
                        <li key={x.id} className="border-l-2 border-accent pl-3">
                          <div className="text-sm font-semibold">{label(x.activity_type)} <span className="font-normal text-gray-400">· {fmtDate(x.activity_date)}</span></div>
                          <p className="text-sm text-gray-600">{x.notes}</p>
                          <div className="text-xs text-gray-400">{x.created_by_name} · {ago(x.created_at)}</div>
                        </li>
                      ))}
                    </ol>
                  )}
                </Card>
              </div>

              <Card>
                <h2 className="font-bold mb-1">Feedback</h2>
                <p className="text-xs text-gray-500 mb-4 flex gap-1"><Info size={13} className="mt-0.5" />Ratings help programme insights. You can update yours any time.</p>
                <div className="grid md:grid-cols-2 gap-6">
                  <div className="grid gap-3">
                    <Stars value={fb.rating} onChange={(n) => setFb({ ...fb, rating: n })} />
                    <Textarea className="!h-20" placeholder="Share a few words (optional)" value={fb.comments} onChange={(e) => setFb({ ...fb, comments: e.target.value })} />
                    <div className="flex flex-wrap gap-2">
                      <Button size="sm" disabled={!fb.rating} onClick={() => run(() => svc.feedback(r.id, fb), 'Feedback saved')}>
                        {mine ? 'Update feedback' : 'Submit feedback'}
                      </Button>
                      {role === 'STUDENT' && (
                        <Button size="sm" variant="dangerOutline" onClick={() => setReport(true)}>
                          <Flag size={14} /> Report advice
                        </Button>
                      )}
                      <Link to={`/${role.toLowerCase()}/support`}>
                        <Button size="sm" variant="ghost">Raise support query</Button>
                      </Link>
                    </div>
                  </div>
                  <div className="grid gap-2 content-start">
                    {r.feedback.length === 0 ? (
                      <p className="text-sm text-gray-500">No feedback yet.</p>
                    ) : (
                      r.feedback.map((f) => (
                        <div key={f.id} className="p-3 rounded-xl bg-ivory text-sm">
                          <div className="flex justify-between"><b>{f.given_by_name}</b><span className="text-amber-500">{'★'.repeat(f.rating)}</span></div>
                          {f.comments && <p className="text-gray-600">{f.comments}</p>}
                        </div>
                      ))
                    )}
                  </div>
                </div>
              </Card>

              <ConfirmationDialog
                open={!!confirm}
                onClose={() => setConfirm(null)}
                title={confirm?.t}
                text={confirm?.x}
                danger={confirm?.d}
                confirmLabel="Confirm"
                onConfirm={async () => { const s = confirm.s; setConfirm(null); await run(() => svc.setStatus(r.id, s), `Mentoring ${s.toLowerCase()}`); }}
              />
              <Dialog open={report} onClose={() => setReport(false)} title="Report unsuitable advice">
                <p className="text-sm text-gray-600 mb-3">Tell the programme team what happened. Reports are reviewed by administrators.</p>
                <Textarea value={reason} onChange={(e) => setReason(e.target.value)} placeholder="Describe the concern" />
                <div className="flex justify-end gap-2 mt-4">
                  <Button variant="ghost" onClick={() => setReport(false)}>Cancel</Button>
                  <Button variant="danger" disabled={reason.trim().length < 10} onClick={async () => { if (await act(() => svc.report(r.id, reason), 'Report submitted')) { setReport(false); setReason(''); } }}>Submit report</Button>
                </div>
              </Dialog>
              <Dialog open={!!activeNoteSession} onClose={() => setActiveNoteSession(null)} title={`Session notes: ${activeNoteSession?.title || ''}`}>
                <form onSubmit={saveSessionNotes} className="grid gap-3">
                  <Field label="Shared notes & takeaways">
                    <Textarea value={noteDraft} onChange={(e) => setNoteDraft(e.target.value)} placeholder="Key decisions, resources, and next steps..." />
                  </Field>
                  {role === 'MENTOR' && (
                    <Field label="Convert an action item into a Goal (optional)">
                      <Input value={noteGoalDraft} onChange={(e) => setNoteGoalDraft(e.target.value)} placeholder="e.g. Complete 2 mock system design rounds" />
                    </Field>
                  )}
                  <div className="flex justify-end gap-2">
                    <Button type="button" variant="ghost" onClick={() => setActiveNoteSession(null)}>Cancel</Button>
                    <Button type="submit">Save notes</Button>
                  </div>
                </form>
              </Dialog>
            </div>
          );
        }}
      </Load>
    </>
  );
}
