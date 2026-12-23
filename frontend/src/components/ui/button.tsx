import { forwardRef, type ButtonHTMLAttributes } from "react"
import { Slot } from "@radix-ui/react-slot"
import { cva, type VariantProps } from "class-variance-authority"
import { cn } from "@/lib/utils"

const variants = cva(
  "inline-flex shrink-0 items-center justify-center gap-2 rounded-lg text-sm font-medium transition-colors disabled:pointer-events-none disabled:opacity-50 [&_svg]:size-4",
  {
    variants: {
      variant: {
        default: "bg-primary text-primary-foreground hover:opacity-90",
        outline: "border border-border bg-card hover:bg-muted shadow-xs",
        ghost: "hover:bg-muted text-muted-foreground hover:text-foreground",
      },
      size: { default: "h-9 px-3.5", icon: "size-10", sm: "h-8 px-3 text-xs" },
    },
    defaultVariants: { variant: "default", size: "default" },
  },
)
type ButtonProps = ButtonHTMLAttributes<HTMLButtonElement> &
  VariantProps<typeof variants> & { asChild?: boolean }
export const Button = forwardRef<HTMLButtonElement, ButtonProps>(
  ({ asChild, variant, size, type = "button", className, ...props }, ref) => {
    const Component = asChild ? Slot : "button"
    return (
      <Component
        ref={ref}
        className={cn(variants({ variant, size }), className)}
        {...(asChild ? {} : { type })}
        {...props}
      />
    )
  },
)
Button.displayName = "Button"
