import { useState } from 'react';
import { Check, Eye, X, ShieldCheck } from 'lucide-react';
import { Button, Card, Dialog, Tag } from '../../components/ui';
import { ExpertiseTags, ProfileHeader, StatusBadge } from '../../components/common/Cards';
import { PageHeader, Section } from '../../components/common/PageHeader';
import { AttachmentsView } from '../../components/common/ProfileMedia';
import { EmptyState, Load } from '../../components/common/States';
import { useAsync } from '../../hooks/useAsync';
import { adminService } from '../../services/adminService';
import { act, fmtDate } from '../../lib/utils';

export default function Verification() {
  const q = useAsync(adminService.verifications, []);
  const [view, setView] = useState(null);

  const decide = async (m, ok) => {
    if (await act(() => adminService.verify(m.id, ok), ok ? `${m.name} verified` : `${m.name} rejected`)) {
      setView(null);
      q.reload();
    }
  };

  return (
    <>
      <PageHeader title="Mentor verification" sub="Click any mentor to review full background, resume, and attachments before they appear to students." />
      <Load q={q} rows={2} className="h-40">
        {(list) => {
          const pend = list.filter((m) => m.verification_status === 'PENDING');
          const rest = list.filter((m) => m.verification_status !== 'PENDING');
          return (
            <div className="grid gap-8">
              <Section title={`Awaiting review (${pend.length})`}>
                {pend.length ? (
                  <div className="grid lg:grid-cols-2 gap-4">
                    {pend.map((m) => (
                      <Card key={m.id} onClick={() => setView(m)} className="grid gap-3 cursor-pointer hover:shadow-md transition">
                        <ProfileHeader name={m.name} src={m.avatar_url} sub={`${m.current_role || 'Role not set'} · ${m.organisation || 'Organisation not set'}`} />
                        <div className="text-xs text-gray-500">
                          {m.email} · registered {fmtDate(m.registered_at)} · {m.mentor_type || 'Type not set'} · {m.experience_years} yrs · {m.industry || 'Industry not set'}
                        </div>
                        <ExpertiseTags items={[...m.areas, ...m.skills]} max={5} />
                        <p className="text-sm text-gray-600 line-clamp-2">{m.bio || 'No biography yet.'}</p>
                        <div className="flex flex-wrap gap-2" onClick={(e) => e.stopPropagation()}>
                          <Button size="sm" variant="outline" onClick={() => setView(m)}><Eye size={15} /> Review full profile</Button>
                          <Button size="sm" variant="success" onClick={() => decide(m, true)}><Check size={15} /> Verify</Button>
                          <Button size="sm" variant="dangerOutline" onClick={() => decide(m, false)}><X size={15} /> Reject</Button>
                        </div>
                      </Card>
                    ))}
                  </div>
                ) : (
                  <EmptyState icon={ShieldCheck} title="No mentors waiting" text="New mentor registrations will appear here." />
                )}
              </Section>

              <Section title="Reviewed mentors">
                <Card className="!p-0 divide-y">
                  {rest.map((m) => (
                    <div
                      key={m.id}
                      onClick={() => setView(m)}
                      className="px-5 py-3 flex items-center justify-between gap-3 text-sm hover:bg-pale/40 cursor-pointer transition"
                    >
                      <div className="flex items-center gap-3 min-w-0">
                        <ProfileHeader name={m.name} src={m.avatar_url} sub={`${m.current_role || 'Role not set'} · ${m.mentor_type || 'Mentor'}`} size={40} />
                      </div>
                      <div className="flex items-center gap-2 shrink-0" onClick={(e) => e.stopPropagation()}>
                        <StatusBadge status={m.verification_status} />
                        <Button size="sm" variant="ghost" onClick={() => setView(m)}><Eye size={14} /> View</Button>
                        {m.verification_status === 'VERIFIED'
                          ? <Button size="sm" variant="ghost" onClick={() => decide(m, false)}>Revoke</Button>
                          : <Button size="sm" variant="ghost" onClick={() => decide(m, true)}>Verify</Button>}
                      </div>
                    </div>
                  ))}
                </Card>
              </Section>
            </div>
          );
        }}
      </Load>

      <Dialog open={!!view} onClose={() => setView(null)} title="Mentor profile review" wide>
        {view && (
          <div className="grid gap-5 text-sm">
            <div className="flex flex-wrap items-start justify-between gap-4 pb-4 border-b border-black/5">
              <ProfileHeader name={view.name} src={view.avatar_url} sub={`${view.current_role || 'Role not set'} · ${view.organisation || 'Organisation not set'}`} size={60}>
                <div className="text-xs text-gray-500 mt-1">{view.email} · registered {fmtDate(view.registered_at)}</div>
              </ProfileHeader>
              <StatusBadge status={view.verification_status} />
            </div>

            <dl className="grid sm:grid-cols-2 gap-3 bg-ivory p-4 rounded-xl">
              <div><dt className="text-xs text-gray-500">Mentor type</dt><dd className="font-semibold">{view.mentor_type || '—'}</dd></div>
              <div><dt className="text-xs text-gray-500">Industry</dt><dd className="font-semibold">{view.industry || '—'}</dd></div>
              <div><dt className="text-xs text-gray-500">Experience</dt><dd className="font-semibold">{view.experience_years} years</dd></div>
              <div><dt className="text-xs text-gray-500">Capacity & availability</dt><dd className="font-semibold">{view.active_mentees} / {view.max_mentees} · {view.is_accepting ? 'Accepting' : 'Paused'}</dd></div>
              <div className="sm:col-span-2"><dt className="text-xs text-gray-500">Educational background</dt><dd className="font-medium whitespace-pre-line">{view.education || '—'}</dd></div>
              <div className="sm:col-span-2"><dt className="text-xs text-gray-500">Previous roles</dt><dd className="font-medium">{view.past_roles?.length ? view.past_roles.join(' · ') : '—'}</dd></div>
              <div className="sm:col-span-2"><dt className="text-xs text-gray-500">Biography</dt><dd className="text-gray-700 whitespace-pre-line">{view.bio || 'No biography yet.'}</dd></div>
            </dl>

            <div>
              <div className="text-xs font-semibold text-gray-500 mb-2">All skills & guidance areas</div>
              <div className="flex flex-wrap gap-1.5">
                {view.skills.map((s) => <Tag key={s}>{s}</Tag>)}
                {view.areas.map((a) => <Tag key={a} className="bg-peach/25 text-orange-900">{a}</Tag>)}
                {!view.skills.length && !view.areas.length && <span className="text-xs text-gray-400">None selected</span>}
              </div>
            </div>

            <div>
              <div className="text-xs font-semibold text-gray-500 mb-2">Resume & link attachments</div>
              <AttachmentsView resumeUrl={view.resume_url} resumeFilename={view.resume_filename} links={view.links} />
            </div>

            <div className="flex justify-end gap-2 pt-2 border-t border-black/5">
              {view.verification_status !== 'VERIFIED' && <Button size="sm" variant="success" onClick={() => decide(view, true)}><Check size={15} /> Verify</Button>}
              {view.verification_status !== 'REJECTED' && <Button size="sm" variant="dangerOutline" onClick={() => decide(view, false)}><X size={15} /> {view.verification_status === 'VERIFIED' ? 'Revoke' : 'Reject'}</Button>}
            </div>
          </div>
        )}
      </Dialog>
    </>
  );
}
