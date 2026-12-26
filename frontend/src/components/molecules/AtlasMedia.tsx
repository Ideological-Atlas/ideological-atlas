import Image from 'next/image';
import { useTranslations } from 'next-intl';
import type { MediaEntity } from '@/lib/public-api/types';

const SILHOUETTE_PLATE = '#f8fafc';

function silhouetteSurface(colour?: string | null): string {
  const hex = (colour ?? '').replace('#', '');
  const full = hex.length === 3 ? [...hex].map(c => c + c).join('') : hex;
  if (!/^[0-9a-f]{6}$/i.test(full)) return SILHOUETTE_PLATE;
  return `color-mix(in srgb, #${full} 42%, white)`;
}

/** The optimiser refuses SVG files, which need no resizing anyway. */
const isVector = (url: string) => /\.svg(\?|$)/i.test(url);

/**
 * One media treatment for cards, quick views, entity pages and comparisons.
 * `sizes` is the width of the frame, so the browser downloads no more pixels than it shows.
 */
export function AtlasMedia({
  entity,
  sizes = '(min-width: 1280px) 300px, (min-width: 640px) 50vw, 100vw',
  priority = false,
}: {
  entity: MediaEntity;
  sizes?: string;
  priority?: boolean;
}) {
  const t = useTranslations('Connected');
  const silhouette = entity.media?.style === 'silhouette';
  const adaptedSymbol = entity.media?.style === 'adapted-symbol';
  const fullBleed = adaptedSymbol || entity.media?.style === 'illustration';
  const isPerson = entity.entity_type === 'figura' || entity.entity_type === 'opinion';
  const pendingFigure = isPerson && !silhouette;
  if (entity.image_url && !pendingFigure) {
    return (
      <div
        data-testid={silhouette ? 'silhouette-color-background' : undefined}
        data-figure-color={silhouette ? entity.color : undefined}
        className="absolute inset-0"
        style={
          fullBleed
            ? { backgroundColor: entity.color ?? undefined }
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
          sizes={sizes}
          preload={priority}
          unoptimized={isVector(entity.image_url)}
          src={entity.image_url}
          alt={entity.image_alt || entity.name}
          style={{
            objectFit: fullBleed || (!silhouette && entity.media?.fit === 'cover') ? 'cover' : 'contain',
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
        <span
          aria-hidden="true"
          className="material-symbols-outlined text-5xl"
          style={{ color: entity.color ?? undefined }}
        >
          {t(`icon_${entity.entity_type}`)}
        </span>
      )}
    </div>
  );
}
