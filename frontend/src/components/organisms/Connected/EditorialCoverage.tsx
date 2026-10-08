'use client';

import { useState } from 'react';
import { useLocale, useTranslations } from 'next-intl';
import { adminRequest } from '@/lib/admin/client';

type CoverageCell = {
  level: string;
  level_uuid: string;
  category: string;
  public_axes: number;
  eligible_entities: number;
  required_entities: number;
  passed: boolean;
};
type CoverageReport = { cells: CoverageCell[]; passed_cells: number; total_cells: number };

export function EditorialCoverage() {
  const t = useTranslations('Connected');
  const locale = useLocale();
  const [report, setReport] = useState<CoverageReport>();
  const [error, setError] = useState('');
  const [loading, setLoading] = useState(false);
  const inspect = async () => {
    setLoading(true);
    setError('');
    try {
      setReport(await adminRequest<CoverageReport>('connected/coverage/', { language: locale }));
    } catch (error) {
      setError(String(error));
    } finally {
      setLoading(false);
    }
  };
  return (
    <section className="space-y-3 rounded-xl border p-4">
      <div className="flex flex-wrap gap-4">
        <button type="button" disabled={loading} onClick={inspect} className="text-primary underline">
          {loading ? t('loading') : t('coverage_audit')}
        </button>
        <a href="/api/admin/connected/export" download="13_connected_catalogue.json" className="text-primary underline">
          {t('export_catalogue')}
        </a>
      </div>
      <p className="text-muted-foreground text-sm">{t('coverage_audit_help')}</p>
      {error && <p role="alert">{error}</p>}
      {report && (
        <div className="overflow-x-auto">
          <table className="w-full text-left text-sm">
            <caption className="mb-3 text-left">
              {report.passed_cells}/{report.total_cells}
            </caption>
            <thead>
              <tr>
                <th>{t('level')}</th>
                <th>{t('type')}</th>
                <th>{t('entities')}</th>
              </tr>
            </thead>
            <tbody>
              {report.cells.map(cell => (
                <tr key={`${cell.level_uuid}-${cell.category}`} className="border-t">
                  <td className="py-2 pr-3">{cell.level}</td>
                  <td className="pr-3">{t(`category_${cell.category}`)}</td>
                  <td>
                    {cell.eligible_entities}/{cell.required_entities} · {cell.passed ? '✓' : '—'}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </section>
  );
}
