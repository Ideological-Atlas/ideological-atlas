import { ImageResponse } from 'next/og';
import { SITE_NAME, type Locale } from './seo';

export const OG_SIZE = { width: 1200, height: 630 };

interface OgCard {
  locale: Locale;
  eyebrow: string;
  title: string;
  /** Colours of the entities on the card, one stripe each. */
  colours?: Array<string | null | undefined>;
  detail?: string;
}

const FALLBACK_COLOUR = '#16a34a';
const LONG_TITLE = 34;

/** Picture shown when a page is shared. */
export function ogCard({ locale, eyebrow, title, colours = [], detail }: OgCard): ImageResponse {
  const stripes = colours.length ? colours : [FALLBACK_COLOUR];
  return new ImageResponse(
    <div
      style={{
        width: '100%',
        height: '100%',
        display: 'flex',
        background: '#020617',
        color: '#f8fafc',
      }}
    >
      <div style={{ display: 'flex', flexDirection: 'column', width: 32 }}>
        {stripes.map((colour, index) => (
          <div key={index} style={{ display: 'flex', flex: 1, background: colour || FALLBACK_COLOUR }} />
        ))}
      </div>
      <div
        style={{
          display: 'flex',
          flex: 1,
          flexDirection: 'column',
          justifyContent: 'space-between',
          padding: '64px 72px',
        }}
      >
        <div style={{ display: 'flex', fontSize: 34, color: '#cbd5e1' }}>{eyebrow}</div>
        <div style={{ display: 'flex', flexDirection: 'column' }}>
          <div
            style={{
              display: 'flex',
              fontSize: title.length > LONG_TITLE ? 68 : 92,
              lineHeight: 1.08,
              letterSpacing: '-0.03em',
              fontWeight: 700,
            }}
          >
            {title}
          </div>
          {detail && <div style={{ display: 'flex', marginTop: 28, fontSize: 36, color: '#86efac' }}>{detail}</div>}
        </div>
        <div style={{ display: 'flex', justifyContent: 'space-between', fontSize: 30, color: '#cbd5e1' }}>
          <span>{SITE_NAME[locale]}</span>
          <span>ideologicalatlas.com</span>
        </div>
      </div>
    </div>,
    { ...OG_SIZE, headers: { 'Cache-Control': 'public, max-age=3600, s-maxage=86400' } },
  );
}
