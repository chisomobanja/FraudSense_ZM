interface ScoreBarProps {
  score: number;
  showLabel?: boolean;
  height?: number;
}

export function ScoreBar({ score, showLabel = true, height = 4 }: ScoreBarProps) {
  const pct = Math.round(score * 100);
  const color =
    pct >= 85 ? "#E8192C" :
    pct >= 75 ? "#FF5722" :
    pct >= 45 ? "#FFB300" :
    "#00CC6A";

  return (
    <div className="flex items-center gap-2">
      <div className="flex-1 bg-elevated overflow-hidden" style={{ height }}>
        <div
          className="h-full transition-all duration-500"
          style={{ width: `${pct}%`, backgroundColor: color }}
        />
      </div>
      {showLabel && (
        <span
          className="font-display text-sm w-10 text-right shrink-0"
          style={{ color }}
        >
          {pct}%
        </span>
      )}
    </div>
  );
}
