export type AdminFieldType = 'text' | 'textarea' | 'number' | 'boolean' | 'select' | 'multiselect' | 'stringlist';

export type AdminOption = { value: string | number; label: string };

export type AdminField = {
  name: string;
  label: string;
  type: AdminFieldType;
  optionsFrom?: AdminResourceKey;
  options?: AdminOption[];
  optionValue?: string;
  optionLabel?: string;
  required?: boolean;
  readOnly?: boolean;
  defaultValue?: unknown;
};

export type AdminResource = {
  key: AdminResourceKey;
  label: string;
  description: string;
  idField: string;
  fields: AdminField[];
  titleField: string;
  manager?: 'default' | 'rules';
};

export type AdminResourceKey =
  | 'complexities'
  | 'sections'
  | 'axes'
  | 'conditioners'
  | 'rules'
  | 'ideologies'
  | 'tags'
  | 'religions'
  | 'countries'
  | 'regions';

const nameFields: AdminField[] = [
  { name: 'name_es', label: 'Name (ES)', type: 'text', required: true },
  { name: 'name_en', label: 'Name (EN)', type: 'text' },
];

const descriptionFields: AdminField[] = [
  { name: 'description_es', label: 'Description (ES)', type: 'textarea' },
  { name: 'description_en', label: 'Description (EN)', type: 'textarea' },
];

export const TAXONOMY_OPTIONS = {
  entity_type: [
    { value: 'pensamiento', label: 'Political thought' },
    { value: 'movimiento', label: 'Movement' },
    { value: 'organizacion', label: 'Organisation' },
    { value: 'figura', label: 'Political figure' },
    { value: 'regimen', label: 'Historical regime' },
  ],
  tipo: [
    { value: 'doctrina', label: 'Doctrina' },
    { value: 'escuela', label: 'Escuela' },
    { value: 'corriente', label: 'Corriente' },
    { value: 'partido', label: 'Partido' },
    { value: 'movimiento', label: 'Movimiento' },
    { value: 'figura', label: 'Figura política' },
    { value: 'régimen', label: 'Régimen' },
  ],
  alcance: [
    { value: 'universal', label: 'Universal' },
    { value: 'nacional', label: 'Nacional' },
    { value: 'regional', label: 'Regional' },
    { value: 'sectorial', label: 'Sectorial' },
  ],
  epoca: [
    { value: 'clásica', label: 'Clásica' },
    { value: 'moderna', label: 'Moderna' },
    { value: 'contemporánea', label: 'Contemporánea' },
    { value: 'transhistórica', label: 'Transhistórica' },
  ],
  estado: [
    { value: 'vigente', label: 'Vigente' },
    { value: 'histórica', label: 'Histórica' },
  ],
};

export const ADMIN_RESOURCES: Record<AdminResourceKey, AdminResource> = {
  complexities: {
    key: 'complexities',
    label: 'Complexities',
    description: 'Abstraction levels of the test',
    idField: 'uuid',
    titleField: 'name',
    fields: [
      ...nameFields,
      ...descriptionFields,
      { name: 'complexity', label: 'Score', type: 'number', required: true },
      { name: 'visible', label: 'Visible', type: 'boolean', defaultValue: true },
    ],
  },
  sections: {
    key: 'sections',
    label: 'Sections',
    description: 'Thematic sections inside each complexity',
    idField: 'uuid',
    titleField: 'name',
    fields: [
      {
        name: 'abstraction_complexity_uuid',
        label: 'Complexity',
        type: 'select',
        optionsFrom: 'complexities',
        required: true,
      },
      ...nameFields,
      ...descriptionFields,
      { name: 'icon', label: 'Icon (S3 key)', type: 'text' },
    ],
  },
  axes: {
    key: 'axes',
    label: 'Axes',
    description: 'Measurement axes of each section',
    idField: 'uuid',
    titleField: 'name',
    fields: [
      {
        name: 'section_uuid',
        label: 'Section',
        type: 'select',
        optionsFrom: 'sections',
        required: true,
      },
      ...nameFields,
      ...descriptionFields,
      { name: 'left_label_es', label: 'Left label (ES)', type: 'text', required: true },
      { name: 'left_label_en', label: 'Left label (EN)', type: 'text' },
      { name: 'right_label_es', label: 'Right label (ES)', type: 'text', required: true },
      { name: 'right_label_en', label: 'Right label (EN)', type: 'text' },
    ],
  },
  conditioners: {
    key: 'conditioners',
    label: 'Conditioners',
    description: 'Variables that drive the visibility of axes and sections',
    idField: 'uuid',
    titleField: 'name',
    fields: [
      ...nameFields,
      ...descriptionFields,
      { name: 'type', label: 'Type', type: 'select', required: true, defaultValue: 'categorical' },
      { name: 'accepted_values', label: 'Accepted values', type: 'stringlist' },
      {
        name: 'source_axis_uuid',
        label: 'Source axis (axis_range)',
        type: 'select',
        optionsFrom: 'axes',
      },
      { name: 'axis_min_value', label: 'Minimum value', type: 'number' },
      { name: 'axis_max_value', label: 'Maximum value', type: 'number' },
    ],
  },
  rules: {
    key: 'rules',
    label: 'Rules',
    description: 'Conditions that gate sections, axes and other conditioners',
    idField: 'uuid',
    titleField: 'owner_name',
    manager: 'rules',
    fields: [],
  },
  ideologies: {
    key: 'ideologies',
    label: 'Ideologies',
    description: 'Ideology catalog and definitions',
    idField: 'uuid',
    titleField: 'name',
    fields: [
      ...nameFields,
      { name: 'color', label: 'Color', type: 'text' },
      { name: 'flag', label: 'Flag (S3 key)', type: 'text' },
      { name: 'background', label: 'Background (S3 key)', type: 'text' },
      {
        name: 'entity_type',
        label: 'Connected-atlas type',
        type: 'select',
        options: TAXONOMY_OPTIONS.entity_type,
        defaultValue: 'pensamiento',
      },
      { name: 'stage_label_es', label: 'Stage / period (ES)', type: 'text' },
      { name: 'stage_label_en', label: 'Stage / period (EN)', type: 'text' },
      { name: 'period_start', label: 'Period start', type: 'number' },
      { name: 'period_end', label: 'Period end', type: 'number' },
      {
        name: 'profile_status',
        label: 'Profile status',
        type: 'select',
        options: [
          { value: 'borrador', label: 'Draft' },
          { value: 'revisado', label: 'Reviewed' },
          { value: 'publicado', label: 'Published' },
          { value: 'retirado', label: 'Retired' },
        ],
        defaultValue: 'borrador',
      },
      { name: 'wikidata_id', label: 'Wikidata ID', type: 'text' },
      { name: 'wikipedia_urls', label: 'Wikipedia URLs (JSON)', type: 'textarea' },
      { name: 'image_alt_es', label: 'Image alt (ES)', type: 'text' },
      { name: 'image_alt_en', label: 'Image alt (EN)', type: 'text' },
      { name: 'image_source', label: 'Image source', type: 'text' },
      { name: 'image_credit', label: 'Image credit', type: 'text' },
      { name: 'image_license', label: 'Image licence', type: 'text' },
      { name: 'image_is_editorial', label: 'Editorial image', type: 'boolean', defaultValue: true },
      { name: 'visible', label: 'Visible', type: 'boolean', defaultValue: true },
      { name: 'tipo', label: 'Kind', type: 'select', options: TAXONOMY_OPTIONS.tipo, defaultValue: 'doctrina' },
      {
        name: 'alcance',
        label: 'Scope',
        type: 'select',
        options: TAXONOMY_OPTIONS.alcance,
        defaultValue: 'universal',
      },
      {
        name: 'epoca',
        label: 'Era',
        type: 'select',
        options: TAXONOMY_OPTIONS.epoca,
        defaultValue: 'moderna',
      },
      {
        name: 'estado',
        label: 'Status',
        type: 'select',
        options: TAXONOMY_OPTIONS.estado,
        defaultValue: 'vigente',
      },
      { name: 'parent_uuid', label: 'Parent ideology', type: 'select', optionsFrom: 'ideologies' },
      {
        name: 'description_supporter_es',
        label: 'Supporter description (ES)',
        type: 'textarea',
      },
      {
        name: 'description_supporter_en',
        label: 'Supporter description (EN)',
        type: 'textarea',
      },
      {
        name: 'description_detractor_es',
        label: 'Detractor description (ES)',
        type: 'textarea',
      },
      {
        name: 'description_detractor_en',
        label: 'Detractor description (EN)',
        type: 'textarea',
      },
      {
        name: 'description_neutral_es',
        label: 'Neutral description (ES)',
        type: 'textarea',
      },
      {
        name: 'description_neutral_en',
        label: 'Neutral description (EN)',
        type: 'textarea',
      },
      { name: 'tag_uuids', label: 'Tags', type: 'multiselect', optionsFrom: 'tags' },
      {
        name: 'country_ids',
        label: 'Countries',
        type: 'multiselect',
        optionsFrom: 'countries',
        optionValue: 'id',
        optionLabel: 'name',
      },
      {
        name: 'region_ids',
        label: 'Regions',
        type: 'multiselect',
        optionsFrom: 'regions',
        optionValue: 'id',
        optionLabel: 'name',
      },
      {
        name: 'religion_uuids',
        label: 'Religions',
        type: 'multiselect',
        optionsFrom: 'religions',
      },
    ],
  },
  tags: {
    key: 'tags',
    label: 'Tags',
    description: 'Catalog tags',
    idField: 'uuid',
    titleField: 'name',
    fields: [...nameFields, ...descriptionFields],
  },
  religions: {
    key: 'religions',
    label: 'Religions',
    description: 'Religions linked to ideologies',
    idField: 'uuid',
    titleField: 'name',
    fields: [...nameFields, ...descriptionFields],
  },
  countries: {
    key: 'countries',
    label: 'Countries',
    description: 'Geography available to link ideologies',
    idField: 'id',
    titleField: 'name',
    fields: [
      { name: 'id', label: 'ID', type: 'number', readOnly: true },
      ...nameFields,
      { name: 'code2', label: 'ISO code (2)', type: 'text' },
      { name: 'flag', label: 'Flag (S3 key)', type: 'text' },
    ],
  },
  regions: {
    key: 'regions',
    label: 'Regions',
    description: 'Regions inside each country',
    idField: 'id',
    titleField: 'name',
    fields: [
      { name: 'id', label: 'ID', type: 'number', readOnly: true },
      {
        name: 'country_id',
        label: 'Country',
        type: 'select',
        optionsFrom: 'countries',
        optionValue: 'id',
        optionLabel: 'name',
        required: true,
      },
      ...nameFields,
      { name: 'flag', label: 'Flag (S3 key)', type: 'text' },
    ],
  },
};

export const CONDITIONER_TYPES = [
  { value: 'boolean', label: 'Boolean' },
  { value: 'categorical', label: 'Categorical' },
  { value: 'scale', label: 'Scale' },
  { value: 'numeric', label: 'Numeric' },
  { value: 'text', label: 'Free text' },
  { value: 'axis_range', label: 'Derived from axis' },
];

export const ADMIN_RESOURCE_ORDER: AdminResourceKey[] = [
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
];
