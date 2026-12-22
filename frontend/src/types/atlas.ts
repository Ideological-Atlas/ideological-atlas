import type { IdeologyAbstractionComplexity } from '@/lib/client/models/IdeologyAbstractionComplexity';
import type { IdeologyConditioner } from '@/lib/client/models/IdeologyConditioner';
import type { IdeologySection } from '@/lib/client/models/IdeologySection';
import type { IdeologyAxis } from '@/lib/client/models/IdeologyAxis';

export interface AnswerData {
  value: number | null;
  margin_left?: number | null;
  margin_right?: number | null;
  is_indifferent?: boolean;
}

export interface AnswerUpdatePayload {
  value?: number | null;
  margin_left?: number | null;
  margin_right?: number | null;
  is_indifferent?: boolean;
}

export interface InitialServerData {
  complexities: IdeologyAbstractionComplexity[];
  conditioners: Record<string, IdeologyConditioner[]>;
  sections: Record<string, IdeologySection[]>;
  axes: Record<string, IdeologyAxis[]>;
  answers: Record<string, AnswerData>;
  conditionerAnswers: Record<string, string>;
}

export interface StructureSlice {
  contentVersion: string;
  structureError: string | null;
  complexities: IdeologyAbstractionComplexity[];
  conditioners: Record<string, IdeologyConditioner[]>;
  sections: Record<string, IdeologySection[]>;
  axes: Record<string, IdeologyAxis[]>;
  isInitialized: boolean;
  isAnswersInitialized: boolean;
  /** The account's answers could not be read; the local ones are still usable. */
  answersError: boolean;
  fetchAllData: () => Promise<void>;
  initializeStructure: (data: InitialServerData) => void;
  resetStructure: () => void;
}

export interface AnswerEditOptions {
  /** Whether answers hidden by this edit are removed too. Default: true. */
  cleanup?: boolean;
  /** Answer the payload completes, when it is not the stored one. */
  base?: AnswerData | null;
}

export interface AnswersSlice {
  answers: Record<string, AnswerData>;
  conditionerAnswers: Record<string, string>;
  tempCompletedAnswerUuid: string | null;
  setTempCompletedAnswerUuid: (uuid: string | null) => void;
  /** Every edit is applied locally at once; the promise tells whether the account has it too. */
  saveAnswer: (axisUuid: string, data: AnswerUpdatePayload, options?: AnswerEditOptions) => Promise<boolean>;
  deleteAnswer: (axisUuid: string, options?: AnswerEditOptions) => Promise<boolean>;
  saveConditionerAnswer: (conditionerUuid: string, value: string, options?: AnswerEditOptions) => Promise<boolean>;
  deleteConditionerAnswer: (conditionerUuid: string, options?: AnswerEditOptions) => Promise<boolean>;
}

export interface PendingMark {
  /** `fill` never replaces an answer the account already has. */
  op: 'fill' | 'save' | 'delete';
  /** The server refused this answer; it is kept here and only sent again on request. */
  rejected?: boolean;
}

export interface PendingAnswers {
  axis: Record<string, PendingMark>;
  conditioners: Record<string, PendingMark>;
}

export interface SyncSlice {
  pending: PendingAnswers;
  /** Account the local answers belong to; null while they are a guest's. */
  answersOwner: string | null;
  syncState: 'idle' | 'saving' | 'error';
  markPending: (edits: {
    axis?: Record<string, 'save' | 'delete'>;
    conditioners?: Record<string, 'save' | 'delete'>;
  }) => void;
  adoptAnswers: (userUuid: string) => void;
  flushPending: () => Promise<boolean>;
  retryPending: () => Promise<boolean>;
  forgetAccountAnswers: () => void;
}

export interface AtlasStore extends StructureSlice, AnswersSlice, SyncSlice {
  /** Reload the structure. Answers are only cleared by `forgetAccountAnswers`, once they are saved. */
  reset: () => void;
}
