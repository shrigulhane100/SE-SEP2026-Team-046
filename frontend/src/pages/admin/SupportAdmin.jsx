import { useState } from 'react';
import { Download, LifeBuoy, Search } from 'lucide-react';
import { toast } from 'sonner';
import { Button, Dialog, Field, Input, Select, Textarea } from '../../components/ui';
import { PageHeader } from '../../components/common/PageHeader';
import { EmptyState, Load } from '../../components/common/States';
import { SupportQueryCard } from '../../components/common/SupportThread';
import { useAsync } from '../../hooks/useAsync';
import { useAuth } from '../../hooks/useAuth';
import { useDebounce } from '../../hooks/useDebounce';
import { adminService } from '../../services/adminService';
import { communicationService } from '../../services/communicationService';
import { act, label } from '../../lib/utils';

export default function SupportAdmin() {
  const { user: me } = useAuth();
  const [status, setStatus] = useState('');
  const [category, setCategory] = useState('');
  const [search, setSearch] = useState('');
  const d = useDebounce(search);
  const q = useAsync(() => communicationService.adminQueries({ status, category, q: d }), [status, category, d]);

  const [selected, setSelected] = useState(null);
  const [nextStatus, setNextStatus] = useState('IN_REVIEW');
  const [reply, setReply] = useState('');
  const [exporting, setExporting] = useState(false);
  const [openIds, setOpenIds] = useState({});

  const toggle = (id) => setOpenIds((prev) => ({ ...prev, [id]: !prev[id] }));

  const openModal = (item) => {
    setSelected(item);
    setNextStatus(item.status === 'OPEN' ? 'IN_REVIEW' : item.status);
    setReply('');
  };

  const saveUpdate = async (e) => {
    e.preventDefault();
    if (!selected) return;
    if (await act(() => communicationService.adminUpdateQuery(selected.id, { status: nextStatus, admin_response: reply.trim() || null }), 'Support query status updated')) {
      setSelected(null);
      q.reload();
    }
  };

  const exportCsv = async () => {
    setExporting(true);
    try {
      await adminService.exportCsv('queries');
      toast.success('Support queries CSV exported.');
    } catch (err) {
      toast.error(err.message);
    } finally {
      setExporting(false);
    }
  };

  const items = q.data || [];
  const allOpen = items.length > 0 && items.every((item) => openIds[item.id]);
  const toggleAll = () => {
    const next = !allOpen;
    setOpenIds(Object.fromEntries(items.map((item) => [item.id, next])));
  };

  return (
    <>
      <PageHeader
        title="Issues & Support Queries"
        sub="Click any query to expand details and chat directly with students and mentors."
        actions={
          <div className="flex flex-wrap gap-2">
            {items.length > 1 && (
              <Button size="sm" variant="ghost" onClick={toggleAll}>
                {allOpen ? 'Compress all' : 'Expand all'}
              </Button>
            )}
            <Button size="sm" variant="outline" loading={exporting} onClick={exportCsv}>
              <Download size={14} /> Export CSV
            </Button>
          </div>
        }
      />
      <div className="flex flex-wrap gap-3 mb-5">
        <div className="relative flex-1 min-w-56 max-w-md">
          <Search size={16} className="absolute left-3 top-3.5 text-gray-400" />
          <Input className="pl-9" placeholder="Search subject, details, user or email" value={search} onChange={(e) => setSearch(e.target.value)} />
        </div>
        <Select className="!w-40" value={status} onChange={(e) => setStatus(e.target.value)}>
          <option value="">All statuses</option>
          {['OPEN', 'IN_REVIEW', 'RESOLVED', 'CLOSED'].map((s) => <option key={s} value={s}>{label(s)}</option>)}
        </Select>
        <Select className="!w-44" value={category} onChange={(e) => setCategory(e.target.value)}>
          <option value="">All categories</option>
          {['BUG', 'ACCOUNT', 'SCHEDULING', 'FEEDBACK', 'OTHER'].map((c) => <option key={c} value={c}>{label(c)}</option>)}
        </Select>
      </div>

      <Load q={q} rows={3} className="h-24">
        {(list) => list.length ? (
          <div className="grid gap-3">
            {list.map((item) => (
              <SupportQueryCard
                key={item.id}
                item={item}
                myUserId={me?.id}
                onReplied={q.reload}
                isAdmin
                expanded={!!openIds[item.id]}
                onToggle={() => toggle(item.id)}
                actions={<Button size="sm" variant="outline" onClick={() => openModal(item)}>Update status</Button>}
              />
            ))}
          </div>
        ) : (
          <EmptyState icon={LifeBuoy} title="No support queries match" />
        )}
      </Load>

      <Dialog open={!!selected} onClose={() => setSelected(null)} title={`Update Status — Query #${selected?.id || ''}`}>
        <form onSubmit={saveUpdate} className="grid gap-3">
          <Field label="Status">
            <Select value={nextStatus} onChange={(e) => setNextStatus(e.target.value)}>
              {['OPEN', 'IN_REVIEW', 'RESOLVED', 'CLOSED'].map((s) => <option key={s} value={s}>{label(s)}</option>)}
            </Select>
          </Field>
          <Field label="Optional status note">
            <Textarea value={reply} onChange={(e) => setReply(e.target.value)} placeholder="Add a closing note or leave empty if replying directly in the thread..." />
          </Field>
          <div className="flex justify-end gap-2">
            <Button type="button" variant="ghost" onClick={() => setSelected(null)}>Cancel</Button>
            <Button type="submit">Save status</Button>
          </div>
        </form>
      </Dialog>
    </>
  );
}
