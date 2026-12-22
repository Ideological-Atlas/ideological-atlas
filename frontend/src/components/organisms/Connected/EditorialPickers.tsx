'use client';

import { useId, useState } from 'react';
import { useTranslations } from 'next-intl';
import { inputClass } from '@/components/organisms/admin/shared';
import type { AdminOption } from '@/lib/admin/client';
import { plainText } from '@/lib/admin/search';

const MATCHES = 8;

/** Chosen records by name, with a search box to add more. */
export function RecordPicker({
  label,
  options,
  value,
  onChange,
}: {
  label: string;
  options: AdminOption[];
  value: string[];
  onChange: (value: string[]) => void;
}) {
  const t = useTranslations('Admin');
  const id = useId();
  const [search, setSearch] = useState('');
  const words = plainText(search).split(/\s+/).filter(Boolean);
  const matches = words.length
    ? options
        .filter(option => !value.includes(String(option.value)))
        .filter(option => words.every(word => plainText(option.label).includes(word)))
        .slice(0, MATCHES)
    : [];

  return (
    <div className="space-y-2 text-sm">
      <label htmlFor={id} className="block font-semibold">
        {label}
      </label>
      {!!value.length && (
        <ul className="space-y-1">
          {value.map(uuid => {
            const name = options.find(option => option.value === uuid)?.label ?? uuid;
            return (
              <li key={uuid} className="bg-secondary flex items-center justify-between gap-3 rounded-md px-3 py-1.5">
                <span className="min-w-0 break-words">{name}</span>
                <button
                  type="button"
                  className="text-destructive shrink-0 font-semibold"
                  aria-label={t('remove_named', { name })}
                  onClick={() => onChange(value.filter(item => item !== uuid))}
                >
                  {t('remove')}
                </button>
              </li>
            );
          })}
        </ul>
      )}
      <input
        id={id}
        type="search"
        autoComplete="off"
        className={inputClass}
        placeholder={t('picker_search')}
        value={search}
        onChange={event => setSearch(event.target.value)}
      />
      {!!words.length && (
        <ul className="border-border divide-border divide-y rounded-md border" aria-live="polite">
          {matches.map(option => (
            <li key={option.value}>
              <button
                type="button"
                className="hover:bg-secondary w-full px-3 py-2 text-left"
                onClick={() => {
                  onChange([...value, String(option.value)]);
                  setSearch('');
                }}
              >
                {option.label}
              </button>
            </li>
          ))}
          {!matches.length && <li className="text-muted-foreground px-3 py-2">{t('no_records')}</li>}
        </ul>
      )}
    </div>
  );
}

/** A record of the catalogue. An identifier that is not in the list is kept as it is. */
export function RecordSelect({
  label,
  options,
  value,
  onChange,
}: {
  label: string;
  options: AdminOption[];
  value: string;
  onChange: (value: string) => void;
}) {
  return (
    <label className="block space-y-1 text-sm font-semibold">
      <span>{label}</span>
      <select className={inputClass} value={value} onChange={event => onChange(event.target.value)}>
        <option value="">—</option>
        {value && !options.some(option => option.value === value) && <option value={value}>{value}</option>}
        {options.map(option => (
          <option key={option.value} value={option.value}>
            {option.label}
          </option>
        ))}
      </select>
    </label>
  );
}

/** Its content only exists while it is open: a stage can have two hundred positions. */
export function LazyDetails({ summary, children }: { summary: React.ReactNode; children: React.ReactNode }) {
  const [open, setOpen] = useState(false);
  return (
    <details
      className="border-border rounded-md border p-3"
      onToggle={event => event.target === event.currentTarget && setOpen(event.currentTarget.open)}
    >
      <summary className="cursor-pointer text-sm">{summary}</summary>
      {open && children}
    </details>
  );
}
