import type { Grade, Label, LabelInput } from '../../api/research';

export type Choice = '0' | '1' | '2' | 'unresolved' | 'skipped';

/** Choices in display order, with the keyboard key that selects each. */
export const CHOICES: { value: Choice; key: string; labelKey: string }[] = [
  { value: '0', key: '0', labelKey: 'grade.0' },
  { value: '1', key: '1', labelKey: 'grade.1' },
  { value: '2', key: '2', labelKey: 'grade.2' },
  { value: 'unresolved', key: 'U', labelKey: 'item.unresolved' },
  { value: 'skipped', key: 'S', labelKey: 'item.skip' },
];

export const choiceFromKey = (key: string): Choice | null =>
  CHOICES.find((c) => c.key.toLowerCase() === key.toLowerCase())?.value ?? null;

export const choiceFromLabel = (label: Label | null): Choice | null => {
  if (!label) return null;
  if (label.status === 'graded') return String(label.grade) as Choice;
  return label.status;
};

export const needsEvidence = (choice: Choice | null): boolean => choice === '1' || choice === '2';

export const toLabelInput = (choice: Choice): Pick<LabelInput, 'status' | 'grade'> =>
  choice === 'unresolved' || choice === 'skipped'
    ? { status: choice, grade: null }
    : { status: 'graded', grade: Number(choice) as Grade };
