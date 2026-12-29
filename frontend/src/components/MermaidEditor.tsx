import { Download } from 'lucide-react';
import mermaid from 'mermaid';
import React, { useEffect, useRef, useState } from 'react';

mermaid.initialize({ startOnLoad: false, theme: 'default', securityLevel: 'loose' });

interface MermaidEditorProps {
  code: string;
  onChange: (code: string) => void;
}

export const MermaidEditor: React.FC<MermaidEditorProps> = ({ code, onChange }) => {
  const previewRef = useRef<HTMLDivElement>(null);
  const [svgHtml, setSvgHtml] = useState('');
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    const renderDiagram = async () => {
      try {
        const id = `mmd_${Date.now()}`;
        const { svg } = await mermaid.render(id, code);
        if (active) {
          setSvgHtml(svg);
          setError(null);
        }
      } catch (err: any) {
        if (active) {
          setError(err?.message || 'Invalid Mermaid syntax');
        }
      }
    };
    renderDiagram();
    return () => {
      active = false;
    };
  }, [code]);

  const exportSvg = () => {
    const blob = new Blob([svgHtml], { type: 'image/svg+xml;charset=utf-8' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = 'diagram.svg';
    a.click();
    URL.revokeObjectURL(url);
  };

  const exportPng = () => {
    const svgEl = previewRef.current?.querySelector('svg');
    if (!svgEl) return;
    const serializer = new XMLSerializer();
    const svgStr = serializer.serializeToString(svgEl);
    const img = new Image();
    img.onload = () => {
      const canvas = document.createElement('canvas');
      canvas.width = img.width * 2 || 1200;
      canvas.height = img.height * 2 || 800;
      const ctx = canvas.getContext('2d');
      if (!ctx) return;
      ctx.fillStyle = '#ffffff';
      ctx.fillRect(0, 0, canvas.width, canvas.height);
      ctx.drawImage(img, 0, 0, canvas.width, canvas.height);
      const pngUrl = canvas.toDataURL('image/png');
      const a = document.createElement('a');
      a.href = pngUrl;
      a.download = 'diagram.png';
      a.click();
    };
    img.src = 'data:image/svg+xml;base64,' + btoa(unescape(encodeURIComponent(svgStr)));
  };

  return (
    <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
      <div className="flex flex-col border border-slate-200 rounded-xl bg-white overflow-hidden">
        <div className="px-4 py-2.5 bg-slate-50 border-b border-slate-200 text-xs font-semibold text-slate-700">
          Mermaid Code
        </div>
        <textarea
          value={code}
          onChange={(e) => onChange(e.target.value)}
          className="flex-1 min-h-[420px] p-4 font-mono text-xs text-slate-800 focus:outline-none resize-none"
          spellCheck={false}
        />
      </div>

      <div className="flex flex-col border border-slate-200 rounded-xl bg-white overflow-hidden">
        <div className="px-4 py-2 bg-slate-50 border-b border-slate-200 flex items-center justify-between">
          <span className="text-xs font-semibold text-slate-700">Live Preview</span>
          <div className="flex items-center gap-2">
            <button
              onClick={exportSvg}
              disabled={!svgHtml}
              className="inline-flex items-center gap-1 px-2.5 py-1 text-xs bg-white border border-slate-200 rounded-lg hover:bg-slate-50"
            >
              <Download className="w-3.5 h-3.5" /> SVG
            </button>
            <button
              onClick={exportPng}
              disabled={!svgHtml}
              className="inline-flex items-center gap-1 px-2.5 py-1 text-xs bg-indigo-600 text-white rounded-lg hover:bg-indigo-500"
            >
              <Download className="w-3.5 h-3.5" /> PNG
            </button>
          </div>
        </div>
        <div className="flex-1 min-h-[420px] p-4 overflow-auto flex items-center justify-center">
          {error ? (
            <div className="text-xs text-rose-600 bg-rose-50 border border-rose-200 rounded-lg p-3">
              {error}
            </div>
          ) : (
            <div ref={previewRef} dangerouslySetInnerHTML={{ __html: svgHtml }} />
          )}
        </div>
      </div>
    </div>
  );
};
