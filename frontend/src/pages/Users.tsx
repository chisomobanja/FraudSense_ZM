import { useEffect, useState } from "react";
import { usersApi } from "../services/api";
import { User, UserRole } from "../types";
import { Header } from "../components/Layout/Header";
import { PageLoader } from "../components/Common/Spinner";
import { formatDistanceToNow } from "date-fns";
import { UserCheck, UserX, Plus, X, Users as UsersIcon } from "lucide-react";
import clsx from "clsx";

const ROLE_COLORS: Record<UserRole, string> = {
  super_admin: "text-fraud",
  admin: "text-warning",
  analyst: "text-info",
  viewer: "text-text-muted",
  client: "text-safe",
};

const ROLE_OPTIONS: { value: UserRole; label: string }[] = [
  { value: "admin", label: "Admin" },
  { value: "analyst", label: "Analyst" },
  { value: "viewer", label: "Viewer" },
  { value: "client", label: "Client" },
];

interface CreateForm {
  email: string;
  full_name: string;
  password: string;
  role: UserRole;
}

const EMPTY_FORM: CreateForm = { email: "", full_name: "", password: "", role: "analyst" };

export function Users() {
  const [users, setUsers] = useState<User[]>([]);
  const [loading, setLoading] = useState(true);
  const [showCreate, setShowCreate] = useState(false);
  const [form, setForm] = useState<CreateForm>(EMPTY_FORM);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    usersApi.list().then((res) => { setUsers(res.data); setLoading(false); });
  }, []);

  async function toggleActive(user: User) {
    await usersApi.update(user.id, { is_active: !user.is_active });
    setUsers((prev) => prev.map((u) => u.id === user.id ? { ...u, is_active: !u.is_active } : u));
  }

  async function handleCreate(e: React.FormEvent) {
    e.preventDefault();
    if (!form.email || !form.full_name || !form.password) return;
    setSubmitting(true);
    setError(null);
    try {
      const res = await usersApi.create(form);
      setUsers((prev) => [res.data, ...prev]);
      setShowCreate(false);
      setForm(EMPTY_FORM);
    } catch (err: unknown) {
      const msg = (err as { response?: { data?: { detail?: string } } })?.response?.data?.detail;
      setError(msg || "Failed to create user.");
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <div className="fade-in">
      <Header
        title="User Management"
        subtitle="Platform users and access control"
        action={
          <button
            onClick={() => { setShowCreate(true); setError(null); setForm(EMPTY_FORM); }}
            className="flex items-center gap-2 px-4 py-2 bg-fraud text-white text-xs font-semibold uppercase tracking-wider hover:bg-[#c0001f] transition-colors"
          >
            <Plus size={13} /> Add User
          </button>
        }
      />

      {/* Create User Modal */}
      {showCreate && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-[#1A1A1A]/60">
          <div className="w-full max-w-md p-6 relative border border-border bg-white">
            <button
              onClick={() => setShowCreate(false)}
              className="absolute top-4 right-4 text-text-muted hover:text-text-primary"
            >
              <X size={16} />
            </button>
            <h2 className="text-sm font-bold uppercase tracking-widest text-text-primary mb-5">Create User</h2>

            <form onSubmit={handleCreate} className="space-y-4">
              <div>
                <label className="block text-[10px] font-semibold uppercase tracking-widest text-text-muted mb-1.5">
                  Full Name
                </label>
                <input
                  value={form.full_name}
                  onChange={(e) => setForm((f) => ({ ...f, full_name: e.target.value }))}
                  placeholder="e.g. Chipo Mwansa"
                  required
                  className="w-full bg-white text-text-primary text-sm px-3 py-2.5 border border-border focus:border-[#1A1A1A] outline-none placeholder:text-text-muted"
                />
              </div>

              <div>
                <label className="block text-[10px] font-semibold uppercase tracking-widest text-text-muted mb-1.5">
                  Email Address
                </label>
                <input
                  type="email"
                  value={form.email}
                  onChange={(e) => setForm((f) => ({ ...f, email: e.target.value }))}
                  placeholder="analyst@yourorg.zm"
                  required
                  className="w-full bg-white text-text-primary text-sm px-3 py-2.5 border border-border focus:border-[#1A1A1A] outline-none placeholder:text-text-muted"
                />
              </div>

              <div>
                <label className="block text-[10px] font-semibold uppercase tracking-widest text-text-muted mb-1.5">
                  Temporary Password
                </label>
                <input
                  type="password"
                  value={form.password}
                  onChange={(e) => setForm((f) => ({ ...f, password: e.target.value }))}
                  placeholder="Min 8 characters"
                  required
                  minLength={8}
                  className="w-full bg-white text-text-primary text-sm px-3 py-2.5 border border-border focus:border-[#1A1A1A] outline-none placeholder:text-text-muted"
                />
              </div>

              <div>
                <label className="block text-[10px] font-semibold uppercase tracking-widest text-text-muted mb-1.5">
                  Role
                </label>
                <select
                  value={form.role}
                  onChange={(e) => setForm((f) => ({ ...f, role: e.target.value as UserRole }))}
                  className="w-full bg-white text-text-primary text-sm px-3 py-2.5 border border-border focus:border-[#1A1A1A] outline-none"
                >
                  {ROLE_OPTIONS.map((r) => (
                    <option key={r.value} value={r.value}>{r.label}</option>
                  ))}
                </select>
                <p className="text-[10px] text-text-muted mt-1">
                  Analyst - can investigate & resolve. Viewer - read-only. Admin - full access.
                </p>
              </div>

              {error && (
                <p className="text-xs text-fraud font-medium">{error}</p>
              )}

              <div className="flex gap-3 pt-1">
                <button
                  type="submit"
                  disabled={submitting}
                  className="flex-1 py-2.5 bg-fraud text-white text-xs font-semibold uppercase tracking-wider hover:bg-[#c0001f] disabled:opacity-50 transition-colors"
                >
                  {submitting ? "Creating..." : "Create User"}
                </button>
                <button
                  type="button"
                  onClick={() => setShowCreate(false)}
                  className="px-4 py-2.5 text-text-muted text-xs font-semibold uppercase tracking-wider hover:text-text-primary transition-colors border border-border"
                >
                  Cancel
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {loading ? (
        <PageLoader />
      ) : users.length === 0 ? (
        <div className="flex flex-col items-center justify-center py-24 text-center">
          <UsersIcon size={40} className="text-text-muted mb-4" />
          <p className="text-text-primary font-semibold mb-1">No users yet</p>
          <p className="text-text-muted text-sm mb-5">Create your first team member to get started.</p>
          <button
            onClick={() => setShowCreate(true)}
            className="flex items-center gap-2 px-4 py-2 bg-fraud text-white text-xs font-semibold uppercase tracking-wider hover:bg-[#c0001f] transition-colors"
          >
            <Plus size={13} /> Add User
          </button>
        </div>
      ) : (
        <div className="overflow-hidden border border-border">
          <table className="w-full">
            <thead>
              <tr className="border-b border-border">
                {["User", "Role", "Tenant", "Last Login", "Status", "Actions"].map((h) => (
                  <th key={h} className="text-left px-5 py-3 text-[10px] font-semibold uppercase tracking-widest text-text-muted">
                    {h}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {users.map((user) => (
                <tr key={user.id} className="border-b border-border hover:bg-[#F9FAFB] transition-colors">
                  <td className="px-5 py-3">
                    <p className="text-sm font-semibold text-text-primary">{user.full_name}</p>
                    <p className="text-xs text-text-muted">{user.email}</p>
                  </td>
                  <td className="px-5 py-3">
                    <span className={clsx("text-xs font-bold uppercase tracking-wider", ROLE_COLORS[user.role])}>
                      {user.role.replace(/_/g, " ")}
                    </span>
                  </td>
                  <td className="px-5 py-3 text-xs text-text-muted">{user.tenant_id ?? "-"}</td>
                  <td className="px-5 py-3 text-xs text-text-muted">
                    {user.last_login
                      ? formatDistanceToNow(new Date(user.last_login), { addSuffix: true })
                      : "Never"}
                  </td>
                  <td className="px-5 py-3">
                    <span className={clsx("text-xs font-semibold uppercase", user.is_active ? "text-safe" : "text-text-muted")}>
                      {user.is_active ? "Active" : "Disabled"}
                    </span>
                  </td>
                  <td className="px-5 py-3">
                    <button
                      onClick={() => toggleActive(user)}
                      className="flex items-center gap-1.5 text-xs text-text-muted hover:text-text-primary transition-colors font-medium"
                    >
                      {user.is_active ? <UserX size={13} /> : <UserCheck size={13} />}
                      {user.is_active ? "Disable" : "Enable"}
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}
