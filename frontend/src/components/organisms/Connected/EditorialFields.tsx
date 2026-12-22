'use client';

import { useEffect, useMemo, useState } from 'react';
import { useLocale, useTranslations } from 'next-intl';
import { inputClass, useAdminErrorText, useAdminLabels } from '@/components/organisms/admin/shared';
import { adminRequest, type AdminOption, type AdminRow } from '@/lib/admin/client';
import type { Position } from '@/lib/client/models/Position';
import type { AxisModel } from '@/lib/performance-client/models/AxisModel';
import { PerformanceService } from '@/lib/performance-client/services/PerformanceService';
import { LazyDetails, RecordPicker, RecordSelect } from './EditorialPickers';
import { DISCOVERY_CATEGORIES } from '@/hooks/controllers/useDiscoveryController';

export type ChangeField = (name: string, value: unknown | ((current: unknown) => unknown)) => void;
export type EditorialOptions = { entities: AdminOption[]; sources: AdminOption[] };
const MAX_IMAGE_BYTES = 5_000_000;

export function EditorialFields({
  draft,
  change,
  options,
}: {
  draft: AdminRow;
  change: ChangeField;
  options: EditorialOptions;
}) {
  const locale = useLocale();
  const t = useTranslations('Connected');
  const labels = useAdminLabels();
  const errorText = useAdminErrorText();
  const es = locale === 'es';
  const media = draft.media as Record<string, string> | null;
  const [axes, setAxes] = useState<AxisModel[]>([]);
  const [uploading, setUploading] = useState(false);
  const [uploadError, setUploadError] = useState('');
  const upload = async (file?: File) => {
    if (!file || !media) return;
    setUploadError('');
    if (file.size > MAX_IMAGE_BYTES) {
      setUploadError(es ? 'La imagen supera los 5 MB' : 'The image is over 5 MB');
      return;
    }
    setUploading(true);
    try {
      const content = await new Promise<string>((resolve, reject) => {
        const reader = new FileReader();
        reader.onload = () => resolve(String(reader.result).split(',')[1]);
        reader.onerror = () => reject(new Error(es ? 'No se pudo leer el archivo' : 'Could not read the file'));
        reader.readAsDataURL(file);
      });
      const result = await adminRequest<{ path: string; original_path: string }>('connected/media/upload/', {
        method: 'POST',
        body: { content, content_type: file.type },
      });
      // The other fields may have changed while it was uploading.
      change('media', (current: unknown) => ({ ...(current as Record<string, string>), ...result }));
    } catch (error) {
      setUploadError(errorText(error));
    } finally {
      setUploading(false);
    }
  };
  useEffect(() => {
    const request = PerformanceService.structureBootstrap();
    request.then(data => setAxes(Object.values(data.axes).flat())).catch(() => setAxes([]));
    return () => request.cancel();
  }, []);
  const positions = (draft.positions ?? []) as Position[];
  const axisNames = useMemo(() => new Map(axes.map(axis => [axis.uuid, axis.name])), [axes]);
  const updatePosition = (index: number, values: Partial<Position>) =>
    change(
      'positions',
      positions.map((p, i) => (i === index ? { ...p, ...values } : p)),
    );
  return (
    <div className="space-y-5">
      {'entity_type' in draft && (
        <label className="block space-y-1 text-sm font-semibold">
          {t('type')}
          <select
            className={inputClass}
            aria-label={t('type')}
            value={String(draft.entity_type)}
            onChange={e => change('entity_type', e.target.value)}
          >
            {DISCOVERY_CATEGORIES.map(type => (
              <option key={type} value={type}>
                {t(`category_${type}`)}
              </option>
            ))}
          </select>
        </label>
      )}
      {'entity_uuid' in draft && (
        <RecordSelect
          label={labels.field('entity_uuid')}
          options={options.entities}
          value={String(draft.entity_uuid ?? '')}
          onChange={value => change('entity_uuid', value)}
        />
      )}
      {'relation_type' in draft && (
        <div className="grid gap-3 sm:grid-cols-2">
          {['source_uuid', 'target_uuid'].map(name => (
            <RecordSelect
              key={name}
              label={labels.field(name)}
              options={options.entities}
              value={String(draft[name] ?? '')}
              onChange={value => change(name, value)}
            />
          ))}
          <label className="space-y-1 text-sm font-semibold">
            {t('relations')}
            <select
              className={inputClass}
              value={String(draft.relation_type)}
              onChange={e => change('relation_type', e.target.value)}
            >
              {['current_of', 'influenced_by', 'led_by', 'advocated_by', 'member_of', 'governed_by'].map(type => (
                <option key={type} value={type}>
                  {t(`relation_${type}_outgoing`)}
                </option>
              ))}
            </select>
          </label>
        </div>
      )}
      {[
        'description_es',
        'description_en',
        'description_neutral_es',
        'description_neutral_en',
        'description_supporter_es',
        'description_supporter_en',
        'description_detractor_es',
        'description_detractor_en',
        'interpretation_es',
        'interpretation_en',
        'note_es',
        'note_en',
        'locator',
        'editorial_note',
      ]
        .filter(name => name in draft)
        .map(name => (
          <label key={name} className="block space-y-1 text-sm font-semibold">
            {labels.field(name)}
            <textarea
              className={inputClass}
              rows={3}
              value={String(draft[name] ?? '')}
              onChange={e => change(name, e.target.value)}
            />
          </label>
        ))}
      {['aliases', 'traditions', 'topics', 'places', 'scope_axis_uuids']
        .filter(name => name in draft)
        .map(name => (
          <label key={name} className="block space-y-1 text-sm font-semibold">
            {labels.field(name)} · {es ? 'un valor por línea' : 'one value per line'}
            <textarea
              className={inputClass}
              rows={2}
              value={((draft[name] as string[] | null) ?? []).join('\n')}
              onChange={e => change(name, e.target.value.split('\n'))}
            />
          </label>
        ))}
      {'source_ids' in draft && (
        <RecordPicker
          label={t('sources')}
          options={options.sources}
          value={(draft.source_ids as string[] | null) ?? []}
          onChange={value => change('source_ids', value)}
        />
      )}
      {'scope' in draft && (
        <label className="block space-y-1 text-sm font-semibold">
          {es ? 'Ámbito del perfil' : 'Profile scope'}
          <select className={inputClass} value={String(draft.scope)} onChange={e => change('scope', e.target.value)}>
            <option value="general">{t('scope_general')}</option>
            <option value="thematic">{t('scope_thematic')}</option>
          </select>
        </label>
      )}
      {'wikipedia_urls' in draft && (
        <fieldset className="space-y-3 rounded-lg border p-4">
          <legend className="px-2">Wikipedia / Wikidata</legend>
          {['es', 'en'].map(language => (
            <label key={language} className="block space-y-1 text-sm font-semibold">
              Wikipedia ({language.toUpperCase()})
              <input
                type="url"
                className={inputClass}
                value={String((draft.wikipedia_urls as Record<string, string> | null)?.[language] ?? '')}
                onChange={e => {
                  const urls = { ...(draft.wikipedia_urls as Record<string, string>) };
                  if (e.target.value) urls[language] = e.target.value;
                  else delete urls[language];
                  change('wikipedia_urls', urls);
                }}
              />
            </label>
          ))}
          {['wikidata_id', 'wikipedia_checked'].map(name => (
            <label key={name} className="block space-y-1 text-sm font-semibold">
              {labels.field(name)}
              <input
                className={inputClass}
                type={name === 'wikipedia_checked' ? 'date' : 'text'}
                value={String(draft[name] ?? '')}
                onChange={e => change(name, e.target.value || null)}
              />
            </label>
          ))}
        </fieldset>
      )}
      {'media' in draft && (
        <details className="rounded-lg border p-4">
          <summary className="cursor-pointer">{t('image_credits')}</summary>
          {!media ? (
            <button
              type="button"
              className="text-primary mt-3"
              onClick={() =>
                change('media', {
                  path: '',
                  original_path: '',
                  role: 'editorial',
                  alt_es: '',
                  alt_en: '',
                  source_url: '',
                  author: '',
                  license: '',
                  license_url: '',
                  modifications: '',
                  framing: '50% 50%',
                })
              }
            >
              {es ? 'Añadir imagen' : 'Add image'}
            </button>
          ) : (
            <div className="mt-4 grid gap-3 sm:grid-cols-2">
              <label className="text-sm sm:col-span-2">
                {es
                  ? 'Subir original (PNG, JPEG o WebP, máximo 5 MB)'
                  : 'Upload original (PNG, JPEG or WebP, up to 5 MB)'}
                <input
                  type="file"
                  accept="image/png,image/jpeg,image/webp"
                  disabled={uploading}
                  className={inputClass}
                  onChange={e => void upload(e.target.files?.[0])}
                />
                <span className="text-muted-foreground mt-1 block text-xs">
                  {es
                    ? 'Completa procedencia, autoría, licencia y textos alternativos antes de guardar. Subir no publica la ficha.'
                    : 'Complete provenance, author, licence and alternative text before saving. Uploading does not publish the entry.'}
                </span>
                {uploadError && (
                  <span role="alert" className="text-destructive">
                    {uploadError}
                  </span>
                )}
              </label>
              <label className="space-y-1 text-sm font-semibold">
                {es ? 'Naturaleza de la imagen' : 'Image role'}
                <select
                  className={inputClass}
                  value={media.role}
                  onChange={e => change('media', { ...media, role: e.target.value })}
                >
                  {['portrait', 'symbol', 'editorial'].map(role => (
                    <option key={role} value={role}>
                      {labels.option(role)}
                    </option>
                  ))}
                </select>
              </label>
              <label className="space-y-1 text-sm font-semibold">
                {es ? 'Estilo visual' : 'Visual style'}
                <select
                  className={inputClass}
                  value={media.style || ''}
                  onChange={e => change('media', { ...media, style: e.target.value || null })}
                >
                  <option value="">{es ? 'Sin revisar' : 'Not reviewed'}</option>
                  <option value="silhouette">{es ? 'Silueta negra' : 'Black silhouette'}</option>
                  <option value="photograph">{es ? 'Fotografía de referencia' : 'Reference photograph'}</option>
                  <option value="symbol">{es ? 'Símbolo documentado' : 'Documented symbol'}</option>
                  <option value="adapted-symbol">{es ? 'Marca real adaptada' : 'Adapted real mark'}</option>
                  <option value="illustration">{es ? 'Ilustración editorial' : 'Editorial illustration'}</option>
                </select>
              </label>
              <label className="block space-y-1 text-sm font-semibold">
                {es ? 'Encuadre en tarjetas' : 'Card framing'}
                <select
                  className={inputClass}
                  value={media.fit || 'contain'}
                  onChange={e => change('media', { ...media, fit: e.target.value })}
                >
                  <option value="contain">{es ? 'Imagen completa' : 'Full image'}</option>
                  <option value="cover">
                    {es ? 'Recorte según el punto de enfoque' : 'Crop using the focal point'}
                  </option>
                </select>
              </label>
              {[
                'path',
                'original_path',
                'alt_es',
                'alt_en',
                'source_url',
                'author',
                'license',
                'license_url',
                'modifications',
                'framing',
              ].map(name => (
                <label key={name} className="space-y-1 text-sm font-semibold">
                  {labels.field(name)}
                  <input
                    className={inputClass}
                    value={media[name] ?? ''}
                    onChange={e => change('media', { ...media, [name]: e.target.value })}
                  />
                </label>
              ))}
              <button
                type="button"
                className="text-destructive text-left text-sm"
                onClick={() => change('media', null)}
              >
                {es ? 'Quitar imagen de este borrador' : 'Remove image from this draft'}
              </button>
            </div>
          )}
        </details>
      )}
      {'positions' in draft && (
        <fieldset className="space-y-3 rounded-lg border p-4">
          <legend className="px-2">{t('documented_positions')}</legend>
          {positions.map((position, index) => (
            <LazyDetails
              key={index}
              summary={`${axisNames.get(position.axis_uuid) ?? position.axis_uuid} · ${labels.option(position.status ?? '')} ${position.value ?? ''}`}
            >
              <div className="mt-4 space-y-3">
                <select
                  aria-label={es ? 'Pregunta' : 'Question'}
                  className={inputClass}
                  value={position.axis_uuid}
                  onChange={e => updatePosition(index, { axis_uuid: e.target.value })}
                >
                  <option value={position.axis_uuid}>{axisNames.get(position.axis_uuid) ?? position.axis_uuid}</option>
                  {axes
                    .filter(a => a.uuid !== position.axis_uuid)
                    .map(a => (
                      <option key={a.uuid} value={a.uuid}>
                        {a.name}
                      </option>
                    ))}
                </select>
                <select
                  aria-label={es ? 'Estado de evidencia' : 'Evidence status'}
                  className={inputClass}
                  value={position.status}
                  onChange={e =>
                    updatePosition(index, {
                      status: e.target.value as Position.status,
                      value: e.target.value === 'numeric' ? (position.value ?? 0) : null,
                    })
                  }
                >
                  {['numeric', 'open', 'not_applicable', 'no_evidence'].map(status => (
                    <option key={status} value={status}>
                      {labels.option(status)}
                    </option>
                  ))}
                </select>
                {position.status === 'numeric' && (
                  <div className="grid grid-cols-3 gap-2">
                    {(['value', 'margin_left', 'margin_right'] as const).map(name => (
                      <label key={name} className="text-xs">
                        {labels.field(name)}
                        <input
                          className={inputClass}
                          type="number"
                          min={name === 'value' ? -100 : 0}
                          max={name === 'value' ? 100 : 200}
                          value={position[name] ?? 0}
                          onChange={e => updatePosition(index, { [name]: Number(e.target.value) })}
                        />
                      </label>
                    ))}
                  </div>
                )}
                {(['justification_es', 'justification_en'] as const).map(name => (
                  <label key={name} className="block space-y-1 text-xs font-semibold">
                    {labels.field(name)}
                    <textarea
                      rows={3}
                      className={inputClass}
                      value={position[name]}
                      onChange={e => updatePosition(index, { [name]: e.target.value })}
                    />
                  </label>
                ))}
                <RecordPicker
                  label={t('sources')}
                  options={options.sources}
                  value={position.source_ids ?? []}
                  onChange={value => updatePosition(index, { source_ids: value })}
                />
                <button
                  type="button"
                  className="text-destructive text-sm"
                  onClick={() =>
                    change(
                      'positions',
                      positions.filter((_, i) => i !== index),
                    )
                  }
                >
                  {es ? 'Eliminar de este borrador' : 'Remove from this draft'}
                </button>
              </div>
            </LazyDetails>
          ))}
          <button
            type="button"
            className="text-primary rounded-md border px-3 py-2 text-sm"
            onClick={() =>
              change('positions', [
                ...positions,
                {
                  axis_uuid: axes.find(a => !positions.some(p => p.axis_uuid === a.uuid))?.uuid ?? '',
                  status: 'no_evidence',
                  value: null,
                  margin_left: 0,
                  margin_right: 0,
                  justification_es: '',
                  justification_en: '',
                  source_ids: [],
                },
              ])
            }
          >
            {es ? 'Añadir posición' : 'Add position'}
          </button>
        </fieldset>
      )}
    </div>
  );
}
