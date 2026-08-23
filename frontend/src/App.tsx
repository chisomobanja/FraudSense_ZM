import { BrowserRouter, Routes, Route, Navigate } from "react-router-dom";
import { AuthProvider, useAuth } from "./context/AuthContext";
import { Layout } from "./components/Layout/Layout";
import { Login } from "./pages/Login";
import { Dashboard } from "./pages/Dashboard";
import { Transactions } from "./pages/Transactions";
import { Alerts } from "./pages/Alerts";
import { Cases } from "./pages/Cases";
import { Models } from "./pages/Models";
import { Entities } from "./pages/Entities";
import { Users } from "./pages/Users";
import { Research } from "./pages/Research";
import { Screenshots } from "./pages/Screenshots";
import { Community } from "./pages/Community";
import { CommunityLookup } from "./pages/CommunityLookup";
import { CommunityReport } from "./pages/CommunityReport";
import { CommunityApi } from "./pages/CommunityApi";
import { CommunityOps } from "./pages/CommunityOps";
import { Training } from "./pages/Training";
import { Intelligence } from "./pages/Intelligence";
import { Campaigns } from "./pages/Campaigns";
import { Leads } from "./pages/Leads";
import { Flora } from "./pages/Flora";

function RequireAuth({ children }: { children: React.ReactNode }) {
  const { user, isLoading } = useAuth();
  if (isLoading) return null;
  if (!user) return <Navigate to="/" replace />;
  return <>{children}</>;
}

function AppRoutes() {
  const { user } = useAuth();
  const isAdmin = user?.role === "super_admin" || user?.role === "admin";

  return (
    <Routes>
      <Route path="/login" element={<Login />} />
      <Route path="/" element={<Community />} />
      <Route path="/community" element={<Community />} />
      <Route path="/community/lookup" element={<CommunityLookup />} />
      <Route path="/community/report" element={<CommunityReport />} />
      <Route path="/community/api" element={<CommunityApi />} />
      <Route path="/research" element={<Research />} />
      <Route
        path="/app"
        element={
          <RequireAuth>
            <Layout />
          </RequireAuth>
        }
      >
        <Route index element={<Dashboard />} />
        <Route path="transactions" element={<Transactions />} />
        <Route path="alerts" element={<Alerts />} />
        <Route path="cases" element={<Cases />} />
        <Route path="entities" element={<Entities />} />
        <Route path="screenshots" element={<Screenshots />} />
        <Route path="community-ops" element={<CommunityOps />} />
        <Route path="training" element={<Training />} />
        {isAdmin && <Route path="models" element={<Models />} />}
        {isAdmin && <Route path="users" element={<Users />} />}
        <Route path="intelligence" element={<Intelligence />} />
        <Route path="campaigns" element={<Campaigns />} />
        <Route path="leads" element={<Leads />} />
        <Route path="flora" element={<Flora />} />
        <Route path="research" element={<Research />} />
        <Route path="*" element={<Navigate to="/app" replace />} />
      </Route>
      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  );
}

export default function App() {
  return (
    <BrowserRouter>
      <AuthProvider>
        <AppRoutes />
      </AuthProvider>
    </BrowserRouter>
  );
}
