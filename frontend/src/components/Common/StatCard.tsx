import { LucideIcon } from "lucide-react";
import clsx from "clsx";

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
    <div className={clsx("bg-card p-5", className)}>
      <div className="flex items-start justify-between">
        <div>
          <p className="text-text-muted text-xs font-semibold uppercase tracking-widest mb-2">{label}</p>
          <p
            className="font-display text-4xl text-text-primary"
            style={accent ? { color: accent } : undefined}
          >
            {value}
          </p>
          {sub && <p className="text-text-muted text-xs mt-1">{sub}</p>}
        </div>
        {Icon && (
          <div
            className="w-10 h-10 flex items-center justify-center"
            style={{ backgroundColor: accent ? `${accent}18` : "#1A1A1A" }}
          >
            <Icon size={18} style={{ color: accent ?? "#888" }} />
          </div>
        )}
      </div>
    </div>
  );
}
