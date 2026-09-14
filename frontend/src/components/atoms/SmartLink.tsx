'use client';

import { Link as ViewTransitionLink } from 'next-view-transitions';
import { useRouter } from 'next/navigation';
import { useLocale } from 'next-intl';
import type { ComponentProps } from 'react';

type Props = ComponentProps<typeof ViewTransitionLink>;

export function Link({ href, onClick, children, onPointerEnter, onFocus, ...props }: Props) {
  const locale = useLocale();
  const router = useRouter();
  const localizedHref = typeof href === 'string' && href.startsWith('/encyclopedia/') ? `/${locale}${href}` : href;
  const isDetail = localizedHref.toString().includes('/encyclopedia/');
  const prefetchDetail = () => {
    if (isDetail) router.prefetch(localizedHref.toString());
  };

  const handleClick = (e: React.MouseEvent<HTMLAnchorElement>) => {
    const targetPath = localizedHref.toString();
    const isHome = targetPath === `/${locale}` || targetPath === '/';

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
      href={localizedHref}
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
