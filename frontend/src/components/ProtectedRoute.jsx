import { Navigate, useLocation } from 'react-router-dom';
import { useAuth } from '../context/AuthContext';

export default function ProtectedRoute({ children }) {
  const { isAuthenticated, role } = useAuth();
  const location = useLocation();

  if (!isAuthenticated) return <Navigate to="/login" replace state={{ from: location }} />;

  // Keep candidate on portal, prevent accidental access to recruiter routes
  if (role === 'candidate' && location.pathname !== '/portal') {
    return <Navigate to="/portal" replace />;
  }

  // Keep non-candidates out of candidate portal
  if (role !== 'candidate' && location.pathname === '/portal') {
    return <Navigate to="/dashboard" replace />;
  }

  // Restrict Super Admin dashboard to super_admin role
  if (location.pathname === '/admin' && role !== 'super_admin') {
    return <Navigate to="/dashboard" replace />;
  }

  return children;
}
