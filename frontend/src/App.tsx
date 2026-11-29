import { lazy, useState } from 'react';
import { BrowserRouter, Routes, Route, Navigate } from 'react-router-dom';
import Layout from './layouts/Layout';
import { RequireAdmin, RequireAuth } from './components/RouteGuards';
import { getAppMode, setAppMode, type AppMode } from './utils/appMode';
import { useServerMode } from './hooks/useServerMode';

// Each page is its own chunk, so the public search page does not download the research tools.
const UserHomePage = lazy(() => import('./pages/UserHomePage'));
const UserSearchPage = lazy(() => import('./pages/UserSearchPage'));
const DevHomePage = lazy(() => import('./pages/DevHomePage'));
const DevSearchPage = lazy(() => import('./pages/DevSearchPage'));
const DevComparePage = lazy(() => import('./pages/DevComparePage'));
const AnnotateHomePage = lazy(() => import('./pages/annotate/AnnotateHomePage'));
const OnboardingPage = lazy(() => import('./pages/annotate/OnboardingPage'));
const AnnotateItemPage = lazy(() => import('./pages/annotate/AnnotateItemPage'));
const RoundItemsPage = lazy(() => import('./pages/annotate/RoundItemsPage').then((m) => ({ default: m.RoundItemsPage })));
const NextItemRedirect = lazy(() => import('./pages/annotate/RoundItemsPage').then((m) => ({ default: m.NextItemRedirect })));
const AdminLayout = lazy(() => import('./components/admin/AdminLayout'));
const AdminHomePage = lazy(() => import('./pages/admin/AdminHomePage'));
const AdminUsersPage = lazy(() => import('./pages/admin/AdminUsersPage'));
const AdminIngestPage = lazy(() => import('./pages/admin/AdminIngestPage'));
const AdminRoundsPage = lazy(() => import('./pages/admin/AdminRoundsPage'));
const AdminRoundPage = lazy(() => import('./pages/admin/AdminRoundPage'));
const AdminBenchmarkPage = lazy(() => import('./pages/admin/AdminBenchmarkPage'));
const KvVerificationPage = lazy(() => import('./pages/KvVerificationPage'));
const SigninPage = lazy(() => import('./pages/SigninPage'));
const SignupPage = lazy(() => import('./pages/SignupPage'));
const AnnotationGuidelinesPage = lazy(() => import('./pages/AnnotationGuidelinesPage'));
const NotFoundPage = lazy(() => import('./pages/NotFoundPage'));

const App = () => {
  const [mode, setMode] = useState<AppMode>(getAppMode);
  const serverMode = useServerMode();
  // The annotation deployment has no search, so its front door is the annotation page.
  const defaultPath = serverMode === 'annotation' ? '/dev/annotate' : mode === 'dev' ? '/dev/' : '/user/';

  const handleSetMode = (newMode: AppMode) => {
    setAppMode(newMode);
    setMode(newMode);
  };

  return (
    <BrowserRouter future={{ v7_startTransition: true, v7_relativeSplatPath: true }}>
      <Routes>
        <Route path="/" element={serverMode === undefined ? null : <Navigate to={defaultPath} replace />} />
        <Route path="/user" element={<Navigate to="/user/" replace />} />
        <Route path="/dev" element={<Navigate to="/dev/" replace />} />

        <Route path="/user/" element={<Layout mode={mode} setMode={handleSetMode} />}>
          <Route index element={<UserHomePage />} />
          <Route path="search" element={<UserSearchPage />} />
        </Route>

        <Route path="/dev/" element={<Layout mode={mode} setMode={handleSetMode} />}>
          <Route index element={<DevHomePage />} />
          <Route path="search" element={<DevSearchPage />} />
          <Route path="benchmark" element={<Navigate to="/dev/admin/benchmark" replace />} />
          <Route path="compare" element={<DevComparePage />} />
          <Route path="annotation" element={<Navigate to="/dev/annotate" replace />} />
          <Route path="annotation/signin" element={<SigninPage />} />
          <Route path="annotation/signup" element={<SignupPage />} />
          <Route path="annotation/guidelines" element={<AnnotationGuidelinesPage />} />
          <Route path="annotate" element={<RequireAuth><AnnotateHomePage /></RequireAuth>} />
          <Route path="annotate/:roundId/onboarding" element={<RequireAuth><OnboardingPage /></RequireAuth>} />
          <Route path="annotate/:roundId/next" element={<RequireAuth><NextItemRedirect /></RequireAuth>} />
          <Route path="annotate/:roundId/items" element={<RequireAuth><RoundItemsPage /></RequireAuth>} />
          <Route path="annotate/:roundId/item/:assignmentId" element={<RequireAuth><AnnotateItemPage /></RequireAuth>} />
          <Route path="admin" element={<RequireAdmin><AdminLayout /></RequireAdmin>}>
            <Route index element={<AdminHomePage />} />
            <Route path="users" element={<AdminUsersPage />} />
            <Route path="ingest" element={<AdminIngestPage />} />
            <Route path="rounds" element={<AdminRoundsPage />} />
            <Route path="rounds/:roundId" element={<AdminRoundPage />} />
            <Route path="benchmark" element={<AdminBenchmarkPage />} />
          </Route>
          <Route path="kv-pairs" element={<RequireAdmin><KvVerificationPage /></RequireAdmin>} />
        </Route>

        <Route element={<Layout mode={mode} setMode={handleSetMode} />}>
          <Route path="*" element={<NotFoundPage />} />
        </Route>
      </Routes>
    </BrowserRouter>
  );
};

export default App;
