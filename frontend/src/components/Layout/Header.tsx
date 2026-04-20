import { useState, useEffect, ReactNode } from "react";
import { wsService } from "../../services/websocket";
import { Wifi, WifiOff } from "lucide-react";

interface HeaderProps {
  title: string;
  subtitle?: string;
  action?: ReactNode;
}

export function Header({ title, subtitle, action }: HeaderProps) {
  const [wsConnected, setWsConnected] = useState(false);
  const [currentTime, setCurrentTime] = useState(new Date());

  useEffect(() => {
    const interval = setInterval(() => {
      setCurrentTime(new Date());
      setWsConnected(wsService.isConnected);
    }, 1000);
    return () => clearInterval(interval);
  }, []);

  return (
    <div className="flex items-start justify-between mb-8">
      <div>
        <h1 className="font-display text-3xl text-text-primary tracking-wide">{title.toUpperCase()}</h1>
        {subtitle && <p className="text-text-secondary text-sm mt-1">{subtitle}</p>}
      </div>

      <div className="flex items-center gap-4 shrink-0">
        {action && <div>{action}</div>}
        <div className="text-right">
          <p className="font-display text-text-primary text-lg">
            {currentTime.toLocaleTimeString("en-ZM", { hour: "2-digit", minute: "2-digit", second: "2-digit" })}
          </p>
          <p className="text-text-muted text-xs">
            {currentTime.toLocaleDateString("en-ZM", { weekday: "short", day: "numeric", month: "short", year: "numeric" })}
          </p>
        </div>

        <div className={`flex items-center gap-1.5 text-xs font-medium ${wsConnected ? "text-safe" : "text-text-muted"}`}>
          {wsConnected ? <Wifi size={13} /> : <WifiOff size={13} />}
          <span>{wsConnected ? "LIVE" : "OFFLINE"}</span>
          {wsConnected && <span className="w-1.5 h-1.5 rounded-full bg-safe pulse-dot" />}
        </div>
      </div>
    </div>
  );
}
