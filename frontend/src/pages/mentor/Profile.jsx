import { useState } from 'react';
import { useForm, Controller } from 'react-hook-form';
import { zodResolver } from '@hookform/resolvers/zod';
import { z } from 'zod';
import { toast } from 'sonner';
import { Plus, Trash2 } from 'lucide-react';
import { Button, Card, Field, Input, Progress, Select, Switch, Textarea, cn } from '../../components/ui';
import { StatusBadge } from '../../components/common/Cards';
import { PageHeader } from '../../components/common/PageHeader';
import { AvatarEditor, ResumeAndLinksEditor } from '../../components/common/ProfileMedia';
import { Load } from '../../components/common/States';
import { useAsync } from '../../hooks/useAsync';
import { useAuth } from '../../hooks/useAuth';
import { profileService } from '../../services/profileService';
import { mentorService } from '../../services/mentorService';
import { act, csv } from '../../lib/utils';

const schema = z.object({
  name: z.string().trim().min(2, 'Enter your name'),
  mentor_type: z.string().optional(),
  industry: z.string().optional(),
  current_role: z.string().optional(),
  organisation: z.string().optional(),
  experience_years: z.coerce.number().min(0, 'Cannot be negative').max(60),
  bio: z.string().optional(),
  skills: z.string().optional(),
  past_roles: z.string().optional(),
  education: z.string().optional(),
  max_mentees: z.coerce.number().int().min(1, 'At least 1').max(20),
  is_accepting: z.boolean(),
  area_ids: z.array(z.number()),
});

const DEFAULT_MODES = [
  { value: 'Online', label: 'Live Video Sessions', description: 'Scheduled 1-on-1 video calls (Google Meet / Jitsi).' },
  { value: 'Chat', label: 'Async Text Chat', description: 'Written Q&A and asynchronous messages.' },
  { value: 'Calls', label: 'Voice / Phone Calls', description: 'Audio check-ins and quick guidance calls.' },
];
const DAYS = ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun'];

function Form({ data, areas, meta, onSaved }) {
  const { refresh } = useAuth();
  const { profile: p, user } = data;
  const [resumeUrl, setResumeUrl] = useState(p.resume_url || '');
  const [resumeFilename, setResumeFilename] = useState(p.resume_filename || '');
  const [links, setLinks] = useState(p.links || []);
  const [preferredModes, setPreferredModes] = useState(p.preferred_modes || []);
  const [slots, setSlots] = useState(p.availability_slots || []);
  const [newSlot, setNewSlot] = useState({ day: 'Sat', start: '10:00', end: '12:00', timezone: 'Asia/Kolkata' });

  const industries = meta.industries || [];
  const hasStdIndustry = !p.industry || industries.includes(p.industry);
  const [industryChoice, setIndustryChoice] = useState(hasStdIndustry ? (p.industry || '') : '__OTHER__');
  const [customIndustry, setCustomIndustry] = useState(hasStdIndustry ? '' : p.industry);

  const modes = meta.mentoring_modes?.length ? meta.mentoring_modes : DEFAULT_MODES;

  const f = useForm({
    resolver: zodResolver(schema),
    defaultValues: {
      ...p,
      name: user.name,
      skills: (p.skills || []).join(', '),
      past_roles: (p.past_roles || []).join(', '),
      area_ids: data.area_ids || [],
    },
  });
  const e = f.formState.errors;

  const save = async (v) => {
    const chosenIndustry = industryChoice === '__OTHER__' ? customIndustry : industryChoice;
    const payload = {
      name: v.name.trim(),
      mentor_type: (v.mentor_type || '').trim(),
      industry: (chosenIndustry || '').trim(),
      current_role: (v.current_role || '').trim(),
      organisation: (v.organisation || '').trim(),
      experience_years: Number(v.experience_years) || 0,
      bio: (v.bio || '').trim(),
      skills: csv(v.skills || ''),
      past_roles: csv(v.past_roles || ''),
      education: (v.education || '').trim(),
      max_mentees: Number(v.max_mentees) || 3,
      is_accepting: !!v.is_accepting,
      area_ids: v.area_ids || [],
      preferred_modes: preferredModes,
      availability_slots: slots,
      resume_url: resumeUrl ? resumeUrl.trim() : null,
      resume_filename: resumeFilename || null,
      links,
    };
    if (await act(() => profileService.save(payload), 'Profile saved')) {
      await Promise.all([refresh(), onSaved()]);
    }
  };

  return (
    <form onSubmit={f.handleSubmit(save)} className="grid gap-5" noValidate>
      <Card>
        <h2 className="font-bold mb-1">Professional details</h2>
        <p className="text-xs text-gray-500 mb-4">You can save partial progress at any time and update details later.</p>
        <div className="grid sm:grid-cols-2 gap-4">
          <Field label="Full name" error={e.name?.message}><Input {...f.register('name')} /></Field>
          <Field label="Mentor type" error={e.mentor_type?.message}>
            <Select {...f.register('mentor_type')}>
              <option value="">Select…</option>
              {meta.mentor_types.map((t) => <option key={t}>{t}</option>)}
            </Select>
          </Field>
          <Field label="Current role" error={e.current_role?.message}><Input {...f.register('current_role')} /></Field>
          <Field label="Organisation" error={e.organisation?.message}><Input {...f.register('organisation')} /></Field>
          <Field label="Industry">
            <Select value={industryChoice} onChange={(ev) => setIndustryChoice(ev.target.value)}>
              <option value="">Select industry…</option>
              {industries.map((ind) => <option key={ind} value={ind}>{ind}</option>)}
              <option value="__OTHER__">Other (specify)</option>
            </Select>
          </Field>
          {industryChoice === '__OTHER__' ? (
            <Field label="Custom industry">
              <Input value={customIndustry} onChange={(ev) => setCustomIndustry(ev.target.value)} placeholder="e.g. Robotics & Semiconductors" />
            </Field>
          ) : (
            <Field label="Years of experience" error={e.experience_years?.message}><Input type="number" {...f.register('experience_years')} /></Field>
          )}
          {industryChoice === '__OTHER__' && (
            <Field label="Years of experience" error={e.experience_years?.message}><Input type="number" {...f.register('experience_years')} /></Field>
          )}
          <Field
            label="Educational background"
            hint="Enter one or more degrees, one per line — Format: Degree, Specialization, Institution (Year)"
            error={e.education?.message}
            className="sm:col-span-2"
          >
            <Textarea
              className="!h-24"
              placeholder={'M.Tech in Artificial Intelligence, IIT Madras (2020)\nB.Tech in Computer Science, NIT Trichy (2018)'}
              {...f.register('education')}
            />
          </Field>
          <Field label="Previous roles" hint="Comma separated" className="sm:col-span-2"><Input {...f.register('past_roles')} /></Field>
          <Field label="Short biography" error={e.bio?.message} className="sm:col-span-2"><Textarea {...f.register('bio')} /></Field>
          <Field label="Expertise tags" error={e.skills?.message} hint="Comma separated" className="sm:col-span-2"><Input {...f.register('skills')} /></Field>
        </div>
      </Card>

      <Card>
        <h2 className="font-bold mb-4">Guidance and capacity</h2>
        <div className="grid gap-4">
          <Controller
            control={f.control}
            name="area_ids"
            render={({ field }) => (
              <Field label="Guidance areas you offer" error={e.area_ids?.message}>
                <div className="flex flex-wrap gap-2">
                  {areas.map((a) => {
                    const on = field.value.includes(a.id);
                    return (
                      <button
                        key={a.id}
                        type="button"
                        aria-pressed={on}
                        onClick={() => field.onChange(on ? field.value.filter((x) => x !== a.id) : [...field.value, a.id])}
                        className={cn('px-3 py-1.5 rounded-full text-sm border', on ? 'bg-accent text-white border-accent' : 'bg-white hover:bg-pale')}
                      >
                        {a.name}
                      </button>
                    );
                  })}
                </div>
              </Field>
            )}
          />
          <Field label="Preferred mentoring modes (select all you offer)">
            <div className="grid sm:grid-cols-3 gap-2.5">
              {modes.map((m) => {
                const on = preferredModes.includes(m.value);
                return (
                  <button
                    key={m.value}
                    type="button"
                    aria-pressed={on}
                    onClick={() => setPreferredModes(on ? preferredModes.filter((x) => x !== m.value) : [...preferredModes, m.value])}
                    className={cn('text-left p-3 rounded-xl border transition', on ? 'bg-accent text-white border-accent' : 'bg-white hover:bg-pale border-black/10')}
                  >
                    <div className="text-sm font-semibold">{m.label}</div>
                    <div className={cn('text-xs mt-1', on ? 'text-white/85' : 'text-gray-500')}>{m.description}</div>
                  </button>
                );
              })}
            </div>
          </Field>

          <Field label="Weekly availability windows (visible to students)">
            <div className="grid gap-2">
              {slots.length > 0 && (
                <div className="flex flex-wrap gap-2">
                  {slots.map((sl, idx) => (
                    <span key={idx} className="inline-flex items-center gap-2 px-3 py-1 rounded-full bg-ivory border border-black/10 text-xs font-medium">
                      {sl.day} {sl.start}–{sl.end} ({sl.timezone || 'IST'})
                      <button type="button" onClick={() => setSlots(slots.filter((_, i) => i !== idx))} className="text-red-500"><Trash2 size={12} /></button>
                    </span>
                  ))}
                </div>
              )}
              <div className="flex flex-wrap gap-2 items-center">
                <Select className="!w-24" value={newSlot.day} onChange={(ev) => setNewSlot({ ...newSlot, day: ev.target.value })}>
                  {DAYS.map((d) => <option key={d} value={d}>{d}</option>)}
                </Select>
                <Input className="!w-32" type="time" value={newSlot.start} onChange={(ev) => setNewSlot({ ...newSlot, start: ev.target.value })} />
                <span className="text-xs text-gray-400">to</span>
                <Input className="!w-32" type="time" value={newSlot.end} onChange={(ev) => setNewSlot({ ...newSlot, end: ev.target.value })} />
                <Button type="button" size="sm" variant="outline" onClick={() => setSlots([...slots, newSlot])}>
                  <Plus size={14} /> Add slot
                </Button>
              </div>
            </div>
          </Field>

          <Field label="Maximum mentees" error={e.max_mentees?.message} hint="Includes active and paused relationships." className="max-w-xs">
            <Input type="number" {...f.register('max_mentees')} />
          </Field>
          <Controller
            control={f.control}
            name="is_accepting"
            render={({ field }) => (
              <div className="flex items-center justify-between gap-4 p-3 rounded-xl bg-ivory">
                <div>
                  <div className="text-sm font-medium">Accepting new requests</div>
                  <div className="text-xs text-gray-500">Turn off to pause discovery without losing your profile.</div>
                </div>
                <Switch label="Accepting requests" checked={field.value} onChange={field.onChange} />
              </div>
            )}
          />
        </div>
      </Card>

      <ResumeAndLinksEditor
        resumeUrl={resumeUrl}
        resumeFilename={resumeFilename}
        links={links}
        onResumeUrlChange={(url, fname) => { setResumeUrl(url); setResumeFilename(fname); }}
        onLinksChange={setLinks}
        onRefresh={async () => { await Promise.all([refresh(), onSaved()]); }}
        onAddSkill={(sk) => {
          const cur = csv(f.getValues('skills') || '');
          if (!cur.some((x) => x.toLowerCase() === sk.toLowerCase())) {
            f.setValue('skills', [...cur, sk].join(', '), { shouldDirty: true });
            toast.success(`Added "${sk}" to skills — click Save profile to persist.`);
          }
        }}
      />

      <div className="flex justify-center">
        <Button type="submit" variant="accent" size="lg" loading={f.formState.isSubmitting}>Save profile</Button>
      </div>
    </form>
  );
}

export default function MentorProfile() {
  const { refresh } = useAuth();
  const q = useAsync(async () => ({
    data: await profileService.get(),
    areas: await mentorService.areas(),
    meta: await mentorService.meta(),
  }), []);

  return (
    <div className="max-w-3xl mx-auto">
      <PageHeader title="My profile" sub="This is what students see when they discover you." />
      <Load q={q} rows={3} className="h-48">
        {({ data, areas, meta }) => (
          <>
            <Card className="mb-5">
              <div className="flex justify-between text-sm mb-2">
                <b>Profile completion</b>
                <span className="flex items-center gap-2">{data.user.profile_completion}% <StatusBadge status={data.profile.verification_status} /></span>
              </div>
              <Progress value={data.user.profile_completion} />
            </Card>
            <AvatarEditor user={data.user} onChanged={() => Promise.all([refresh(), q.reload()])} />
            <Form data={data} areas={areas} meta={meta} onSaved={q.reload} />
          </>
        )}
      </Load>
    </div>
  );
}
