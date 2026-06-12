import { LucideIcon } from "lucide-react";

interface StatCardProps {
  label: string;
  value: string | number;
  icon?: LucideIcon;
  accent?: string;
  sub?: string;
  className?: string;
}

export function StatCard({ label, value, icon: Icon, accent, sub, className }: StatCardProps) {
  return (
    <div className={className}>
      <p className="text-text-muted text-xs font-semibold uppercase tracking-widest mb-2">{label}</p>
      <div className="flex items-baseline gap-2">
        <p
          className="font-display text-4xl text-text-primary"
          style={accent ? { color: accent } : undefined}
        >
          {value}
        </p>
        {Icon && (
          <Icon size={16} style={{ color: accent ?? "#4B5563" }} />
        )}
      </div>
      {sub && <p className="text-text-muted text-xs mt-1">{sub}</p>}
    </div>
  );
}
