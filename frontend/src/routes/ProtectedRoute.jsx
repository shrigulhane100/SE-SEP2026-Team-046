import { Navigate, useLocation } from 'react-router-dom';
import { useAuth } from '../hooks/useAuth';
import { HOME } from '../config/nav';
import { ErrorState, LoadingState } from '../components/common/States';
import { Button } from '../components/ui';

// UX-level guard only. The backend enforces RBAC on every endpoint.
export default function ProtectedRoute({ role, children }) {
  const { user, loading, networkError, emailVerificationRequired, refresh, logout } = useAuth();
  const loc = useLocation();
  if (loading) return <div className="p-8 max-w-xl mx-auto"><LoadingState rows={3} /></div>;
  if (!user && networkError) {
    return (
      <div className="p-8 max-w-lg mx-auto">
        <ErrorState message={networkError} onRetry={refresh} />
        <div className="text-center mt-3">
          <Button variant="ghost" size="sm" onClick={logout}>Sign out cleanly</Button>
        </div>
      </div>
    );
  }
  if (!user) return <Navigate to="/login" replace state={{ from: loc.pathname + loc.search }} />;
  if (emailVerificationRequired && user.role !== 'ADMIN' && !user.email_verified) {
    return <Navigate to="/verify-email" replace />;
  }
  if (user.role !== role) return <Navigate to={HOME[user.role]} replace />;
  return children;
}
