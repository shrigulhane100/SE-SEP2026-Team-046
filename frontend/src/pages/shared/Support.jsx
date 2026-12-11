import { useState } from 'react';
import { LifeBuoy, Send } from 'lucide-react';
import { toast } from 'sonner';
import { Button, Card, Field, Input, Select, Textarea } from '../../components/ui';
import { PageHeader } from '../../components/common/PageHeader';
import { EmptyState, Load } from '../../components/common/States';
import { SupportAttachmentPicker, SupportQueryCard } from '../../components/common/SupportThread';
import { useAsync } from '../../hooks/useAsync';
import { useAuth } from '../../hooks/useAuth';
import { communicationService } from '../../services/communicationService';

const CATEGORIES = [
  ['BUG', 'Technical bug / UI issue'],
  ['ACCOUNT', 'Account or verification issue'],
  ['SCHEDULING', 'Meet, calendar, or notification issue'],
  ['FEEDBACK', 'Feature suggestion / feedback'],
  ['OTHER', 'Other query'],
];

export default function Support() {
  const { user } = useAuth();
  const q = useAsync(communicationService.myQueries, []);
  const [form, setForm] = useState({ category: 'BUG', subject: '', description: '' });
  const [attachment, setAttachment] = useState(null);
  const [busy, setBusy] = useState(false);
  const [openIds, setOpenIds] = useState({});

  const toggle = (id) => setOpenIds((prev) => ({ ...prev, [id]: !prev[id] }));

  const submit = async (e) => {
    e.preventDefault();
    if (form.subject.trim().length < 4 || form.description.trim().length < 10) {
      toast.error('Please enter a subject (min 4 chars) and clear details (min 10 chars).');
      return;
    }
    setBusy(true);
    try {
      const created = await communicationService.createQuery({
        ...form,
        page_url: window.location.pathname,
        attachment_url: attachment?.url || null,
        attachment_label: attachment?.label || null,
      });
      toast.success('Issue submitted to programme administrators.');
      setForm({ category: 'BUG', subject: '', description: '' });
      setAttachment(null);
      if (created?.id) setOpenIds((prev) => ({ ...prev, [created.id]: true }));
      q.reload();
    } catch (err) {
      toast.error(err.message);
    } finally {
      setBusy(false);
    }
  };

  const list = q.data || [];
  const allOpen = list.length > 0 && list.every((item) => openIds[item.id]);
  const toggleAll = () => {
    const next = !allOpen;
    setOpenIds(Object.fromEntries(list.map((item) => [item.id, next])));
  };

  return (
    <div className="max-w-4xl mx-auto">
      <PageHeader title="Help & Support Queries" sub="Raise technical issues, attach screenshots/PDFs, and chat directly with administrators." />
      <div className="grid gap-6 lg:grid-cols-5">
        <Card className="lg:col-span-2 h-fit">
          <h2 className="font-bold mb-3 flex items-center gap-2"><LifeBuoy size={17} /> Raise a query / issue</h2>
          <form onSubmit={submit} className="grid gap-3">
            <Field label="Category">
              <Select value={form.category} onChange={(e) => setForm({ ...form, category: e.target.value })}>
                {CATEGORIES.map(([v, l]) => <option key={v} value={v}>{l}</option>)}
              </Select>
            </Field>
            <Field label="Subject">
              <Input value={form.subject} onChange={(e) => setForm({ ...form, subject: e.target.value })} placeholder="Brief summary" />
            </Field>
            <Field label="Details">
              <Textarea value={form.description} onChange={(e) => setForm({ ...form, description: e.target.value })} placeholder="What happened and how can admins help?" />
            </Field>
            <Field label="Supporting attachment (optional)">
              <SupportAttachmentPicker attachment={attachment} onChange={setAttachment} />
            </Field>
            <Button type="submit" loading={busy}><Send size={14} /> Submit query</Button>
          </form>
        </Card>

        <div className="lg:col-span-3">
          <div className="flex items-center justify-between mb-3">
            <h2 className="font-bold">My raised queries ({list.length})</h2>
            {list.length > 1 && (
              <Button size="sm" variant="ghost" onClick={toggleAll}>
                {allOpen ? 'Compress all' : 'Expand all'}
              </Button>
            )}
          </div>
          <Load q={q} rows={3} className="h-24">
            {(items) => items.length ? (
              <div className="grid gap-3">
                {items.map((item) => (
                  <SupportQueryCard
                    key={item.id}
                    item={item}
                    myUserId={user?.id}
                    onReplied={q.reload}
                    expanded={!!openIds[item.id]}
                    onToggle={() => toggle(item.id)}
                  />
                ))}
              </div>
            ) : (
              <EmptyState icon={LifeBuoy} title="No queries yet" text="Any issue you raise will appear here with live two-way discussion." />
            )}
          </Load>
        </div>
      </div>
    </div>
  );
}
