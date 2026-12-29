import React, { useState } from 'react';
import { ConsensusSummary } from '../api/client';

interface ConsensusMeterProps {
  summary: ConsensusSummary;
}

export const ConsensusMeter: React.FC<ConsensusMeterProps> = ({ summary }) => {
  const [weighted, setWeighted] = useState(false);

  const yesPct = weighted ? summary.weighted_yes_pct ?? 0 : summary.yes_pct ?? 0;
  const mixedPct = weighted ? summary.weighted_mixed_pct ?? 0 : summary.mixed_pct ?? 0;
  const noPct = weighted ? summary.weighted_no_pct ?? 0 : summary.no_pct ?? 0;

  return (
    <div className="bg-white border border-slate-200 rounded-xl p-5 shadow-sm space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h3 className="text-sm font-semibold text-slate-900">Consensus Meter</h3>
          <p className="text-xs text-slate-500">
            Yes: {summary.yes_count ?? 0} • Mixed: {summary.mixed_count ?? 0} • No: {summary.no_count ?? 0} •
            Insufficient Info: {summary.not_enough_info_count ?? 0}
          </p>
        </div>

        <label className="inline-flex items-center gap-2 text-xs font-medium text-slate-700 cursor-pointer select-none">
          <input
            type="checkbox"
            checked={weighted}
            onChange={(e) => setWeighted(e.target.checked)}
            className="rounded border-slate-300 text-indigo-600 focus:ring-indigo-500"
          />
          Quality-Weighted View (Score: {summary.weighted_score ?? 0}%)
        </label>
      </div>

      {/* Horizontal Stacked Progress Bar */}
      <div className="h-6 w-full rounded-full overflow-hidden bg-slate-100 flex text-[11px] font-semibold text-white">
        {yesPct > 0 && (
          <div
            style={{ width: `${yesPct}%` }}
            className="bg-emerald-500 flex items-center justify-center transition-all"
            title={`Yes (Supports): ${yesPct}%`}
          >
            {yesPct >= 10 ? `${yesPct}%` : ''}
          </div>
        )}
        {mixedPct > 0 && (
          <div
            style={{ width: `${mixedPct}%` }}
            className="bg-amber-400 text-slate-900 flex items-center justify-center transition-all"
            title={`Mixed: ${mixedPct}%`}
          >
            {mixedPct >= 10 ? `${mixedPct}%` : ''}
          </div>
        )}
        {noPct > 0 && (
          <div
            style={{ width: `${noPct}%` }}
            className="bg-rose-500 flex items-center justify-center transition-all"
            title={`No (Refutes): ${noPct}%`}
          >
            {noPct >= 10 ? `${noPct}%` : ''}
          </div>
        )}
      </div>

      <div className="flex items-center gap-6 text-xs">
        <span className="flex items-center gap-1.5">
          <span className="w-3 h-3 rounded-full bg-emerald-500 inline-block" />
          <strong>Yes (Supports):</strong> {yesPct}%
        </span>
        <span className="flex items-center gap-1.5">
          <span className="w-3 h-3 rounded-full bg-amber-400 inline-block" />
          <strong>Mixed:</strong> {mixedPct}%
        </span>
        <span className="flex items-center gap-1.5">
          <span className="w-3 h-3 rounded-full bg-rose-500 inline-block" />
          <strong>No (Refutes):</strong> {noPct}%
        </span>
      </div>
    </div>
  );
};
