import { useState } from 'react';
import { Check, CheckCircle2, Download, Eye, Search, UserPlus, X } from 'lucide-react';
import { toast } from 'sonner';
import { Avatar, Button, Card, ConfirmationDialog, Dialog, Field, Input, Progress, Select, Tag } from '../../components/ui';
import { StatusBadge } from '../../components/common/Cards';
import { PageHeader } from '../../components/common/PageHeader';
import { AttachmentsView } from '../../components/common/ProfileMedia';
import { EmptyState, Load } from '../../components/common/States';
import { useAsync } from '../../hooks/useAsync';
import { useDebounce } from '../../hooks/useDebounce';
import { useAuth } from '../../hooks/useAuth';
import { adminService } from '../../services/adminService';
import { mentorService } from '../../services/mentorService';
import { act, fmtDate, label } from '../../lib/utils';

function UserDetailModal({ userId, onClose, onChanged }) {
  const q = useAsync(() => (userId ? adminService.userDetail(userId) : Promise.resolve(null)), [userId]);

  const verifyMentor = async (approve) => {
    if (await act(() => adminService.verify(userId, approve), approve ? 'Mentor verified' : 'Mentor rejected')) {
      q.reload();
      onChanged();
    }
  };

  return (
    <Dialog open={!!userId} onClose={onClose} title="User details" wide>
      <Load q={q} rows={3} className="h-32">
        {(d) => {
          if (!d) return null;
          const { user: u, profile: p, areas = [], stats = {} } = d;
          return (
            <div className="grid gap-5 text-sm">
              <div className="flex flex-wrap items-center justify-between gap-4 pb-4 border-b border-black/5">
                <div className="flex items-center gap-3">
                  <Avatar name={u.name} src={u.avatar_url} size={56} />
                  <div>
                    <div className="text-lg font-extrabold">{u.name}</div>
                    <div className="text-xs text-gray-500">
                      {u.email}
                      {u.role === 'ADMIN' && u.staff_type ? ` · ${label(u.staff_type)}` : ''}
                      {' · '}Joined {fmtDate(u.created_at)}
                    </div>
                  </div>
                </div>
                <div className="flex flex-wrap gap-2">
                  <StatusBadge status={u.role} />
                  <StatusBadge status={u.is_active ? 'ACTIVE' : 'INACTIVE'} />
                  {u.role === 'MENTOR' && u.verification_status && <StatusBadge status={u.verification_status} />}
                </div>
              </div>

              {u.role !== 'ADMIN' && (
                <div>
                  <div className="flex justify-between text-xs text-gray-500 mb-1">
                    <span>Profile completion</span>
                    <span>{u.profile_completion}%</span>
                  </div>
                  <Progress value={u.profile_completion} />
                </div>
              )}

              <div className="grid grid-cols-3 gap-3 text-center">
                <div className="p-3 rounded-xl bg-ivory"><div className="text-xl font-extrabold">{stats.requests_count ?? 0}</div><div className="text-xs text-gray-500">Requests</div></div>
                <div className="p-3 rounded-xl bg-ivory"><div className="text-xl font-extrabold">{stats.active_relationships ?? 0}</div><div className="text-xs text-gray-500">Active / Paused</div></div>
                <div className="p-3 rounded-xl bg-ivory"><div className="text-xl font-extrabold">{stats.completed_relationships ?? 0}</div><div className="text-xs text-gray-500">Completed</div></div>
              </div>

              {u.role === 'STUDENT' && p && (
                <div className="grid gap-4">
                  <dl className="grid sm:grid-cols-2 gap-3 bg-ivory p-4 rounded-xl">
                    <div><dt className="text-xs text-gray-500">Roll number</dt><dd className="font-semibold mono">{p.roll_number || '—'}</dd></div>
                    <div><dt className="text-xs text-gray-500">Academic level</dt><dd className="font-semibold">{p.academic_level || '—'}</dd></div>
                    <div><dt className="text-xs text-gray-500">Career stage</dt><dd className="font-semibold">{p.career_stage || '—'}</dd></div>
                    <div><dt className="text-xs text-gray-500">Primary career objective</dt><dd className="font-semibold">{p.career_objective ? label(p.career_objective) : '—'}</dd></div>
                    <div><dt className="text-xs text-gray-500">Preferred mentoring mode</dt><dd className="font-semibold">{p.preferred_mode || '—'}</dd></div>
                    <div><dt className="text-xs text-gray-500">Target roles & interests</dt><dd className="font-semibold">{p.interests || '—'}</dd></div>
                    <div className="sm:col-span-2"><dt className="text-xs text-gray-500">Educational background</dt><dd className="font-medium whitespace-pre-line">{p.education || '—'}</dd></div>
                    <div className="sm:col-span-2"><dt className="text-xs text-gray-500">Goals summary</dt><dd className="text-gray-700 whitespace-pre-line">{p.goals_summary || '—'}</dd></div>
                  </dl>
                  <div>
                    <div className="text-xs font-semibold text-gray-500 mb-2">Skills & guidance areas</div>
                    <div className="flex flex-wrap gap-1.5">
                      {(p.skills || []).map((s) => <Tag key={s}>{s}</Tag>)}
                      {areas.map((a) => <Tag key={a} className="bg-peach/25 text-orange-900">{a}</Tag>)}
                      {!p.skills?.length && !areas.length && <span className="text-xs text-gray-400">None selected</span>}
                    </div>
                  </div>
                  <div>
                    <div className="text-xs font-semibold text-gray-500 mb-2">Resume & link attachments</div>
                    <AttachmentsView resumeUrl={p.resume_url} resumeFilename={p.resume_filename} links={p.links} />
                  </div>
                </div>
              )}

              {u.role === 'MENTOR' && p && (
                <div className="grid gap-4">
                  <dl className="grid sm:grid-cols-2 gap-3 bg-ivory p-4 rounded-xl">
                    <div><dt className="text-xs text-gray-500">Mentor type</dt><dd className="font-semibold">{p.mentor_type || '—'}</dd></div>
                    <div><dt className="text-xs text-gray-500">Industry</dt><dd className="font-semibold">{p.industry || '—'}</dd></div>
                    <div><dt className="text-xs text-gray-500">Current role</dt><dd className="font-semibold">{p.current_role || '—'}</dd></div>
                    <div><dt className="text-xs text-gray-500">Organisation</dt><dd className="font-semibold">{p.organisation || '—'}</dd></div>
                    <div><dt className="text-xs text-gray-500">Experience</dt><dd className="font-semibold">{p.experience_years} years</dd></div>
                    <div><dt className="text-xs text-gray-500">Capacity & availability</dt><dd className="font-semibold">Max {p.max_mentees} · {p.is_accepting ? 'Accepting' : 'Paused'}</dd></div>
                    <div className="sm:col-span-2"><dt className="text-xs text-gray-500">Educational background</dt><dd className="font-medium whitespace-pre-line">{p.education || '—'}</dd></div>
                    <div className="sm:col-span-2"><dt className="text-xs text-gray-500">Previous roles</dt><dd className="font-medium">{p.past_roles?.length ? p.past_roles.join(' · ') : '—'}</dd></div>
                    <div className="sm:col-span-2"><dt className="text-xs text-gray-500">Biography</dt><dd className="text-gray-700 whitespace-pre-line">{p.bio || '—'}</dd></div>
                  </dl>
                  <div>
                    <div className="text-xs font-semibold text-gray-500 mb-2">Expertise & guidance areas</div>
                    <div className="flex flex-wrap gap-1.5">
                      {(p.skills || []).map((s) => <Tag key={s}>{s}</Tag>)}
                      {areas.map((a) => <Tag key={a} className="bg-peach/25 text-orange-900">{a}</Tag>)}
                      {!p.skills?.length && !areas.length && <span className="text-xs text-gray-400">None selected</span>}
                    </div>
                  </div>
                  <div>
                    <div className="text-xs font-semibold text-gray-500 mb-2">Resume & link attachments</div>
                    <AttachmentsView resumeUrl={p.resume_url} resumeFilename={p.resume_filename} links={p.links} />
                  </div>
                  <div className="flex justify-end gap-2 pt-2 border-t border-black/5">
                    {p.verification_status !== 'VERIFIED' && <Button size="sm" variant="success" onClick={() => verifyMentor(true)}><Check size={15} /> Verify mentor</Button>}
                    {p.verification_status !== 'REJECTED' && <Button size="sm" variant="dangerOutline" onClick={() => verifyMentor(false)}><X size={15} /> {p.verification_status === 'VERIFIED' ? 'Revoke' : 'Reject'}</Button>}
                  </div>
                </div>
              )}
            </div>
          );
        }}
      </Load>
    </Dialog>
  );
}

function CreateAdminModal({ open, onClose, onCreated, staffTypes }) {
  const options = staffTypes?.length
    ? staffTypes
    : ['PROGRAMME_ADMIN', 'PROGRAMME_COORDINATOR', 'PLACEMENT_TEAM', 'FACULTY_ADVISOR', 'SYSTEM_ADMIN'];
  const [name, setName] = useState('');
  const [email, setEmail] = useState('');
  const [staffType, setStaffType] = useState(options[0]);
  const [password, setPassword] = useState('');
  const [confirm, setConfirm] = useState('');
  const [busy, setBusy] = useState(false);

  const submit = async (e) => {
    e.preventDefault();
    if (name.trim().length < 2) { toast.error('Enter administrator full name.'); return; }
    if (!email.trim().includes('@')) { toast.error('Enter a valid email address.'); return; }
    if (password.length < 8) { toast.error('Password must be at least 8 characters.'); return; }
    if (password !== confirm) { toast.error('Passwords do not match.'); return; }
    setBusy(true);
    try {
      await adminService.createAdmin({
        name: name.trim(),
        email: email.trim(),
        password,
        staff_type: staffType || options[0],
      });
      toast.success(`Administrator account created for ${email.trim()}.`);
      setName('');
      setEmail('');
      setPassword('');
      setConfirm('');
      onCreated();
      onClose();
    } catch (err) {
      toast.error(err.message);
    } finally {
      setBusy(false);
    }
  };

  return (
    <Dialog open={open} onClose={onClose} title="Add administrator">
      <form onSubmit={submit} className="grid gap-4 text-sm">
        <p className="text-gray-600 text-xs">
          New administrator accounts are created immediately as active and email-verified staff members.
        </p>
        <Field label="Full name">
          <Input required value={name} onChange={(e) => setName(e.target.value)} placeholder="e.g. Coordinator Name" />
        </Field>
        <Field label="Email address">
          <Input type="email" required value={email} onChange={(e) => setEmail(e.target.value)} placeholder="staff@ds.study.iitm.ac.in" />
        </Field>
        <Field label="Staff role">
          <Select value={staffType} onChange={(e) => setStaffType(e.target.value)}>
            {options.map((t) => <option key={t} value={t}>{label(t)}</option>)}
          </Select>
        </Field>
        <div className="grid sm:grid-cols-2 gap-3">
          <Field label="Password (min 8 chars)">
            <Input type="password" required minLength={8} value={password} onChange={(e) => setPassword(e.target.value)} />
          </Field>
          <Field label="Confirm password">
            <Input type="password" required minLength={8} value={confirm} onChange={(e) => setConfirm(e.target.value)} />
          </Field>
        </div>
        <div className="flex justify-end gap-2 pt-2">
          <Button variant="ghost" onClick={onClose}>Cancel</Button>
          <Button type="submit" loading={busy}>Create Admin</Button>
        </div>
      </form>
    </Dialog>
  );
}

export default function Users() {
  const { user: me } = useAuth();
  const [s, setS] = useState('');
  const [role, setRole] = useState('');
  const [activeFilter, setActiveFilter] = useState('');
  const [exporting, setExporting] = useState(false);
  const [addOpen, setAddOpen] = useState(false);
  const d = useDebounce(s);
  const [t, setT] = useState(null);
  const [detailId, setDetailId] = useState(null);
  const metaQ = useAsync(() => mentorService.meta().catch(() => null), []);
  const q = useAsync(
    () => adminService.users({ q: d, role, is_active: activeFilter === '' ? undefined : activeFilter === 'true' }),
    [d, role, activeFilter]
  );

  const exportUsers = async () => {
    setExporting(true);
    try {
      await adminService.exportCsv('users');
      toast.success('Users CSV exported.');
    } catch (err) {
      toast.error(err.message);
    } finally {
      setExporting(false);
    }
  };

  return (
    <>
      <PageHeader
        title="User management"
        sub="Click any user to view full profile details, resume, and links, add programme admins, or manage account access."
        actions={
          <div className="flex flex-wrap gap-2">
            <Button size="sm" onClick={() => setAddOpen(true)}>
              <UserPlus size={14} /> Add Admin
            </Button>
            <Button size="sm" variant="outline" loading={exporting} onClick={exportUsers}>
              <Download size={14} /> Export CSV
            </Button>
          </div>
        }
      />
      <div className="flex flex-wrap gap-3 mb-5">
        <div className="relative flex-1 min-w-56 max-w-md">
          <Search size={16} className="absolute left-3 top-3.5 text-gray-400" />
          <Input className="pl-9" placeholder="Search name or email" value={s} onChange={(e) => setS(e.target.value)} aria-label="Search users" />
        </div>
        <Select className="!w-40" value={role} onChange={(e) => setRole(e.target.value)} aria-label="Role">
          <option value="">All roles</option>
          <option value="STUDENT">Students</option>
          <option value="MENTOR">Mentors</option>
          <option value="ADMIN">Admins</option>
        </Select>
        <Select className="!w-40" value={activeFilter} onChange={(e) => setActiveFilter(e.target.value)} aria-label="Status">
          <option value="">All statuses</option>
          <option value="true">Active only</option>
          <option value="false">Deactivated only</option>
        </Select>
      </div>
      <Load q={q} rows={4} className="h-14">
        {(list) => list.length ? (
          <Card className="!p-0 overflow-x-auto">
            <table className="w-full text-sm min-w-[680px]">
              <thead className="text-left text-gray-500 border-b">
                <tr>{['User', 'Role', 'Joined', 'Status', ''].map((h) => <th key={h} className="px-5 py-3 font-medium">{h}</th>)}</tr>
              </thead>
              <tbody>
                {list.map((u) => (
                  <tr
                    key={u.id}
                    onClick={() => setDetailId(u.id)}
                    className="border-b last:border-0 hover:bg-pale/40 cursor-pointer transition"
                  >
                    <td className="px-5 py-3">
                      <div className="flex items-center gap-3">
                        <Avatar name={u.name} src={u.avatar_url} size={34} />
                        <div>
                          <div className="font-semibold flex items-center gap-1.5">
                            {u.name}
                            {u.email_verified && <CheckCircle2 size={13} className="text-emerald-600" title="Email verified" />}
                          </div>
                          <div className="text-xs text-gray-500">{u.email}</div>
                        </div>
                      </div>
                    </td>
                    <td className="px-5 py-3">
                      {label(u.role)}
                      {u.role === 'MENTOR' && <div className="mt-1"><StatusBadge status={u.verification_status} /></div>}
                      {u.role === 'ADMIN' && u.staff_type && <div className="text-xs text-gray-500 mt-0.5">{label(u.staff_type)}</div>}
                    </td>
                    <td className="px-5 py-3 whitespace-nowrap">{fmtDate(u.created_at)}</td>
                    <td className="px-5 py-3"><StatusBadge status={u.is_active ? 'ACTIVE' : 'INACTIVE'} /></td>
                    <td className="px-5 py-3 text-right whitespace-nowrap" onClick={(e) => e.stopPropagation()}>
                      <div className="inline-flex gap-2">
                        <Button size="sm" variant="ghost" onClick={() => setDetailId(u.id)}><Eye size={14} /> View</Button>
                        {u.id !== me.id && (
                          <Button size="sm" variant={u.is_active ? 'dangerOutline' : 'outline'} onClick={() => setT(u)}>
                            {u.is_active ? 'Deactivate' : 'Activate'}
                          </Button>
                        )}
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </Card>
        ) : <EmptyState title="No users match" />}
      </Load>
      <UserDetailModal userId={detailId} onClose={() => setDetailId(null)} onChanged={q.reload} />
      <CreateAdminModal open={addOpen} onClose={() => setAddOpen(false)} onCreated={q.reload} staffTypes={metaQ.data?.staff_types} />
      <ConfirmationDialog
        open={!!t}
        onClose={() => setT(null)}
        danger={t?.is_active}
        title={`${t?.is_active ? 'Deactivate' : 'Activate'} ${t?.name}?`}
        text={t?.is_active ? 'They will no longer be able to log in. Their history is kept.' : 'They will be able to log in again.'}
        confirmLabel={t?.is_active ? 'Deactivate' : 'Activate'}
        onConfirm={async () => { if (await act(() => adminService.setActive(t.id, !t.is_active), 'Account updated')) { setT(null); q.reload(); } }}
      />
    </>
  );
}
