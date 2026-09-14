import type { IdeologyConditioner } from '@/lib/client/models/IdeologyConditioner';
import type { IdeologySection } from '@/lib/client/models/IdeologySection';
import type { IdeologyAxis } from '@/lib/client/models/IdeologyAxis';
import type { AnswerData } from '@/types/atlas';
import {
  checkVisibility,
  computeVirtualConditionerAnswers,
  mergeConditionerAnswers,
  type AnswersByConditioner,
} from '@/lib/domain/atlas-visibility';

export { checkVisibility } from '@/lib/domain/atlas-visibility';

export interface CascadeResult {
  nextCondAnswers: Record<string, string>;
  nextAxisAnswers: Record<string, AnswerData>;
  condsToRemoveRemote: string[];
  axesToRemoveRemote: string[];
}

export const calculateGlobalCleanup = (
  proposedAxisAnswers: Record<string, AnswerData>,
  proposedCondAnswers: AnswersByConditioner,
  allConditioners: IdeologyConditioner[],
  allSections: IdeologySection[],
  axesMap: Record<string, IdeologyAxis[]>,
): CascadeResult => {
  const nextCondAnswers = { ...proposedCondAnswers };
  const nextAxisAnswers = { ...proposedAxisAnswers };
  const condsToRemoveRemote: string[] = [];
  const axesToRemoveRemote: string[] = [];

  let changed = true;

  while (changed) {
    changed = false;

    const combinedAnswers = mergeConditionerAnswers(
      nextCondAnswers,
      computeVirtualConditionerAnswers(nextAxisAnswers, allConditioners),
    );

    for (const cond of allConditioners) {
      if (nextCondAnswers[cond.uuid]) {
        if (!checkVisibility(cond.condition_rules, combinedAnswers)) {
          delete nextCondAnswers[cond.uuid];
          condsToRemoveRemote.push(cond.uuid);
          changed = true;
        }
      }
    }

    for (const sec of allSections) {
      const isSectionVisible = checkVisibility(sec.condition_rules, combinedAnswers);
      const sectionAxes = axesMap[sec.uuid] || [];

      for (const axis of sectionAxes) {
        if (nextAxisAnswers[axis.uuid]) {
          const isAxisVisible = isSectionVisible && checkVisibility(axis.condition_rules, combinedAnswers);

          if (!isAxisVisible) {
            delete nextAxisAnswers[axis.uuid];
            axesToRemoveRemote.push(axis.uuid);
            changed = true;
          }
        }
      }
    }
  }

  return {
    nextCondAnswers,
    nextAxisAnswers,
    condsToRemoveRemote,
    axesToRemoveRemote,
  };
};

export const calculateCascadingDeletions = (
  targetConditionerUuid: string,
  currentCondAnswers: Record<string, string>,
  currentAxisAnswers: Record<string, AnswerData>,
  allConditioners: IdeologyConditioner[],
  allSections: IdeologySection[],
  axesMap: Record<string, IdeologyAxis[]>,
): CascadeResult => {
  const proposedCondAnswers = { ...currentCondAnswers };
  delete proposedCondAnswers[targetConditionerUuid];

  return calculateGlobalCleanup(currentAxisAnswers, proposedCondAnswers, allConditioners, allSections, axesMap);
};
