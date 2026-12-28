import { useLocale, useTranslations } from 'next-intl';
import { Link } from '@/components/atoms/SmartLink';
import { AtlasMedia } from '@/components/molecules/AtlasMedia';
import { TestInvitation } from '@/components/molecules/TestInvitation';
import { COMPARISONS, type CuratedComparison } from '@/lib/comparisons';
import { entityHref } from '@/lib/entity-links';
import type { EntityCard as CardData } from '@/lib/client/models/EntityCard';
import type { EntityComparison } from '@/lib/client/models/EntityComparison';
import type { EntityComparisonRow } from '@/lib/client/models/EntityComparisonRow';
import { toLocale } from '@/lib/seo';

const OTHERS_SHOWN = 8;
const DEFAULT_COLOUR = 'var(--primary)';

/** A position from −100 to 100 as a percentage of the width of the axis. */
const offset = (value: number) => `${(Math.max(-100, Math.min(100, value)) + 100) / 2}%`;

interface Side {
  name: string;
  colour: string;
}

function EntityCard({ entity, name }: { entity: CardData; name: string }) {
  const locale = useLocale();
  const t = useTranslations('Compare');
  return (
    <section className="border-border bg-card flex min-w-0 flex-col overflow-hidden rounded-2xl border">
      <div className="bg-muted relative h-28 sm:h-44">
        <AtlasMedia entity={entity} sizes="(min-width: 896px) 430px, 50vw" />
      </div>
      <div className="flex flex-1 flex-col gap-3 p-4 sm:p-5">
        <h2 className="text-lg font-bold break-words sm:text-xl">{name}</h2>
        <p className="text-muted-foreground line-clamp-5 text-sm leading-relaxed">{entity.description}</p>
        <Link
          href={entityHref(locale, entity)}
          className="text-primary mt-auto inline-flex min-h-11 items-center text-sm font-semibold underline-offset-4 hover:underline"
        >
          {t('see_entity', { name })}
        </Link>
      </div>
    </section>
  );
}

function Marker({ side, value }: { side: Side; value: number }) {
  return (
    <span
      className="ring-background border-foreground/60 absolute top-1/2 size-4 -translate-x-1/2 -translate-y-1/2 rounded-full border ring-2"
      style={{ left: offset(value), backgroundColor: side.colour }}
    />
  );
}

function AxisList({ title, axes, a, b }: { title: string; axes: EntityComparisonRow[]; a: Side; b: Side }) {
  const t = useTranslations('Compare');
  const describe = ({ name }: Side, value: number, { axis }: EntityComparisonRow) => {
    if (!value) return t('centre', { name });
    const side = value < 0 ? axis.left_label : axis.right_label;
    return side ? t('leans', { name, side, value }) : t('axis_value', { name, value });
  };
  return (
    <section className="mt-12">
      <h2 className="mb-5 text-2xl font-bold">{title}</h2>
      {axes.length ? (
        <ul className="space-y-7">
          {axes.map(row => (
            <li key={row.axis.uuid}>
              <h3 className="font-semibold">{row.axis.name}</h3>
              <div className="text-muted-foreground mt-2 flex justify-between gap-6 text-xs">
                <span>{row.axis.left_label}</span>
                <span className="text-right">{row.axis.right_label}</span>
              </div>
              <div aria-hidden="true" className="bg-secondary relative mx-2 my-3 h-2 rounded-full">
                <span className="bg-muted-foreground/50 absolute inset-y-0 left-1/2 w-px" />
                <Marker side={a} value={row.value_a} />
                <Marker side={b} value={row.value_b} />
              </div>
              <ul className="space-y-1 text-sm">
                {[
                  { side: a, value: row.value_a },
                  { side: b, value: row.value_b },
                ].map(({ side, value }) => (
                  <li key={side.name} className="flex items-baseline gap-2">
                    <span
                      aria-hidden="true"
                      className="border-foreground/60 size-2.5 shrink-0 rounded-full border"
                      style={{ backgroundColor: side.colour }}
                    />
                    {describe(side, value, row)}
                  </li>
                ))}
              </ul>
            </li>
          ))}
        </ul>
      ) : (
        <p className="text-muted-foreground">{t('no_axes')}</p>
      )}
    </section>
  );
}

export function EntityVersus({ comparison, data }: { comparison: CuratedComparison; data: EntityComparison }) {
  const locale = toLocale(useLocale());
  const t = useTranslations('Compare');
  const names = { a: comparison.a[locale], b: comparison.b[locale] };
  const colourA = data.a.color || DEFAULT_COLOUR;
  const a: Side = { name: names.a, colour: colourA };
  // Two entities of the same colour would be impossible to tell apart on the axis.
  const b: Side = {
    name: names.b,
    colour: !data.b.color || data.b.color.toLowerCase() === colourA.toLowerCase() ? 'var(--foreground)' : data.b.color,
  };
  const others = COMPARISONS.filter(other => other.group === comparison.group && other !== comparison)
    .sort((x, y) => shared(y, comparison) - shared(x, comparison))
    .slice(0, OTHERS_SHOWN);
  return (
    <article>
      <h1 className="text-3xl font-black tracking-tight md:text-4xl">{t('pair_heading', names)}</h1>
      <p className="mt-4 text-lg leading-relaxed">
        {data.affinity == null
          ? t('affinity_missing')
          : t('affinity_text', {
              ...names,
              affinity: data.affinity.toLocaleString(locale, { maximumFractionDigits: 1 }),
            })}
      </p>
      <div className="mt-8 grid grid-cols-2 gap-3 sm:gap-6">
        <EntityCard entity={data.a} name={names.a} />
        <EntityCard entity={data.b} name={names.b} />
      </div>
      <AxisList title={t('differences')} axes={data.differences} a={a} b={b} />
      <AxisList title={t('agreements')} axes={data.agreements} a={a} b={b} />
      <p className="text-muted-foreground mt-6 text-sm">{t('scale')}</p>
      <div className="mt-12">
        <TestInvitation
          title={t('you_title')}
          text={t('you_text')}
          label={t('you_button')}
          comparable={{
            href: `/${locale}/atlas/discovery`,
            text: t('you_answered_text'),
            label: t('you_answered_button'),
          }}
        />
      </div>
      <nav aria-labelledby="other-comparisons" className="mt-12">
        <h2 id="other-comparisons" className="mb-4 text-xl font-bold">
          {t('others')}
        </h2>
        <ul className="flex flex-wrap gap-2">
          {others.map(other => (
            <li key={other.slug[locale]}>
              <Link
                href={`/${locale}/compare/${other.slug[locale]}`}
                className="border-border hover:border-primary hover:text-primary inline-flex min-h-11 items-center rounded-lg border px-4 text-sm font-semibold transition-colors"
              >
                {t('pair_title', { a: other.a[locale], b: other.b[locale] })}
              </Link>
            </li>
          ))}
        </ul>
      </nav>
    </article>
  );
}

/** How many of its two entities a comparison has in common with another one. */
function shared(x: CuratedComparison, y: CuratedComparison): number {
  const own = [y.a.uuid, y.b.uuid];
  return Number(own.includes(x.a.uuid)) + Number(own.includes(x.b.uuid));
}
