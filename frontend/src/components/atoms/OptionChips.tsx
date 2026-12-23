import { clsx } from 'clsx';

interface OptionChipsProps {
  options: string[];
  chosen: string[];
  onToggle: (option: string) => void;
  label: string;
  hint: string;
  disabled?: boolean;
  variant?: 'default' | 'other';
}

/** Every option at sight, for the questions that take more than one. */
export function OptionChips({ options, chosen, onToggle, label, hint, disabled, variant }: OptionChipsProps) {
  const active =
    variant === 'other'
      ? 'bg-other-user border-other-user text-white'
      : 'bg-primary border-primary text-primary-foreground';
  return (
    <div role="group" aria-label={label} className="flex flex-col gap-3">
      <p className="text-muted-foreground text-xs">{hint}</p>
      <div className="flex flex-wrap gap-2">
        {options.map(option => (
          <button
            key={option}
            type="button"
            aria-pressed={chosen.includes(option)}
            disabled={disabled}
            onClick={() => onToggle(option)}
            className={clsx(
              'min-h-9 rounded-lg border px-3 py-1.5 text-left text-sm font-bold transition-colors',
              chosen.includes(option)
                ? active
                : 'border-border bg-secondary/50 text-foreground enabled:hover:bg-secondary',
            )}
          >
            {option}
          </button>
        ))}
      </div>
    </div>
  );
}
