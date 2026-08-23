import React from 'react';
import { BrowserRouter, Routes, Route, Navigate } from 'react-router-dom';
import { AuthProvider, useAuth } from './lib/auth.tsx';
import LoginPage from './pages/LoginPage';
import OpsPage from './pages/OpsPage';

function ProtectedRoute({ children }: { children: React.ReactNode }) {
  const { isAuthenticated, isOps } = useAuth();
  if (!isAuthenticated) return <Navigate to="/login" replace />;
  if (!isOps) return <Navigate to="/login" replace />;
  return <>{children}</>;
}

function AppRoutes() {
  const { isAuthenticated } = useAuth();
  return (
    <Routes>
      <Route path="/login" element={isAuthenticated ? <Navigate to="/ops" replace /> : <LoginPage />} />
      <Route path="/ops" element={<ProtectedRoute><OpsPage /></ProtectedRoute>} />
      <Route path="*" element={<Navigate to="/ops" replace />} />
    </Routes>
  );
}

export default function App() {
  return (
    <AuthProvider>
      <BrowserRouter>
        <AppRoutes />
      </BrowserRouter>
    </AuthProvider>
  );
}
