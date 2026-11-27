import React, { useState } from "react";

interface TooltipProps {
  content: string;
  children: React.ReactNode;
  position?: "top" | "bottom" | "left" | "right";
  delay?: number;
}

export default function Tooltip({ content, children, position = "top" }: TooltipProps) {
  const [visible, setVisible] = useState(false);

  const positionClass = {
    top:    "bottom-[calc(100%+8px)] left-1/2 -translate-x-1/2",
    bottom: "top-[calc(100%+8px)] left-1/2 -translate-x-1/2",
    left:   "right-[calc(100%+8px)] top-1/2 -translate-y-1/2",
    right:  "left-[calc(100%+8px)] top-1/2 -translate-y-1/2",
  };

  const arrowClass = {
    top:    "top-full left-1/2 -translate-x-1/2 border-t-slate-700",
    bottom: "bottom-full left-1/2 -translate-x-1/2 border-b-slate-700",
    left:   "left-full top-1/2 -translate-y-1/2 border-l-slate-700",
    right:  "right-full top-1/2 -translate-y-1/2 border-r-slate-700",
  };

  return (
    <div
      className="relative inline-flex"
      onMouseEnter={() => setVisible(true)}
      onMouseLeave={() => setVisible(false)}
    >
      {children}
      {visible && content && (
        <div
          className={`absolute ${positionClass[position]} z-50 px-2.5 py-1.5 rounded-md bg-slate-800 border border-white/10 text-xs font-medium text-slate-200 whitespace-nowrap shadow-xl pointer-events-none`}
          style={{ animation: "fade-in 0.15s ease-out" }}
        >
          {content}
          <span className={`absolute border-4 border-transparent ${arrowClass[position]}`} />
        </div>
      )}
    </div>
  );
}
