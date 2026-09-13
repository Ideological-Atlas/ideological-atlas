'use server';

import { revalidatePath } from 'next/cache';

import { adminFetch } from '@/lib/admin/api';

export async function listResource(resource: string, params: Record<string, string> = {}) {
  const query = new URLSearchParams(params).toString();
  return adminFetch<{ count: number; results: Record<string, unknown>[] }>(
    `/api/admin/${resource}/${query ? `?${query}` : ''}`,
  );
}

export async function saveResource(resource: string, idField: string, id: unknown, payload: Record<string, unknown>) {
  const isUpdate = id !== undefined && id !== null && id !== '';
  const path = isUpdate ? `/api/admin/${resource}/${id}/` : `/api/admin/${resource}/`;
  const result = await adminFetch<Record<string, unknown>>(path, {
    method: isUpdate ? 'PUT' : 'POST',
    body: payload,
  });

  revalidatePath('/[locale]/admin', 'layout');
  return result;
}

export async function deleteResource(resource: string, id: unknown) {
  await adminFetch(`/api/admin/${resource}/${id}/`, { method: 'DELETE' });
  revalidatePath('/[locale]/admin', 'layout');
}

export async function saveAxisDefinition(ideologyUuid: string, payload: Record<string, unknown>) {
  const result = await adminFetch<Record<string, unknown>>(`/api/admin/ideologies/${ideologyUuid}/definitions/axis/`, {
    method: 'PUT',
    body: payload,
  });
  revalidatePath('/[locale]/admin', 'layout');
  return result;
}

export async function deleteAxisDefinition(ideologyUuid: string, axisUuid: string) {
  await adminFetch(`/api/admin/ideologies/${ideologyUuid}/definitions/axis/${axisUuid}/`, {
    method: 'DELETE',
  });
  revalidatePath('/[locale]/admin', 'layout');
}

export async function saveConditionerDefinition(ideologyUuid: string, payload: Record<string, unknown>) {
  const result = await adminFetch<Record<string, unknown>>(
    `/api/admin/ideologies/${ideologyUuid}/definitions/conditioner/`,
    { method: 'PUT', body: payload },
  );
  revalidatePath('/[locale]/admin', 'layout');
  return result;
}

export async function deleteConditionerDefinition(ideologyUuid: string, conditionerUuid: string) {
  await adminFetch(`/api/admin/ideologies/${ideologyUuid}/definitions/conditioner/${conditionerUuid}/`, {
    method: 'DELETE',
  });
  revalidatePath('/[locale]/admin', 'layout');
}
