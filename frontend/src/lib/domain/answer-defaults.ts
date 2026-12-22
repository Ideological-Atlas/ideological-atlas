/** Margin given to a fresh answer everywhere in the app; the API applies no default of its own. */
export const DEFAULT_MARGIN = 25;

/** Margins that fit the -100..100 scale around a value. */
export const fitMargins = (value: number, margin = DEFAULT_MARGIN) => ({
  margin_left: Math.min(margin, value + 100),
  margin_right: Math.min(margin, 100 - value),
});
