import { Link, useNavigate } from 'react-router-dom';
import { ArrowLeft, Compass, Home } from 'lucide-react';
import { Button, Card } from '../../components/ui';
import { LogoSymbol } from '../../components/layout/PublicLayout';
import { HOME } from '../../config/nav';
import { useAuth } from '../../hooks/useAuth';

export default function NotFound() {
  const { user } = useAuth();
  const nav = useNavigate();
  const homePath = user ? HOME[user.role] : '/';

  return (
    <div className="min-h-screen hero-bg flex items-center justify-center p-4">
      <Card className="max-w-md w-full text-center grid gap-4">
        <div className="mx-auto"><LogoSymbol size={44} /></div>
        <div>
          <div className="text-xs font-semibold uppercase tracking-wider text-brand">404 · Page Not Found</div>
          <h1 className="text-2xl font-extrabold mt-1">We could not find that page</h1>
          <p className="text-sm text-gray-500 mt-1">
            The link may have changed, or you navigated away from an expired view.
          </p>
        </div>
        <div className="flex flex-wrap justify-center gap-2 pt-1">
          <Button variant="outline" onClick={() => nav(-1)}><ArrowLeft size={15} /> Go back</Button>
          <Link to={homePath}>
            <Button><Home size={15} /> {user ? 'Dashboard' : 'Home'}</Button>
          </Link>
          <Link to="/explore">
            <Button variant="ghost"><Compass size={15} /> Explore</Button>
          </Link>
        </div>
      </Card>
    </div>
  );
}
