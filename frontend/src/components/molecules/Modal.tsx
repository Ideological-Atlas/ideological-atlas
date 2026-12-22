'use client';

import { useRef } from 'react';
import { motion, AnimatePresence } from 'framer-motion';
import { useTranslations } from 'next-intl';
import { cn } from '@/lib/utils';
import { useDialogFocus } from '@/hooks/useDialogFocus';

interface ModalProps {
  isOpen: boolean;
  onClose: () => void;
  children: React.ReactNode;
  maxWidth?: string;
  className?: string;
  /** Accessible name. Use `labelledBy` instead when the dialog shows its own title. */
  label?: string;
  labelledBy?: string;
  /** Draws a header with this title and a close button, and names the dialog after it. */
  title?: string;
}

function Dialog({ onClose, children, maxWidth, className, label, labelledBy, title }: Omit<ModalProps, 'isOpen'>) {
  const t = useTranslations('Connected');
  const ref = useRef<HTMLDivElement>(null);
  useDialogFocus(ref, onClose);

  return (
    <div className="fixed inset-0 z-[150] flex items-center justify-center px-4">
      <motion.div
        initial={{ opacity: 0 }}
        animate={{ opacity: 1 }}
        exit={{ opacity: 0 }}
        onClick={onClose}
        className="bg-background/80 absolute inset-0 backdrop-blur-sm"
      />
      <motion.div
        ref={ref}
        role="dialog"
        aria-modal="true"
        aria-label={labelledBy ? undefined : (title ?? label)}
        aria-labelledby={labelledBy}
        tabIndex={-1}
        initial={{ opacity: 0, scale: 0.95, y: 20 }}
        animate={{ opacity: 1, scale: 1, y: 0 }}
        exit={{ opacity: 0, scale: 0.95, y: 20 }}
        className={cn(
          'bg-card border-border relative max-h-[90dvh] w-full overflow-x-hidden overflow-y-auto rounded-2xl border shadow-2xl outline-none',
          maxWidth,
          className,
        )}
      >
        {title && (
          <div className="border-border bg-card sticky top-0 z-10 flex items-center justify-between gap-4 border-b p-6">
            <h2 className="text-foreground text-xl font-bold">{title}</h2>
            <button
              type="button"
              onClick={onClose}
              aria-label={t('close')}
              className="text-muted-foreground hover:text-foreground flex rounded-full p-1 transition-colors"
            >
              <span aria-hidden="true" className="material-symbols-outlined">
                close
              </span>
            </button>
          </div>
        )}
        {children}
      </motion.div>
    </div>
  );
}

export function Modal({ isOpen, maxWidth = 'max-w-md', ...dialog }: ModalProps) {
  return <AnimatePresence>{isOpen && <Dialog maxWidth={maxWidth} {...dialog} />}</AnimatePresence>;
}
