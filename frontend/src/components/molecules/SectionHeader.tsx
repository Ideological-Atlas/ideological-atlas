'use client';

import { motion } from 'framer-motion';
import { clsx } from 'clsx';

interface SectionHeaderProps {
  title: string;
  subtitle: string;
  align?: 'center' | 'left';
  className?: string;
  titleClassName?: string;
  /** `h1` only for the title of the page. */
  as?: 'h1' | 'h2';
}

export function SectionHeader({
  title,
  subtitle,
  align = 'center',
  className,
  titleClassName,
  as: Title = 'h2',
}: SectionHeaderProps) {
  return (
    <motion.div
      initial={false}
      whileInView={{ opacity: 1, y: 0 }}
      viewport={{ once: true }}
      transition={{ duration: 0.5 }}
      className={clsx(
        'flex flex-col gap-4',
        align === 'center' ? 'items-center text-center' : 'items-start text-left',
        className,
      )}
    >
      <Title
        className={clsx(
          'text-foreground text-3xl leading-tight font-black tracking-tight md:text-4xl lg:text-5xl',
          titleClassName,
        )}
      >
        {title}
      </Title>
      <p className="text-muted-foreground max-w-[600px] text-lg leading-relaxed font-normal">{subtitle}</p>
    </motion.div>
  );
}
