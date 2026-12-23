import { clsx } from 'clsx';
import { useTranslations } from 'next-intl';

interface IndifferentCheckboxProps {
  checked: boolean;
  onToggle: () => void;
  disabled?: boolean;
  color?: string;
}

export function IndifferentCheckbox({ checked, onToggle, disabled, color }: IndifferentCheckboxProps) {
  const t = useTranslations('Atlas');
  return (
    <button
      type="button"
      role="checkbox"
      aria-checked={checked}
      onClick={onToggle}
      disabled={disabled}
      className="text-muted-foreground hover:text-foreground group flex min-h-8 items-center gap-2 text-sm transition-colors"
    >
      <span
        aria-hidden="true"
        className={clsx(
          'flex h-5 w-5 items-center justify-center rounded border transition-colors',
          checked
            ? 'bg-primary border-primary'
            : 'border-muted-foreground group-hover:border-foreground bg-transparent',
        )}
        style={checked && color ? { backgroundColor: color, borderColor: color } : undefined}
      >
        {checked && (
          <span className="material-symbols-outlined text-primary-foreground text-[16px] font-bold">check</span>
        )}
      </span>
      {t('indifferent_label')}
    </button>
  );
}
