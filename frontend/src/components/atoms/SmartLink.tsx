'use client';

import { Link as ViewTransitionLink } from 'next-view-transitions';
import { useRouter } from 'next/navigation';
import { useLocale } from 'next-intl';
import type { ComponentProps } from 'react';
import { localizedHref } from '@/lib/localized-href';

type Props = ComponentProps<typeof ViewTransitionLink>;

export function Link({ href, onClick, children, onPointerEnter, onFocus, ...props }: Props) {
  const locale = useLocale();
  const router = useRouter();
  const target = typeof href === 'string' ? localizedHref(locale, href) : href;
  // Long lists of links: they are only prefetched when someone is about to follow one.
  const isDetail = /\/(encyclopedia|entities|compare)\//.test(target.toString());
  const prefetchDetail = () => {
    if (isDetail) router.prefetch(target.toString());
  };

  const handleClick = (e: React.MouseEvent<HTMLAnchorElement>) => {
    const targetPath = target.toString();
    const isHome = targetPath === `/${locale}`;

    if (isHome) {
      document.documentElement.classList.add('back-transition');
    } else {
      document.documentElement.classList.remove('back-transition');
    }

    if (onClick) onClick(e);
  };

  return (
    <ViewTransitionLink
      {...props}
      href={target}
      prefetch={isDetail ? false : props.prefetch}
      onPointerEnter={event => {
        prefetchDetail();
        onPointerEnter?.(event);
      }}
      onFocus={event => {
        prefetchDetail();
        onFocus?.(event);
      }}
      onClick={handleClick}
    >
      {children}
    </ViewTransitionLink>
  );
}
