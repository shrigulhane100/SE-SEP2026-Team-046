import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { motion } from 'motion/react';
import { Compass, Link2, TrendingUp, Target, Sparkles, GraduationCap, FlaskConical, Rocket, Briefcase, ShieldCheck, Clock, BarChart3, Star, ChevronDown, ArrowRight } from 'lucide-react';
import { toast } from 'sonner';
import { Button, Card, Field, Tag, Textarea } from '../../components/ui';
import { MentorCard } from '../../components/common/Cards';
import { LoadingState } from '../../components/common/States';
import { LogoSymbol } from '../../components/layout/PublicLayout';
import { HOME } from '../../config/nav';
import { useAsync } from '../../hooks/useAsync';
import { useAuth } from '../../hooks/useAuth';
import { mentorService } from '../../services/mentorService';
import { experienceService } from '../../services/experienceService';
import { fmtDate, label } from '../../lib/utils';

const fade = { initial: { opacity: 0, y: 18 }, whileInView: { opacity: 1, y: 0 }, viewport: { once: true }, transition: { duration: 0.45, ease: 'easeOut' } };
const steps = [[Compass, 'Discover', 'Search mentors by guidance area, industry, experience and availability.'], [Link2, 'Connect', 'Send a short structured request. Mentors respond within 48 hours.'], [TrendingUp, 'Grow', 'Set goals, log activities and track your progress together.']];
const areas = [[Briefcase, 'Placements'], [GraduationCap, 'Higher Studies'], [FlaskConical, 'Research'], [Rocket, 'Entrepreneurship'], [Compass, 'Career Clarity']];
const why = [[ShieldCheck, 'Verified mentors', 'Every mentor profile is reviewed by the programme team.'], [Clock, 'Respectful of time', 'Capacity limits and 48-hour expiry keep requests manageable.'], [Target, 'Tracked progress', 'Goals, activities and feedback keep mentoring purposeful.'], [BarChart3, 'Privacy first', 'Admins see aggregate insights, never private mentoring notes.']];

function StarPicker({ value, onChange }) {
  const [hover, setHover] = useState(0);
  const shown = hover || value;
  return (
    <div className="flex flex-wrap items-center justify-center gap-2" role="radiogroup" aria-label="Experience rating">
      {[1, 2, 3, 4, 5].map((n) => (
        <motion.button
          key={n}
          type="button"
          role="radio"
          aria-checked={Math.ceil(value) === n}
          aria-label={`${n} star${n > 1 ? 's' : ''}`}
          whileHover={{ scale: 1.15 }}
          whileTap={{ scale: 0.92 }}
          onMouseEnter={() => setHover(n)}
          onMouseLeave={() => setHover(0)}
          onClick={() => onChange(n)}
          className={n <= shown ? 'text-amber-400 transition-colors' : 'text-gray-300 transition-colors'}
        >
          <Star size={28} fill="currentColor" />
        </motion.button>
      ))}
      <div className="flex items-center gap-1 ml-2">
        <button
          type="button"
          onClick={() => onChange(Math.max(1, Number((value - 0.5).toFixed(1))))}
          className="px-1.5 py-0.5 text-xs rounded border border-black/10 hover:bg-pale"
          aria-label="Decrease by 0.5 star"
        >
          -0.5
        </button>
        <span className="text-sm font-semibold text-gray-600 min-w-12 text-center">{value} / 5</span>
        <button
          type="button"
          onClick={() => onChange(Math.min(5, Number((value + 0.5).toFixed(1))))}
          className="px-1.5 py-0.5 text-xs rounded border border-black/10 hover:bg-pale"
          aria-label="Increase by 0.5 star"
        >
          +0.5
        </button>
      </div>
    </div>
  );
}

export default function Landing() {
  const { user } = useAuth();
  const q = useAsync(() => mentorService.publicList({ limit: 3 }), []);
  const expQ = useAsync(experienceService.publicList, []);
  const canPost = user && ['STUDENT', 'MENTOR'].includes(user.role);
  const [rating, setRating] = useState(5);
  const [comment, setComment] = useState('');
  const [hasExisting, setHasExisting] = useState(false);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    if (!canPost) {
      setHasExisting(false);
      setComment('');
      setRating(5);
      return;
    }
    let live = true;
    experienceService.mine().then((mine) => {
      if (!live || !mine) return;
      setHasExisting(true);
      setRating(Math.round(Number(mine.rating)) || 5);
      setComment(mine.comment);
    }).catch(() => {});
    return () => { live = false; };
  }, [canPost, user?.id]);

  const submitExperience = async (e) => {
    e.preventDefault();
    const trimmed = comment.trim();
    if (trimmed.length < 10) {
      toast.error('Please write at least 10 characters about your experience.');
      return;
    }
    setBusy(true);
    try {
      await experienceService.save({ rating, comment: trimmed });
      setHasExisting(true);
      toast.success('Thank you! Your experience has been saved.');
      expQ.reload();
    } catch (err) {
      toast.error(err.message);
    } finally {
      setBusy(false);
    }
  };

  const expList = expQ.data || [];

  return (
    <div>
      {/* Full-viewport opening logo showcase */}
      <section className="hero-bg min-h-[calc(100vh-4rem)] flex flex-col items-center justify-center text-center px-4 md:px-8 py-12 relative overflow-hidden">
        <motion.div
          initial={{ opacity: 0, scale: 0.94, y: 16 }}
          animate={{ opacity: 1, scale: 1, y: 0 }}
          transition={{ duration: 0.65, ease: 'easeOut' }}
          className="w-full max-w-3xl mx-auto flex flex-col items-center"
        >
          <img
            src="/logo-with-tagline.png"
            alt="Rock Starz – Dazzling Towards Destiny"
            className="w-full max-w-2xl h-auto object-contain drop-shadow-sm select-none"
          />
          <p className="mt-6 text-lg md:text-xl text-gray-600 max-w-2xl">
            Mentorship, career guidance, and structured progress tracking built for IITM BS students.
          </p>
          <div className="mt-8 flex flex-wrap justify-center gap-3">
            <Link to="/explore"><Button size="lg">Explore Mentors</Button></Link>
            {user ? (
              <Link to={HOME[user.role]}><Button size="lg" variant="outline">Go to Dashboard <ArrowRight size={17} /></Button></Link>
            ) : (
              <Link to="/register?role=MENTOR"><Button size="lg" variant="outline">Become a Mentor</Button></Link>
            )}
          </div>
        </motion.div>

        <motion.a
          href="#overview"
          animate={{ y: [0, 7, 0] }}
          transition={{ duration: 2.2, repeat: Infinity, ease: 'easeInOut' }}
          className="mt-12 inline-flex flex-col items-center gap-1 text-xs font-semibold text-gray-500 hover:text-brand transition-colors"
        >
          <span>Scroll to explore</span>
          <ChevronDown size={18} />
        </motion.a>
      </section>

      <section id="overview" className="hero-bg overflow-hidden border-t border-black/5">
        <div className="max-w-7xl mx-auto px-4 md:px-8 py-16 md:py-24 grid md:grid-cols-2 gap-12 items-center">
          <motion.div {...fade}>
            <span className="inline-flex items-center gap-2 px-3 py-1 rounded-full bg-white/80 text-brand text-xs font-semibold mb-4 shadow-sm">
              <LogoSymbol size={16} /> Find guidance. Build your future.
            </span>
            <h1 className="text-4xl md:text-5xl font-extrabold leading-[1.08]">Your next breakthrough starts with the right mentor.</h1>
            <p className="mt-5 text-lg text-gray-600 max-w-lg">Connect with experienced professionals, discover new opportunities and turn your ambitions into achievable goals.</p>
            <div className="mt-8 flex flex-wrap gap-3">
              <Link to="/explore"><Button size="lg">Explore Mentors</Button></Link>
              {user ? (
                <Link to={HOME[user.role]}><Button size="lg" variant="outline">Go to Dashboard</Button></Link>
              ) : (
                <Link to="/register?role=MENTOR"><Button size="lg" variant="outline">Become a Mentor</Button></Link>
              )}
            </div>
          </motion.div>
          <div className="relative h-[360px] hidden md:block" aria-hidden>
            <motion.div
              animate={{ scale: [1, 1.04, 1], opacity: [0.75, 0.95, 0.75] }}
              transition={{ duration: 6, repeat: Infinity, ease: 'easeInOut' }}
              className="absolute inset-x-6 inset-y-4 rounded-[48px] bg-gradient-to-br from-lav/60 via-pale to-peach/50 blur-sm"
            />
            <motion.div
              animate={{ y: [0, -8, 0] }}
              transition={{ duration: 5, repeat: Infinity, ease: 'easeInOut' }}
              className="absolute inset-0 flex items-center justify-center pointer-events-none"
            >
              <div className="w-28 h-28 rounded-3xl glass flex items-center justify-center shadow-lg">
                <LogoSymbol size={72} />
              </div>
            </motion.div>
            {[['Career Guidance', Compass, 'top-2 left-0'], ['Skill Growth', Sparkles, 'top-36 right-0'], ['Goal Tracking', Target, 'bottom-4 left-12']].map(([t, Icon, pos], i) => (
              <motion.div key={t} animate={{ y: [0, -10, 0] }} transition={{ duration: 4 + i, repeat: Infinity, ease: 'easeInOut' }} className={`absolute ${pos} glass rounded-2xl px-5 py-4 flex items-center gap-3`}><span className="w-10 h-10 rounded-xl bg-brand text-white flex items-center justify-center"><Icon size={18} /></span><span className="font-head font-bold">{t}</span></motion.div>))}
          </div>
        </div>
      </section>

      <section className="max-w-7xl mx-auto px-4 md:px-8 py-16">
        <motion.h2 {...fade} className="text-3xl font-extrabold text-center">How it works</motion.h2>
        <div className="grid md:grid-cols-3 gap-6 mt-10">{steps.map(([Icon, t, d], i) => <motion.div key={t} {...fade} transition={{ delay: i * 0.08, duration: 0.45 }}><Card className="h-full hover:-translate-y-1 hover:shadow-md transition-all duration-200"><div className="w-12 h-12 rounded-2xl bg-pale text-brand flex items-center justify-center mb-4"><Icon /></div><div className="mono text-gray-400">0{i + 1}</div><h3 className="text-xl font-bold">{t}</h3><p className="text-gray-600 mt-1">{d}</p></Card></motion.div>)}</div>
      </section>

      <section className="max-w-7xl mx-auto px-4 md:px-8 pb-16">
        <motion.div {...fade} className="flex items-end justify-between mb-6">
          <div><h2 className="text-3xl font-extrabold">Featured mentors</h2><p className="text-gray-500 text-sm mt-1">Verified professionals and alumni ready to guide your next step.</p></div>
          <Link to="/explore" className="text-brand font-semibold text-sm hover:underline">See all</Link>
        </motion.div>
        {q.loading ? <LoadingState rows={1} className="h-56" /> : (q.data || []).length ? <div className="grid md:grid-cols-3 gap-5">{q.data.map((m) => <MentorCard key={m.id} m={m} to={user ? (user.role === 'STUDENT' ? `/student/mentors/${m.id}` : HOME[user.role]) : '/login'} requestTo={user ? (user.role === 'STUDENT' ? `/student/mentors/${m.id}?request=1` : HOME[user.role]) : '/login'} />)}</div> : <motion.div {...fade}><Card className="max-w-2xl mx-auto text-center py-10 text-sm text-gray-500">Verified mentors will appear here once approved by the programme team.</Card></motion.div>}
      </section>

      <section className="bg-white py-16"><div className="max-w-7xl mx-auto px-4 md:px-8">
        <motion.h2 {...fade} className="text-3xl font-extrabold text-center">Guidance areas</motion.h2>
        <motion.div {...fade} className="flex flex-wrap justify-center gap-3 mt-8">{areas.map(([Icon, t]) => <span key={t} className="inline-flex items-center gap-2 px-5 py-3 rounded-2xl bg-ivory border border-black/5 font-semibold hover:-translate-y-0.5 transition-transform duration-200"><Icon size={18} className="text-brand" />{t}</span>)}</motion.div>
        <p className="text-center text-sm text-gray-500 mt-4">Mentors also cover AI/ML, software development, VLSI and more.</p>
      </div></section>

      <section className="max-w-7xl mx-auto px-4 md:px-8 py-16">
        <motion.h2 {...fade} className="text-3xl font-extrabold text-center">Why Rock Starz</motion.h2>
        <div className="grid sm:grid-cols-2 lg:grid-cols-4 gap-5 mt-10">{why.map(([Icon, t, d], i) => <motion.div key={t} {...fade} transition={{ delay: i * 0.06, duration: 0.4 }}><Card className="h-full hover:-translate-y-1 hover:shadow-md transition-all duration-200"><Icon className="text-brand mb-3" /><h3 className="font-bold">{t}</h3><p className="text-sm text-gray-600 mt-1">{d}</p></Card></motion.div>)}</div>
      </section>

      <section id="experiences" className="max-w-5xl mx-auto px-4 md:px-8 pb-16">
        <motion.div {...fade} className="text-center">
          <h2 className="text-3xl font-extrabold">Experiences</h2>
          <p className="text-sm text-gray-500 mt-1">Stories from students and mentors on Rock Starz.</p>
        </motion.div>

        <div className="mt-8">
          {expQ.loading ? <LoadingState rows={1} className="h-36 max-w-2xl mx-auto" /> : expList.length ? (
            <div className={expList.length === 1 ? 'max-w-xl mx-auto' : 'grid md:grid-cols-2 gap-5'}>
              {expList.map((item, idx) => (
                <motion.div key={item.id} {...fade} transition={{ delay: idx * 0.06, duration: 0.4 }}>
                  <Card className="flex flex-col justify-between gap-3 h-full hover:-translate-y-0.5 hover:shadow-md transition-all duration-200">
                    <div>
                      <div className="flex items-center justify-between gap-2 mb-2">
                        <span className="inline-flex items-center gap-1 text-amber-400 font-semibold text-sm">
                          {'★'.repeat(Math.round(item.rating))}{'☆'.repeat(5 - Math.round(item.rating))}
                          <span className="text-gray-600 ml-1">{item.rating} / 5</span>
                        </span>
                        <Tag>{label(item.author_role)}</Tag>
                      </div>
                      <p className="italic text-gray-700">“{item.comment}”</p>
                    </div>
                    <div className="flex items-center justify-between text-xs text-gray-500 pt-2 border-t border-black/5">
                      <span className="font-semibold text-gray-800 text-sm">{item.author_name}</span>
                      <span>{fmtDate(item.updated_at)}</span>
                    </div>
                  </Card>
                </motion.div>
              ))}
            </div>
          ) : (
            <motion.div {...fade}>
              <Card className="max-w-xl mx-auto text-center py-8 text-sm text-gray-500">
                No experiences shared yet. Be the first student or mentor to share your story!
              </Card>
            </motion.div>
          )}
        </div>

        <motion.div {...fade}>
          <Card className="mt-6 max-w-xl mx-auto">
            {canPost ? (
              <form onSubmit={submitExperience} className="grid gap-4 text-center">
                <h3 className="font-bold">{hasExisting ? 'Update your experience' : 'Share your experience'}</h3>
                <div>
                  <div className="text-sm font-medium mb-2">How would you rate your experience?</div>
                  <StarPicker value={rating} onChange={setRating} />
                </div>
                <Field label="Your comment" hint="Minimum 10 characters" className="text-left">
                  <Textarea className="!h-24" placeholder="Share how mentoring on Rock Starz helped you..." value={comment} onChange={(e) => setComment(e.target.value)} />
                </Field>
                <div className="flex justify-center">
                  <Button type="submit" variant="accent" loading={busy}>{hasExisting ? 'Update experience' : 'Submit experience'}</Button>
                </div>
              </form>
            ) : user?.role === 'ADMIN' ? (
              <p className="text-sm text-gray-500 text-center">Experiences can only be submitted by logged-in students and mentors.</p>
            ) : (
              <div className="flex flex-col items-center text-center gap-3">
                <div className="text-sm text-gray-600">Logged-in students and mentors can rate Rock Starz and share their experience.</div>
                <Link to="/login"><Button size="sm" variant="outline">Login to add experience</Button></Link>
              </div>
            )}
          </Card>
        </motion.div>
      </section>

      <section className="max-w-5xl mx-auto px-4 md:px-8 pb-8">
        <motion.div {...fade} className="rounded-section bg-gradient-to-br from-brand to-indigo2 text-white text-center p-10 md:p-14">
          {user ? (
            <>
              <h2 className="text-3xl font-extrabold">Glad you joined the mentoring community!</h2>
              <p className="mt-2 text-white/80">Continue exploring mentors, tracking your goals, and growing together.</p>
              <div className="mt-6 flex justify-center gap-3 flex-wrap">
                <Link to={HOME[user.role]}><Button size="lg" className="bg-white !text-brand hover:bg-pale">Go to Dashboard <ArrowRight size={17} /></Button></Link>
                <Link to="/explore"><Button size="lg" variant="ghost" className="!text-white hover:bg-white/10">Explore Mentors</Button></Link>
              </div>
            </>
          ) : (
            <>
              <h2 className="text-3xl font-extrabold">Join the mentoring community</h2>
              <p className="mt-2 text-white/80">Students find direction. Mentors give back. Together they grow.</p>
              <div className="mt-6 flex justify-center gap-3 flex-wrap"><Link to="/register"><Button size="lg" className="bg-white !text-brand hover:bg-pale">Get Started</Button></Link><Link to="/login"><Button size="lg" variant="ghost" className="!text-white hover:bg-white/10">Login</Button></Link></div>
            </>
          )}
        </motion.div>
      </section>
    </div>
  );
}
