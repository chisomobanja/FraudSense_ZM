import { NavLink, useLocation } from "react-router-dom";
import { useAuth } from "../../context/AuthContext";
import {
  LayoutDashboard,
  ArrowLeftRight,
  Bell,
  FolderOpen,
  Brain,
  Network,
  Camera,
  Users,
  LogOut,
  BookOpen,
  Database,
  BarChart3,
  Search,
  Shield,
  Fingerprint,
  Sprout,
} from "lucide-react";
import clsx from "clsx";

const NAV_ITEMS = [
  { to: "/app", icon: LayoutDashboard, label: "Dashboard", exact: true },
  { to: "/app/transactions", icon: ArrowLeftRight, label: "Transactions" },
  { to: "/app/alerts", icon: Bell, label: "Alerts" },
  { to: "/app/cases", icon: FolderOpen, label: "Cases" },
  { to: "/app/entities", icon: Network, label: "Entities" },
  { to: "/app/screenshots", icon: Camera, label: "Annotation" },
  { to: "/app/training", icon: BarChart3, label: "Training" },
  { to: "/app/models", icon: Brain, label: "ML Models" },
  { to: "/app/users", icon: Users, label: "Users" },
  { to: "/app/intelligence", icon: Search, label: "Intelligence" },
  { to: "/app/leads", icon: Fingerprint, label: "Lead Intel" },
  { to: "/app/flora", icon: Sprout, label: "Flora" },
  { to: "/app/research", icon: BookOpen, label: "Research" },
  { to: "/app/community-ops", icon: Database, label: "Community Ops" },
  { to: "/app/campaigns", icon: Shield, label: "Campaigns" },
];

export function Sidebar() {
  const { user, logout } = useAuth();
  const location = useLocation();

  const isAdmin = user?.role === "super_admin" || user?.role === "admin";

  return (
    <aside className="w-56 bg-surface flex flex-col h-screen shrink-0">
      {/* Logo */}
      <div className="px-5 py-6">
        <div className="flex items-center gap-2.5">
          <img src="/fraudsense-logo.png" alt="FraudSense Labs" className="h-8 w-8 object-contain" />
          <div>
            <span className="font-display text-text-primary text-lg tracking-wide">FRAUDSENSE</span>
            <span className="font-display text-fraud text-lg tracking-wide"> LABS</span>
          </div>
        </div>
      </div>

      {/* Nav */}
      <nav className="flex-1 px-3 space-y-0.5 overflow-y-auto">
        {NAV_ITEMS.map(({ to, icon: Icon, label, exact }) => {
          const isActive = exact ? location.pathname === to : location.pathname.startsWith(to);
          if (to === "/app/users" && !isAdmin) return null;
          if (to === "/app/models" && !isAdmin) return null;
          // research is visible to all roles

          return (
            <NavLink
              key={to}
              to={to}
              className={clsx(
                "flex items-center gap-3 px-3 py-2.5 text-sm font-medium transition-colors",
                isActive
                  ? "bg-elevated text-text-primary"
                  : "text-text-secondary hover:text-text-primary hover:bg-elevated"
              )}
            >
              <Icon
                size={16}
                className={isActive ? "text-fraud" : "text-text-muted"}
              />
              {label}
              {to === "/app/alerts" && <AlertBadge />}
            </NavLink>
          );
        })}
      </nav>

      {/* User */}
      <div className="px-3 pb-4 pt-2 mt-auto">
        <div className="px-3 py-3 bg-elevated">
          <p className="text-sm font-semibold text-text-primary truncate">{user?.full_name}</p>
          <p className="text-[11px] text-text-muted mt-0.5 truncate">{user?.email}</p>
          <p className="text-[10px] text-text-muted mt-1 uppercase tracking-wider font-semibold">
            {user?.role?.replace(/_/g, " ")}
          </p>
        </div>
        <button
          onClick={logout}
          className="flex items-center gap-2 w-full mt-2 px-3 py-2 text-text-muted hover:text-fraud text-sm font-medium transition-colors"
        >
          <LogOut size={14} />
          Sign Out
        </button>
      </div>
    </aside>
  );
}

function AlertBadge() {
  return (
    <span className="ml-auto bg-fraud text-white text-[10px] font-bold px-1.5 py-0.5 min-w-[18px] text-center">
      !
    </span>
  );
}
