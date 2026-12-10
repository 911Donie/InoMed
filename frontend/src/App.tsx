import React from 'react';
import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { AccessibilityProvider, useAccessibility } from './contexts/AccessibilityContext';
import { AuthProvider, roleHomePath, useAuth } from './contexts/AuthContext';
import { AuthPage } from './pages/AuthPages';
import { PatientPortal } from './dashboards/PatientDashboard';
import { DoctorPortal } from './dashboards/DoctorDashboard';
import { AdminPortal } from './dashboards/AdminDashboard';
import { HospitalPortal } from './dashboards/HospitalDashboard';
import { UserRole } from './types/api';

const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      staleTime: 30_000,
      retry: 1,
    },
  },
});

const ProtectedRoute: React.FC<{ role: UserRole; children: React.ReactNode }> = ({ role, children }) => {
  const { user, loading } = useAuth();
  const { t } = useAccessibility();
  if (loading) {
    return <div className="flex min-h-screen items-center justify-center text-sm text-slate-600">{t('ly_loading_app')}</div>;
  }
  if (!user) {
    return <Navigate to="/login" replace />;
  }
  if (user.role !== role) {
    return <Navigate to={roleHomePath(user.role)} replace />;
  }
  return <>{children}</>;
};

const RootRedirect: React.FC = () => {
  const { user, loading } = useAuth();
  const { t } = useAccessibility();
  if (loading) {
    return <div className="flex min-h-screen items-center justify-center text-sm text-slate-600">{t('ly_loading')}</div>;
  }
  if (!user) return <Navigate to="/login" replace />;
  return <Navigate to={roleHomePath(user.role)} replace />;
};

export const App: React.FC = () => (
  <QueryClientProvider client={queryClient}>
    <AccessibilityProvider>
      <AuthProvider>
        <BrowserRouter>
          <Routes>
            <Route path="/" element={<RootRedirect />} />
            <Route path="/login" element={<AuthPage />} />
            <Route
              path="/patient/*"
              element={
                <ProtectedRoute role="patient">
                  <PatientPortal />
                </ProtectedRoute>
              }
            />
            <Route
              path="/doctor/*"
              element={
                <ProtectedRoute role="doctor">
                  <DoctorPortal />
                </ProtectedRoute>
              }
            />
            <Route
              path="/admin/*"
              element={
                <ProtectedRoute role="admin">
                  <AdminPortal />
                </ProtectedRoute>
              }
            />
            <Route
              path="/hospital/*"
              element={
                <ProtectedRoute role="hospital_admin">
                  <HospitalPortal />
                </ProtectedRoute>
              }
            />
            <Route path="*" element={<Navigate to="/" replace />} />
          </Routes>
        </BrowserRouter>
      </AuthProvider>
    </AccessibilityProvider>
  </QueryClientProvider>
);

export default App;

