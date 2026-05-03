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
  Shield,
  BookOpen,
  Database,
} from "lucide-react";
import clsx from "clsx";

const NAV_ITEMS = [
  { to: "/", icon: LayoutDashboard, label: "Dashboard", exact: true },
  { to: "/transactions", icon: ArrowLeftRight, label: "Transactions" },
  { to: "/alerts", icon: Bell, label: "Alerts" },
  { to: "/cases", icon: FolderOpen, label: "Cases" },
  { to: "/entities", icon: Network, label: "Entities" },
  { to: "/screenshots", icon: Camera, label: "Annotation" },
  { to: "/models", icon: Brain, label: "ML Models" },
  { to: "/users", icon: Users, label: "Users" },
  { to: "/research", icon: BookOpen, label: "Research" },
  { to: "/community-ops", icon: Database, label: "Community Ops" },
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
          <div className="w-8 h-8 bg-fraud flex items-center justify-center shrink-0">
            <Shield size={16} className="text-white" />
          </div>
          <div>
            <span className="font-display text-white text-lg tracking-wide">FRAUD</span>
            <span className="font-display text-fraud text-lg tracking-wide">SENSE</span>
          </div>
        </div>
        <p className="text-text-muted text-[10px] mt-1 font-medium tracking-widest uppercase">Intelligence Platform</p>
      </div>

      {/* Nav */}
      <nav className="flex-1 px-3 space-y-0.5 overflow-y-auto">
        {NAV_ITEMS.map(({ to, icon: Icon, label, exact }) => {
          const isActive = exact ? location.pathname === to : location.pathname.startsWith(to);
          if (to === "/users" && !isAdmin) return null;
          if (to === "/models" && !isAdmin) return null;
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
              {to === "/alerts" && <AlertBadge />}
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
