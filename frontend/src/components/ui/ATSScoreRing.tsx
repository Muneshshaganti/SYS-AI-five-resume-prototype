import { useEffect, useRef } from "react";

interface ATSScoreRingProps {
  score: number; // 0-100
  size?: number;
  strokeWidth?: number;
  label?: string;
  showScore?: boolean;
  animated?: boolean;
}

function getScoreColor(score: number): { stroke: string; text: string; glow: string } {
  if (score >= 85) return { stroke: "#10b981", text: "text-emerald-400", glow: "rgba(16,185,129,0.3)" };
  if (score >= 70) return { stroke: "#14b8a6", text: "text-teal-400", glow: "rgba(20,184,166,0.3)" };
  if (score >= 50) return { stroke: "#f59e0b", text: "text-amber-400", glow: "rgba(245,158,11,0.3)" };
  return { stroke: "#ef4444", text: "text-red-400", glow: "rgba(239,68,68,0.3)" };
}

function getScoreLabel(score: number): string {
  if (score >= 85) return "Excellent";
  if (score >= 70) return "Good";
  if (score >= 50) return "Fair";
  return "Needs Work";
}

export default function ATSScoreRing({
  score,
  size = 120,
  strokeWidth = 9,
  label,
  showScore = true,
  animated = true,
}: ATSScoreRingProps) {
  const circleRef = useRef<SVGCircleElement>(null);
  const clampedScore = Math.min(100, Math.max(0, score));
  const radius = (size - strokeWidth * 2) / 2;
  const circumference = 2 * Math.PI * radius;
  const offset = circumference - (clampedScore / 100) * circumference;
  const colors = getScoreColor(clampedScore);

  useEffect(() => {
    if (!circleRef.current || !animated) return;
    circleRef.current.style.strokeDashoffset = `${circumference}`;
    const timer = setTimeout(() => {
      if (circleRef.current) {
        circleRef.current.style.transition = "stroke-dashoffset 1.3s cubic-bezier(0, 0, 0.2, 1)";
        circleRef.current.style.strokeDashoffset = `${offset}`;
      }
    }, 100);
    return () => clearTimeout(timer);
  }, [clampedScore, circumference, offset, animated]);

  const center = size / 2;

  return (
    <div className="flex flex-col items-center gap-2">
      <div
        className="relative flex items-center justify-center"
        style={{ width: size, height: size }}
      >
        {/* Glow effect */}
        <div
          className="absolute inset-0 rounded-full opacity-20 blur-xl"
          style={{ background: colors.glow }}
        />

        <svg
          width={size}
          height={size}
          className="ats-ring-svg"
          viewBox={`0 0 ${size} ${size}`}
        >
          {/* Track circle */}
          <circle
            className="ats-ring-track"
            cx={center}
            cy={center}
            r={radius}
          />
          {/* Fill circle */}
          <circle
            ref={circleRef}
            cx={center}
            cy={center}
            r={radius}
            fill="none"
            stroke={colors.stroke}
            strokeWidth={strokeWidth}
            strokeLinecap="round"
            strokeDasharray={circumference}
            strokeDashoffset={animated ? circumference : offset}
          />
        </svg>

        {/* Center text */}
        {showScore && (
          <div className="absolute inset-0 flex flex-col items-center justify-center">
            <span className={`font-extrabold leading-none ${colors.text}`} style={{ fontSize: size * 0.22 }}>
              {clampedScore}
            </span>
            <span className="text-slate-500 font-medium" style={{ fontSize: size * 0.1 }}>/ 100</span>
          </div>
        )}
      </div>

      {/* Label */}
      {(label || showScore) && (
        <div className="text-center">
          {label && <div className="text-xs text-slate-400 font-medium">{label}</div>}
          <div className={`text-xs font-bold ${colors.text}`}>{getScoreLabel(clampedScore)}</div>
        </div>
      )}
    </div>
  );
}
