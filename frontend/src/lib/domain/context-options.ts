/** Joins the options chosen in a question that takes several; the API uses the same one. */
const SEPARATOR = '|';

/** Options that stand for others. One without any excludes all the rest. */
export type OptionGroups = Record<string, string[]>;

export const chosenOptions = (answer: string | undefined): string[] => (answer ? answer.split(SEPARATOR) : []);

export const joinOptions = (options: string[]): string => options.join(SEPARATOR);

const overlap = (one: string, two: string, groups: OptionGroups): boolean => {
  if (groups[one]?.length === 0 || groups[two]?.length === 0) return true;
  const members = groups[two] ?? [two];
  return (groups[one] ?? [one]).some(option => members.includes(option));
};

/**
 * Answer after pressing an option: it is added in the order of the list, or removed if it was
 * there. Adding one leaves out those that say the same, such as "All" and any of its members.
 */
export function toggleOption(answer: string, option: string, options: string[], groups: OptionGroups = {}): string {
  const chosen = chosenOptions(answer);
  const next = chosen.includes(option)
    ? chosen.filter(item => item !== option)
    : [...chosen.filter(item => !overlap(item, option, groups)), option];
  return joinOptions(options.filter(item => next.includes(item)));
}
