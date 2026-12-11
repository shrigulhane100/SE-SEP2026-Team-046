import { useState } from 'react';
import { Link, Navigate, useLocation, useNavigate, useSearchParams } from 'react-router-dom';
import { motion } from 'motion/react';
import { useForm } from 'react-hook-form';
import { zodResolver } from '@hookform/resolvers/zod';
import { z } from 'zod';
import { toast } from 'sonner';
import { useAuth } from '../../hooks/useAuth';
import { HOME } from '../../config/nav';
import { Button, Card, Field, Input, Select, cn } from '../../components/ui';
import { USE_MOCK } from '../../api/client';
import { Logo } from '../../components/layout/PublicLayout';
import { authService } from '../../services/authService';
import { mentorService } from '../../services/mentorService';
import { useAsync } from '../../hooks/useAsync';
import { label } from '../../lib/utils';

const Shell = ({ title, sub, children }) => (
  <div className="hero-bg min-h-screen flex items-center justify-center p-4">
    <motion.div
      initial={{ opacity: 0, y: 14, scale: 0.98 }}
      animate={{ opacity: 1, y: 0, scale: 1 }}
      transition={{ duration: 0.32, ease: 'easeOut' }}
      className="w-full max-w-md"
    >
      <Link to="/" className="flex justify-center mb-6 transition-transform duration-200 hover:scale-[1.03]"><Logo size="lg" /></Link>
      <Card className="p-7"><h1 className="text-2xl font-extrabold">{title}</h1><p className="text-sm text-gray-500 mt-1 mb-5">{sub}</p>{children}</Card>
    </motion.div>
  </div>
);
const DEMO = [['Student', 'student@rockstarz.dev'], ['Mentor', 'mentor@rockstarz.dev'], ['Admin', 'admin@rockstarz.dev']];

export function Login() {
  const { user, login, emailVerificationRequired } = useAuth(); const nav = useNavigate(); const loc = useLocation(); const [busy, setBusy] = useState(false);
  const f = useForm({ resolver: zodResolver(z.object({ email: z.string().email('Enter a valid email'), password: z.string().min(6, 'At least 6 characters') })), defaultValues: { email: '', password: '' } });
  if (user) {
    if (emailVerificationRequired && user.role !== 'ADMIN' && !user.email_verified) {
      return <Navigate to="/verify-email" replace />;
    }
    return <Navigate to={HOME[user.role]} replace />;
  }
  const submit = async ({ email, password }) => {
    setBusy(true);
    try {
      const u = await login(email, password);
      nav(loc.state?.from?.startsWith(`/${u.role.toLowerCase()}`) ? loc.state.from : HOME[u.role], { replace: true });
    } catch (e) {
      toast.error(e.message);
      if (e?.status === 403 && /verify your email/i.test(e.message || '')) {
        nav(`/verify-email?email=${encodeURIComponent(email.trim())}`, { replace: true });
      }
    } finally { setBusy(false); }
  };
  return (
    <Shell title="Welcome back" sub="Log in to continue your mentoring journey.">
      <form onSubmit={f.handleSubmit(submit)} className="grid gap-4" noValidate>
        <Field label="Email" error={f.formState.errors.email?.message}><Input type="email" autoComplete="email" {...f.register('email')} /></Field>
        <Field label="Password" error={f.formState.errors.password?.message}><Input type="password" autoComplete="current-password" {...f.register('password')} /></Field>
        <div className="text-right -mt-2">
          <Link to="/forgot-password" className="text-xs font-semibold text-brand hover:underline">Forgot password?</Link>
        </div>
        <Button type="submit" loading={busy} className="w-full">Login</Button>
      </form>
      {USE_MOCK && <div className="mt-5 p-3 rounded-xl bg-pale/60 text-xs"><b>Demo accounts</b> (password <span className="mono">demo123</span>) <div className="flex gap-2 mt-2">{DEMO.map(([r, e]) => <button key={r} type="button" onClick={() => { f.setValue('email', e); f.setValue('password', 'demo123'); }} className="px-3 py-1.5 rounded-lg bg-white border font-semibold hover:bg-white/70">{r}</button>)}</div></div>}
      <p className="text-sm text-center mt-4">New here? <Link to="/register" className="text-brand font-semibold">Create an account</Link></p>
    </Shell>
  );
}

const schema = z.object({ role: z.enum(['STUDENT', 'MENTOR']), name: z.string().min(2, 'Enter your name'), email: z.string().email('Enter a valid email'), password: z.string().min(8, 'At least 8 characters'), confirm: z.string(), roll_number: z.string().optional(), career_objective: z.string().optional(), mentor_type: z.string().optional() })
  .refine((d) => d.password === d.confirm, { path: ['confirm'], message: 'Passwords do not match' })
  .refine((d) => d.role !== 'STUDENT' || (d.roll_number || '').trim().length >= 4, { path: ['roll_number'], message: 'Enter your roll number' });
export function Register() {
  const { user, register: signUp, emailVerificationRequired } = useAuth(); const nav = useNavigate(); const [sp] = useSearchParams(); const [busy, setBusy] = useState(false);
  const metaQ = useAsync(() => mentorService.meta().catch(() => null), []);
  const objectiveOptions = metaQ.data?.career_objectives || ['PLACEMENT', 'HIGHER_STUDIES', 'ENTREPRENEURSHIP', 'CAREER_CLARITY'];
  const mentorTypeOptions = metaQ.data?.mentor_types || ['Recent Graduate', 'Industry Professional', 'Research Mentor', 'Entrepreneur', 'Faculty'];
  const f = useForm({ resolver: zodResolver(schema), defaultValues: { role: sp.get('role') === 'MENTOR' ? 'MENTOR' : 'STUDENT', career_objective: 'CAREER_CLARITY', mentor_type: 'Industry Professional' } });
  const role = f.watch('role');
  if (user) {
    if (emailVerificationRequired && user.role !== 'ADMIN' && !user.email_verified) {
      return <Navigate to="/verify-email" replace />;
    }
    return <Navigate to={HOME[user.role]} replace />;
  }
  const submit = async ({ confirm, ...d }) => {
    setBusy(true);
    try {
      const payload = {
        role: d.role,
        name: d.name.trim(),
        email: d.email.trim(),
        password: d.password,
        ...(d.role === 'MENTOR'
          ? { mentor_type: d.mentor_type }
          : { roll_number: d.roll_number?.trim(), career_objective: d.career_objective }),
      };
      const u = await signUp(payload);
      if (emailVerificationRequired && u.role !== 'ADMIN' && !u.email_verified) {
        toast.success('Account created! Enter the 6-digit verification code sent to your email.');
        nav('/verify-email', { replace: true });
      } else {
        toast.success(u.role === 'MENTOR' ? 'Account created. Complete your profile for verification.' : 'Account created. Complete your profile to get matched.');
        nav(`/${u.role.toLowerCase()}/profile`, { replace: true });
      }
    } catch (err) {
      toast.error(err.message);
    } finally {
      setBusy(false);
    }
  };
  const e = f.formState.errors;
  return (
    <Shell title="Create your account" sub="Join the Rock Starz mentoring community.">
      <div className="grid grid-cols-2 gap-2 mb-4" role="radiogroup" aria-label="Role">{[['STUDENT', 'I need guidance'], ['MENTOR', 'I want to mentor']].map(([v, t]) => <button key={v} type="button" role="radio" aria-checked={role === v} onClick={() => f.setValue('role', v)} className={cn('h-11 rounded-xl border text-sm font-semibold', role === v ? 'bg-brand text-white border-brand' : 'bg-white hover:bg-pale')}>{t}</button>)}</div>
      <form onSubmit={f.handleSubmit(submit)} className="grid gap-4" noValidate>
        <Field label="Full name" error={e.name?.message}><Input {...f.register('name')} /></Field>
        <Field label="Email" error={e.email?.message}><Input type="email" {...f.register('email')} /></Field>
        {role === 'STUDENT' ? <>
          <Field label="Roll number" error={e.roll_number?.message}><Input placeholder="e.g. 24F2000101" {...f.register('roll_number')} /></Field>
            <Field label="Primary career objective" hint="You can update this anytime in My Profile."><Select {...f.register('career_objective')}>{objectiveOptions.map((o) => <option key={o} value={o}>{o === 'CAREER_CLARITY' ? 'I need career clarity' : label(o)}</option>)}</Select></Field></>
          : <Field label="Mentor type" hint="Mentor accounts are verified by the programme team."><Select {...f.register('mentor_type')}>{mentorTypeOptions.map((t) => <option key={t}>{t}</option>)}</Select></Field>}
        <div className="grid grid-cols-2 gap-3"><Field label="Password" error={e.password?.message}><Input type="password" {...f.register('password')} /></Field><Field label="Confirm" error={e.confirm?.message}><Input type="password" {...f.register('confirm')} /></Field></div>
        <Button type="submit" loading={busy} className="w-full">Create account</Button>
      </form>
      <p className="text-sm text-center mt-4">Already registered? <Link to="/login" className="text-brand font-semibold">Login</Link></p>
    </Shell>
  );
}

export function ForgotPassword() {
  const { user } = useAuth();
  const [email, setEmail] = useState('');
  const [busy, setBusy] = useState(false);
  const [sent, setSent] = useState(false);
  if (user) return <Navigate to={HOME[user.role]} replace />;
  const submit = async (e) => {
    e.preventDefault();
    if (!email.trim()) return;
    setBusy(true);
    try {
      await authService.forgotPassword(email.trim());
      setSent(true);
      toast.success('If that email exists, recovery instructions have been sent.');
    } catch (err) {
      toast.error(err.message);
    } finally {
      setBusy(false);
    }
  };
  return (
    <Shell title="Reset your password" sub="We'll email a secure recovery link to your registered address.">
      {sent ? (
        <div className="grid gap-4 text-sm">
          <p className="text-gray-600 bg-pale/60 rounded-xl p-3">
            Check your inbox for the reset link (valid for 30 minutes). Have a reset token already?
          </p>
          <Link to="/reset-password"><Button className="w-full">Enter reset token</Button></Link>
          <Link to="/login" className="text-center text-brand font-semibold">Back to Login</Link>
        </div>
      ) : (
        <form onSubmit={submit} className="grid gap-4">
          <Field label="Registered email">
            <Input type="email" required value={email} onChange={(e) => setEmail(e.target.value)} placeholder="name@ds.study.iitm.ac.in" />
          </Field>
          <Button type="submit" loading={busy} className="w-full">Send recovery link</Button>
          <Link to="/login" className="text-sm text-center text-brand font-semibold">Back to Login</Link>
        </form>
      )}
    </Shell>
  );
}

export function VerifyEmail() {
  const { user, verifyEmailCode, refresh, logout } = useAuth();
  const [sp] = useSearchParams();
  const nav = useNavigate();
  const [email, setEmail] = useState(user?.email || sp.get('email') || '');
  const [code, setCode] = useState('');
  const [busy, setBusy] = useState(false);
  const [resending, setResending] = useState(false);

  if (user && (user.email_verified || user.role === 'ADMIN')) {
    return <Navigate to={HOME[user.role]} replace />;
  }

  const resend = async () => {
    const targetEmail = (user?.email || email).trim();
    if (!targetEmail) { toast.error('Enter your registered email address first.'); return; }
    setResending(true);
    try {
      if (user) await authService.sendVerification();
      else await authService.requestVerificationCode(targetEmail);
      toast.success(`Verification code sent to ${targetEmail}`);
    } catch (err) {
      toast.error(err.message);
    } finally {
      setResending(false);
    }
  };

  const verify = async (e) => {
    e.preventDefault();
    if (code.trim().length < 4) { toast.error('Enter the 6-digit code from your email.'); return; }
    setBusy(true);
    try {
      let verifiedUser;
      if (user) {
        await authService.verifyEmail(code.trim());
        verifiedUser = await refresh();
      } else {
        if (!email.trim()) { toast.error('Enter your registered email address.'); setBusy(false); return; }
        verifiedUser = await verifyEmailCode(email.trim(), code.trim());
      }
      toast.success('Email verified! Welcome to Rock Starz.');
      if (verifiedUser?.role) {
        nav(`/${verifiedUser.role.toLowerCase()}/profile`, { replace: true });
      }
    } catch (err) {
      toast.error(err.message);
    } finally {
      setBusy(false);
    }
  };

  return (
    <Shell
      title="Verify your email"
      sub={user ? `Enter the 6-digit verification code sent to ${user.email}.` : 'Enter your email address and the 6-digit verification code sent to you.'}
    >
      <form onSubmit={verify} className="grid gap-4">
        {!user && (
          <Field label="Registered email">
            <Input type="email" required value={email} onChange={(e) => setEmail(e.target.value)} placeholder="you@ds.study.iitm.ac.in" />
          </Field>
        )}
        <Field label="6-digit verification code" hint="Check your inbox (and spam folder) for the verification code.">
          <Input required value={code} onChange={(e) => setCode(e.target.value)} placeholder="123456" maxLength={16} />
        </Field>
        <Button type="submit" loading={busy} className="w-full">Verify email & continue</Button>
      </form>
      <div className="flex items-center justify-between text-xs mt-4 pt-3 border-t">
        <button type="button" onClick={resend} disabled={resending} className="text-brand font-semibold hover:underline">
          {resending ? 'Sending…' : 'Resend verification code'}
        </button>
        {user ? (
          <button type="button" onClick={() => { logout(); nav('/login', { replace: true }); }} className="text-gray-500 hover:text-gray-800">
            Use another account
          </button>
        ) : (
          <Link to="/login" className="text-gray-600 hover:text-gray-900 font-medium">Back to Login</Link>
        )}
      </div>
    </Shell>
  );
}

export function ResetPassword() {
  const { user } = useAuth();
  const [sp] = useSearchParams();
  const nav = useNavigate();
  const [token, setToken] = useState(sp.get('token') || '');
  const [pw, setPw] = useState('');
  const [busy, setBusy] = useState(false);
  if (user) return <Navigate to={HOME[user.role]} replace />;
  const submit = async (e) => {
    e.preventDefault();
    if (pw.length < 8) {
      toast.error('Password must be at least 8 characters');
      return;
    }
    setBusy(true);
    try {
      await authService.resetPassword(token.trim(), pw);
      toast.success('Password updated! Please log in with your new password.');
      nav('/login', { replace: true });
    } catch (err) {
      toast.error(err.message);
    } finally {
      setBusy(false);
    }
  };
  return (
    <Shell title="Set new password" sub="Paste the token from your recovery email and choose a strong password.">
      <form onSubmit={submit} className="grid gap-4">
        <Field label="Reset token">
          <Input required value={token} onChange={(e) => setToken(e.target.value)} placeholder="Paste reset token" />
        </Field>
        <Field label="New password (min 8 characters)">
          <Input type="password" required minLength={8} value={pw} onChange={(e) => setPw(e.target.value)} />
        </Field>
        <Button type="submit" loading={busy} className="w-full">Reset password</Button>
        <Link to="/login" className="text-sm text-center text-brand font-semibold">Back to Login</Link>
      </form>
    </Shell>
  );
}
