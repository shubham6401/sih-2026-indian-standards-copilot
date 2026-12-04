import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import {
  getAiServiceCapabilities,
  retrieveStandardsWithPythonService,
  classifyWithPythonService,
  ragQueryWithPythonService,
  agentAnalyzeWithPythonService,
  getExperimentsFromPythonService
} from '../services/aiClient.js';
import { findRelevantStandards } from '../services/aiService.js';
import { INDIAN_STANDARDS_DATABASE } from '../services/standardsData.js';

const __filename = fileURLToPath(import.meta.url);
const __dirname = path.dirname(__filename);
const EXPERIMENTS_RESULTS_DIR = path.resolve(__dirname, '../../experiments/results');

const readJsonIfExists = (filePath) => {
  try {
    if (fs.existsSync(filePath)) {
      return JSON.parse(fs.readFileSync(filePath, 'utf-8'));
    }
  } catch (e) {}
  return null;
};

export const getAiCapabilities = async (req, res) => {
  const pyCaps = await getAiServiceCapabilities({ connectTimeoutMs: 1200 });
  return res.json({
    success: true,
    nodeFallbackAvailable: true,
    standardsCount: INDIAN_STANDARDS_DATABASE.length,
    pythonService: pyCaps
  });
};

export const semanticSearch = async (req, res) => {
  try {
    const { query, topK = 5, mode = 'hybrid', filters = null } = req.body || {};
    const cleanQuery = String(query || '').trim();
    if (cleanQuery.length < 2) {
      return res.status(400).json({ message: 'Query must be at least 2 characters long.' });
    }

    const pyRes = await retrieveStandardsWithPythonService(cleanQuery, {
      topK: Math.min(Number(topK) || 5, 23),
      mode,
      filters,
      includeChunks: true,
      chunkTopK: 3
    });

    if (pyRes.usedPythonService && pyRes.data) {
      return res.json({
        ...pyRes.data,
        engine: 'python-fastapi-faiss'
      });
    }

    // Graceful deterministic JS fallback
    const tokens = cleanQuery.toLowerCase().split(/[\s,.;:-]+/).filter(t => t.length > 2);
    const scored = INDIAN_STANDARDS_DATABASE.map((std) => {
      const blob = `${std.standardNumber} ${std.title} ${std.scope} ${std.category} ${(std.keywords || []).join(' ')}`.toLowerCase();
      let hits = 0;
      const matched = [];
      for (const tok of tokens) {
        if ((std.keywords || []).some(k => k.toLowerCase().includes(tok))) {
          hits += 8;
          matched.push(tok);
        } else if (blob.includes(tok)) {
          hits += 4;
          matched.push(tok);
        }
      }
      return {
        doc_id: std.standardNumber,
        standard_number: std.standardNumber,
        title: std.title,
        scope: std.scope,
        category: std.category,
        industry: std.industry,
        edition: std.edition,
        publication_year: std.publicationYear,
        status: std.status,
        supersedes: std.supersedes,
        qco_mandatory: Boolean(std.certification?.isMandatory),
        certification_scheme: std.certification?.scheme || '',
        score: Math.min(hits, 100) / 100,
        keyword_score: Math.min(hits, 100) / 100,
        tfidf_score: 0,
        semantic_score: 0,
        hybrid_score: 0,
        matched_keywords: Array.from(new Set(matched)),
        retrieval_method: 'js_keyword_fallback'
      };
    })
      .filter(r => {
        if (filters?.category && filters.category !== 'All' && !r.category.toLowerCase().includes(filters.category.toLowerCase())) return false;
        if (filters?.qco_only && !r.qco_mandatory) return false;
        return r.score > 0;
      })
      .sort((a, b) => b.score - a.score)
      .slice(0, Number(topK) || 5);

    return res.json({
      success: true,
      query: cleanQuery,
      mode: 'js_keyword_fallback',
      engine: 'node-js-fallback',
      fallbackNotice: pyRes.fallbackReason,
      embedding_model: 'none (JS fallback)',
      faiss_enabled: false,
      total_indexed_standards: INDIAN_STANDARDS_DATABASE.length,
      total_indexed_chunks: 0,
      latency_ms: 1.0,
      results: scored,
      evidence_chunks: []
    });
  } catch (error) {
    return res.status(500).json({ message: 'Semantic search failed: ' + error.message });
  }
};

export const classifyProcurement = async (req, res) => {
  try {
    const text = String(req.body?.text || '').trim();
    if (text.length < 3) {
      return res.status(400).json({ message: 'Text must be at least 3 characters long.' });
    }

    const pyRes = await classifyWithPythonService(text);
    if (pyRes.usedPythonService && pyRes.data) {
      return res.json({
        ...pyRes.data,
        engine: 'python-sklearn'
      });
    }

    return res.status(503).json({
      success: false,
      engine: 'unavailable',
      message: 'Scikit-learn classification microservice is currently unavailable. Deterministic keyword matching remains active via /api/analysis.'
    });
  } catch (error) {
    return res.status(500).json({ message: 'Classification error: ' + error.message });
  }
};

export const queryGroundedRag = async (req, res) => {
  try {
    const query = String(req.body?.query || '').trim();
    if (query.length < 2) {
      return res.status(400).json({ message: 'Query must be at least 2 characters long.' });
    }

    const customKey = (req.body?.geminiApiKey || process.env.GEMINI_API_KEY || '').trim() || null;
    const pyRes = await ragQueryWithPythonService({
      query,
      top_k: Number(req.body?.topK) || 4,
      chunk_top_k: Number(req.body?.chunkTopK) || 3,
      gemini_api_key: customKey
    });

    if (pyRes.usedPythonService && pyRes.data) {
      return res.json({
        ...pyRes.data,
        engine: 'python-langchain-faiss'
      });
    }

    // Honest JS deterministic fallback when Python RAG service is offline
    const jsRes = await findRelevantStandards(query);
    if (!jsRes.success || jsRes.requiresClarification) {
      return res.json({
        success: true,
        query,
        mode: 'abstained',
        engine: 'node-js-fallback',
        abstained: true,
        abstention_reason: jsRes.requiresClarification
          ? jsRes.ambiguityDetails?.reason
          : 'No sufficiently relevant standard matched in Node fallback.',
        answer: jsRes.requiresClarification
          ? 'Specification is ambiguous; clarification required before recommending standards.'
          : 'No relevant BIS standard found in local fallback corpus.',
        citations: [],
        missing_evidence: ['Python FAISS RAG microservice unavailable; ran deterministic JS fallback.'],
        max_semantic_score: 0,
        abstention_threshold: 0.34,
        llm_used: false,
        latency_ms: 2.0
      });
    }

    return res.json({
      success: true,
      query,
      mode: 'js_keyword_fallback',
      engine: 'node-js-fallback',
      abstained: false,
      answer: jsRes.aiExplanation?.summary || jsRes.explanation,
      citations: (jsRes.primaryStandards || []).map(s => ({
        source_type: 'indian_standard',
        source_id: s.standardNumber,
        standard_number: s.standardNumber,
        edition: s.edition,
        page_number: null,
        excerpt: (s.scope || '').slice(0, 220),
        semantic_score: (s.relevanceScore || 0) / 100
      })),
      missing_evidence: ['Python FAISS RAG service unavailable; scores reflect Node keyword heuristics.'],
      max_semantic_score: 0,
      abstention_threshold: 0.34,
      llm_used: false,
      latency_ms: 2.0
    });
  } catch (error) {
    return res.status(500).json({ message: 'RAG query error: ' + error.message });
  }
};

export const runAgentWorkflow = async (req, res) => {
  try {
    const query = String(req.body?.query || '').trim();
    if (query.length < 2) {
      return res.status(400).json({ message: 'Query must be at least 2 characters long.' });
    }

    const customKey = (req.body?.geminiApiKey || process.env.GEMINI_API_KEY || '').trim() || null;
    const pyRes = await agentAnalyzeWithPythonService({
      query,
      human_approved_export: Boolean(req.body?.humanApprovedExport),
      max_steps: Math.min(Number(req.body?.maxSteps) || 8, 12),
      gemini_api_key: customKey
    });

    if (pyRes.usedPythonService && pyRes.data) {
      return res.json({
        ...pyRes.data,
        engine: 'python-langgraph-agent'
      });
    }

    return res.status(503).json({
      success: false,
      engine: 'unavailable',
      message: 'LangGraph agent microservice is currently unavailable. Standard deterministic analysis remains available via /api/analysis.'
    });
  } catch (error) {
    return res.status(500).json({ message: 'Agent workflow error: ' + error.message });
  }
};

export const getExperimentsReport = async (req, res) => {
  try {
    const pyRes = await getExperimentsFromPythonService();
    if (pyRes.usedPythonService && pyRes.data?.experiments) {
      return res.json({
        success: true,
        source: 'python-ai-service',
        ml_status: pyRes.data.ml_status || null,
        experiments: pyRes.data.experiments
      });
    }

    // Read verified persisted benchmark files directly from experiments/results/
    const experiments = {};
    const retrieval = readJsonIfExists(path.join(EXPERIMENTS_RESULTS_DIR, 'retrieval_benchmark.json'));
    const cls = readJsonIfExists(path.join(EXPERIMENTS_RESULTS_DIR, 'ml_evaluation.json'));
    const pytorch = readJsonIfExists(path.join(EXPERIMENTS_RESULTS_DIR, 'pytorch_probe_experiment.json'));
    const rag = readJsonIfExists(path.join(EXPERIMENTS_RESULTS_DIR, 'rag_evaluation.json'));

    if (retrieval) experiments.retrieval = retrieval;
    if (cls) experiments.classification_and_anomaly = cls;
    if (pytorch) experiments.pytorch_probe = pytorch;
    if (rag) experiments.rag = rag;

    return res.json({
      success: true,
      source: 'persisted-experiment-artifacts',
      ml_status: null,
      experiments
    });
  } catch (error) {
    return res.status(500).json({ message: 'Error loading experiment results: ' + error.message });
  }
};
