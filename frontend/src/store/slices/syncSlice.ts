import type { StateCreator } from 'zustand';
import type { AtlasStore, PendingAnswers, PendingMark, SyncSlice } from '@/types/atlas';
import { AnswersSyncService } from '@/lib/client/services/AnswersSyncService';
import { ApiError } from '@/lib/client/core/ApiError';
import { useAuthStore } from '@/store/useAuthStore';

type Kind = keyof PendingAnswers;
interface Item {
  kind: Kind;
  uuid: string;
  mark: PendingMark;
}

const EMPTY: PendingAnswers = { axis: {}, conditioners: {} };

export const pendingItems = (pending: PendingAnswers): Item[] =>
  (['axis', 'conditioners'] as const).flatMap(kind =>
    Object.entries(pending[kind]).map(([uuid, mark]) => ({ kind, uuid, mark })),
  );

export const hasPendingAnswers = (state: Pick<AtlasStore, 'pending'>) =>
  Object.keys(state.pending.axis).length > 0 || Object.keys(state.pending.conditioners).length > 0;

/** Saved answers, with everything the server has not confirmed yet applied on top. */
export function overlayPending<T>(remote: Record<string, T>, local: Record<string, T>, marks: PendingAnswers[Kind]) {
  const merged = { ...remote };
  for (const [uuid, mark] of Object.entries(marks)) {
    if (mark.op === 'delete') delete merged[uuid];
    else if (uuid in local && (mark.op === 'save' || !(uuid in merged))) merged[uuid] = local[uuid];
  }
  return merged;
}

const isRejection = (error: unknown) => error instanceof ApiError && [400, 422].includes(error.status);

/**
 * Edits are local first. Each one leaves a mark that only a server confirmation removes, so a failed
 * request, a closed tab or an expired session can delay an answer but never drop it.
 */
export const createSyncSlice: StateCreator<AtlasStore, [], [], SyncSlice> = (set, get) => {
  let running: Promise<boolean> | undefined;

  const replaceMarks = (items: Item[], next: (item: Item) => PendingMark | undefined) =>
    set(state => {
      const pending = { axis: { ...state.pending.axis }, conditioners: { ...state.pending.conditioners } };
      for (const item of items) {
        // A newer edit made while the request was in flight still has to be sent.
        if (pending[item.kind][item.uuid] !== item.mark) continue;
        const mark = next(item);
        if (mark) pending[item.kind][item.uuid] = mark;
        else delete pending[item.kind][item.uuid];
      }
      return { pending };
    });

  const putAll = async (items: Item[], mode: 'fill' | 'overwrite'): Promise<void> => {
    if (!items.length) return;
    const { answers, conditionerAnswers } = get();
    try {
      await AnswersSyncService.putBulk({
        mode,
        axis: items.flatMap(({ kind, uuid }) =>
          kind === 'axis' && answers[uuid] ? [{ uuid, answer: answers[uuid] }] : [],
        ),
        conditioners: items.flatMap(({ kind, uuid }) =>
          kind === 'conditioners' && conditionerAnswers[uuid] ? [{ uuid, value: conditionerAnswers[uuid] }] : [],
        ),
      });
      replaceMarks(items, () => undefined);
    } catch (error) {
      if (!isRejection(error)) throw error;
      if (items.length === 1) {
        replaceMarks(items, ({ mark }) => ({ ...mark, rejected: true }));
        return;
      }
      // One invalid answer must not hold back the rest.
      const middle = Math.ceil(items.length / 2);
      await putAll(items.slice(0, middle), mode);
      await putAll(items.slice(middle), mode);
    }
  };

  const remove = async (item: Item) => {
    try {
      await (item.kind === 'axis'
        ? AnswersSyncService.deleteAxis(item.uuid)
        : AnswersSyncService.deleteConditioner(item.uuid));
    } catch (error) {
      if (!(error instanceof ApiError && error.status === 404)) throw error;
    }
    replaceMarks([item], () => undefined);
  };

  const run = async (): Promise<boolean> => {
    try {
      while (true) {
        const user = useAuthStore.getState().user;
        const items = pendingItems(get().pending).filter(item => !item.mark.rejected);
        if (!items.length) {
          const rejected = hasPendingAnswers(get());
          set({ syncState: rejected ? 'error' : 'idle' });
          return !rejected;
        }
        if (!user || get().answersOwner !== user.uuid) {
          set({ syncState: 'error' });
          return false;
        }
        set({ syncState: 'saving' });
        const deletions = items.filter(item => item.mark.op === 'delete');
        for (let index = 0; index < deletions.length; index += 5)
          await Promise.all(deletions.slice(index, index + 5).map(remove));
        await putAll(
          items.filter(item => item.mark.op === 'fill'),
          'fill',
        );
        await putAll(
          items.filter(item => item.mark.op === 'save'),
          'overwrite',
        );
      }
    } catch (error) {
      console.error('Answers not saved:', error instanceof ApiError ? error.status : 'network');
      set({ syncState: 'error' });
      return false;
    }
  };

  return {
    pending: EMPTY,
    answersOwner: null,
    syncState: 'idle',

    markPending: ({ axis = {}, conditioners = {} }) => {
      // Guest answers have no account to reach yet: they are all marked when one is adopted.
      if (!get().answersOwner && !useAuthStore.getState().isAuthenticated) return;
      const marks = (ops: Record<string, 'save' | 'delete'>) =>
        Object.fromEntries(Object.entries(ops).map(([uuid, op]) => [uuid, { op }]));
      set(({ pending }) => ({
        pending: {
          axis: { ...pending.axis, ...marks(axis) },
          conditioners: { ...pending.conditioners, ...marks(conditioners) },
        },
      }));
    },

    adoptAnswers: userUuid => {
      const { answersOwner, answers, conditionerAnswers, pending } = get();
      if (answersOwner === userUuid) return;
      if (answersOwner) {
        // They belong to another account that used this device.
        set({
          answers: {},
          conditionerAnswers: {},
          tempCompletedAnswerUuid: null,
          pending: EMPTY,
          answersOwner: userUuid,
          syncState: 'idle',
        });
        return;
      }
      const fill = (values: object, marks: PendingAnswers[Kind]) => ({
        ...Object.fromEntries(Object.keys(values).map(uuid => [uuid, { op: 'fill' as const }])),
        ...marks,
      });
      set({
        answersOwner: userUuid,
        pending: { axis: fill(answers, pending.axis), conditioners: fill(conditionerAnswers, pending.conditioners) },
      });
    },

    flushPending: () => {
      if (!running) {
        if (!useAuthStore.getState().isAuthenticated) return Promise.resolve(!hasPendingAnswers(get()));
        const current = run().finally(() => {
          if (running === current) running = undefined;
        });
        running = current;
      }
      // An edit made just as the previous run was finishing still needs its own run.
      return running.then(saved => {
        const waiting = pendingItems(get().pending).some(item => !item.mark.rejected);
        return saved && waiting ? get().flushPending() : saved;
      });
    },

    retryPending: () => {
      replaceMarks(pendingItems(get().pending), ({ mark }) => ({ op: mark.op }));
      return get().flushPending();
    },

    forgetAccountAnswers: () => {
      if (!get().answersOwner) return;
      set({
        answers: {},
        conditionerAnswers: {},
        tempCompletedAnswerUuid: null,
        pending: EMPTY,
        answersOwner: null,
        syncState: 'idle',
        isAnswersInitialized: false,
      });
    },
  };
};
