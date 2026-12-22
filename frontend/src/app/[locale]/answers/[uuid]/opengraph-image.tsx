import { ImageResponse } from 'next/og';
import { getTranslations } from 'next-intl/server';
import { sharedResultAuthor } from '@/lib/shared-result';

export const size = { width: 1200, height: 630 };
export const contentType = 'image/png';
export const alt = 'Atlas Ideológico · Ideological Atlas';

/** Decorative positions: the image never draws the real answers behind the link. */
const ROWS = [
  { mine: 22, theirs: 34 },
  { mine: 61, theirs: 55 },
  { mine: 80, theirs: 41 },
  { mine: 38, theirs: 70 },
];

export default async function SharedResultImage({ params }: { params: Promise<{ locale: string; uuid: string }> }) {
  const { locale, uuid } = await params;
  const t = await getTranslations({ locale, namespace: 'Share' });
  const tCommon = await getTranslations({ locale, namespace: 'Common' });
  const username = await sharedResultAuthor(uuid);

  return new ImageResponse(
    <div
      style={{
        width: '100%',
        height: '100%',
        display: 'flex',
        justifyContent: 'space-between',
        padding: 72,
        background: '#020617',
        color: '#f8fafc',
      }}
    >
      <div style={{ width: 600, display: 'flex', flexDirection: 'column', justifyContent: 'space-between' }}>
        <div style={{ display: 'flex', fontSize: 34, color: '#4ade80' }}>{tCommon('ideological_atlas')}</div>
        <div style={{ display: 'flex', flexDirection: 'column', gap: 24 }}>
          <div
            style={{
              fontSize: username && username.length > 24 ? 52 : 68,
              lineHeight: 1.1,
              lineClamp: 3,
              display: 'block',
            }}
          >
            {username ? t('preview_title_named', { username }) : t('preview_title')}
          </div>
          <div style={{ display: 'flex', fontSize: 30, lineHeight: 1.35, color: '#cbd5e1' }}>{t('preview_call')}</div>
        </div>
        <div style={{ display: 'flex', fontSize: 26, color: '#94a3b8' }}>ideologicalatlas.com</div>
      </div>
      <div style={{ width: 380, display: 'flex', flexDirection: 'column', justifyContent: 'center', gap: 64 }}>
        {ROWS.map(({ mine, theirs }) => (
          <div
            key={mine}
            style={{ display: 'flex', position: 'relative', height: 12, borderRadius: 6, background: '#1e293b' }}
          >
            {[
              { left: theirs, background: '#60a5fa' },
              { left: mine, background: '#4ade80' },
            ].map(({ left, background }) => (
              <div
                key={background}
                style={{
                  position: 'absolute',
                  left: `${left}%`,
                  top: -14,
                  width: 40,
                  height: 40,
                  borderRadius: 20,
                  border: '5px solid #020617',
                  background,
                }}
              />
            ))}
          </div>
        ))}
      </div>
    </div>,
    size,
  );
}
