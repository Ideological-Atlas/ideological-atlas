'use client';

import { useState } from 'react';
import { useTranslations } from 'next-intl';
import { inputClass } from '@/components/organisms/admin/shared';
import type { AdminRow } from '@/lib/admin/client';

/** The whole record as text. It only becomes the record while it is valid. */
export function EditorialJson({
  record,
  onChange,
  onBroken,
}: {
  record: AdminRow;
  onChange: (record: AdminRow) => void;
  onBroken: (broken: boolean) => void;
}) {
  const t = useTranslations('Connected');
  const [open, setOpen] = useState(false);
  // What is being typed; otherwise the text follows the other fields.
  const [text, setText] = useState<string>();
  const [broken, setBroken] = useState(false);

  const edit = (value: string) => {
    setText(value);
    let parsed: unknown;
    try {
      parsed = JSON.parse(value);
    } catch {
      parsed = undefined;
    }
    const valid = !!parsed && typeof parsed === 'object' && !Array.isArray(parsed);
    setBroken(!valid);
    onBroken(!valid);
    if (valid) onChange(parsed as AdminRow);
  };

  return (
    <details className="border-border rounded-lg border p-4" onToggle={event => setOpen(event.currentTarget.open)}>
      <summary className="cursor-pointer text-sm font-semibold">{t('editor_json')}</summary>
      {open && (
        <textarea
          aria-label={t('editor_json')}
          aria-invalid={broken}
          spellCheck={false}
          rows={22}
          className={`${inputClass} mt-3 font-mono text-xs`}
          value={text ?? JSON.stringify(record, null, 2)}
          onChange={event => edit(event.target.value)}
          // Broken text stays: it is the only copy of what was typed.
          onBlur={() => !broken && setText(undefined)}
        />
      )}
    </details>
  );
}
