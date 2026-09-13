export type AdminFieldType = 'text' | 'textarea' | 'number' | 'boolean' | 'select' | 'multiselect' | 'stringlist';

export type AdminField = {
  name: string;
  label: string;
  type: AdminFieldType;
  optionsFrom?: AdminResourceKey;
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
};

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

const nameFields: AdminField[] = [
  { name: 'name_es', label: 'Name (ES)', type: 'text', required: true },
  { name: 'name_en', label: 'Name (EN)', type: 'text' },
];

const descriptionFields: AdminField[] = [
  { name: 'description_es', label: 'Description (ES)', type: 'textarea' },
  { name: 'description_en', label: 'Description (EN)', type: 'textarea' },
];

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
      { name: 'visible', label: 'Visible', type: 'boolean', defaultValue: true },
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
  'ideologies',
  'tags',
  'religions',
  'countries',
  'regions',
];
