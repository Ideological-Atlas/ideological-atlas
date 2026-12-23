'use client';

import { useEffect, useId, useRef, useState, type KeyboardEvent, type PointerEvent, type ReactNode } from 'react';
import Image from 'next/image';
import { useTranslations } from 'next-intl';
import { HERO_IMAGE_SRC } from '@/lib/brand';
import type { AtlasScene } from './atlas-scene';
import { pageIsIdle } from './in-slices';
import { CHAPTERS } from './palette';
import styles from './InteractiveAtlas.module.css';

function Control({
  label,
  icon,
  disabled,
  onClick,
}: {
  label: string;
  icon: string;
  disabled: boolean;
  onClick: () => void;
}) {
  return (
    <button
      type="button"
      className={styles.button}
      aria-label={label}
      title={label}
      disabled={disabled}
      onClick={onClick}
    >
      <span className="material-symbols-outlined" aria-hidden="true">
        {icon}
      </span>
    </button>
  );
}

export function AtlasFrame({ children }: { children: ReactNode }) {
  return <div className="w-full max-w-[620px] min-w-0 lg:w-1/2 lg:shrink-0">{children}</div>;
}

export function InteractiveAtlas() {
  const t = useTranslations('Hero.book');
  const tCommon = useTranslations('Common');
  const canvas = useRef<HTMLCanvasElement>(null);
  const scene = useRef<AtlasScene | null>(null);
  const pointer = useRef<{ id: number; x: number; y: number; distance: number } | null>(null);
  const [status, setStatus] = useState<'loading' | 'ready' | 'error'>('loading');
  const [page, setPage] = useState(0);
  const [turning, setTurning] = useState(false);
  const [attempt, setAttempt] = useState(0);
  const ambientPreference = useRef(true);
  const [ambientEnabled, setAmbientEnabled] = useState(true);
  const [reducedMotion, setReducedMotion] = useState(false);
  const descriptionId = useId();
  const titleId = useId();

  useEffect(() => {
    const element = canvas.current;
    if (!element) return;
    const cancellation = new AbortController();
    const { signal } = cancellation;
    let currentScene: AtlasScene | null = null;
    const observer = new IntersectionObserver(
      async ([entry]) => {
        if (!entry.isIntersecting) return;
        observer.disconnect();
        try {
          // The still image is already there: links and buttons must answer before the relief.
          await pageIsIdle(signal);
          if (signal.aborted) return;
          const { createAtlasScene } = await import('./atlas-scene');
          const created = await createAtlasScene(
            element,
            {
              ambientEnabled: ambientPreference.current,
              onMotionPreference: setReducedMotion,
              onChange: (index, busy) => {
                setPage(index);
                setTurning(busy);
              },
              onError: () => {
                currentScene?.dispose();
                currentScene = null;
                scene.current = null;
                setTurning(false);
                setStatus('error');
              },
            },
            signal,
          );
          if (signal.aborted) return created.dispose();
          currentScene = created;
          scene.current = created;
          setStatus('ready');
        } catch {
          if (!signal.aborted) setStatus('error');
        }
      },
      { rootMargin: '150px' },
    );
    observer.observe(element);
    return () => {
      cancellation.abort();
      observer.disconnect();
      currentScene?.dispose();
      scene.current = null;
    };
  }, [attempt]);

  function movePointer(event: PointerEvent<HTMLCanvasElement>) {
    const drag = pointer.current;
    if (drag && drag.id === event.pointerId) {
      const dx = event.clientX - drag.x;
      const dy = event.clientY - drag.y;
      drag.distance += Math.abs(dx) + Math.abs(dy);
      scene.current?.rotate(dx * 0.004, dy * 0.003);
      drag.x = event.clientX;
      drag.y = event.clientY;
    } else if (event.pointerType === 'mouse') {
      const box = event.currentTarget.getBoundingClientRect();
      scene.current?.hover((event.clientX - box.left) / box.width - 0.5, (event.clientY - box.top) / box.height - 0.5);
    }
  }

  function releasePointer(event: PointerEvent<HTMLCanvasElement>) {
    const drag = pointer.current;
    pointer.current = null;
    if (event.currentTarget.hasPointerCapture(event.pointerId))
      event.currentTarget.releasePointerCapture(event.pointerId);
    if (event.type === 'pointerup' && drag && drag.distance < 6) {
      const box = event.currentTarget.getBoundingClientRect();
      const position = (event.clientX - box.left) / box.width;
      if (position < 0.3) scene.current?.turn(-1);
      if (position > 0.7) scene.current?.turn(1);
    }
  }

  function handleKey(event: KeyboardEvent<HTMLCanvasElement>) {
    if (event.shiftKey && (event.key === 'ArrowLeft' || event.key === 'ArrowRight')) {
      event.preventDefault();
      scene.current?.rotate(event.key === 'ArrowLeft' ? -0.1 : 0.1, 0);
      return;
    }
    const actions: Record<string, () => void> = {
      ArrowLeft: () => scene.current?.turn(-1),
      ArrowRight: () => scene.current?.turn(1),
      ArrowUp: () => scene.current?.rotate(0, -0.08),
      ArrowDown: () => scene.current?.rotate(0, 0.08),
      '+': () => scene.current?.zoom(1),
      '=': () => scene.current?.zoom(1),
      '-': () => scene.current?.zoom(-1),
      Home: () => scene.current?.reset(),
    };
    if (actions[event.key]) {
      event.preventDefault();
      actions[event.key]();
    }
  }

  const ready = status === 'ready';

  return (
    <AtlasFrame>
      <figure
        className={styles.atlas}
        aria-label={t('label')}
        data-testid="interactive-atlas"
        data-state={status}
        data-page={page}
        aria-busy={status === 'loading' || turning}
      >
        <div className={styles.viewport}>
          <canvas
            key={attempt}
            ref={canvas}
            className={styles.canvas}
            data-ready={ready}
            tabIndex={ready ? 0 : -1}
            role="group"
            aria-label={t('label')}
            aria-describedby={descriptionId}
            aria-keyshortcuts="ArrowLeft ArrowRight ArrowUp ArrowDown Shift+ArrowLeft Shift+ArrowRight Home + -"
            onKeyDown={handleKey}
            onPointerDown={event => {
              if (!ready || !event.isPrimary || event.button !== 0) return;
              pointer.current = { id: event.pointerId, x: event.clientX, y: event.clientY, distance: 0 };
              event.currentTarget.setPointerCapture(event.pointerId);
            }}
            onPointerMove={movePointer}
            onPointerUp={releasePointer}
            onPointerCancel={releasePointer}
            onLostPointerCapture={() => {
              pointer.current = null;
            }}
            onPointerLeave={() => {
              if (!pointer.current) scene.current?.hover(0, 0);
            }}
          />
          {!ready && (
            <div className={styles.fallback}>
              <Image
                src={HERO_IMAGE_SRC}
                alt={tCommon('atlas_illustration_alt')}
                fill
                sizes="(min-width: 1024px) 550px, 90vw"
                priority
              />
            </div>
          )}
          {ready && (
            <div className={styles.tools}>
              {!reducedMotion && (
                <Control
                  label={t(ambientEnabled ? 'pauseAnimation' : 'resumeAnimation')}
                  icon={ambientEnabled ? 'pause' : 'play_arrow'}
                  disabled={false}
                  onClick={() => {
                    const enabled = !ambientPreference.current;
                    ambientPreference.current = enabled;
                    setAmbientEnabled(enabled);
                    scene.current?.setAmbientMotion(enabled);
                  }}
                />
              )}
              <Control label={t('zoomOut')} icon="remove" disabled={false} onClick={() => scene.current?.zoom(-1)} />
              <Control label={t('zoomIn')} icon="add" disabled={false} onClick={() => scene.current?.zoom(1)} />
              <Control label={t('reset')} icon="restart_alt" disabled={false} onClick={() => scene.current?.reset()} />
            </div>
          )}
          {status !== 'ready' && (
            <div className={styles.status} role="status">
              {t(status === 'loading' ? 'loading' : 'fallback')}
              {status === 'error' && (
                <button
                  type="button"
                  className={styles.retry}
                  onClick={() => {
                    setStatus('loading');
                    setPage(0);
                    setTurning(false);
                    setAttempt(value => value + 1);
                  }}
                >
                  {t('retry')}
                </button>
              )}
            </div>
          )}
        </div>
        <figcaption className={styles.caption}>
          <div className={styles.description}>
            <span id={titleId} className={styles.title} aria-live="polite" aria-atomic="true">
              {t(`chapters.${CHAPTERS[page]}`)}
            </span>
            <p className={styles.hint}>{t(ready ? 'hint' : 'stillHint')}</p>
          </div>
          <div className={styles.navigation} aria-label={t('navigation')}>
            <Control
              label={t('previous')}
              icon="chevron_left"
              disabled={!ready || turning || page === 0}
              onClick={() => scene.current?.turn(-1)}
            />
            <span className={styles.count} aria-hidden="true">
              {page + 1} / {CHAPTERS.length}
            </span>
            <Control
              label={t('next')}
              icon="chevron_right"
              disabled={!ready || turning || page === CHAPTERS.length - 1}
              onClick={() => scene.current?.turn(1)}
            />
          </div>
        </figcaption>
        <p className="sr-only" id={descriptionId}>
          {t('instructions')}
        </p>
      </figure>
    </AtlasFrame>
  );
}
