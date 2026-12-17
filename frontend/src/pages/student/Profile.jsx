import { useState } from 'react';
import { useForm, Controller } from 'react-hook-form';
import { zodResolver } from '@hookform/resolvers/zod';
import { z } from 'zod';
import { toast } from 'sonner';
import { Button, Card, Field, Input, Progress, Select, Textarea, cn } from '../../components/ui';
import { PageHeader } from '../../components/common/PageHeader';
import { AvatarEditor, ResumeAndLinksEditor } from '../../components/common/ProfileMedia';
import { Load } from '../../components/common/States';
import { useAsync } from '../../hooks/useAsync';
import { useAuth } from '../../hooks/useAuth';
import { profileService } from '../../services/profileService';
import { mentorService } from '../../services/mentorService';
import { act, csv, label } from '../../lib/utils';

const DEFAULT_STAGES = [
  'Undergraduation in progress',
  'Undergraduate (Completed)',
  'Postgraduation in progress',
  'Postgraduate (Completed)',
  'Pursuing research (MS / PhD)',
  'Obtained doctorate (PhD)',
  'Seeking internship',
  'Preparing for placements',
  'Fresher (< 1 year experience)',
  'Early career (1–5 years experience)',
  'Experienced professional (5–10 years)',
  'Senior / Expert (10+ years)',
  'Entrepreneur / Founder',
  'Career transition / Returning professional',
];

const DEFAULT_MODES = [
  { value: 'Online', label: 'Live Video Sessions', description: 'Scheduled 1-on-1 video calls (Google Meet / Zoom).' },
  { value: 'Chat', label: 'Async Text Chat', description: 'Written Q&A, resume reviews, and asynchronous messages.' },
  { value: 'Calls', label: 'Voice / Phone Calls', description: 'Audio check-ins and quick career guidance calls.' },
];

const schema = z.object({
  name: z.string().trim().min(2, 'Enter your name'),
  roll_number: z.string().trim().min(4, 'Enter your roll number'),
  academic_level: z.string().optional(),
  education: z.string().optional(),
  career_stage: z.string().optional(),
  skills: z.string().optional(),
  interests: z.string().optional(),
  goals_summary: z.string().optional(),
  preferred_mode: z.string().optional(),
  career_objective: z.string().optional(),
  area_ids: z.array(z.number()),
});

function Form({ data, areas, meta, onSaved }) {
  const { refresh } = useAuth();
  const { profile: p, user } = data;
  const stages = meta.career_stages?.length ? meta.career_stages : DEFAULT_STAGES;
  const stageOptions = p.career_stage && !stages.includes(p.career_stage) ? [p.career_stage, ...stages] : stages;
  const modes = meta.mentoring_modes?.length ? meta.mentoring_modes : DEFAULT_MODES;

  const [resumeUrl, setResumeUrl] = useState(p.resume_url || '');
  const [resumeFilename, setResumeFilename] = useState(p.resume_filename || '');
  const [links, setLinks] = useState(p.links || []);

  const f = useForm({
    resolver: zodResolver(schema),
    defaultValues: {
      ...p,
      name: user.name,
      skills: (p.skills || []).join(', '),
      area_ids: data.area_ids || [],
    },
  });
  const e = f.formState.errors;

  const save = async (v) => {
    const payload = {
      name: v.name.trim(),
      roll_number: v.roll_number.trim(),
      academic_level: v.academic_level || null,
      education: (v.education || '').trim(),
      career_stage: (v.career_stage || '').trim(),
      career_objective: v.career_objective || null,
      skills: csv(v.skills || ''),
      interests: (v.interests || '').trim(),
      goals_summary: (v.goals_summary || '').trim(),
      preferred_mode: v.preferred_mode || null,
      area_ids: v.area_ids || [],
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
        <h2 className="font-bold mb-1">Academic & current standing</h2>
        <p className="text-xs text-gray-500 mb-4">You can save partial progress at any time and finish the rest later.</p>
        <div className="grid sm:grid-cols-2 gap-4">
          <Field label="Full name" error={e.name?.message}><Input {...f.register('name')} /></Field>
          <Field label="Roll number" error={e.roll_number?.message}><Input {...f.register('roll_number')} /></Field>
          <Field label="Academic level (IITM BS)" error={e.academic_level?.message}>
            <Select {...f.register('academic_level')}>
              <option value="">Select level…</option>
              {['Foundation', 'Diploma', 'Degree'].map((x) => <option key={x} value={x}>{x}</option>)}
            </Select>
          </Field>
          <Field
            label="Current career stage"
            hint="Where you are right now academically or professionally."
            error={e.career_stage?.message}
          >
            <Select {...f.register('career_stage')}>
              <option value="">Select stage…</option>
              {stageOptions.map((s) => <option key={s} value={s}>{s}</option>)}
            </Select>
          </Field>
          <Field
            label="Educational background"
            hint="Enter one or more degrees, one per line — Format: Degree / Programme, Institution (Year)"
            error={e.education?.message}
            className="sm:col-span-2"
          >
            <Textarea
              className="!h-24"
              placeholder={'BS in Data Science and Applications, IIT Madras (2024–2027)\nB.Tech in Computer Science, XYZ University (2022–2026)'}
              {...f.register('education')}
            />
          </Field>
        </div>
      </Card>

      <Card>
        <h2 className="font-bold mb-1">Career objectives, goals & mentoring preferences</h2>
        <p className="text-xs text-gray-500 mb-4">What you want to achieve and how you prefer mentors to connect with you.</p>
        <div className="grid gap-4">
          <Field label="Primary career objective" error={e.career_objective?.message}>
            <Select {...f.register('career_objective')}>
              <option value="">Select objective…</option>
              {meta.career_objectives.map((o) => <option key={o} value={o}>{label(o)}</option>)}
            </Select>
          </Field>
          <Field label="Technical & domain skills" hint="Comma separated (e.g. Python, SQL, Machine Learning)">
            <Input placeholder="e.g. Python, SQL, React" {...f.register('skills')} />
          </Field>
          <Field
            label="Target roles & career interests"
            hint="Industries, roles, or fields you want to explore."
            error={e.interests?.message}
          >
            <Input placeholder="e.g. Data Engineering, FinTech startups, Applied AI" {...f.register('interests')} />
          </Field>
          <Field
            label="Goals summary"
            hint="Concrete outcomes you hope to work on in the next 3–6 months."
            error={e.goals_summary?.message}
          >
            <Textarea placeholder="e.g. Prepare for technical interviews, review my project portfolio, and plan my final-year specialization." {...f.register('goals_summary')} />
          </Field>

          <Controller
            control={f.control}
            name="preferred_mode"
            render={({ field }) => (
              <Field label="Preferred mentoring mode" error={e.preferred_mode?.message}>
                <div className="grid sm:grid-cols-3 gap-3 mt-1" role="radiogroup" aria-label="Preferred mentoring mode">
                  {modes.map((m) => {
                    const active = field.value === m.value;
                    return (
                      <button
                        key={m.value}
                        type="button"
                        role="radio"
                        aria-checked={active}
                        onClick={() => field.onChange(active ? '' : m.value)}
                        className={cn(
                          'text-left rounded-xl border p-3 transition-all duration-150',
                          active ? 'border-accent bg-accent/10 ring-1 ring-accent' : 'border-gray-200 bg-white hover:bg-pale/60'
                        )}
                      >
                        <div className="text-sm font-semibold">{m.label}</div>
                        <div className="text-xs text-gray-500 mt-1">{m.description}</div>
                      </button>
                    );
                  })}
                </div>
              </Field>
            )}
          />

          <Controller
            control={f.control}
            name="area_ids"
            render={({ field }) => (
              <Field label="Guidance areas needed" error={e.area_ids?.message}>
                <div className="flex flex-wrap gap-2">
                  {areas.map((a) => {
                    const on = field.value.includes(a.id);
                    return (
                      <button
                        key={a.id}
                        type="button"
                        aria-pressed={on}
                        onClick={() => field.onChange(on ? field.value.filter((x) => x !== a.id) : [...field.value, a.id])}
                        className={cn('px-3 py-1.5 rounded-full text-sm border transition', on ? 'bg-accent text-white border-accent' : 'bg-white hover:bg-pale')}
                      >
                        {a.name}
                      </button>
                    );
                  })}
                </div>
              </Field>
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

export default function StudentProfile() {
  const { refresh } = useAuth();
  const q = useAsync(async () => ({
    data: await profileService.get(),
    areas: await mentorService.areas(),
    meta: await mentorService.meta(),
  }), []);

  return (
    <div className="max-w-3xl mx-auto">
      <PageHeader title="My profile" sub="A complete profile helps us match you with the right mentors." />
      <Load q={q} rows={3} className="h-48">
        {({ data, areas, meta }) => (
          <>
            <Card className="mb-5">
              <div className="flex justify-between text-sm mb-2">
                <b>Profile completion</b>
                <span>{data.user.profile_completion}%</span>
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
