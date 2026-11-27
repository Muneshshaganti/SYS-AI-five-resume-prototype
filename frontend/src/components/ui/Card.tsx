import React from "react";
import { motion } from "framer-motion";

interface CardProps {
  children: React.ReactNode;
  className?: string;
  animate?: boolean;
  onClick?: () => void;
}

export default function Card({ children, className = "", animate = true, onClick }: CardProps) {
  const baseClasses = `glass rounded-xl p-6 ${onClick ? "cursor-pointer" : ""} ${className}`;

  if (animate) {
    return (
      <motion.div
        whileHover={onClick || className.includes("glass-hover") ? { y: -4, borderColor: "rgba(99, 102, 241, 0.3)" } : {}}
        onClick={onClick}
        className={baseClasses}
      >
        {children}
      </motion.div>
    );
  }

  return (
    <div onClick={onClick} className={baseClasses}>
      {children}
    </div>
  );
}
