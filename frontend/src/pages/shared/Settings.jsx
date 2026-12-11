import { useState } from 'react';
import { CheckCircle2, Download, Mail } from 'lucide-react';
import { toast } from 'sonner';
import { useAuth } from '../../hooks/useAuth';
import { Button, Card, Field, Input, Switch } from '../../components/ui';
import { PageHeader } from '../../components/common/PageHeader';
import { authService } from '../../services/authService';
import { profileService } from '../../services/profileService';
import { act } from '../../lib/utils';
import { USE_MOCK } from '../../api/client';

export default function Settings() {
  const { user, refresh, logout } = useAuth();
  const [name, setName] = useState(user.name);
  const [pw, setPw] = useState({ c: '', n: '' });
  const [otp, setOtp] = useState('');
  const [verifying, setVerifying] = useState(false);
  const [exporting, setExporting] = useState(false);

  const sendCode = async () => {
    const res = await act(() => authService.sendVerification(), 'Verification code sent to your email.');
    if (res?.already_verified) refresh();
  };

  const verifyCode = async (e) => {
    e.preventDefault();
    if (!otp.trim()) return;
    setVerifying(true);
    try {
      await authService.verifyEmail(otp.trim());
      toast.success('Email address verified!');
      setOtp('');
      await refresh();
    } catch (err) {
      toast.error(err.message);
    } finally {
      setVerifying(false);
    }
  };

  const runExport = async () => {
    setExporting(true);
    try {
      await profileService.exportMentoring();
      toast.success('Export started in the background.');
    } catch (err) {
      toast.error(err.message);
    } finally {
      setExporting(false);
    }
  };

  return (
    <div className="max-w-2xl mx-auto">
      <PageHeader title="Settings" sub="Account security, email verification, calendar sync, and data exports." />
      <div className="grid gap-5">
        <Card>
          <h2 className="font-bold mb-3">Account</h2>
          <div className="grid gap-3">
            <Field label="Full name"><Input value={name} onChange={(e) => setName(e.target.value)} /></Field>
            <Field label="Email"><Input value={user.email} disabled /></Field>
            <Button className="justify-self-start" disabled={name.trim().length < 2} onClick={async () => { if (await act(() => authService.updateMe({ name }), 'Account updated')) refresh(); }}>Save</Button>
          </div>
        </Card>

        <Card>
          <div className="flex flex-wrap items-center justify-between gap-2 mb-3">
            <h2 className="font-bold flex items-center gap-2"><Mail size={17} /> Email verification</h2>
            {user.email_verified ? (
              <span className="inline-flex items-center gap-1 px-2.5 py-1 rounded-full text-xs font-semibold bg-emerald-100 text-emerald-800">
                <CheckCircle2 size={13} /> Verified
              </span>
            ) : (
              <span className="px-2.5 py-1 rounded-full text-xs font-semibold bg-amber-100 text-amber-800">Unverified</span>
            )}
          </div>
          {user.email_verified ? (
            <p className="text-sm text-gray-600">Your email <b>{user.email}</b> is verified for notifications, calendar invites, and account recovery.</p>
          ) : (
            <div className="grid gap-3">
              <p className="text-xs text-gray-500">Request a 6-digit verification code for <b>{user.email}</b> and enter it below.</p>
              <form onSubmit={verifyCode} className="flex flex-wrap gap-2">
                <Input className="max-w-[180px]" placeholder="6-digit code" value={otp} onChange={(e) => setOtp(e.target.value)} />
                <Button type="submit" size="sm" loading={verifying} disabled={otp.trim().length < 4}>Verify code</Button>
                <Button type="button" size="sm" variant="outline" onClick={sendCode}>Send / Resend code</Button>
              </form>
            </div>
          )}
        </Card>

        <Card>
          <h2 className="font-bold mb-3">Notifications</h2>
          <div className="flex items-center justify-between gap-4">
            <div>
              <div className="text-sm font-medium">Email notifications</div>
              <div className="text-xs text-gray-500">In-app notifications are always active. When enabled, request, message, and `.ics` session invites are emailed too.</div>
            </div>
            <Switch label="Email notifications" checked={!!user.settings?.email_notifications} onChange={async (v) => { if (await act(() => authService.updateMe({ settings: { email_notifications: v } }))) refresh(); }} />
          </div>
        </Card>

        {user.role !== 'ADMIN' && (
          <Card className="flex flex-wrap items-center justify-between gap-4">
            <div>
              <h2 className="font-bold">Export mentoring records</h2>
              <p className="text-xs text-gray-500 mt-0.5">Download your goals, activities, and session notes as CSV without interrupting navigation.</p>
            </div>
            <Button size="sm" variant="outline" loading={exporting} onClick={runExport}>
              <Download size={15} /> Export CSV
            </Button>
          </Card>
        )}

        <Card>
          <h2 className="font-bold mb-3">Change password</h2>
          <div className="grid gap-3">
            <Field label="Current password"><Input type="password" value={pw.c} onChange={(e) => setPw({ ...pw, c: e.target.value })} /></Field>
            <Field label="New password"><Input type="password" value={pw.n} onChange={(e) => setPw({ ...pw, n: e.target.value })} /></Field>
            <Button className="justify-self-start" disabled={!pw.c || pw.n.length < 8} onClick={async () => { if (await act(() => authService.changePassword(pw.c, pw.n), 'Password changed')) setPw({ c: '', n: '' }); }}>Update password</Button>
          </div>
        </Card>

        {USE_MOCK && <Card className="border-dashed"><h2 className="font-bold mb-1">Demo data</h2><p className="text-sm text-gray-500 mb-3">Sample data is stored in your browser. Reset to restore the original dataset.</p><Button variant="dangerOutline" onClick={async () => { await authService.resetDemo(); toast.success('Demo data reset'); logout(); }}>Reset demo data</Button></Card>}
      </div>
    </div>
  );
}
