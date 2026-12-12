import { useState } from 'react';
import { Link, NavLink, Outlet, useLocation } from 'react-router-dom';
import { motion } from 'motion/react';
import { Menu, X } from 'lucide-react';
import { useAuth } from '../../hooks/useAuth';
import { useAsync } from '../../hooks/useAsync';
import { mentorService } from '../../services/mentorService';
import { HOME } from '../../config/nav';
import { Button, cn } from '../ui';

export const LogoSymbol = ({ size = 36, className }) => (
  <img
    src="/logo-symbol.png"
    alt="Rock Starz"
    width={size}
    height={size}
    className={cn('object-contain shrink-0', className)}
    style={{ width: size, height: size }}
  />
);

export const Logo = ({ compact, size = 'md', className }) => (
  compact ? (
    <LogoSymbol size={36} className={className} />
  ) : (
    <img
      src="/logo-with-tagline.png"
      alt="Rock Starz – Dazzling Towards Destiny"
      className={cn('w-auto object-contain select-none', size === 'lg' ? 'h-14 sm:h-16' : 'h-10 sm:h-11', className)}
    />
  )
);

const links = [['/', 'Home'], ['/explore', 'Explore Mentors'], ['/how-it-works', 'How It Works'], ['/about', 'About']];
export default function PublicLayout() {
  const { user } = useAuth(); const [open, setOpen] = useState(false); const loc = useLocation();
  const metaQ = useAsync(() => mentorService.meta().catch(() => null), []);
  const contactEmail = metaQ.data?.contact_email || 'contact@rockstarz.dev';
  return (
    <div className="min-h-screen flex flex-col">
      <header className="sticky top-0 z-30 glass !border-x-0 !border-t-0">
        <div className="max-w-7xl mx-auto h-16 px-4 md:px-8 flex items-center justify-between">
          <Link to="/" className="transition-transform duration-200 hover:scale-[1.02]"><Logo /></Link>
          <nav className="hidden md:flex items-center gap-1" aria-label="Main">{links.map(([to, t]) => <NavLink key={to} to={to} end className={({ isActive }) => cn('px-3 py-2 rounded-lg text-sm font-medium transition hover:bg-pale', isActive && 'text-brand bg-pale')}>{t}</NavLink>)}</nav>
          <div className="hidden md:flex gap-2">{user ? <Link to={HOME[user.role]}><Button size="sm">Go to dashboard</Button></Link> : <><Link to="/login"><Button size="sm" variant="ghost">Login</Button></Link><Link to="/register"><Button size="sm">Get Started</Button></Link></>}</div>
          <button className="md:hidden p-2" onClick={() => setOpen(!open)} aria-label="Menu">{open ? <X /> : <Menu />}</button>
        </div>
        {open && <div className="md:hidden px-4 pb-4 grid gap-1">{links.map(([to, t]) => <Link key={to} to={to} onClick={() => setOpen(false)} className="px-3 py-2 rounded-lg hover:bg-pale">{t}</Link>)}{user ? <Link to={HOME[user.role]} onClick={() => setOpen(false)}><Button className="w-full">Go to dashboard</Button></Link> : <><Link to="/login" onClick={() => setOpen(false)} className="px-3 py-2">Login</Link><Link to="/register" onClick={() => setOpen(false)}><Button className="w-full">Get Started</Button></Link></>}</div>}
      </header>
      <main className="flex-1">
        <motion.div
          key={loc.pathname}
          initial={{ opacity: 0, y: 8 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.2, ease: 'easeOut' }}
        >
          <Outlet />
        </motion.div>
      </main>
      <footer className="bg-indigo2 text-white/80 mt-16">
        <div className="max-w-7xl mx-auto px-4 md:px-8 py-10 grid gap-8 md:grid-cols-4 text-sm">
          <div className="md:col-span-2">
            <div className="inline-block bg-white/95 rounded-2xl px-3.5 py-2 mb-3">
              <img src="/logo-with-tagline.png" alt="Rock Starz – Dazzling Towards Destiny" className="h-9 w-auto object-contain" />
            </div>
            <p className="max-w-sm">A mentorship, guidance and professional-development platform for IITM BS students. Find guidance. Build your future.</p>
          </div>
          <div><div className="font-semibold text-white mb-2">Platform</div><div className="grid gap-1"><Link to="/explore">Explore mentors</Link><Link to="/how-it-works">How it works</Link><Link to="/about">About</Link></div></div>
          <div><div className="font-semibold text-white mb-2">Help</div><div className="grid gap-1"><span>Contact: {contactEmail}</span><span>Privacy: admins see aggregate data only</span><span>Guidelines: career mentoring only, no referrals</span></div></div>
        </div>
        <div className="border-t border-white/10 text-center text-xs py-4">© 2026 Rock Starz · SE-SEP2026-Team-046 · Student Mentoring & Career Support Platform</div>
      </footer>
    </div>
  );
}
