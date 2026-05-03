import { useState, FormEvent } from "react";
import { useNavigate } from "react-router-dom";
import { useAuth } from "../context/AuthContext";
import { Shield, Eye, EyeOff } from "lucide-react";

export function Login() {
  const { login } = useAuth();
  const navigate = useNavigate();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [showPass, setShowPass] = useState(false);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);

  async function handleSubmit(e: FormEvent) {
    e.preventDefault();
    setError("");
    setLoading(true);
    try {
      await login(email, password);
      navigate("/");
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
          <div className="w-10 h-10 bg-fraud flex items-center justify-center">
            <Shield size={20} className="text-white" />
          </div>
          <div>
            <span className="font-display text-white text-2xl">FRAUD</span>
            <span className="font-display text-fraud text-2xl">SENSE</span>
          </div>
        </div>

        <div>
          <h2 className="font-display text-5xl text-white leading-tight mb-6">
            AI-POWERED<br />FRAUD<br />INTELLIGENCE
          </h2>
          <p className="text-text-secondary text-base leading-relaxed max-w-sm">
            Real-time detection. Sub-100ms scoring. Built for African financial markets.
          </p>

        </div>

        <p className="text-text-muted text-xs">
          © {new Date().getFullYear()} FraudSense Technologies · Zambia
        </p>
      </div>

      {/* Right - login form */}
      <div className="flex-1 flex items-center justify-center p-8">
        <div className="w-full max-w-sm">
          <div className="lg:hidden flex items-center gap-2 mb-8">
            <div className="w-8 h-8 bg-fraud flex items-center justify-center">
              <Shield size={16} className="text-white" />
            </div>
            <span className="font-display text-white text-xl">FRAUDSENSE</span>
          </div>

          <h1 className="font-display text-3xl text-white mb-1">SIGN IN</h1>
          <p className="text-text-muted text-sm mb-8">Access the intelligence platform</p>

          <form onSubmit={handleSubmit} className="space-y-4">
            <div>
              <label className="block text-xs font-semibold uppercase tracking-widest text-text-muted mb-2">
                Email Address
              </label>
              <input
                type="email"
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                placeholder="analyst@fraudsense.zm"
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
