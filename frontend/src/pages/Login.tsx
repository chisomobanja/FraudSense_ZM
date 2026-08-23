import { useState, useEffect, FormEvent } from "react";
import { useNavigate } from "react-router-dom";
import { useAuth } from "../context/AuthContext";
import { Eye, EyeOff } from "lucide-react";

export function Login() {
  const { login, user } = useAuth();
  const navigate = useNavigate();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [showPass, setShowPass] = useState(false);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    if (user) navigate("/app", { replace: true });
  }, [user, navigate]);

  async function handleSubmit(e: FormEvent) {
    e.preventDefault();
    setError("");
    setLoading(true);
    try {
      await login(email, password);
    } catch (err: unknown) {
      const msg = (err as { response?: { data?: { detail?: string } } })?.response?.data?.detail;
      setError(msg ?? "Login failed. Check your credentials.");
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="min-h-screen bg-black flex">
      {/* Left - brand panel */}
      <div className="hidden lg:flex w-1/2 bg-surface flex-col justify-between p-12">
        <div className="flex items-center gap-3">
          <img src="/fraudsense-logo.png" alt="FraudSense Labs" className="h-10 w-10 object-contain" />
          <div>
            <span className="font-display text-text-primary text-2xl">FRAUDSENSE</span>
            <span className="font-display text-fraud text-2xl"> LABS</span>
          </div>
        </div>

        <div>
          <h2 className="font-display text-5xl text-text-primary leading-tight mb-6">
            OPEN<br />FRAUD<br />RESEARCH
          </h2>
          <p className="text-text-secondary text-base leading-relaxed max-w-sm">
            Community intelligence, ATT&CK-style fraud techniques, and deployable detection tooling for African mobile money ecosystems.
          </p>

        </div>

        <p className="text-text-muted text-xs">
          © {new Date().getFullYear()} FraudSense Labs
        </p>
      </div>

      {/* Right - login form */}
      <div className="flex-1 flex items-center justify-center p-8">
        <div className="w-full max-w-sm">
          <div className="lg:hidden flex items-center gap-2 mb-8">
            <img src="/fraudsense-logo.png" alt="FraudSense Labs" className="h-8 w-8 object-contain" />
            <span className="font-display text-text-primary text-xl">FRAUDSENSE</span>
            <span className="font-display text-fraud text-xl"> LABS</span>
          </div>

          <h1 className="font-display text-3xl text-text-primary mb-1">SIGN IN</h1>
          <p className="text-text-muted text-sm mb-8">Access the internal research platform</p>

          <form onSubmit={handleSubmit} className="space-y-4">
            <div>
              <label className="block text-xs font-semibold uppercase tracking-widest text-text-muted mb-2">
                Email Address
              </label>
              <input
                type="email"
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                placeholder="analyst@fraudsenselabs.org"
                required
                className="w-full bg-elevated text-text-primary text-sm px-4 py-3 outline-none focus:ring-1 focus:ring-fraud placeholder:text-text-muted font-medium"
              />
            </div>

            <div>
              <label className="block text-xs font-semibold uppercase tracking-widest text-text-muted mb-2">
                Password
              </label>
              <div className="relative">
                <input
                  type={showPass ? "text" : "password"}
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  placeholder="••••••••"
                  required
                  className="w-full bg-elevated text-text-primary text-sm px-4 py-3 pr-11 outline-none focus:ring-1 focus:ring-fraud placeholder:text-text-muted font-medium"
                />
                <button
                  type="button"
                  onClick={() => setShowPass((p) => !p)}
                  className="absolute right-3 top-1/2 -translate-y-1/2 text-text-muted hover:text-text-primary"
                >
                  {showPass ? <EyeOff size={16} /> : <Eye size={16} />}
                </button>
              </div>
            </div>

            {error && (
              <div className="bg-fraud/10 text-fraud text-sm p-3 font-medium">
                {error}
              </div>
            )}

            <button
              type="submit"
              disabled={loading}
              className="w-full bg-fraud hover:bg-[#cc0f22] text-white font-display text-sm tracking-widest py-3.5 transition-colors disabled:opacity-50 mt-2"
            >
              {loading ? "AUTHENTICATING..." : "SIGN IN"}
            </button>
          </form>

        </div>
      </div>
    </div>
  );
}
