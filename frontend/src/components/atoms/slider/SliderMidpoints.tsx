import { clsx } from 'clsx';
import { useTranslations } from 'next-intl';
import { midpointWidth, type AxisMidpoint } from '@/lib/domain/axis-midpoints';

interface SliderMidpointsProps {
  midpoints: AxisMidpoint[];
  /** The stance next to the answer: two when it is halfway, none when there is no position to compare with. */
  nearest: AxisMidpoint[];
  color: string;
  isDraft?: boolean;
}

const toPercent = (value: number) => (value + 100) / 2;

/**
 * Stances between both ends. Every label fits under its mark on a wide card. A phone has no room for
 * that, so it shows a dot for each one and spells out only the closest to the answer.
 */
export function SliderMidpoints({ midpoints, nearest, color, isDraft = false }: SliderMidpointsProps) {
  const t = useTranslations('Atlas');
  // Custom colours can be too light to read as text.
  const textColor = `color-mix(in srgb, ${color} 80%, var(--foreground))`;
  const width = midpointWidth(midpoints);
  const isNear = (value: number) => nearest.some(stance => stance.value === value);

  return (
    <div className="@container w-full" data-testid="axis-midpoints">
      <div className="@xl:hidden">
        <div aria-hidden="true" className="relative h-1.5">
          {midpoints.map(({ value }) => (
            <span
              key={value}
              className={clsx(
                'absolute top-0 h-1.5 w-1.5 -translate-x-1/2 rounded-full transition-colors',
                !isNear(value) && 'bg-muted-foreground/60',
              )}
              style={{
                left: `${toPercent(value)}%`,
                backgroundColor: isNear(value) ? color : undefined,
              }}
            />
          ))}
        </div>
        {/* Room for the longest label is always reserved, so that moving the answer never moves the page. */}
        <p className="min-h-16 px-1 pt-2 text-center text-sm leading-snug text-balance">
          {nearest.length > 1 && <span className="text-muted-foreground">{t('slider_between')}</span>}
          {nearest.length === 1 && (
            <>
              <span className="text-muted-foreground block text-xs">{t('slider_near')}</span>
              <span
                className={clsx('font-semibold', isDraft && 'text-muted-foreground')}
                style={isDraft ? undefined : { color: textColor }}
              >
                {nearest[0].label}
              </span>
            </>
          )}
        </p>
      </div>

      <ul className="text-muted-foreground hidden min-h-12 text-xs leading-tight @xl:grid @xl:grid-cols-1">
        {midpoints.map(({ value, label }) => {
          const active = isNear(value) && !isDraft;
          return (
            <li
              key={value}
              className={clsx(
                'col-start-1 row-start-1 flex -translate-x-1/2 flex-col items-center gap-1 px-1.5 text-center text-balance transition-colors',
                active && 'font-semibold',
              )}
              style={{
                marginLeft: `${toPercent(value)}%`,
                width: `min(${width}%, 11rem)`,
                color: active ? textColor : undefined,
              }}
            >
              <span aria-hidden="true" className="h-2 w-px bg-current opacity-50" />
              {label}
            </li>
          );
        })}
      </ul>
    </div>
  );
}
