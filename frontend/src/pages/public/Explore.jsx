import { useState } from 'react';
import { Search } from 'lucide-react';
import { Button, Input, Select } from '../../components/ui';
import { MentorCard } from '../../components/common/Cards';
import { EmptyState, Load } from '../../components/common/States';
import { useAsync } from '../../hooks/useAsync';
import { useDebounce } from '../../hooks/useDebounce';
import { mentorService } from '../../services/mentorService';

export default function Explore() {
  const [f, setF] = useState({ q: '', area_id: '', mode: '', sort: 'relevance' });
  const d = useDebounce(f.q);
  const metaQ = useAsync(async () => ({ ...(await mentorService.meta()), areas: await mentorService.areas() }), []);
  const res = useAsync(
    () => mentorService.publicList({ ...f, q: d }),
    [d, f.area_id, f.mode, f.sort]
  );

  return (
    <div className="max-w-7xl mx-auto px-4 md:px-8 py-12">
      <h1 className="text-3xl font-extrabold">Explore mentors</h1>
      <p className="text-gray-500 mt-1">Browse verified mentor profiles. Log in as a student for personalized match scores, shortlisting, and requests.</p>
      <div className="grid sm:grid-cols-2 lg:grid-cols-5 gap-3 my-6">
        <div className="relative lg:col-span-2">
          <Search size={16} className="absolute left-3 top-3.5 text-gray-400" />
          <Input className="pl-9" placeholder="Search by name, role or skill" value={f.q} onChange={(e) => setF({ ...f, q: e.target.value })} aria-label="Search mentors" />
        </div>
        <Select value={f.area_id} onChange={(e) => setF({ ...f, area_id: e.target.value })} aria-label="Guidance area">
          <option value="">All guidance areas</option>
          {(metaQ.data?.areas || []).map((a) => <option key={a.id} value={a.id}>{a.name}</option>)}
        </Select>
        <Select value={f.mode} onChange={(e) => setF({ ...f, mode: e.target.value })} aria-label="Mentoring mode">
          <option value="">All modes</option>
          {(metaQ.data?.mentoring_modes || [
            { value: 'Online', label: 'Live Video Sessions' },
            { value: 'Chat', label: 'Async Text Chat' },
            { value: 'Calls', label: 'Voice / Phone Calls' },
          ]).map((m) => <option key={m.value} value={m.value}>{m.label}</option>)}
        </Select>
        <div className="flex gap-2">
          <Select value={f.sort} onChange={(e) => setF({ ...f, sort: e.target.value })} aria-label="Sort" className="flex-1">
            <option value="relevance">Sort: availability</option>
            <option value="rating">Sort: top rated</option>
            <option value="experience">Sort: experience</option>
          </Select>
          <Button variant="ghost" onClick={() => setF({ q: '', area_id: '', mode: '', sort: 'relevance' })}>Clear</Button>
        </div>
      </div>
      <Load q={res} rows={3} className="h-56">
        {(list) => list.length ? (
          <div className="grid sm:grid-cols-2 lg:grid-cols-3 gap-5">
            {list.map((m) => <MentorCard key={m.id} m={m} to="/login" requestTo="/login" />)}
          </div>
        ) : (
          <EmptyState title="No mentors found" text="Try a different search or filter." />
        )}
      </Load>
    </div>
  );
}
