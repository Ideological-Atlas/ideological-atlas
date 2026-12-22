import { useState, useEffect, useCallback, useRef } from 'react';
import { DEFAULT_MARGIN } from '@/lib/domain/answer-defaults';
import type { AnswerData, AnswerUpdatePayload } from '@/store/useAtlasStore';

interface UseAxisInteractionProps {
  axisUuid: string;
  answerData?: AnswerData;
  onSave?: (uuid: string, data: AnswerUpdatePayload) => void;
  onDelete?: (uuid: string) => void;
  readOnly?: boolean;
}

export function useAxisInteraction({ axisUuid, answerData, onSave, onDelete, readOnly }: UseAxisInteractionProps) {
  const [value, setValue] = useState(0);
  const [marginLeft, setMarginLeft] = useState(DEFAULT_MARGIN);
  const [marginRight, setMarginRight] = useState(DEFAULT_MARGIN);
  const [isIndifferent, setIsIndifferent] = useState(false);
  const [isDropdownOpen, setIsDropdownOpen] = useState(false);

  const saveTimeoutRef = useRef<NodeJS.Timeout | null>(null);

  useEffect(() => {
    return () => {
      if (saveTimeoutRef.current) clearTimeout(saveTimeoutRef.current);
    };
  }, []);

  useEffect(() => {
    if (answerData) {
      const newValue = answerData.value ?? 0;
      const newIndifferent = answerData.is_indifferent ?? false;

      // eslint-disable-next-line react-hooks/set-state-in-effect
      setValue(prev => (prev !== newValue ? newValue : prev));

      setIsIndifferent(prev => (prev !== newIndifferent ? newIndifferent : prev));

      setMarginLeft(answerData.margin_left ?? DEFAULT_MARGIN);
      setMarginRight(answerData.margin_right ?? DEFAULT_MARGIN);
    } else {
      setValue(0);
      setIsIndifferent(false);
      setMarginLeft(DEFAULT_MARGIN);
      setMarginRight(DEFAULT_MARGIN);
    }
  }, [answerData]);

  const commitSave = useCallback(
    (payload: AnswerUpdatePayload) => {
      if (readOnly || !onSave) return;
      onSave(axisUuid, payload);
    },
    [axisUuid, onSave, readOnly],
  );

  const handleSliderChange = useCallback(
    (updates: { value?: number; marginLeft?: number; marginRight?: number }) => {
      if (readOnly || isIndifferent) return;

      if (updates.value !== undefined) setValue(updates.value);
      if (updates.marginLeft !== undefined) setMarginLeft(updates.marginLeft);
      if (updates.marginRight !== undefined) setMarginRight(updates.marginRight);
    },
    [readOnly, isIndifferent],
  );

  const handleCommit = useCallback(() => {
    commitSave({ value, margin_left: marginLeft, margin_right: marginRight, is_indifferent: false });
  }, [commitSave, value, marginLeft, marginRight]);

  const handleThumbWheel = useCallback(
    (delta: number) => {
      if (readOnly || isIndifferent) return;

      let newMl = marginLeft + delta;
      let newMr = marginRight + delta;

      if (newMl < 0) newMl = 0;
      if (newMr < 0) newMr = 0;

      const maxMl = value + 100;
      const maxMr = 100 - value;

      if (newMl > maxMl) newMl = maxMl;
      if (newMr > maxMr) newMr = maxMr;

      setMarginLeft(newMl);
      setMarginRight(newMr);

      if (saveTimeoutRef.current) clearTimeout(saveTimeoutRef.current);
      saveTimeoutRef.current = setTimeout(() => {
        commitSave({ value, margin_left: newMl, margin_right: newMr, is_indifferent: false });
      }, 500);
    },
    [readOnly, isIndifferent, marginLeft, marginRight, value, commitSave],
  );

  const handleDropdownChange = useCallback(
    (targetMargin: number) => {
      if (readOnly) return;

      const maxMarginLeft = value + 100;
      const maxMarginRight = 100 - value;

      const newMarginLeft = Math.min(targetMargin, maxMarginLeft);
      const newMarginRight = Math.min(targetMargin, maxMarginRight);

      setMarginLeft(newMarginLeft);
      setMarginRight(newMarginRight);

      commitSave({
        value,
        margin_left: newMarginLeft,
        margin_right: newMarginRight,
        is_indifferent: false,
      });
    },
    [readOnly, value, commitSave],
  );

  const toggleIndifferent = useCallback(() => {
    if (readOnly) return;

    const nextState = !isIndifferent;
    setIsIndifferent(nextState);

    if (nextState) {
      setValue(0);
      setMarginLeft(DEFAULT_MARGIN);
      setMarginRight(DEFAULT_MARGIN);

      commitSave({ is_indifferent: true, value: null, margin_left: null, margin_right: null });
    } else {
      if (onDelete) onDelete(axisUuid);
    }
  }, [readOnly, isIndifferent, commitSave, onDelete, axisUuid]);

  const handleCopyFromOther = useCallback(
    (otherData: AnswerData) => {
      if (readOnly) return;

      const newData = {
        value: otherData.value,
        margin_left: otherData.margin_left,
        margin_right: otherData.margin_right,
        is_indifferent: otherData.is_indifferent,
      };

      if (newData.is_indifferent) {
        setIsIndifferent(true);
      } else {
        setIsIndifferent(false);
        setValue(newData.value ?? 0);
        setMarginLeft(newData.margin_left ?? DEFAULT_MARGIN);
        setMarginRight(newData.margin_right ?? DEFAULT_MARGIN);
      }

      commitSave(newData);
    },
    [readOnly, commitSave],
  );

  const handleReset = useCallback(() => {
    if (readOnly || !onDelete) return;
    onDelete(axisUuid);
  }, [readOnly, onDelete, axisUuid]);

  return {
    state: {
      value,
      marginLeft,
      marginRight,
      isIndifferent,
      isDropdownOpen,
    },
    actions: {
      setIsDropdownOpen,
      handleSliderChange,
      handleCommit,
      handleThumbWheel,
      handleDropdownChange,
      toggleIndifferent,
      handleCopyFromOther,
      handleReset,
    },
  };
}
