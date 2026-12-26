export type AdminFieldType =
  | 'text'
  | 'textarea'
  | 'number'
  | 'boolean'
  | 'select'
  | 'multiselect'
  | 'stringlist'
  | 'links';

export type AdminResourceKey =
  | 'complexities'
  | 'sections'
  | 'axes'
  | 'conditioners'
  | 'ideologies'
  | 'tags'
  | 'religions'
  | 'countries'
  | 'regions';

/** Labels come from the `Admin.fields` and `Admin.options` messages. */
export type AdminField = {
  name: string;
  type: AdminFieldType;
  /** Fixed values. */
  options?: readonly string[];
  /** Records of another resource. */
  optionsFrom?: AdminResourceKey;
  required?: boolean;
  defaultValue?: unknown;
  /** Where the list keeps the linked records when it does not send their identifiers. */
  linkedIn?: string;
};

export type AdminResource = {
  key: AdminResourceKey;
  idField: 'uuid' | 'id';
  /** Fields shown in the list, next to the name. */
  columns: readonly string[];
  /** The list is a summary: the form needs the whole record. */
  hasDetail?: boolean;
  fields: readonly AdminField[];
};

const names: AdminField[] = [
  { name: 'name_es', type: 'text', required: true },
  { name: 'name_en', type: 'text' },
];
const descriptions: AdminField[] = [
  { name: 'description_es', type: 'textarea' },
  { name: 'description_en', type: 'textarea' },
];

export const ADMIN_RESOURCES: Record<AdminResourceKey, AdminResource> = {
  complexities: {
    key: 'complexities',
    idField: 'uuid',
    columns: ['complexity', 'description'],
    fields: [
      ...names,
      ...descriptions,
      { name: 'complexity', type: 'number', required: true },
      { name: 'visible', type: 'boolean', defaultValue: true },
    ],
  },
  sections: {
    key: 'sections',
    idField: 'uuid',
    columns: ['description'],
    fields: [
      { name: 'abstraction_complexity_uuid', type: 'select', optionsFrom: 'complexities', required: true },
      ...names,
      ...descriptions,
      { name: 'icon', type: 'text' },
    ],
  },
  axes: {
    key: 'axes',
    idField: 'uuid',
    columns: ['left_label', 'right_label'],
    fields: [
      { name: 'section_uuid', type: 'select', optionsFrom: 'sections', required: true },
      ...names,
      ...descriptions,
      { name: 'left_label_es', type: 'text', required: true },
      { name: 'left_label_en', type: 'text' },
      { name: 'right_label_es', type: 'text', required: true },
      { name: 'right_label_en', type: 'text' },
    ],
  },
  conditioners: {
    key: 'conditioners',
    idField: 'uuid',
    columns: ['type', 'accepted_values'],
    fields: [
      ...names,
      ...descriptions,
      {
        name: 'type',
        type: 'select',
        required: true,
        defaultValue: 'categorical',
        options: ['boolean', 'categorical', 'scale', 'numeric', 'text', 'axis_range'],
      },
      { name: 'accepted_values', type: 'stringlist' },
      { name: 'multiple', type: 'boolean', defaultValue: false },
      { name: 'source_axis_uuid', type: 'select', optionsFrom: 'axes' },
      { name: 'axis_min_value', type: 'number' },
      { name: 'axis_max_value', type: 'number' },
    ],
  },
  ideologies: {
    key: 'ideologies',
    idField: 'uuid',
    hasDetail: true,
    columns: ['entity_type', 'tipo', 'estado'],
    fields: [
      ...names,
      { name: 'visible', type: 'boolean', defaultValue: true },
      {
        name: 'profile_status',
        type: 'select',
        options: ['borrador', 'revisado', 'publicado', 'retirado'],
        defaultValue: 'borrador',
      },
      {
        name: 'entity_type',
        type: 'select',
        options: ['pensamiento', 'movimiento', 'organizacion', 'figura', 'opinion', 'regimen'],
        defaultValue: 'pensamiento',
      },
      { name: 'parent_uuid', type: 'select', optionsFrom: 'ideologies' },
      {
        name: 'tipo',
        type: 'select',
        options: ['doctrina', 'escuela', 'corriente', 'partido', 'movimiento', 'figura', 'régimen'],
        defaultValue: 'doctrina',
      },
      {
        name: 'alcance',
        type: 'select',
        options: ['universal', 'nacional', 'regional', 'sectorial'],
        defaultValue: 'universal',
      },
      {
        name: 'epoca',
        type: 'select',
        options: ['clásica', 'moderna', 'contemporánea', 'transhistórica'],
        defaultValue: 'moderna',
      },
      { name: 'estado', type: 'select', options: ['vigente', 'histórica'], defaultValue: 'vigente' },
      { name: 'stage_label_es', type: 'text' },
      { name: 'stage_label_en', type: 'text' },
      { name: 'period_start', type: 'number' },
      { name: 'period_end', type: 'number' },
      { name: 'description_neutral_es', type: 'textarea' },
      { name: 'description_neutral_en', type: 'textarea' },
      { name: 'description_supporter_es', type: 'textarea' },
      { name: 'description_supporter_en', type: 'textarea' },
      { name: 'description_detractor_es', type: 'textarea' },
      { name: 'description_detractor_en', type: 'textarea' },
      { name: 'tag_uuids', type: 'multiselect', optionsFrom: 'tags', linkedIn: 'tags' },
      { name: 'religion_uuids', type: 'multiselect', optionsFrom: 'religions', linkedIn: 'associated_religions' },
      { name: 'country_ids', type: 'multiselect', optionsFrom: 'countries', linkedIn: 'associated_countries' },
      { name: 'region_ids', type: 'multiselect', optionsFrom: 'regions', linkedIn: 'associated_regions' },
      { name: 'wikipedia_urls', type: 'links' },
      { name: 'wikidata_id', type: 'text' },
      { name: 'color', type: 'text' },
      { name: 'flag', type: 'text' },
      { name: 'background', type: 'text' },
      { name: 'image_alt_es', type: 'text' },
      { name: 'image_alt_en', type: 'text' },
      { name: 'image_source', type: 'text' },
      { name: 'image_credit', type: 'text' },
      { name: 'image_license', type: 'text' },
      { name: 'image_is_editorial', type: 'boolean', defaultValue: true },
    ],
  },
  tags: { key: 'tags', idField: 'uuid', columns: ['description'], fields: [...names, ...descriptions] },
  religions: { key: 'religions', idField: 'uuid', columns: ['description'], fields: [...names, ...descriptions] },
  countries: {
    key: 'countries',
    idField: 'id',
    columns: ['id', 'code2'],
    fields: [...names, { name: 'code2', type: 'text' }, { name: 'flag', type: 'text' }],
  },
  regions: {
    key: 'regions',
    idField: 'id',
    columns: ['id'],
    fields: [
      { name: 'country_id', type: 'select', optionsFrom: 'countries', required: true },
      ...names,
      { name: 'flag', type: 'text' },
    ],
  },
};

/** Tiles of the content panel. `rules` has a page of its own. */
export const ADMIN_CONTENT = [
  'complexities',
  'sections',
  'axes',
  'conditioners',
  'rules',
  'ideologies',
  'tags',
  'religions',
  'countries',
  'regions',
] as const;
