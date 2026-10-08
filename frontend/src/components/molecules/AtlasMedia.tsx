'use client';

import Image from 'next/image';
import { useTranslations } from 'next-intl';
import type { EntityView } from '@/lib/client/models/EntityView';

const SILHOUETTE_PLATE = '#f8fafc';

function silhouetteSurface(colour?: string | null): string {
  const hex = (colour ?? '').replace('#', '');
  const full = hex.length === 3 ? [...hex].map(c => c + c).join('') : hex;
  if (!/^[0-9a-f]{6}$/i.test(full)) return SILHOUETTE_PLATE;
  return `color-mix(in srgb, #${full} 42%, white)`;
}

/** One media treatment for cards, quick views, entity pages and comparisons. */
export function AtlasMedia({ entity }: { entity: EntityView }) {
  const t = useTranslations('Connected');
  const silhouette = entity.media?.style === 'silhouette';
  const adaptedSymbol = entity.media?.style === 'adapted-symbol';
  const fullBleed = adaptedSymbol || entity.media?.style === 'illustration';
  const pendingFigure = entity.entity_type === 'figura' && !silhouette;
  if (entity.image_url && !pendingFigure) {
    return (
      <div
        data-testid={silhouette ? 'silhouette-color-background' : undefined}
        data-figure-color={silhouette ? entity.color : undefined}
        className="absolute inset-0"
        style={
          fullBleed
            ? { backgroundColor: entity.color }
            : silhouette
              ? {
                  backgroundColor: silhouetteSurface(entity.color),
                  backgroundImage:
                    'radial-gradient(circle at 50% 42%, rgba(255,255,255,.52), transparent 58%), linear-gradient(160deg, rgba(255,255,255,.08), rgba(15,23,42,.18))',
                }
              : undefined
        }
      >
        <Image
          fill
          unoptimized
          src={entity.image_url}
          alt={entity.image_alt || entity.name}
          style={{
            objectFit: silhouette ? 'contain' : fullBleed ? 'cover' : entity.media?.fit || 'contain',
            objectPosition: silhouette || fullBleed ? '50% 50%' : entity.media?.framing || '50% 35%',
          }}
        />
        {fullBleed && (
          <span
            aria-hidden="true"
            data-testid="fullbleed-color-wash"
            className="pointer-events-none absolute inset-0 opacity-70 mix-blend-soft-light"
            style={{
              background: `radial-gradient(120% 140% at 8% 92%, ${entity.color} 0%, transparent 55%), linear-gradient(135deg, rgba(255,255,255,.16), rgba(15,23,42,.42))`,
            }}
          />
        )}
      </div>
    );
  }
  return (
    <div className="absolute inset-0 flex items-center justify-center p-2 text-center">
      {pendingFigure ? (
        <span className="text-muted-foreground text-xs">{t('silhouette_pending')}</span>
      ) : (
        <span aria-hidden="true" className="material-symbols-outlined text-5xl" style={{ color: entity.color }}>
          {t(`icon_${entity.entity_type}`)}
        </span>
      )}
    </div>
  );
}
