import React, { Suspense, lazy, useEffect } from "react";
import { Navigate, Route, Routes, useLocation } from "react-router-dom";
import Spinner from "./components/ui/Spinner.tsx";
import { Layout } from './components/Layout';
import { useAuth } from './lib/auth';

// Auth
const Login = lazy(() => import("./pages/auth/Login.tsx"));

// HR Pages
const Dashboard = lazy(() => import("./pages/dashboard/Dashboard.tsx"));
const CreateJob = lazy(() => import("./pages/jobs/CreateJob.tsx"));
const ATSConfig = lazy(() => import("./pages/ats/ATSConfig.tsx"));
const CandidatesList = lazy(() => import("./pages/candidates/CandidatesList.tsx"));
const AssessmentSetup = lazy(() => import("./pages/assessment/AssessmentSetup.tsx"));
const Invitations = lazy(() => import("./pages/invitations/Invitations.tsx"));
const LiveMonitoring = lazy(() => import("./pages/monitoring/LiveMonitoring.tsx"));
const ProctoringReview = lazy(() => import("./pages/proctoring/ProctoringReview.tsx"));
const FinalReview = lazy(() => import("./pages/review/FinalReview.tsx"));
const HRInterviews = lazy(() => import("./pages/interviews/HRInterviews.tsx"));
const Decisions = lazy(() => import("./pages/decisions/Decisions.tsx"));
const Analytics = lazy(() => import("./pages/analytics/Analytics.tsx"));
const PlatformSettings = lazy(() => import("./pages/settings/PlatformSettings.tsx"));

// Candidate Pages
const CandApply = lazy(() => import("./pages/candidate/Apply.tsx"));
const CandInvitation = lazy(() => import("./pages/candidate/Invitation.tsx"));
const CandDeviceCheck = lazy(() => import("./pages/candidate/DeviceCheck.tsx"));
const CandConsent = lazy(() => import("./pages/candidate/Consent.tsx"));
const CandExam = lazy(() => import("./pages/candidate/Exam.tsx"));
const CandSubmitted = lazy(() => import("./pages/candidate/Submitted.tsx"));


// Modern SaaS Pages
const AISuite = lazy(() => import("./pages/ai/AISuite.tsx"));
const ResumeBuilder = lazy(() => import("./pages/resume/ResumeBuilder.tsx"));
const Templates = lazy(() => import("./pages/templates/Templates.tsx"));
const QuestionBank = lazy(() => import("./pages/questions/QuestionBank.tsx"));
const AuditLog = lazy(() => import("./pages/audit/AuditLog.tsx"));
const RecruiterJobs = lazy(() => import("./pages/dashboard/RecruiterJobs.tsx"));
const Settings = lazy(() => import("./pages/settings/Settings.tsx"));
const CandidateDetail = lazy(() => import("./pages/candidates/CandidateDetail.tsx"));
const ATSAnalyzer = lazy(() => import("./pages/ats/ATSAnalyzer.tsx"));

// Loading fallback
const PageLoader = () => (
  <div style={{ height: '100vh', width: '100vw', display: 'flex', flexDirection: 'column', alignItems: 'center', justifyContent: 'center', background: '#F1F1EE', gap: '14px' }}>
    <Spinner size="lg" />
    <div style={{ fontFamily: 'Fraunces, serif', fontSize: '18px', fontWeight: 600, color: '#333D79' }}>SYS <span style={{ color: '#B98A2E' }}>AI</span></div>
    <div style={{ fontSize: '13px', color: '#5B6272' }}>Loading Platform...</div>
  </div>
);

const ProtectedRoute = ({ children, requireRole }: { children: React.ReactNode, requireRole?: string }) => {
  const { isAuthenticated, user, isLoading } = useAuth();
  const location = useLocation();

  if (isLoading) return <PageLoader />;
  if (!isAuthenticated) return <Navigate to="/login" state={{ from: location }} replace />;
  if (requireRole && user?.role !== requireRole && user?.role !== 'SUPER_ADMIN') {
     // fallback if lacking role, though typically handled via better UX
     return <Navigate to="/dashboard" replace />;
  }

  return <>{children}</>;
};

function App() {
  const { checkAuth, isLoading } = useAuth();

  useEffect(() => {
    checkAuth();
  }, [checkAuth]);

  if (isLoading) {
    return <PageLoader />;
  }

  return (
    <Suspense fallback={<PageLoader />}>
      <Routes>
        <Route path="/login" element={<Login />} />

        <Route
          element={
            <ProtectedRoute>
              <Layout />
            </ProtectedRoute>
          }
        >
          <Route index element={<Navigate to="dashboard" replace />} />
          <Route path="dashboard" element={<Dashboard />} />
          <Route path="jobs/new" element={<CreateJob />} />
          <Route path="ats-config" element={<ATSConfig />} />
          <Route path="candidates" element={<CandidatesList />} />
          <Route path="assessment" element={<AssessmentSetup />} />
          <Route path="invitations" element={<Invitations />} />
          <Route path="live-monitoring" element={<LiveMonitoring />} />
          <Route path="proctoring-review" element={<ProctoringReview />} />
          <Route path="final-review" element={<FinalReview />} />
          <Route path="hr-interviews" element={<HRInterviews />} />
          <Route path="decisions" element={<Decisions />} />
          <Route path="analytics" element={<Analytics />} />
          <Route path="settings" element={<PlatformSettings />} />

          {/* Default */}
          <Route path="*" element={<Navigate to="dashboard" replace />} />
        </Route>

        {/* Public Candidate Experience (No HR Layout or Auth Required) */}
        <Route path="candidate-view" element={<CandApply />} />
        <Route path="candidate-view/invitation" element={<CandInvitation />} />
        <Route path="candidate-view/device-check" element={<CandDeviceCheck />} />
        <Route path="candidate-view/consent" element={<CandConsent />} />
        <Route path="candidate-view/exam" element={<CandExam />} />
        <Route path="candidate-view/submitted" element={<CandSubmitted />} />
      </Routes>
    </Suspense>
  );
}

export default App;
