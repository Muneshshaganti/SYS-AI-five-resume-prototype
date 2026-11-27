import { useEffect, useRef } from "react";

interface ProgressProps {
  value: number; // 0-100
  color?: "indigo" | "teal" | "emerald" | "amber" | "red" | "purple";
  size?: "xs" | "sm" | "md" | "lg";
  showLabel?: boolean;
  label?: string;
  animated?: boolean;
  className?: string;
}

const colorClass = {
  indigo:  "progress-indigo",
  teal:    "progress-teal",
  emerald: "progress-emerald",
  amber:   "progress-amber",
  red:     "progress-red",
  purple:  "bg-gradient-to-r from-purple-500 to-purple-400",
};

const heightClass = {
  xs: "h-1",
  sm: "h-1.5",
  md: "h-2",
  lg: "h-3",
};

export default function Progress({
  value,
  color = "indigo",
  size = "sm",
  showLabel = false,
  label,
  animated = true,
  className = "",
}: ProgressProps) {
  const fillRef = useRef<HTMLDivElement>(null);
  const clampedValue = Math.min(100, Math.max(0, value));

  useEffect(() => {
    if (fillRef.current && animated) {
      fillRef.current.style.width = "0%";
      requestAnimationFrame(() => {
        requestAnimationFrame(() => {
          if (fillRef.current) {
            fillRef.current.style.width = `${clampedValue}%`;
          }
        });
      });
    }
  }, [clampedValue, animated]);

  return (
    <div className={className}>
      {(showLabel || label) && (
        <div className="flex items-center justify-between mb-1.5">
          {label && <span className="text-xs text-slate-400 font-medium">{label}</span>}
          {showLabel && (
            <span className="text-xs font-bold text-slate-300">{clampedValue}%</span>
          )}
        </div>
      )}
      <div className={`progress-track ${heightClass[size]}`}>
        <div
          ref={fillRef}
          className={`progress-fill ${colorClass[color]}`}
          style={{
            width: animated ? "0%" : `${clampedValue}%`,
            transition: animated ? "width 0.9s cubic-bezier(0, 0, 0.2, 1)" : "none",
          }}
        />
      </div>
    </div>
  );
}
