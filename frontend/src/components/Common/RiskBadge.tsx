import clsx from "clsx";
import { RiskLevel } from "../../types";

const CONFIG: Record<RiskLevel, { label: string; bg: string; text: string }> = {
  critical: { label: "CRITICAL", bg: "bg-fraud", text: "text-white" },
  high: { label: "HIGH", bg: "bg-[#FF5722]", text: "text-white" },
  medium: { label: "MEDIUM", bg: "bg-warning", text: "text-black" },
  low: { label: "LOW", bg: "bg-safe", text: "text-black" },
};

interface RiskBadgeProps {
  level: RiskLevel;
  size?: "sm" | "md";
}

export function RiskBadge({ level, size = "sm" }: RiskBadgeProps) {
  const { label, bg, text } = CONFIG[level] ?? CONFIG.low;
  return (
    <span
      className={clsx(
        "font-display tracking-wider font-semibold",
        bg,
        text,
        size === "sm" ? "text-[10px] px-1.5 py-0.5" : "text-xs px-2 py-1"
      )}
    >
      {label}
    </span>
  );
}
