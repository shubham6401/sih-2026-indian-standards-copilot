import React, { useState, useEffect } from 'react';
import {
  Cpu,
  Search,
  BarChart3,
  ShieldCheck,
  AlertTriangle,
  FileText,
  Workflow,
  CheckCircle2,
  Loader2,
  Database
} from 'lucide-react';
import { Button } from '../components/common/Button';
import { Badge } from '../components/common/Badge';
import { api } from '../services/api';

export const AiLabAndExperimentsPage = () => {
  const [activeTab, setActiveTab] = useState('workbench');
  const [capabilities, setCapabilities] = useState(null);
  const [experiments, setExperiments] = useState(null);
  const [loadingExp, setLoadingExp] = useState(true);

  const [query, setQuery] = useState(
    'transient overvoltage suppression and dust-water ingress sealing for outdoor roadway illumination fixtures'
  );
  const [searchMode, setSearchMode] = useState('hybrid');
  const [humanApprovedExport, setHumanApprovedExport] = useState(false);
  const [running, setRunning] = useState(false);
  const [runError, setRunError] = useState('');

  const [retrievalRes, setRetrievalRes] = useState(null);
  const [mlRes, setMlRes] = useState(null);
  const [ragRes, setRagRes] = useState(null);
  const [agentRes, setAgentRes] = useState(null);

  useEffect(() => {
    Promise.allSettled([api.getAiCapabilities(), api.getAiExperiments()]).then(
      ([capR, expR]) => {
        if (capR.status === 'fulfilled') setCapabilities(capR.value);
        if (expR.status === 'fulfilled') setExperiments(expR.value);
        setLoadingExp(false);
      }
    );
  }, []);

  const handleRunWorkbench = async (e) => {
    e.preventDefault();
    if (!query.trim()) return;
    setRunning(true);
    setRunError('');

    const customGeminiKey = localStorage.getItem('is_custom_gemini_key') || undefined;

    const [ret, cls, rag, agt] = await Promise.allSettled([
      api.semanticSearchStandards({ query: query.trim(), topK: 5, mode: searchMode }),
      api.classifyProcurementText(query.trim()),
      api.queryGroundedRag({ query: query.trim(), topK: 4, chunkTopK: 3, geminiApiKey: customGeminiKey }),
      api.runAgentWorkflow({
        query: query.trim(),
        humanApprovedExport,
        geminiApiKey: customGeminiKey
      })
    ]);

    setRetrievalRes(ret.status === 'fulfilled' ? ret.value : null);
    setMlRes(cls.status === 'fulfilled' ? cls.value : { unavailable: true, message: cls.reason?.message });
    setRagRes(rag.status === 'fulfilled' ? rag.value : null);
    setAgentRes(agt.status === 'fulfilled' ? agt.value : { unavailable: true, message: agt.reason?.message });

    if (ret.status === 'rejected' && rag.status === 'rejected') {
      setRunError('Failed to execute AI pipeline.');
    }
    setRunning(false);
  };

  const pySvc = capabilities?.pythonService;
  const retrievalExp = experiments?.experiments?.retrieval;
  const mlExp = experiments?.experiments?.classification_and_anomaly;
  const pytorchExp = experiments?.experiments?.pytorch_probe;
  const ragExp = experiments?.experiments?.rag;

  return (
    <div className="space-y-6 max-w-6xl mx-auto animate-fade-in pb-12">
      {/* Header */}
      <div className="pb-4 border-b border-slate-200 flex flex-col md:flex-row md:items-center justify-between gap-3">
        <div>
          <div className="flex items-center gap-2 mb-1">
            <span className="text-[10px] font-bold uppercase tracking-wider text-gov-800 bg-gov-50 px-2 py-0.5 rounded border border-gov-200">
              AI & Data Engineering Lab
            </span>
            <Badge variant={pySvc?.available ? 'success' : 'warning'} size="xs">
              {pySvc?.available ? 'Python FastAPI + FAISS Online' : 'Python Service Offline (JS Fallback Active)'}
            </Badge>
          </div>
          <h1 className="text-xl sm:text-2xl font-bold text-slate-900 tracking-tight">
            Semantic Retrieval, ML Classification, RAG & Benchmarks
          </h1>
          <p className="text-xs text-slate-500 mt-0.5">
            Live inspection separating Lexical Keywords, FAISS Semantic Similarity, Scikit-learn Probabilities, and Grounded Citations.
          </p>
        </div>

        <div className="flex items-center gap-2">
          <button
            type="button"
            onClick={() => setActiveTab('workbench')}
            className={`px-3 py-1.5 rounded-md text-xs font-bold cursor-pointer border ${
              activeTab === 'workbench'
                ? 'bg-gov-700 text-white border-gov-800'
                : 'bg-white text-slate-700 border-slate-200 hover:bg-slate-50'
            }`}
          >
            Live AI Workbench
          </button>
          <button
            type="button"
            onClick={() => setActiveTab('benchmarks')}
            className={`px-3 py-1.5 rounded-md text-xs font-bold cursor-pointer border ${
              activeTab === 'benchmarks'
                ? 'bg-gov-700 text-white border-gov-800'
                : 'bg-white text-slate-700 border-slate-200 hover:bg-slate-50'
            }`}
          >
            Verified Experiments
          </button>
        </div>
      </div>

      {/* Runtime Capability Strip */}
      {capabilities && (
        <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 text-xs">
          <div className="p-3 bg-white rounded-lg border border-slate-200">
            <span className="text-[10px] font-bold uppercase text-slate-400 block">Standards Corpus</span>
            <span className="text-base font-bold text-slate-900">{capabilities.standardsCount} Verified BIS</span>
          </div>
          <div className="p-3 bg-white rounded-lg border border-slate-200">
            <span className="text-[10px] font-bold uppercase text-slate-400 block">Semantic Index</span>
            <span className="text-base font-bold text-slate-900">
              {pySvc?.available ? 'FAISS (MiniLM-L6-v2)' : 'Fallback Only'}
            </span>
          </div>
          <div className="p-3 bg-white rounded-lg border border-slate-200">
            <span className="text-[10px] font-bold uppercase text-slate-400 block">ML Classifier</span>
            <span className="text-base font-bold text-slate-900">
              {pySvc?.ml_classification?.available ? 'TF-IDF + LogReg' : 'Offline'}
            </span>
          </div>
          <div className="p-3 bg-white rounded-lg border border-slate-200">
            <span className="text-[10px] font-bold uppercase text-slate-400 block">Document OCR</span>
            <span className="text-base font-bold text-slate-900">
              {pySvc?.ocr?.available ? 'Tesseract Ready' : 'Unavailable (PDF Text)'}
            </span>
          </div>
        </div>
      )}

      {activeTab === 'workbench' && (
        <div className="space-y-5">
          <form onSubmit={handleRunWorkbench} className="bg-white rounded-lg border border-slate-200 p-4 space-y-3 shadow-2xs">
            <label className="block text-xs font-bold text-slate-800">
              Procurement Requirement or Paraphrased Query
            </label>
            <textarea
              rows={3}
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              className="w-full p-2.5 text-xs rounded-md border border-slate-300 focus:outline-none focus:ring-2 focus:ring-gov-500"
              placeholder="Enter technical specifications, tender clause, or out-of-domain test query..."
            />

            <div className="flex flex-wrap items-center justify-between gap-3">
              <div className="flex flex-wrap items-center gap-3 text-xs">
                <div className="flex items-center gap-1.5">
                  <span className="font-semibold text-slate-600">Retrieval Mode:</span>
                  <select
                    value={searchMode}
                    onChange={(e) => setSearchMode(e.target.value)}
                    className="px-2 py-1 rounded border border-slate-300 bg-white text-xs font-semibold"
                  >
                    <option value="hybrid">Hybrid (FAISS + TF-IDF)</option>
                    <option value="semantic">Dense Semantic (FAISS)</option>
                    <option value="tfidf">Sparse TF-IDF</option>
                    <option value="keyword">Keyword Baseline</option>
                  </select>
                </div>

                <label className="inline-flex items-center gap-1.5 text-slate-700 cursor-pointer">
                  <input
                    type="checkbox"
                    checked={humanApprovedExport}
                    onChange={(e) => setHumanApprovedExport(e.target.checked)}
                    className="rounded border-slate-300"
                  />
                  <span>Human Approval for Formal Report Export</span>
                </label>
              </div>

              <Button type="submit" size="sm" variant="primary" disabled={running} icon={running ? Loader2 : Search}>
                {running ? 'Running Pipeline...' : 'Run Retrieval, ML, RAG & Agent'}
              </Button>
            </div>
            {runError && <p className="text-xs text-rose-700 font-semibold">{runError}</p>}
          </form>

          {/* Results Grid */}
          {(retrievalRes || mlRes || ragRes || agentRes) && (
            <div className="grid grid-cols-1 lg:grid-cols-2 gap-5">
              {/* 1. ML Prediction Card */}
              <div className="bg-white rounded-lg border border-slate-200 p-4 space-y-3">
                <div className="flex items-center justify-between border-b border-slate-100 pb-2">
                  <h3 className="text-xs font-bold uppercase tracking-wider text-slate-900 flex items-center gap-1.5">
                    <Cpu className="w-4 h-4 text-gov-700" />
                    <span>Supervised ML Prediction (Scikit-learn)</span>
                  </h3>
                  <Badge variant="primary" size="xs">Model Probability</Badge>
                </div>

                {mlRes?.unavailable ? (
                  <p className="text-xs text-amber-800 bg-amber-50 p-2.5 rounded border border-amber-200">
                    {mlRes.message}
                  </p>
                ) : mlRes ? (
                  <div className="space-y-2.5 text-xs">
                    <div className="flex items-center justify-between">
                      <span className="text-slate-600">Predicted Domain:</span>
                      <span className="font-bold text-slate-900">{mlRes.predicted_domain}</span>
                    </div>
                    <div className="flex items-center justify-between">
                      <span className="text-slate-600">Classifier Probability ({mlRes.model_name}):</span>
                      <span className="font-mono font-bold text-gov-800">
                        {(mlRes.confidence_probability * 100).toFixed(1)}% {mlRes.uncertain ? '(Uncertain)' : ''}
                      </span>
                    </div>
                    <div className="flex items-center justify-between">
                      <span className="text-slate-600">Completeness Ratio:</span>
                      <span className="font-mono font-bold">
                        {(mlRes.anomaly_assessment?.completeness_ratio * 100).toFixed(0)}%
                        {mlRes.anomaly_assessment?.is_underspecified_sparse ? ' • Underspecified' : ' • Sufficient'}
                      </span>
                    </div>
                    <p className="text-[11px] text-slate-500 bg-slate-50 p-2 rounded border border-slate-200">
                      {mlRes.anomaly_assessment?.interpretation}
                    </p>
                  </div>
                ) : null}
              </div>

              {/* 2. Grounded RAG & Abstention Card */}
              <div className="bg-white rounded-lg border border-slate-200 p-4 space-y-3">
                <div className="flex items-center justify-between border-b border-slate-100 pb-2">
                  <h3 className="text-xs font-bold uppercase tracking-wider text-slate-900 flex items-center gap-1.5">
                    <ShieldCheck className="w-4 h-4 text-emerald-700" />
                    <span>Grounded RAG & Citations</span>
                  </h3>
                  {ragRes && (
                    <Badge variant={ragRes.abstained ? 'warning' : 'success'} size="xs">
                      {ragRes.mode} (max cosine: {ragRes.max_semantic_score})
                    </Badge>
                  )}
                </div>

                {ragRes && (
                  <div className="space-y-2.5 text-xs">
                    <p className="text-slate-800 whitespace-pre-line leading-relaxed bg-slate-50 p-2.5 rounded border border-slate-200">
                      {ragRes.answer}
                    </p>
                    {ragRes.missing_evidence?.length > 0 && (
                      <div className="text-[11px] text-amber-900 bg-amber-50 p-2 rounded border border-amber-200">
                        <strong>Missing Evidence:</strong> {ragRes.missing_evidence.join(' • ')}
                      </div>
                    )}
                    {ragRes.citations?.length > 0 && (
                      <div className="space-y-1">
                        <span className="text-[10px] font-bold uppercase text-slate-500">Retrieved Citations:</span>
                        {ragRes.citations.slice(0, 4).map((c, idx) => (
                          <div key={idx} className="text-[11px] p-1.5 rounded bg-white border border-slate-200">
                            <span className="font-mono font-bold text-gov-800">
                              {c.source_id}{c.page_number ? ` (Page ${c.page_number})` : ''}
                            </span>
                            <span className="text-slate-400 ml-2">cos={c.semantic_score}</span>
                            <p className="text-slate-600 truncate mt-0.5">{c.excerpt}</p>
                          </div>
                        ))}
                      </div>
                    )}
                  </div>
                )}
              </div>

              {/* 3. Semantic vs Lexical Retrieval Scores */}
              <div className="bg-white rounded-lg border border-slate-200 p-4 space-y-3">
                <div className="flex items-center justify-between border-b border-slate-100 pb-2">
                  <h3 className="text-xs font-bold uppercase tracking-wider text-slate-900 flex items-center gap-1.5">
                    <Database className="w-4 h-4 text-gov-700" />
                    <span>Retrieval Ranking (Similarity Scores)</span>
                  </h3>
                  {retrievalRes && (
                    <Badge variant="secondary" size="xs">
                      {retrievalRes.mode} • {retrievalRes.latency_ms} ms
                    </Badge>
                  )}
                </div>

                {retrievalRes?.results?.map((r) => (
                  <div key={r.standard_number} className="p-2.5 rounded border border-slate-200 text-xs space-y-1">
                    <div className="flex items-center justify-between gap-2">
                      <span className="font-mono font-bold text-slate-900">{r.standard_number}</span>
                      <span className="text-[10px] font-mono text-slate-600">
                        hybrid={r.hybrid_score} | cos={r.semantic_score} | tfidf={r.tfidf_score} | kw={r.keyword_score}
                      </span>
                    </div>
                    <p className="text-slate-700 font-medium">{r.title}</p>
                  </div>
                ))}
              </div>

              {/* 4. LangGraph Agent Execution Trace */}
              <div className="bg-white rounded-lg border border-slate-200 p-4 space-y-3">
                <div className="flex items-center justify-between border-b border-slate-100 pb-2">
                  <h3 className="text-xs font-bold uppercase tracking-wider text-slate-900 flex items-center gap-1.5">
                    <Workflow className="w-4 h-4 text-gov-700" />
                    <span>LangGraph Agent Trace & Approval Gate</span>
                  </h3>
                  {agentRes && !agentRes.unavailable && (
                    <Badge variant={agentRes.status === 'completed' ? 'success' : 'warning'} size="xs">
                      {agentRes.status}
                    </Badge>
                  )}
                </div>

                {agentRes?.unavailable ? (
                  <p className="text-xs text-amber-800 bg-amber-50 p-2.5 rounded border border-amber-200">
                    {agentRes.message}
                  </p>
                ) : agentRes ? (
                  <div className="space-y-2 text-xs">
                    {agentRes.agent_trace?.map((t) => (
                      <div key={t.step} className="p-2 rounded bg-slate-50 border border-slate-200 flex items-start justify-between gap-2">
                        <div>
                          <span className="font-mono font-bold text-gov-800">Step {t.step}: {t.node}</span>
                          <p className="text-[11px] text-slate-600">{t.tool} — {t.summary}</p>
                        </div>
                        <span className="text-[10px] font-mono text-slate-500 shrink-0">{t.latency_ms}ms</span>
                      </div>
                    ))}
                    {agentRes.clarification_questions?.length > 0 && (
                      <div className="p-2 bg-amber-50 border border-amber-200 rounded text-[11px] text-amber-900">
                        <strong>Clarification Required:</strong> {agentRes.clarification_questions.join(' ')}
                      </div>
                    )}
                    {agentRes.version_alerts?.length > 0 && (
                      <div className="p-2 bg-rose-50 border border-rose-200 rounded text-[11px] text-rose-900">
                        <strong>Outdated Reference:</strong> {agentRes.version_alerts.map(a => `${a.cited} -> ${a.recommended_replacement}`).join('; ')}
                      </div>
                    )}
                  </div>
                ) : null}
              </div>
            </div>
          )}
        </div>
      )}

      {activeTab === 'benchmarks' && (
        <div className="space-y-5">
          {loadingExp ? (
            <div className="p-8 text-center text-xs text-slate-500">Loading verified experiment JSON artifacts...</div>
          ) : (
            <>
              {/* Retrieval Benchmark Table */}
              {retrievalExp && (
                <div className="bg-white rounded-lg border border-slate-200 p-5 space-y-3">
                  <div className="flex items-center justify-between">
                    <h3 className="text-sm font-bold text-slate-900 flex items-center gap-2">
                      <BarChart3 className="w-4 h-4 text-gov-700" />
                      <span>Retrieval Evaluation ({retrievalExp.dataset.eval_queries} Verified Queries, {retrievalExp.dataset.corpus_standards} BIS Standards)</span>
                    </h3>
                    <span className="text-[11px] font-mono text-slate-500">{retrievalExp.dataset.embedding_model}</span>
                  </div>
                  <div className="overflow-x-auto">
                    <table className="w-full text-xs text-left border-collapse">
                      <thead>
                        <tr className="border-b border-slate-200 text-slate-500 uppercase text-[10px]">
                          <th className="py-2 pr-3">Method</th>
                          <th className="py-2 px-3">P@1</th>
                          <th className="py-2 px-3">Recall@3</th>
                          <th className="py-2 px-3">Recall@5</th>
                          <th className="py-2 px-3">MRR</th>
                          <th className="py-2 px-3">NDCG@5</th>
                          <th className="py-2 px-3">Paraphrase MRR</th>
                          <th className="py-2 pl-3">Latency (ms)</th>
                        </tr>
                      </thead>
                      <tbody className="divide-y divide-slate-100 font-mono">
                        {retrievalExp.results.map((r) => (
                          <tr key={r.mode} className={r.mode === 'hybrid' ? 'bg-emerald-50/50 font-bold' : ''}>
                            <td className="py-2 pr-3 uppercase font-sans font-bold text-slate-900">{r.mode}</td>
                            <td className="py-2 px-3">{r.precision_at_1}</td>
                            <td className="py-2 px-3">{r.recall_at_3}</td>
                            <td className="py-2 px-3">{r.recall_at_5}</td>
                            <td className="py-2 px-3">{r.mrr}</td>
                            <td className="py-2 px-3">{r.ndcg_at_5}</td>
                            <td className="py-2 px-3">{r.paraphrase_mrr}</td>
                            <td className="py-2 pl-3">{r.mean_latency_ms}</td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                  <p className="text-[11px] text-slate-500">
                    {retrievalExp.limitations?.[0]}
                  </p>
                </div>
              )}

              {/* ML Classification Benchmark */}
              {mlExp && (
                <div className="bg-white rounded-lg border border-slate-200 p-5 space-y-3">
                  <div className="flex items-center justify-between">
                    <h3 className="text-sm font-bold text-slate-900">
                      Classification Evaluation (Train/CV n={mlExp.dataset.train_cv_samples}, Held-Out n={mlExp.dataset.heldout_eval_samples})
                    </h3>
                    <Badge variant="primary" size="xs">StratifiedGroupKFold (No Leakage)</Badge>
                  </div>
                  <div className="overflow-x-auto">
                    <table className="w-full text-xs text-left border-collapse">
                      <thead>
                        <tr className="border-b border-slate-200 text-slate-500 uppercase text-[10px]">
                          <th className="py-2 pr-3">Model</th>
                          <th className="py-2 px-3">Group-CV Acc</th>
                          <th className="py-2 px-3">Group-CV Macro F1</th>
                          <th className="py-2 px-3">Held-Out Acc</th>
                          <th className="py-2 px-3">Held-Out Macro F1</th>
                        </tr>
                      </thead>
                      <tbody className="divide-y divide-slate-100 font-mono">
                        {mlExp.model_comparison.map((m) => (
                          <tr key={m.model}>
                            <td className="py-2 pr-3 font-sans font-bold text-slate-900">{m.model}</td>
                            <td className="py-2 px-3">{m.cv_group_accuracy}</td>
                            <td className="py-2 px-3">{m.cv_group_macro_f1}</td>
                            <td className="py-2 px-3">{m.heldout_accuracy}</td>
                            <td className="py-2 px-3">{m.heldout_macro_f1}</td>
                          </tr>
                        ))}
                        {pytorchExp && (
                          <tr className="bg-slate-50">
                            <td className="py-2 pr-3 font-sans font-bold text-slate-800">pytorch_domain_mlp (probe)</td>
                            <td className="py-2 px-3">—</td>
                            <td className="py-2 px-3">val_loss={pytorchExp.best_val_loss}</td>
                            <td className="py-2 px-3">{pytorchExp.heldout_accuracy}</td>
                            <td className="py-2 px-3">{pytorchExp.heldout_macro_f1}</td>
                          </tr>
                        )}
                      </tbody>
                    </table>
                  </div>
                  <p className="text-[11px] text-slate-500">
                    {mlExp.limitations?.[0]}
                  </p>
                </div>
              )}

              {/* RAG Groundedness Benchmark */}
              {ragExp && (
                <div className="bg-white rounded-lg border border-slate-200 p-5 space-y-3">
                  <h3 className="text-sm font-bold text-slate-900">
                    RAG Groundedness & Abstention Evaluation ({ragExp.total_eval_queries} Queries)
                  </h3>
                  <div className="grid grid-cols-2 sm:grid-cols-5 gap-3 text-xs">
                    <div className="p-2.5 bg-slate-50 rounded border border-slate-200">
                      <span className="text-[10px] text-slate-500 block">Citation Correctness</span>
                      <span className="text-lg font-mono font-bold text-emerald-700">{(ragExp.in_domain_citation_correctness * 100).toFixed(0)}%</span>
                    </div>
                    <div className="p-2.5 bg-slate-50 rounded border border-slate-200">
                      <span className="text-[10px] text-slate-500 block">Evidence Coverage</span>
                      <span className="text-lg font-mono font-bold text-emerald-700">{(ragExp.in_domain_evidence_coverage * 100).toFixed(0)}%</span>
                    </div>
                    <div className="p-2.5 bg-slate-50 rounded border border-slate-200">
                      <span className="text-[10px] text-slate-500 block">Unsupported Claim Rate</span>
                      <span className="text-lg font-mono font-bold text-slate-900">{(ragExp.in_domain_unsupported_claim_rate * 100).toFixed(0)}%</span>
                    </div>
                    <div className="p-2.5 bg-slate-50 rounded border border-slate-200">
                      <span className="text-[10px] text-slate-500 block">OOD Abstention Acc</span>
                      <span className="text-lg font-mono font-bold text-gov-800">{(ragExp.out_of_domain_abstention_accuracy * 100).toFixed(0)}%</span>
                    </div>
                    <div className="p-2.5 bg-slate-50 rounded border border-slate-200">
                      <span className="text-[10px] text-slate-500 block">Mean Latency</span>
                      <span className="text-lg font-mono font-bold text-slate-900">{ragExp.mean_latency_ms} ms</span>
                    </div>
                  </div>
                  <p className="text-[11px] text-slate-500">Mode: {ragExp.evaluation_mode}</p>
                </div>
              )}
            </>
          )}
        </div>
      )}
    </div>
  );
};
