import { CheckCircle2, KeyRound, PlugZap, XCircle } from 'lucide-react';
import React, { useEffect, useState } from 'react';
import { api } from '../api/client';

const PRESETS = [
  {
    name: 'OpenAI',
    base_url: 'https://api.openai.com/v1',
    model_name: 'gpt-4o-mini',
    embedding_model: 'text-embedding-3-small',
  },
  {
    name: 'OpenRouter',
    base_url: 'https://openrouter.ai/api/v1',
    model_name: 'openai/gpt-4o-mini',
    embedding_model: 'openai/text-embedding-3-small',
  },
  {
    name: 'Gemini (OpenAI-compat)',
    base_url: 'https://generativelanguage.googleapis.com/v1beta/openai/',
    model_name: 'gemini-2.0-flash',
    embedding_model: 'text-embedding-004',
  },
  {
    name: 'Groq',
    base_url: 'https://api.groq.com/openai/v1',
    model_name: 'llama-3.3-70b-versatile',
    embedding_model: 'text-embedding-3-small',
  },
  {
    name: 'DeepSeek',
    base_url: 'https://api.deepseek.com/v1',
    model_name: 'deepseek-chat',
    embedding_model: 'text-embedding-3-small',
  },
];

export const Settings: React.FC = () => {
  const [baseUrl, setBaseUrl] = useState('https://api.openai.com/v1');
  const [apiKey, setApiKey] = useState('');
  const [maskedKey, setMaskedKey] = useState('');
  const [modelName, setModelName] = useState('gpt-4o-mini');
  const [embeddingModel, setEmbeddingModel] = useState('text-embedding-3-small');
  const [temperature, setTemperature] = useState(0.2);
  const [saving, setSaving] = useState(false);
  const [testing, setTesting] = useState(false);
  const [testResult, setTestResult] = useState<{
    ok: boolean;
    model?: string;
    latency_ms?: number;
    reply?: string;
    error?: string;
  } | null>(null);
  const [savedNotice, setSavedNotice] = useState(false);

  useEffect(() => {
    api.getLLMSettings().then((s) => {
      setBaseUrl(s.base_url);
      setMaskedKey(s.api_key_masked);
      setModelName(s.model_name);
      setEmbeddingModel(s.embedding_model);
      setTemperature(s.temperature);
    });
  }, []);

  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault();
    setSaving(true);
    setSavedNotice(false);
    try {
      const updated = await api.updateLLMSettings({
        base_url: baseUrl,
        api_key: apiKey || undefined,
        model_name: modelName,
        embedding_model: embeddingModel,
        temperature,
      });
      setMaskedKey(updated.api_key_masked);
      setApiKey('');
      setSavedNotice(true);
    } finally {
      setSaving(false);
    }
  };

  const handleTest = async () => {
    setTesting(true);
    setTestResult(null);
    try {
      const res = await api.testLLM();
      setTestResult(res);
    } finally {
      setTesting(false);
    }
  };

  return (
    <div className="max-w-2xl space-y-6">
      <div>
        <h2 className="text-xl font-bold text-slate-900">LLM Gateway Settings</h2>
        <p className="text-sm text-slate-500">
          Configure any OpenAI-compatible API endpoint. API keys are encrypted at rest with Fernet AES before persisting in PostgreSQL.
        </p>
      </div>

      {/* Quick Presets */}
      <div className="flex flex-wrap gap-2">
        {PRESETS.map((p) => (
          <button
            key={p.name}
            type="button"
            onClick={() => {
              setBaseUrl(p.base_url);
              setModelName(p.model_name);
              setEmbeddingModel(p.embedding_model);
            }}
            className="px-3 py-1.5 text-xs font-medium bg-white border border-slate-200 rounded-lg hover:bg-slate-50"
          >
            {p.name}
          </button>
        ))}
      </div>

      <form onSubmit={handleSave} className="bg-white border border-slate-200 rounded-xl p-5 shadow-sm space-y-4">
        <div>
          <label className="block text-xs font-semibold text-slate-700 mb-1">Base URL</label>
          <input
            type="url"
            value={baseUrl}
            onChange={(e) => setBaseUrl(e.target.value)}
            required
            className="w-full px-3 py-2 text-sm border border-slate-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-indigo-500"
          />
        </div>

        <div>
          <label className="block text-xs font-semibold text-slate-700 mb-1 flex items-center gap-1">
            <KeyRound className="w-3.5 h-3.5" /> API Key {maskedKey && <span className="text-slate-400 font-normal">(Current: {maskedKey})</span>}
          </label>
          <input
            type="password"
            value={apiKey}
            onChange={(e) => setApiKey(e.target.value)}
            placeholder={maskedKey ? 'Leave blank to keep existing key' : 'sk-...'}
            className="w-full px-3 py-2 text-sm border border-slate-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-indigo-500"
          />
        </div>

        <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1">Model Name</label>
            <input
              type="text"
              value={modelName}
              onChange={(e) => setModelName(e.target.value)}
              required
              className="w-full px-3 py-2 text-sm border border-slate-300 rounded-lg"
            />
          </div>
          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1">Embedding Model</label>
            <input
              type="text"
              value={embeddingModel}
              onChange={(e) => setEmbeddingModel(e.target.value)}
              required
              className="w-full px-3 py-2 text-sm border border-slate-300 rounded-lg"
            />
          </div>
        </div>

        <div>
          <label className="block text-xs font-semibold text-slate-700 mb-1">
            Temperature ({temperature})
          </label>
          <input
            type="range"
            min={0}
            max={1}
            step={0.05}
            value={temperature}
            onChange={(e) => setTemperature(parseFloat(e.target.value))}
            className="w-full"
          />
        </div>

        <div className="flex flex-wrap items-center gap-3 pt-2">
          <button
            type="submit"
            disabled={saving}
            className="px-4 py-2 text-sm font-medium bg-indigo-600 hover:bg-indigo-500 text-white rounded-lg disabled:opacity-50"
          >
            {saving ? 'Saving...' : 'Save Settings'}
          </button>
          <button
            type="button"
            onClick={handleTest}
            disabled={testing}
            className="inline-flex items-center gap-1.5 px-4 py-2 text-sm font-medium bg-slate-900 hover:bg-slate-800 text-white rounded-lg disabled:opacity-50"
          >
            <PlugZap className="w-4 h-4" /> {testing ? 'Testing...' : 'Test Connection'}
          </button>
          {savedNotice && <span className="text-xs text-emerald-700 font-medium">Settings saved!</span>}
        </div>
      </form>

      {testResult && (
        <div
          className={`p-4 rounded-xl border text-xs flex items-start gap-2.5 ${
            testResult.ok
              ? 'bg-emerald-50 border-emerald-200 text-emerald-900'
              : 'bg-rose-50 border-rose-200 text-rose-900'
          }`}
        >
          {testResult.ok ? (
            <CheckCircle2 className="w-4 h-4 text-emerald-600 shrink-0 mt-0.5" />
          ) : (
            <XCircle className="w-4 h-4 text-rose-600 shrink-0 mt-0.5" />
          )}
          <div>
            {testResult.ok ? (
              <>
                <div className="font-semibold">Connection successful!</div>
                <div>
                  Model: {testResult.model} • Latency: {testResult.latency_ms} ms • Reply: "{testResult.reply}"
                </div>
              </>
            ) : (
              <>
                <div className="font-semibold">Connection failed</div>
                <div>{testResult.error}</div>
              </>
            )}
          </div>
        </div>
      )}
    </div>
  );
};
