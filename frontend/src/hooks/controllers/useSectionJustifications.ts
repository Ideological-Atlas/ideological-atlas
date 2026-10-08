'use client';

import { useEffect, useState } from 'react';
import { useLocale } from 'next-intl';
import { ConnectedService } from '@/lib/client/services/ConnectedService';
import type { SectionJustifications } from '@/lib/client/models/SectionJustifications';
import { cachedRead } from '@/lib/read-cache';
import { requestScope } from '@/lib/catalog';

/**
 * Detailed justifications of one profile section.
 *
 * They live outside the profile item (a full profile with long bilingual texts
 * does not fit in DynamoDB's 400 KB item limit), so each tab loads its own
 * section. While it is loading the interface keeps showing the text returned by
 * the comparison endpoint.
 */
export function useSectionJustifications(profileUuid?: string, sectionUuid?: string) {
  const locale = useLocale();
  const key = profileUuid && sectionUuid ? `${requestScope(locale)}:justifications:${profileUuid}:${sectionUuid}` : '';
  const [state, setState] = useState<{
    key: string;
    data?: SectionJustifications;
    error?: boolean;
  }>();
  useEffect(() => {
    if (!key || !profileUuid || !sectionUuid) return;
    let active = true;
    cachedRead(key, () => ConnectedService.profileSectionJustifications({ uuid: profileUuid, section: sectionUuid }))
      .then(data => {
        if (active) setState({ key, data });
      })
      .catch(() => {
        if (active) setState({ key, error: true });
      });
    return () => {
      active = false;
    };
  }, [key, profileUuid, sectionUuid]);
  const current = state?.key === key ? state : undefined;
  return {
    data: current?.data,
    loading: Boolean(key) && !current,
    error: current?.error ?? false,
  };
}
