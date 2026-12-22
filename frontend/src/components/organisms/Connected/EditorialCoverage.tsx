'use client';

import { useState } from 'react';
import { useLocale, useTranslations } from 'next-intl';
import { PanelError, useAdminErrorText } from '@/components/organisms/admin/shared';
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
  const errorText = useAdminErrorText();
  const [report, setReport] = useState<CoverageReport>();
  const [error, setError] = useState('');
  const [loading, setLoading] = useState(false);
  const [exporting, setExporting] = useState(false);
  // Not a plain link: when the catalogue is too big the API explains it, and a link would save that as the file.
  const download = async () => {
    setExporting(true);
    setError('');
    try {
      const catalogue = await adminRequest('connected/export/', { language: locale });
      const url = URL.createObjectURL(new Blob([JSON.stringify(catalogue, null, 2)], { type: 'application/json' }));
      const link = document.createElement('a');
      link.href = url;
      link.download = '13_connected_catalogue.json';
      link.click();
      setTimeout(() => URL.revokeObjectURL(url), 1000);
    } catch (caught) {
      setError(errorText(caught));
    } finally {
      setExporting(false);
    }
  };
  const inspect = async () => {
    setLoading(true);
    setError('');
    try {
      setReport(await adminRequest<CoverageReport>('connected/coverage/', { language: locale }));
    } catch (error) {
      setError(errorText(error));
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
        <button type="button" disabled={exporting} onClick={download} className="text-primary underline">
          {exporting ? t('loading') : t('export_catalogue')}
        </button>
      </div>
      <p className="text-muted-foreground text-sm">{t('coverage_audit_help')}</p>
      <PanelError>{error}</PanelError>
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
