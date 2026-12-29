import React, { useState } from 'react';
import { ExtractionRow } from '../api/client';

interface ExtractionTableProps {
  columns: string[];
  rows: ExtractionRow[];
}

export const ExtractionTable: React.FC<ExtractionTableProps> = ({ columns, rows }) => {
  const [activeQuote, setActiveQuote] = useState<{
    paperTitle: string;
    column: string;
    quote: string;
    page: number | null;
  } | null>(null);

  if (rows.length === 0) {
    return (
      <div className="border border-dashed border-slate-300 rounded-xl p-8 text-center text-sm text-slate-500 bg-white">
        No extractions yet. Run <strong>Extract Structured Table</strong> to populate Elicit-style columns for your included papers.
      </div>
    );
  }

  return (
    <div className="space-y-3">
      <div className="overflow-x-auto border border-slate-200 rounded-xl bg-white shadow-sm">
        <table className="min-w-full divide-y divide-slate-200 text-xs">
          <thead className="bg-slate-50">
            <tr>
              <th className="px-4 py-3 text-left font-semibold text-slate-700 min-w-[240px]">Paper</th>
              {columns.map((col) => (
                <th key={col} className="px-4 py-3 text-left font-semibold text-slate-700 min-w-[180px]">
                  {col}
                </th>
              ))}
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100">
            {rows.map((row) => (
              <tr key={row.paper_id} className="hover:bg-slate-50/70 align-top">
                <td className="px-4 py-3">
                  <div className="font-medium text-slate-900">{row.title}</div>
                  <div className="text-[11px] text-slate-400 mt-0.5">
                    {row.year || 'n.d.'} {row.doi ? `• ${row.doi}` : ''}
                  </div>
                </td>
                {columns.map((col) => {
                  const cell = row.cells[col];
                  return (
                    <td key={col} className="px-4 py-3 text-slate-700">
                      {cell ? (
                        <div>
                          <div className="leading-relaxed">{cell.value}</div>
                          {cell.quote && (
                            <button
                              onClick={() =>
                                setActiveQuote({
                                  paperTitle: row.title,
                                  column: col,
                                  quote: cell.quote,
                                  page: cell.page_number,
                                })
                              }
                              className="mt-1 text-[11px] text-indigo-600 hover:underline"
                            >
                              View quote {cell.page_number ? `(p.${cell.page_number})` : ''}
                            </button>
                          )}
                        </div>
                      ) : (
                        <span className="text-slate-300">—</span>
                      )}
                    </td>
                  );
                })}
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      {activeQuote && (
        <div className="bg-indigo-50 border border-indigo-200 rounded-xl p-4 text-xs">
          <div className="flex items-center justify-between mb-1">
            <span className="font-semibold text-indigo-900">
              {activeQuote.column} — {activeQuote.paperTitle}
              {activeQuote.page ? ` (Page ${activeQuote.page})` : ''}
            </span>
            <button onClick={() => setActiveQuote(null)} className="text-indigo-600 hover:underline">
              Close
            </button>
          </div>
          <blockquote className="italic text-indigo-950 border-l-2 border-indigo-400 pl-3 py-0.5">
            "{activeQuote.quote}"
          </blockquote>
        </div>
      )}
    </div>
  );
};
