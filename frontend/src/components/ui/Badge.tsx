import React from "react";

export type BadgeVariant = "indigo" | "purple" | "teal" | "pink" | "emerald" | "amber" | "red" | "slate" | "success" | "warning" | "outline";
type BadgeSize = "sm" | "md" | "lg";

interface BadgeProps {
  variant?: BadgeVariant;
  size?: BadgeSize;
  children: React.ReactNode;
  icon?: React.ReactNode;
  className?: string;
  dot?: boolean;
}

const variantClass: Record<BadgeVariant, string> = {
  indigo:  "badge-indigo",
  purple:  "badge-purple",
  teal:    "badge-teal",
  pink:    "badge-pink",
  emerald: "badge-emerald",
  amber:   "badge-amber",
  red:     "badge-red",
  slate:   "badge-slate",
  success: "badge-emerald",
  warning: "badge-amber",
  outline: "badge-slate",
};

const sizeClass: Record<BadgeSize, string> = {
  sm: "text-[10px] py-0.5 px-2",
  md: "",
  lg: "text-xs py-1 px-3",
};

const dotColor: Record<BadgeVariant, string> = {
  indigo:  "bg-indigo-400",
  purple:  "bg-purple-400",
  teal:    "bg-teal-400",
  pink:    "bg-pink-400",
  emerald: "bg-emerald-400",
  amber:   "bg-amber-400",
  red:     "bg-red-400",
  slate:   "bg-slate-400",
  success: "bg-emerald-400",
  warning: "bg-amber-400",
  outline: "bg-slate-400",
};

export default function Badge({
  variant = "indigo",
  size = "md",
  children,
  icon,
  className = "",
  dot = false,
}: BadgeProps) {
  return (
    <span className={`badge ${variantClass[variant]} ${sizeClass[size]} ${className}`}>
      {dot && (
        <span className={`w-1.5 h-1.5 rounded-full ${dotColor[variant]} flex-shrink-0`} />
      )}
      {icon && <span className="flex-shrink-0">{icon}</span>}
      {children}
    </span>
  );
}
