import * as React from "react";
import { Slot } from "@radix-ui/react-slot";
import { cva, type VariantProps } from "class-variance-authority";
import { cn } from "@/lib/utils";

// Dose controls: moulded plastic that sinks on press. transform only, never `all`.
const buttonVariants = cva(
  "inline-flex select-none items-center justify-center gap-2 whitespace-nowrap rounded-md text-sm font-medium transition-[transform,background-color,box-shadow,color] duration-150 ease-out focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-ring focus-visible:transition-none active:translate-y-[2px] disabled:pointer-events-none disabled:opacity-50 aria-[busy=true]:cursor-progress [&_svg]:pointer-events-none [&_svg]:size-4 [&_svg]:shrink-0",
  {
    variants: {
      variant: {
        default:
          "bg-primary text-primary-foreground shadow-[inset_0_1px_0_var(--glint-soft),0_0_0_1px_var(--color-accent-deep),0_2px_0_var(--color-accent-deep)] hover:bg-primary-deep active:shadow-[0_0_0_1px_var(--color-accent-deep)]",
        secondary:
          "bg-white text-ink shadow-[inset_0_1px_0_var(--glint),0_0_0_1px_var(--color-rule),0_2px_0_var(--color-rule)] hover:bg-paper-2 active:shadow-[0_0_0_1px_var(--color-rule)]",
        outline: "border border-border bg-transparent text-ink hover:bg-accent",
        destructive:
          "bg-white text-destructive shadow-[0_0_0_1px_var(--red-200),0_2px_0_var(--red-200)] hover:bg-red-50 active:shadow-[0_0_0_1px_var(--red-200)]",
        ghost: "text-ink-2 hover:bg-accent hover:text-ink",
        link: "text-primary underline-offset-4 hover:underline",
      },
      size: {
        default: "h-10 px-4",
        sm: "h-8 px-3 text-xs",
        lg: "h-12 px-6 text-base",
        icon: "size-10",
      },
    },
    defaultVariants: { variant: "default", size: "default" },
  },
);

export interface ButtonProps extends React.ButtonHTMLAttributes<HTMLButtonElement>, VariantProps<typeof buttonVariants> {
  asChild?: boolean;
}

const Button = React.forwardRef<HTMLButtonElement, ButtonProps>(({ className, variant, size, asChild = false, ...props }, ref) => {
  const Comp = asChild ? Slot : "button";
  return <Comp className={cn(buttonVariants({ variant, size, className }))} ref={ref} {...props} />;
});
Button.displayName = "Button";

export { Button, buttonVariants };
