interface DescribedAxis {
  description: string | null;
  left_label: string | null;
  right_label: string | null;
}

/**
 * What each end of a question implies. The description says it in two lines, each one starting with
 * the name of its end. Descriptions written in any other way explain neither end.
 */
export function axisSides({ description, left_label, right_label }: DescribedAxis) {
  const lines = (description ?? '').split('\n').map(line => line.trim());
  const explain = (label: string | null) => {
    const start = `${label}: `;
    return label ? lines.find(line => line.startsWith(start))?.slice(start.length) : undefined;
  };
  return { left: explain(left_label), right: explain(right_label) };
}
