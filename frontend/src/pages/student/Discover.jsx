import { useState } from 'react';
import { Link } from 'react-router-dom';
import { Bookmark, Search, SearchX, Sparkles } from 'lucide-react';
import { toast } from 'sonner';
import { Button, Input, Select } from '../../components/ui';
import { MentorCard } from '../../components/common/Cards';
import { PageHeader } from '../../components/common/PageHeader';
import { EmptyState, Load } from '../../components/common/States';
import { useAsync } from '../../hooks/useAsync';
import { useDebounce } from '../../hooks/useDebounce';
import { mentorService } from '../../services/mentorService';
import { relationshipService } from '../../services/relationshipService';
import { requestService } from '../../services/requestService';
import { shortlistService } from '../../services/communicationService';

const init = {
  q: '',
  area_id: '',
  industry: '',
  mentor_type: '',
  availability: '',
  mode: '',
  min_experience: '',
  min_rating: '',
  sort: 'relevance',
  match_mode: 'skill',
};

export default function Discover() {
  const [f, setF] = useState(init);
  const [shortlistedOnly, setShortlistedOnly] = useState(false);
  const [limit, setLimit] = useState(24);
  const d = useDebounce(f.q);
  const set = (k) => (e) => { setLimit(24); setF({ ...f, [k]: e.target.value }); };

  const meta = useAsync(async () => ({ ...(await mentorService.meta()), areas: await mentorService.areas() }), []);
  const res = useAsync(
    () => mentorService.list({ ...f, q: d, limit }),
    [d, f.area_id, f.industry, f.mentor_type, f.availability, f.mode, f.min_experience, f.min_rating, f.sort, f.match_mode, limit]
  );
  const shortlistQ = useAsync(() => shortlistService.list().catch(() => []), []);
  const reqsQ = useAsync(() => requestService.list('PENDING').catch(() => []), []);
  const relsQ = useAsync(() => relationshipService.list().catch(() => []), []);
  const shortlistSet = new Set(shortlistQ.data || []);
  const openRel = (relsQ.data || []).find((r) => r.status === 'ACTIVE' || r.status === 'PAUSED');
  const pendingReq = (reqsQ.data || [])[0] || null;
  const requestBlocked = Boolean(openRel || pendingReq);

  const toggleShortlist = async (mentorId, isSaved) => {
    try {
      if (isSaved) {
        await shortlistService.remove(mentorId);
        toast.info('Removed from shortlist');
      } else {
        await shortlistService.add(mentorId);
        toast.success('Mentor shortlisted');
      }
      shortlistQ.reload();
    } catch (err) {
      toast.error(err.message);
    }
  };

  const m = meta.data;
  return (
    <>
      <PageHeader
        title="Discover mentors"
        sub="Filter by guidance area, mentoring mode, rating, and availability, or shortlist mentors to compare."
        actions={
          <div className="flex flex-wrap items-center gap-2">
            <div className="inline-flex rounded-xl border border-black/10 bg-white p-0.5 text-xs" role="group" aria-label="Matching mode">
              <button
                type="button"
                onClick={() => { setLimit(24); setF({ ...f, match_mode: 'skill' }); }}
                className={`px-3 py-1.5 rounded-lg font-medium transition ${f.match_mode !== 'intelligent' ? 'bg-brand text-white' : 'text-gray-600 hover:text-ink'}`}
              >
                Skill Matching
              </button>
              <button
                type="button"
                onClick={() => { setLimit(24); setF({ ...f, match_mode: 'intelligent' }); }}
                className={`px-3 py-1.5 rounded-lg font-medium inline-flex items-center gap-1 transition ${f.match_mode === 'intelligent' ? 'bg-accent text-white' : 'text-gray-600 hover:text-ink'}`}
              >
                <Sparkles size={13} /> Intelligent Matching
              </button>
            </div>
            <Button
              size="sm"
              variant={shortlistedOnly ? 'accent' : 'outline'}
              onClick={() => setShortlistedOnly(!shortlistedOnly)}
            >
              <Bookmark size={14} fill={shortlistedOnly ? 'currentColor' : 'none'} />
              Shortlisted ({shortlistSet.size})
            </Button>
          </div>
        }
      />
      <div className="grid gap-3 mb-6 sm:grid-cols-2 lg:grid-cols-4">
        <div className="relative sm:col-span-2 lg:col-span-4">
          <Search size={16} className="absolute left-3 top-3.5 text-gray-400" />
          <Input className="pl-9" placeholder="Search by name, role, organisation or skill" value={f.q} onChange={set('q')} aria-label="Search mentors" />
        </div>
        <Select value={f.area_id} onChange={set('area_id')} aria-label="Guidance area">
          <option value="">All guidance areas</option>
          {m?.areas.map((a) => <option key={a.id} value={a.id}>{a.name}</option>)}
        </Select>
        <Select value={f.industry} onChange={set('industry')} aria-label="Industry">
          <option value="">All industries</option>
          {m?.industries.map((i) => <option key={i}>{i}</option>)}
        </Select>
        <Select value={f.mentor_type} onChange={set('mentor_type')} aria-label="Mentor type">
          <option value="">All mentor types</option>
          {m?.mentor_types.map((i) => <option key={i}>{i}</option>)}
        </Select>
        <Select value={f.mode} onChange={set('mode')} aria-label="Mentoring mode">
          <option value="">All mentoring modes</option>
          <option value="Online">Live Video Sessions</option>
          <option value="Chat">Async Text Chat</option>
          <option value="Calls">Voice / Phone Calls</option>
        </Select>
        <Select value={f.availability} onChange={set('availability')} aria-label="Availability">
          <option value="">Any availability</option>
          <option value="available">Available now</option>
          <option value="unavailable">Currently unavailable</option>
        </Select>
        <Select value={f.min_experience} onChange={set('min_experience')} aria-label="Years of experience">
          <option value="">Any experience</option>
          <option value="2">2+ years</option>
          <option value="5">5+ years</option>
          <option value="10">10+ years</option>
        </Select>
        <Select value={f.min_rating} onChange={set('min_rating')} aria-label="Minimum rating">
          <option value="">Any rating</option>
          <option value="4">4.0+ stars</option>
          <option value="4.5">4.5+ stars</option>
        </Select>
        <div className="flex gap-2">
          <Select value={f.sort} onChange={set('sort')} aria-label="Sort" className="flex-1">
            <option value="relevance">Sort: relevance</option>
            <option value="rating">Sort: highest rated</option>
            <option value="experience">Sort: experience</option>
          </Select>
          <Button variant="ghost" onClick={() => { setShortlistedOnly(false); setLimit(24); setF(init); }}>Clear</Button>
        </div>
      </div>

      <Load q={res} rows={3} className="h-56">
        {(list) => {
          const shown = shortlistedOnly ? list.filter((x) => shortlistSet.has(x.id)) : list;
          return (
            <>
              {openRel && (
                <div className="mb-4 rounded-xl border border-amber-200 bg-amber-50 px-4 py-3 text-sm text-amber-950 flex flex-wrap items-center justify-between gap-2">
                  <span>
                    You already have an active mentor (<b>{openRel.mentor.name}</b>). Complete or close your current mentoring relationship before requesting another mentor.
                  </span>
                  <Link to={`/student/mentoring/${openRel.id}`} className="font-semibold text-brand hover:underline">
                    View active mentoring →
                  </Link>
                </div>
              )}
              {!openRel && pendingReq && (
                <div className="mb-4 rounded-xl border border-amber-200 bg-amber-50 px-4 py-3 text-sm text-amber-950 flex flex-wrap items-center justify-between gap-2">
                  <span>
                    You have a pending mentoring request to <b>{pendingReq.mentor.name}</b>. You can request another mentor once it is declined, cancelled, or expires.
                  </span>
                  <Link to="/student/requests" className="font-semibold text-brand hover:underline">
                    View my requests →
                  </Link>
                </div>
              )}
              {shown.length ? (
                <>
                  <p className="text-sm text-gray-500 mb-3">{shown.length} mentor{shown.length > 1 ? 's' : ''}</p>
                  <div className="grid md:grid-cols-2 xl:grid-cols-3 gap-5">
                    {shown.map((x) => (
                      <MentorCard
                        key={x.id}
                        m={x}
                        shortlisted={shortlistSet.has(x.id)}
                        onToggleShortlist={toggleShortlist}
                        requestDisabled={requestBlocked}
                      />
                    ))}
                  </div>
                  {list.length >= limit && limit < 100 && (
                    <div className="mt-6 text-center">
                      <Button variant="outline" onClick={() => setLimit((prev) => Math.min(100, prev + 24))}>
                        Load more mentors
                      </Button>
                    </div>
                  )}
                </>
              ) : (
                <EmptyState
                  icon={SearchX}
                  title={shortlistedOnly ? 'No shortlisted mentors match' : 'No mentors match'}
                  text={shortlistedOnly ? 'Bookmark mentors using the ribbon icon or switch off the shortlist filter.' : 'Try removing a filter or searching a different skill.'}
                  action={<Button size="sm" onClick={() => { setShortlistedOnly(false); setF(init); }}>Reset filters</Button>}
                />
              )}
            </>
          );
        }}
      </Load>
    </>
  );
}
