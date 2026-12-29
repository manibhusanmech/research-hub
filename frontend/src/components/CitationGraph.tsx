import cytoscape from 'cytoscape';
import { Maximize2, ZoomIn, ZoomOut } from 'lucide-react';
import React, { useEffect, useRef, useState } from 'react';

const CLUSTER_COLORS = [
  '#4f46e5',
  '#0ea5e9',
  '#10b981',
  '#f59e0b',
  '#ec4899',
  '#8b5cf6',
  '#ef4444',
  '#14b8a6',
];

interface CitationGraphProps {
  nodes: any[];
  edges: any[];
  networkType: string;
}

export const CitationGraph: React.FC<CitationGraphProps> = ({ nodes, edges, networkType }) => {
  const containerRef = useRef<HTMLDivElement>(null);
  const cyRef = useRef<cytoscape.Core | null>(null);
  const [selected, setSelected] = useState<any | null>(null);

  useEffect(() => {
    if (!containerRef.current) return;
    if (cyRef.current) {
      cyRef.current.destroy();
    }

    const cy = cytoscape({
      container: containerRef.current,
      elements: [...nodes, ...edges],
      style: [
        {
          selector: 'node',
          style: {
            'background-color': (ele: any) =>
              CLUSTER_COLORS[(ele.data('cluster') || 0) % CLUSTER_COLORS.length],
            label: 'data(label)',
            width: 'data(size)',
            height: 'data(size)',
            'font-size': '10px',
            'text-valign': 'bottom',
            'text-margin-y': 4,
            color: '#1e293b',
            'text-wrap': 'wrap',
            'text-max-width': '110px',
            'border-width': 2,
            'border-color': '#ffffff',
          },
        },
        {
          selector: 'edge',
          style: {
            width: (ele: any) => Math.min(5, Math.max(1, ele.data('weight') || 1)),
            'line-color': '#cbd5e1',
            'target-arrow-color': '#94a3b8',
            'target-arrow-shape': networkType === 'citation' ? 'triangle' : 'none',
            'curve-style': 'bezier',
          },
        },
        {
          selector: 'node:selected',
          style: {
            'border-color': '#0f172a',
            'border-width': 3,
          },
        },
      ],
      layout: {
        name: nodes.length > 0 ? 'cose' : 'grid',
        animate: false,
        padding: 30,
      } as any,
    });

    cy.on('tap', 'node', (evt) => {
      setSelected(evt.target.data());
    });

    cyRef.current = cy;
    return () => {
      cy.destroy();
    };
  }, [nodes, edges, networkType]);

  return (
    <div className="relative border border-slate-200 rounded-xl bg-white overflow-hidden">
      <div className="absolute top-3 right-3 z-10 flex items-center gap-1 bg-white/90 backdrop-blur border border-slate-200 rounded-lg p-1 shadow-sm">
        <button
          onClick={() => cyRef.current?.zoom((cyRef.current.zoom() || 1) * 1.2)}
          className="p-1.5 hover:bg-slate-100 rounded text-slate-600"
          title="Zoom in"
        >
          <ZoomIn className="w-4 h-4" />
        </button>
        <button
          onClick={() => cyRef.current?.zoom((cyRef.current.zoom() || 1) * 0.8)}
          className="p-1.5 hover:bg-slate-100 rounded text-slate-600"
          title="Zoom out"
        >
          <ZoomOut className="w-4 h-4" />
        </button>
        <button
          onClick={() => cyRef.current?.fit(undefined, 30)}
          className="p-1.5 hover:bg-slate-100 rounded text-slate-600"
          title="Fit graph"
        >
          <Maximize2 className="w-4 h-4" />
        </button>
      </div>

      {nodes.length === 0 ? (
        <div className="h-[420px] flex items-center justify-center text-sm text-slate-400">
          Import papers into this project to visualize the {networkType} network.
        </div>
      ) : (
        <div ref={containerRef} className="w-full h-[420px]" />
      )}

      {selected && (
        <div className="border-t border-slate-200 bg-slate-50 px-4 py-2.5 text-xs flex items-center justify-between">
          <div>
            <span className="font-semibold text-slate-800">{selected.full_title}</span>
            <span className="ml-3 text-slate-500">
              Degree: {selected.degree} • Cluster #{selected.cluster + 1}
              {selected.year ? ` • ${selected.year}` : ''}
            </span>
          </div>
          <button onClick={() => setSelected(null)} className="text-slate-400 hover:text-slate-700">
            Dismiss
          </button>
        </div>
      )}
    </div>
  );
};
