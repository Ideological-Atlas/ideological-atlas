'use client';

import { useTranslations } from 'next-intl';
import type { AdminField } from '@/lib/admin/config';
import type { AdminOption } from '@/lib/admin/client';
import { inputClass, useAdminLabels } from './shared';

/** Checkboxes: a list box loses the whole selection with one careless click. */
function CheckList({
  id,
  options,
  value,
  onChange,
}: {
  id: string;
  options: AdminOption[];
  value: unknown[];
  onChange: (value: unknown[]) => void;
}) {
  const chosen = new Set(value.map(String));
  return (
    <ul id={id} className="border-border max-h-40 overflow-y-auto rounded-md border p-2">
      {options.map(option => (
        <li key={option.value}>
          <label className="flex items-center gap-2 py-1 text-sm">
            <input
              type="checkbox"
              className="accent-primary"
              checked={chosen.has(String(option.value))}
              onChange={event =>
                onChange(
                  event.target.checked
                    ? [...value, option.value]
                    : value.filter(item => String(item) !== String(option.value)),
                )
              }
            />
            {option.label}
          </label>
        </li>
      ))}
    </ul>
  );
}

export function ResourceField({
  field,
  value,
  linked,
  error,
  onChange,
}: {
  field: AdminField;
  /** Undefined when the API did not send the stored value. */
  value: unknown;
  /** Records to choose from, or undefined while they load. */
  linked?: AdminOption[];
  error?: string;
  onChange: (value: unknown) => void;
}) {
  const t = useTranslations('Admin');
  const labels = useAdminLabels();
  const id = `admin-${field.name}`;
  const label = labels.field(field.name);
  const options = field.options?.map(option => ({ value: option, label: labels.option(option) })) ?? linked;
  const common = {
    id,
    className: inputClass,
    'aria-invalid': !!error,
    'aria-describedby': error || value === undefined ? `${id}-note` : undefined,
  };

  let control: React.ReactNode;
  if (field.type === 'boolean') {
    control = (
      <label className="flex items-center gap-2 text-sm font-semibold">
        <input
          type="checkbox"
          className="accent-primary size-4"
          checked={Boolean(value)}
          onChange={event => onChange(event.target.checked)}
        />
        {label}
      </label>
    );
  } else if (field.type === 'select') {
    const current = String(value ?? '');
    const known = !current || options?.some(option => String(option.value) === current);
    control = (
      <select
        {...common}
        value={current}
        onChange={event =>
          onChange(options?.find(option => String(option.value) === event.target.value)?.value ?? event.target.value)
        }
      >
        <option value="">—</option>
        {!known && <option value={current}>{current}</option>}
        {options?.map(option => (
          <option key={option.value} value={String(option.value)}>
            {option.label}
          </option>
        ))}
      </select>
    );
  } else if (field.type === 'multiselect') {
    control = options ? (
      <CheckList id={id} options={options} value={(value as unknown[]) ?? []} onChange={onChange} />
    ) : (
      <p className="text-muted-foreground text-sm">{t('loading')}</p>
    );
  } else if (field.type === 'links') {
    const links = (value ?? {}) as Record<string, string>;
    control = (
      <div className="space-y-2">
        {['es', 'en'].map(language => (
          <input
            key={language}
            type="url"
            className={inputClass}
            aria-label={`${label} (${language.toUpperCase()})`}
            placeholder={`https://${language}.wikipedia.org/wiki/…`}
            value={links[language] ?? ''}
            onChange={event => onChange({ ...links, [language]: event.target.value })}
          />
        ))}
      </div>
    );
  } else if (field.type === 'textarea' || field.type === 'stringlist') {
    control = (
      <textarea
        {...common}
        rows={4}
        value={Array.isArray(value) ? value.join('\n') : String(value ?? '')}
        onChange={event => onChange(field.type === 'stringlist' ? event.target.value.split('\n') : event.target.value)}
      />
    );
  } else {
    control = (
      <input
        {...common}
        type={field.type === 'number' ? 'number' : 'text'}
        value={String(value ?? '')}
        onChange={event => onChange(event.target.value)}
      />
    );
  }

  const wide = field.type === 'textarea' || field.type === 'links';
  const grouped = field.type === 'boolean' || field.type === 'multiselect' || field.type === 'links';
  return (
    <div className={`space-y-1 ${wide ? 'md:col-span-2' : ''}`}>
      {field.type !== 'boolean' &&
        (grouped ? (
          <p className="text-sm font-semibold">{label}</p>
        ) : (
          <label htmlFor={id} className="block text-sm font-semibold">
            {label}
            {field.required && <span aria-hidden="true"> *</span>}
          </label>
        ))}
      {control}
      {(error || value === undefined || field.type === 'stringlist') && (
        <p id={`${id}-note`} className={`text-xs ${error ? 'text-destructive' : 'text-muted-foreground'}`}>
          {error ?? t(value === undefined ? 'unknown_value' : 'one_per_line')}
        </p>
      )}
    </div>
  );
}
