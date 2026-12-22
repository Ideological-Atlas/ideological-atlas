'use client';

import { useEffect, useMemo, useState } from 'react';
import { useTranslations } from 'next-intl';
import { Button } from '@/components/atoms/Button';
import { Modal } from '@/components/molecules/Modal';
import type { AdminResource, AdminResourceKey } from '@/lib/admin/config';
import { AdminError, adminRequest, fetchOptions, type AdminOption } from '@/lib/admin/client';
import { formPayload, formValues, missingFields, type AdminRow } from '@/lib/admin/form';
import { ChangeList } from './ChangeList';
import { ResourceField } from './ResourceField';
import { ConfirmDialog, PanelError, useAdminErrorText } from './shared';

/** Create or edit a record. Edits are reviewed before they go live and only send what changed. */
export function ResourceForm({
  resource,
  row,
  onClose,
  onSaved,
}: {
  resource: AdminResource;
  row?: AdminRow;
  onClose: () => void;
  onSaved: () => void;
}) {
  const t = useTranslations('Admin');
  const tCommon = useTranslations('Common');
  const errorText = useAdminErrorText();
  const [initial] = useState(() => formValues(resource, row));
  const [values, setValues] = useState(initial);
  const [options, setOptions] = useState<Partial<Record<AdminResourceKey, AdminOption[]>>>({});
  const [failure, setFailure] = useState<unknown>();
  const [missing, setMissing] = useState<string[]>([]);
  const [reviewing, setReviewing] = useState(false);
  const [leaving, setLeaving] = useState(false);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    let active = true;
    const linked = new Set(resource.fields.flatMap(field => field.optionsFrom ?? []));
    for (const key of linked)
      fetchOptions(key)
        .then(list => {
          if (active) setOptions(current => ({ ...current, [key]: list }));
        })
        .catch(caught => {
          if (active) setFailure(caught);
        });
    return () => {
      active = false;
    };
  }, [resource]);

  const payload = useMemo(
    () => formPayload(resource, values, row ? initial : undefined),
    [resource, values, row, initial],
  );
  const changed = values !== initial && Object.keys(formPayload(resource, values, initial)).length > 0;
  const close = () => (changed ? setLeaving(true) : onClose());

  const save = async () => {
    setBusy(true);
    setFailure(undefined);
    try {
      await adminRequest(row ? `${resource.key}/${String(row[resource.idField])}/` : `${resource.key}/`, {
        method: row ? 'PATCH' : 'POST',
        body: payload,
      });
      onSaved();
    } catch (caught) {
      setFailure(caught);
      setReviewing(false);
      setBusy(false);
    }
  };

  const submit = (event: React.FormEvent) => {
    event.preventDefault();
    const empty = missingFields(resource, payload, !row);
    setMissing(empty);
    if (empty.length) document.getElementById(`admin-${empty[0]}`)?.focus();
    else if (row) setReviewing(true);
    else void save();
  };

  /** Names instead of identifiers in the review. */
  const format = (name: string, value: unknown) => {
    const field = resource.fields.find(item => item.name === name);
    const list = field?.optionsFrom && options[field.optionsFrom];
    if (!list) return undefined;
    return [value]
      .flat()
      .filter(item => item != null && item !== '')
      .map(item => list.find(option => String(option.value) === String(item))?.label ?? String(item))
      .join('\n');
  };

  return (
    <>
      <Modal isOpen onClose={close} maxWidth="max-w-3xl" title={t(row ? 'edit_record' : 'new_record')}>
        {reviewing ? (
          <div className="space-y-5 p-6">
            <p className="text-muted-foreground text-sm">{t('review_help')}</p>
            <ChangeList names={Object.keys(payload)} before={initial} after={payload} format={format} />
            <div className="flex flex-wrap justify-end gap-3">
              <Button variant="ghost" onClick={() => setReviewing(false)} disabled={busy}>
                {t('keep_editing')}
              </Button>
              <Button onClick={() => void save()} isLoading={busy} disabled={!Object.keys(payload).length}>
                {t('save_now')}
              </Button>
            </div>
          </div>
        ) : (
          <form onSubmit={submit} noValidate className="space-y-6 p-6">
            <PanelError>{failure ? errorText(failure) : ''}</PanelError>
            <div className="grid gap-5 md:grid-cols-2">
              {resource.fields.map(field => (
                <ResourceField
                  key={field.name}
                  field={field}
                  value={values[field.name]}
                  linked={field.optionsFrom && options[field.optionsFrom]}
                  error={
                    missing.includes(field.name)
                      ? t('required')
                      : failure instanceof AdminError
                        ? failure.fields[field.name]?.join(' ')
                        : undefined
                  }
                  onChange={value => setValues(current => ({ ...current, [field.name]: value }))}
                />
              ))}
            </div>
            <div className="flex flex-wrap justify-end gap-3">
              <Button type="button" variant="ghost" onClick={close}>
                {tCommon('cancel')}
              </Button>
              <Button type="submit" isLoading={busy} disabled={!!row && !changed}>
                {t(row ? 'review_changes' : 'create')}
              </Button>
            </div>
          </form>
        )}
      </Modal>
      {leaving && (
        <ConfirmDialog
          title={t('discard_title')}
          action={t('discard')}
          onConfirm={onClose}
          onClose={() => setLeaving(false)}
        >
          <p>{t('discard_help')}</p>
        </ConfirmDialog>
      )}
    </>
  );
}
