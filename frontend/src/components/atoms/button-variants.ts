import { tv } from 'tailwind-variants';

/** Shared with links that look like buttons, also in server components. */
export const button = tv({
  base: 'relative inline-flex items-center justify-center whitespace-nowrap rounded-lg text-sm font-bold ring-offset-background transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-2 disabled:pointer-events-none disabled:opacity-50 select-none overflow-hidden tracking-[0.015em] active:scale-95',
  variants: {
    variant: {
      primary: 'bg-primary text-primary-foreground hover:bg-primary-hover shadow-sm',
      secondary: 'bg-secondary text-secondary-foreground hover:bg-secondary-hover',
      outline: 'border border-input bg-background hover:bg-accent hover:text-accent-foreground',
      ghost: 'hover:bg-accent hover:text-accent-foreground',
      destructive: 'bg-destructive text-destructive-foreground hover:bg-destructive/90',
      other: 'bg-other-user text-white hover:bg-other-user/90 shadow-sm',
    },
    size: {
      default: 'h-10 px-4 py-2 min-w-[84px]',
      sm: 'h-9 rounded-md px-3',
      lg: 'h-12 rounded-lg px-8 text-base',
      icon: 'h-10 w-10 min-w-0',
    },
  },
  defaultVariants: {
    variant: 'primary',
    size: 'default',
  },
});
