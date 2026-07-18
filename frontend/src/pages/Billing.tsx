import { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { Header } from "../components/Layout/Header";
import { PageLoader } from "../components/Common/Spinner";
import { billingApi } from "../services/api";
import { useAuth } from "../context/AuthContext";
import { SubscriptionPlan, TenantSubscription, CheckoutSession } from "../types";
import {
  CreditCard, Zap, Shield,
  RefreshCw, ExternalLink, AlertTriangle,
} from "lucide-react";
import clsx from "clsx";

const TIER_ICONS: Record<string, React.ElementType> = {
  free: Shield,
  starter: Zap,
  business: Shield,
  enterprise: Zap,
};

const TIER_COLORS: Record<string, string> = {
  free: "text-text-muted",
  starter: "text-blue-500",
  business: "text-fraud",
  enterprise: "text-purple-500",
};

export function Billing() {
  const { user } = useAuth();
  const navigate = useNavigate();
  const [plans, setPlans] = useState<SubscriptionPlan[]>([]);
  const [subscription, setSubscription] = useState<TenantSubscription | null>(null);
  const [loading, setLoading] = useState(true);
  const [checkoutLoading, setCheckoutLoading] = useState<string | null>(null);
  const [portalLoading, setPortalLoading] = useState(false);
  const [msg, setMsg] = useState("");

  async function fetchData() {
    setLoading(true);
    try {
      const [pRes, sRes] = await Promise.all([
        billingApi.plans(),
        billingApi.subscription(),
      ]);
      setPlans(pRes.data);
      setSubscription(sRes.data);
    } catch {
      // not logged in or no tenant
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => { fetchData(); }, []);

  async function handleCheckout(tier: string) {
    setCheckoutLoading(tier);
    setMsg("");
    try {
      const res = await billingApi.checkout(tier);
      const data: CheckoutSession = res.data;
      setMsg(`Checkout session created. Redirect to ${data.checkout_url} (Stripe pending — placeholder)`);
      await fetchData();
    } catch {
      setMsg("Failed to create checkout session");
    } finally {
      setCheckoutLoading(null);
    }
  }

  async function handlePortal() {
    setPortalLoading(true);
    try {
      const res = await billingApi.portal();
      setMsg(res.data.message);
    } catch {
      setMsg("Failed to open billing portal");
    } finally {
      setPortalLoading(false);
    }
  }

  const currentTier = subscription?.plan_tier || "free";

  if (loading) return <PageLoader />;

  return (
    <div className="fade-in pb-16">
      <Header title="Billing & Plans" subtitle="Subscription management and pricing" />

      {/* Current subscription status */}
      {subscription && (
        <div className="px-6 pb-8 border-b border-border">
          <div className="flex items-center justify-between pb-4">
            <div>
              <p className="text-xs font-bold uppercase tracking-widest text-text-muted mb-1">Current Plan</p>
              <p className="font-display text-xl text-text-primary capitalize">{subscription.plan_tier}</p>
            </div>
            <div className="text-right">
              <p className="text-xs font-bold uppercase tracking-widest text-text-muted mb-1">Status</p>
              <span className={clsx(
                "text-xs font-semibold border px-2 py-0.5",
                subscription.status === "active" ? "text-safe border-safe/30" : "text-warning border-warning/30"
              )}>
                {subscription.status.replace("_", " ")}
              </span>
            </div>
          </div>

          <div className="flex gap-8 pb-4 text-xs">
            <div>
              <p className="text-text-muted uppercase tracking-wider font-semibold mb-1">Scoring Used</p>
              <p className="text-text-primary font-mono">{subscription.scoring_used_this_month.toLocaleString()} / mo</p>
            </div>
            <div>
              <p className="text-text-muted uppercase tracking-wider font-semibold mb-1">Lookups Today</p>
              <p className="text-text-primary font-mono">{subscription.lookups_used_today.toLocaleString()}</p>
            </div>
            <div>
              <p className="text-text-muted uppercase tracking-wider font-semibold mb-1">Billing Email</p>
              <p className="text-text-primary">{subscription.billing_email || user?.email || "—"}</p>
            </div>
          </div>

          <div className="flex gap-3">
            <button onClick={handlePortal} disabled={portalLoading}
              className="px-4 py-2 bg-fraud text-white text-xs font-semibold uppercase tracking-wider disabled:opacity-50 flex items-center gap-2"
            >
              {portalLoading ? <RefreshCw size={12} className="animate-spin" /> : <CreditCard size={12} />}
              Billing Portal
            </button>
            {subscription.cancel_at_period_end && (
              <button onClick={() => navigate("/community/api")}
                className="px-4 py-2 text-xs font-semibold uppercase tracking-wider border border-fraud/30 text-fraud"
              >
                Reactivate
              </button>
            )}
          </div>

          {msg && (
            <div className="flex items-start gap-2 mt-4">
              <AlertTriangle size={12} className="text-warning shrink-0 mt-0.5" />
              <p className="text-xs text-text-secondary">{msg}</p>
            </div>
          )}
        </div>
      )}

      {/* Available Plans */}
      <div className="px-6 pt-8">
        <h3 className="text-xs font-bold uppercase tracking-widest text-text-muted mb-5">Available Plans</h3>
        <div className="flex border border-border">
          {plans.map((plan, idx) => {
            const Icon = TIER_ICONS[plan.tier] || Shield;
            const isCurrent = plan.tier === currentTier;
            const isEnterprise = plan.tier === "enterprise";
            const features = plan.features as Record<string, boolean> | null;

            return (
              <div key={plan.tier} className={clsx(
                "flex-1 flex flex-col",
                idx < plans.length - 1 && "border-r border-border"
              )}>
                <div className="border-b border-border p-5">
                  <div className="flex items-center gap-2 mb-3">
                    <Icon size={16} className={TIER_COLORS[plan.tier] || "text-text-muted"} />
                    <p className="font-display text-lg text-text-primary">{plan.name}</p>
                    {isCurrent && (
                      <span className="ml-auto text-xs font-semibold border border-border px-2 py-0.5">Active</span>
                    )}
                  </div>
                  <div>
                    {plan.price_zmw > 0 ? (
                      <>
                        <span className="font-display text-2xl text-text-primary">K {plan.price_zmw.toLocaleString()}</span>
                        <span className="text-text-muted text-xs ml-1">/mo</span>
                      </>
                    ) : (
                      <span className="font-display text-2xl text-text-primary">
                        {plan.tier === "enterprise" ? "Custom" : "Free"}
                      </span>
                    )}
                  </div>
                  {plan.tier === "business" && (
                    <p className="text-fraud text-[9px] font-bold uppercase tracking-widest mt-2">Most Popular</p>
                  )}
                </div>
                <div className="p-5 flex flex-col flex-1">
                  <p className="text-xs text-text-muted mb-3">{plan.daily_lookups.toLocaleString()} lookups/day &middot; {plan.monthly_scoring.toLocaleString()} scores/mo</p>
                  <p className="text-xs text-text-secondary mb-4 leading-relaxed">{plan.description}</p>
                  {features && (
                    <ul className="space-y-1.5 mb-5 flex-1">
                      {Object.entries(features).map(([key, enabled]) => (
                        <li key={key} className="flex items-start gap-2 text-xs">
                          <span className={enabled ? "text-safe" : "text-text-muted"}>
                            {enabled ? "✓" : "✗"}
                          </span>
                          <span className={enabled ? "text-text-primary" : "text-text-muted"}>
                            {key.replace(/_/g, " ").replace(/\b\w/g, (c) => c.toUpperCase())}
                          </span>
                        </li>
                      ))}
                    </ul>
                  )}
                  {isCurrent ? (
                    <button disabled
                      className="w-full px-4 py-2 text-xs font-semibold uppercase tracking-wider bg-elevated text-text-muted cursor-not-allowed"
                    >
                      Current Plan
                    </button>
                  ) : isEnterprise ? (
                    <a href="mailto:sales@fraudsense.zm"
                      className="w-full px-4 py-2 text-xs font-semibold uppercase tracking-wider border border-border text-text-secondary hover:text-text-primary transition-colors text-center block"
                    >
                      Contact Sales
                    </a>
                  ) : (
                    <button onClick={() => handleCheckout(plan.tier)} disabled={checkoutLoading === plan.tier}
                      className={clsx(
                        "w-full px-4 py-2 text-xs font-semibold uppercase tracking-wider transition-all flex items-center justify-center gap-2",
                        plan.tier === "business"
                          ? "bg-fraud text-white"
                          : "border border-border text-text-secondary hover:text-text-primary"
                      )}
                    >
                      {checkoutLoading === plan.tier ? <RefreshCw size={12} className="animate-spin" /> : <ExternalLink size={12} />}
                      {checkoutLoading === plan.tier ? "Processing..." : "Upgrade"}
                    </button>
                  )}
                </div>
              </div>
            );
          })}
        </div>
      </div>
    </div>
  );
}
