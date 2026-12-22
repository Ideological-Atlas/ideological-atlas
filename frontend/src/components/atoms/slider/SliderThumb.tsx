'use client';

import { clsx } from 'clsx';

export interface SliderThumbControl {
  label: string;
  value: number;
  min: number;
  max: number;
  valueText: string;
  onChange: (value: number) => void;
  onCommit?: () => void;
}

interface SliderThumbProps {
  left: number;
  active: boolean;
  type: 'bracket' | 'center';
  color: string;
  isDragging: boolean | null;
  /** Makes the thumb a keyboard control; the pointer is handled by the whole track. */
  control?: SliderThumbControl;
}

const STEPS: Record<string, number> = {
  ArrowLeft: -5,
  ArrowDown: -5,
  ArrowRight: 5,
  ArrowUp: 5,
  PageDown: -20,
  PageUp: 20,
};

function keyboardProps({ label, value, min, max, valueText, onChange, onCommit }: SliderThumbControl) {
  return {
    role: 'slider',
    tabIndex: 0,
    'aria-label': label,
    'aria-valuemin': min,
    'aria-valuemax': max,
    'aria-valuenow': value,
    'aria-valuetext': valueText,
    onKeyDown: (event: React.KeyboardEvent) => {
      const step = STEPS[event.key];
      const next =
        step !== undefined
          ? value + (event.shiftKey ? Math.sign(step) : step)
          : event.key === 'Home'
            ? min
            : event.key === 'End'
              ? max
              : undefined;
      if (next === undefined && event.key !== 'Enter' && event.key !== ' ') return;
      event.preventDefault();
      if (next !== undefined) onChange(Math.max(min, Math.min(max, next)));
    },
    // Saved on release, so holding a key down sends one answer.
    onKeyUp: (event: React.KeyboardEvent) => {
      if (event.key in STEPS || ['Home', 'End', 'Enter', ' '].includes(event.key)) onCommit?.();
    },
  };
}

export function SliderThumb({ left, active, type, color, isDragging, control }: SliderThumbProps) {
  const focus =
    control &&
    'focus-visible:ring-ring focus-visible:ring-offset-background focus-visible:ring-2 outline-none ring-offset-2';
  if (type === 'center') {
    return (
      <div
        data-thumb="center"
        {...(control && keyboardProps(control))}
        className={clsx(
          'pointer-events-none absolute top-1/2 z-30 flex h-7 w-7 -translate-x-1/2 -translate-y-1/2 items-center justify-center rounded-full border-[2px] border-white shadow-md transition-transform',
          active ? 'scale-110' : '',
          isDragging && !active && 'opacity-50',
          focus,
        )}
        style={{ left: `${left}%`, backgroundColor: color }}
      >
        <div className="h-2 w-2 rounded-full bg-white/50 blur-[0.5px]" />
      </div>
    );
  }

  return (
    <div
      {...(control && keyboardProps(control))}
      className={clsx(
        'bg-card pointer-events-none absolute top-1/2 z-30 h-5 w-5 -translate-x-1/2 -translate-y-1/2 rounded-full border-[3px] shadow-sm transition-transform',
        active ? 'scale-110' : '',
        isDragging && !active && 'opacity-50',
        focus,
      )}
      style={{ left: `${left}%`, borderColor: color }}
    />
  );
}
