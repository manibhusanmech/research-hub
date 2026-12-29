import { X } from 'lucide-react';
import React from 'react';

interface PdfViewerProps {
  paperId: number | null;
  title?: string;
  onClose: () => void;
}

export const PdfViewer: React.FC<PdfViewerProps> = ({ paperId, title, onClose }) => {
  if (!paperId) return null;
  const apiBase = import.meta.env.VITE_API_URL || '/api';

  return (
    <div className="fixed inset-0 z-50 bg-slate-900/60 backdrop-blur-sm flex items-center justify-center p-4">
      <div className="bg-white rounded-2xl shadow-xl w-full max-w-5xl h-[85vh] flex flex-col overflow-hidden">
        <div className="px-4 py-3 border-b border-slate-200 flex items-center justify-between">
          <h3 className="text-sm font-semibold text-slate-900 truncate">{title || `Paper #${paperId}`}</h3>
          <button
            onClick={onClose}
            className="p-1.5 rounded-lg hover:bg-slate-100 text-slate-500"
          >
            <X className="w-4 h-4" />
          </button>
        </div>
        <iframe
          src={`${apiBase}/discovery/papers/${paperId}/pdf`}
          className="flex-1 w-full border-0"
          title="PDF Viewer"
        />
      </div>
    </div>
  );
};
