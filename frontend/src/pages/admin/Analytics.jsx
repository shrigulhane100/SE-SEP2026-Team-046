import { useState } from 'react';
import { Percent, Clock, Send, Download, Trash2, Star, LifeBuoy, Sparkles, RefreshCw } from 'lucide-react';
import { toast } from 'sonner';
import { StatCard, StatsGrid } from '../../components/common/Cards';
import { PageHeader, Section } from '../../components/common/PageHeader';
import { Button, Card, Tabs } from '../../components/ui';
import { Load } from '../../components/common/States';
import { useAsync } from '../../hooks/useAsync';
import { adminService } from '../../services/adminService';
import { act, fmtDate } from '../../lib/utils';
import { ChartCard, HBar, RegistrationsChart, StatusDonut } from './charts';

export default function Analytics() {
  const [days, setDays] = useState('');
  const [exporting, setExporting] = useState(false);
  const q = useAsync(() => adminService.stats(days), [days]);
  const insightsQ = useAsync(adminService.insights, []);
  const expQ = useAsync(adminService.experiences, []);

  const exportCsv = async (kind) => {
    setExporting(true);
    try {
      await adminService.exportCsv(kind);
      toast.success(`Exported ${kind} CSV.`);
    } catch (err) {
      toast.error(err.message);
    } finally {
      setExporting(false);
    }
  };

  return (
    <>
      <PageHeader
        title="Reports & insights"
        sub="Programme-level aggregates, supply-demand recruitment insights, and platform feedback."
        actions={
          <div className="flex flex-wrap items-center gap-2">
            <Tabs value={days} onChange={setDays} tabs={[{ id: '7', label: '7 days' }, { id: '30', label: '30 days' }, { id: '90', label: '90 days' }, { id: '', label: 'All time' }]} />
            <Button size="sm" variant="outline" loading={exporting} onClick={() => exportCsv('relationships')}>
              <Download size={14} /> Export Summary
            </Button>
          </div>
        }
      />

      <Load q={q} rows={4}>
        {(s) => (
          <div className="grid gap-6">
            <StatsGrid cols={4}>
              <StatCard label="Requests in period" value={s.totals.total_requests} icon={Send} />
              <StatCard label="Acceptance rate" value={`${s.acceptance_rate}%`} icon={Percent} />
              <StatCard label="Avg. response time" value={s.avg_response_hours === null ? '—' : `${s.avg_response_hours}h`} icon={Clock} />
              <StatCard label="Open support queries" value={s.totals.open_queries ?? 0} icon={LifeBuoy} to="/admin/support" />
            </StatsGrid>
            <div className="grid lg:grid-cols-2 gap-4">
              <ChartCard title="Request outcomes"><StatusDonut data={s.request_status} /></ChartCard>
              <ChartCard title="Demand by guidance area"><HBar data={s.demand} /></ChartCard>
              <ChartCard title="Registrations by month"><RegistrationsChart data={s.registrations} /></ChartCard>
              <ChartCard title="Mentors by type"><HBar data={s.mentor_types} color="#397F78" /></ChartCard>
            </div>
            <p className="text-sm text-gray-500">
              Participation: {s.participation.students_with_request} students have sent requests; {s.participation.mentors_with_mentee} mentors currently have mentees; {s.totals.active_relationships} active relationships.
            </p>
          </div>
        )}
      </Load>

      <div className="mt-8">
        <Section
          title="Programme AI Insights & Recruitment Advisor"
          action={
            <Button size="sm" variant="outline" onClick={insightsQ.reload}>
              <RefreshCw size={13} /> Refresh
            </Button>
          }
        >
          <Load q={insightsQ} rows={2} className="h-32">
            {(ins) => (
              <Card className="grid gap-4">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <span className="font-semibold text-brand inline-flex items-center gap-1.5 text-sm">
                    <Sparkles size={15} /> Aggregate Recruitment &amp; Programme Brief
                  </span>
                  <div className="flex flex-wrap gap-1.5 text-[11px] font-medium">
                    <span className="px-2 py-0.5 rounded-full bg-pale text-brand">
                      Slot utilization: {ins.utilization_pct ?? 0}%
                    </span>
                    <span className="px-2 py-0.5 rounded-full bg-ivory border border-black/10 text-gray-700">
                      30d signups: {ins.recent_signups_30d ?? 0} ({ins.growth_pct_30d >= 0 ? `+${ins.growth_pct_30d ?? 0}%` : `${ins.growth_pct_30d}%`})
                    </span>
                  </div>
                </div>
                <p className="text-sm text-gray-700">{ins.summary}</p>
                {ins.area_gaps?.length > 0 && (
                  <div className="flex flex-wrap gap-2">
                    {ins.area_gaps.map((g) => (
                      <span
                        key={g.area_id}
                        className={`text-xs px-2.5 py-1 rounded-full border font-medium ${
                          g.gap_level === 'HIGH'
                            ? 'bg-red-50 text-red-800 border-red-200'
                            : g.gap_level === 'MEDIUM'
                              ? 'bg-amber-50 text-amber-900 border-amber-200'
                              : 'bg-emerald-50 text-emerald-800 border-emerald-200'
                        }`}
                      >
                        {g.area}: {g.interested_students} student(s) / {g.free_slots} open slot(s) · {g.gap_level}
                      </span>
                    ))}
                  </div>
                )}
                {ins.underserved_skills?.length > 0 && (
                  <div className="text-xs">
                    <div className="font-semibold text-gray-800 mb-1.5">Top student skills needing more mentors</div>
                    <div className="flex flex-wrap gap-1.5">
                      {ins.underserved_skills.map((sk) => (
                        <span key={sk.skill} className="px-2.5 py-1 rounded-full bg-amber-50 text-amber-900 border border-amber-200">
                          {sk.skill}: {sk.student_demand} student(s) vs {sk.mentor_supply} mentor(s)
                        </span>
                      ))}
                    </div>
                  </div>
                )}
                <div className="grid md:grid-cols-2 gap-4 text-xs text-gray-600">
                  <div>
                    <div className="font-semibold text-gray-800 mb-1">Recommended actions</div>
                    <ul className="list-disc pl-4 grid gap-1">
                      {ins.recommendations.map((rec, i) => <li key={i}>{rec}</li>)}
                    </ul>
                  </div>
                  <div>
                    <div className="font-semibold text-gray-800 mb-1">Workshop &amp; community ideas</div>
                    <ul className="list-disc pl-4 grid gap-1">
                      {ins.workshop_ideas.map((idea, i) => <li key={i}>{idea}</li>)}
                    </ul>
                  </div>
                </div>
              </Card>
            )}
          </Load>
        </Section>
      </div>

      <div className="mt-8">
        <Section title="Platform Experiences (Public & Internal Ratings)">
          <Load q={expQ} rows={2} className="h-20">
            {(items) => items.length === 0 ? (
              <p className="text-sm text-gray-500">No platform experience reviews submitted yet.</p>
            ) : (
              <div className="grid gap-3">
                {items.map((item) => (
                  <Card key={item.id} className="flex flex-wrap justify-between items-start gap-3">
                    <div className="text-sm flex-1 min-w-64">
                      <div className="flex flex-wrap items-center gap-2">
                        <b>{item.author_name}</b>
                        <span className="text-xs text-gray-500 capitalize">({item.author_role.toLowerCase()})</span>
                        <span className="inline-flex items-center gap-1 text-amber-600 font-semibold text-xs">
                          <Star size={12} fill="currentColor" /> {item.rating} / 5
                        </span>
                        <span className={`text-[11px] px-2 py-0.5 rounded-full font-semibold ${item.is_published ? 'bg-emerald-100 text-emerald-800' : 'bg-gray-200 text-gray-700'}`}>
                          {item.is_published ? 'Published on Landing' : 'Internal only (< 3.0)'}
                        </span>
                      </div>
                      <p className="text-gray-600 mt-1">{item.comment}</p>
                      <div className="text-xs text-gray-400 mt-1">{fmtDate(item.updated_at)}</div>
                    </div>
                    <Button
                      size="sm"
                      variant="dangerOutline"
                      onClick={async () => {
                        if (await act(() => adminService.deleteExperience(item.id), 'Review removed')) expQ.reload();
                      }}
                    >
                      <Trash2 size={14} /> Delete
                    </Button>
                  </Card>
                ))}
              </div>
            )}
          </Load>
        </Section>
      </div>
    </>
  );
}
