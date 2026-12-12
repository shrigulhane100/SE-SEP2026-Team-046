import { useEffect, useRef, useState } from 'react';
import { useLocation, useNavigationType } from 'react-router-dom';
import { AnimatePresence, motion } from 'motion/react';
import { useAuth } from '../../hooks/useAuth';

const AUTH_ROUTES = ['/login', '/register', '/forgot-password', '/reset-password'];

export default function AuthRouteTransition() {
  const { pathname } = useLocation();
  const navType = useNavigationType();
  const { user } = useAuth();
  const prevPath = useRef(pathname);
  const [showSplash, setShowSplash] = useState(false);

  useEffect(() => {
    const previous = prevPath.current;
    prevPath.current = pathname;
    if (user || navType === 'POP' || !AUTH_ROUTES.includes(pathname)) {
      setShowSplash(false);
      return;
    }
    if (previous !== pathname) {
      setShowSplash(true);
      const timer = setTimeout(() => setShowSplash(false), 520);
      return () => clearTimeout(timer);
    }
  }, [pathname, user, navType]);

  return (
    <AnimatePresence>
      {showSplash && (
        <motion.div
          key="auth-brand-splash"
          initial={{ opacity: 0 }}
          animate={{ opacity: 1 }}
          exit={{ opacity: 0 }}
          transition={{ duration: 0.2, ease: 'easeOut' }}
          className="fixed inset-0 z-50 hero-bg flex flex-col items-center justify-center p-6 pointer-events-none"
          aria-hidden="true"
        >
          <motion.div
            initial={{ opacity: 0, scale: 0.92, y: 8 }}
            animate={{ opacity: 1, scale: 1, y: 0 }}
            exit={{ opacity: 0, scale: 1.03, y: -6 }}
            transition={{ duration: 0.28, ease: 'easeOut' }}
            className="flex flex-col items-center gap-4"
          >
            <img
              src="/logo-with-tagline.png"
              alt="Rock Starz"
              className="h-20 sm:h-24 w-auto object-contain drop-shadow-sm"
            />
            <div className="w-28 h-1 rounded-full bg-brand/15 overflow-hidden">
              <motion.div
                initial={{ x: '-100%' }}
                animate={{ x: '100%' }}
                transition={{ duration: 0.5, ease: 'easeInOut' }}
                className="w-1/2 h-full rounded-full bg-gradient-to-r from-brand to-lav"
              />
            </div>
          </motion.div>
        </motion.div>
      )}
    </AnimatePresence>
  );
}
