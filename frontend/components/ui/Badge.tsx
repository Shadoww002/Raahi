import * as React from "react";
import { cva, type VariantProps } from "class-variance-authority";

import { cn } from "@/lib/utils";

const badgeVariants = cva(
  "inline-flex max-w-full items-center gap-1 rounded-full px-2.5 py-0.5 text-xs font-medium border whitespace-normal break-words text-left leading-snug transition-colors",
  {
    variants: {
      variant: {
        default: "bg-mutedSurface text-ink border-borderSubtle",
        terracotta: "bg-terracotta/10 text-terracotta border-terracotta/25",
        indigo: "bg-indigoDeep/10 text-indigoDeep border-indigoDeep/20",
        gold: "bg-marigold/15 text-estimate border-marigold/35",
        verified: "bg-verified/10 text-verified border-verified/30",
        estimate: "bg-estimate/10 text-estimate border-estimate/30",
        danger: "bg-danger/10 text-danger border-danger/30",
      },
    },
    defaultVariants: {
      variant: "default",
    },
  }
);

export interface BadgeProps
  extends React.HTMLAttributes<HTMLSpanElement>,
    VariantProps<typeof badgeVariants> {}

export function Badge({ className, variant, ...props }: BadgeProps) {
  return <span className={cn(badgeVariants({ variant }), className)} {...props} />;
}
