/**
 * HTTP Client Bridge to Python FastAPI AI Microservice (Phase B)
 * Enforces explicit timeouts, input validation, sanitized errors, and graceful fallback.
 */

const DEFAULT_CONNECT_TIMEOUT_MS = 2500;
const DEFAULT_REQUEST_TIMEOUT_MS = 15000;

export const getAiServiceConfig = (overrides = {}) => {
  const rawUrl = overrides.baseUrl !== undefined ? overrides.baseUrl : process.env.AI_SERVICE_URL;
  const baseUrl = rawUrl ? String(rawUrl).trim().replace(/\/+$/, '') : '';
  const connectTimeoutMs = Number(overrides.connectTimeoutMs || process.env.AI_SERVICE_CONNECT_TIMEOUT_MS) || DEFAULT_CONNECT_TIMEOUT_MS;
  const requestTimeoutMs = Number(overrides.requestTimeoutMs || process.env.AI_SERVICE_REQUEST_TIMEOUT_MS) || DEFAULT_REQUEST_TIMEOUT_MS;
  const internalApiKey = (overrides.internalApiKey !== undefined ? overrides.internalApiKey : process.env.AI_SERVICE_INTERNAL_API_KEY || '').trim();

  return {
    baseUrl,
    configured: Boolean(baseUrl),
    connectTimeoutMs,
    requestTimeoutMs,
    internalApiKey
  };
};

/**
 * Query GET /capabilities on the Python AI service with a bounded timeout.
 */
export const getAiServiceCapabilities = async (overrides = {}) => {
  const cfg = getAiServiceConfig(overrides);
  if (!cfg.configured) {
    return {
      configured: false,
      available: false,
      reason: 'AI_SERVICE_URL is not configured.'
    };
  }

  try {
    const res = await fetch(`${cfg.baseUrl}/capabilities`, {
      method: 'GET',
      signal: AbortSignal.timeout(cfg.connectTimeoutMs)
    });

    if (!res.ok) {
      return {
        configured: true,
        available: false,
        reason: `AI service returned status ${res.status}.`
      };
    }

    const data = await res.json();
    return {
      configured: true,
      available: true,
      ...data
    };
  } catch (err) {
    const isTimeout = err?.name === 'TimeoutError' || err?.name === 'AbortError';
    return {
      configured: true,
      available: false,
      reason: isTimeout ? 'AI service capability check timed out.' : 'AI service unreachable.'
    };
  }
};

/**
 * Send a PDF buffer to Python FastAPI POST /extract.
 * Returns structured outcome so callers can distinguish validation errors (4xx)
 * from service unavailability/timeout (fallback to JS).
 */
export const extractPdfWithPythonService = async (
  pdfBuffer,
  filename = 'document.pdf',
  tenderTitle = '',
  overrides = {}
) => {
  const cfg = getAiServiceConfig(overrides);
  if (!cfg.configured) {
    return {
      usedPythonService: false,
      fallbackReason: 'AI_SERVICE_URL not configured'
    };
  }

  if (!Buffer.isBuffer(pdfBuffer) || pdfBuffer.length === 0) {
    return {
      usedPythonService: false,
      validationError: true,
      statusCode: 400,
      message: 'Empty PDF buffer provided.'
    };
  }

  const safeFilename = String(filename || 'document.pdf').trim() || 'document.pdf';
  const form = new FormData();
  form.append('document', new Blob([pdfBuffer], { type: 'application/pdf' }), safeFilename);
  if (tenderTitle) {
    form.append('tender_title', String(tenderTitle).slice(0, 300));
  }

  const headers = {};
  if (cfg.internalApiKey) {
    headers['x-ai-service-key'] = cfg.internalApiKey;
  }

  try {
    const res = await fetch(`${cfg.baseUrl}/extract`, {
      method: 'POST',
      headers,
      body: form,
      signal: AbortSignal.timeout(cfg.requestTimeoutMs)
    });

    const contentType = res.headers.get('content-type') || '';
    const payload = contentType.includes('application/json') ? await res.json() : null;

    if (res.ok && payload && payload.success) {
      return {
        usedPythonService: true,
        data: payload
      };
    }

    // 4xx PDF validation rejection from FastAPI (invalid/corrupted/encrypted/oversized PDF)
    if (res.status >= 400 && res.status < 500 && res.status !== 401 && res.status !== 403 && res.status !== 408 && res.status !== 429) {
      const safeDetail = typeof payload?.detail === 'string'
        ? payload.detail
        : 'Uploaded PDF failed structural validation.';
      return {
        usedPythonService: true,
        validationError: true,
        statusCode: res.status,
        message: safeDetail
      };
    }

    // 5xx or auth/rate error -> graceful fallback to JS parser
    return {
      usedPythonService: false,
      fallbackReason: `Python AI service returned HTTP ${res.status}`
    };
  } catch (err) {
    const isTimeout = err?.name === 'TimeoutError' || err?.name === 'AbortError';
    console.warn(`[aiClient] Python AI service fallback triggered (${isTimeout ? 'timeout' : 'unavailable'}):`, err.message);
    return {
      usedPythonService: false,
      fallbackReason: isTimeout ? 'Python AI service request timed out' : 'Python AI service unavailable'
    };
  }
};

/**
 * Call Python FastAPI POST /retrieve for semantic/hybrid search over FAISS + TF-IDF.
 * Falls back gracefully when AI_SERVICE_URL is unset, unreachable, or times out.
 */
export const retrieveStandardsWithPythonService = async (
  query,
  options = {},
  overrides = {}
) => {
  const cfg = getAiServiceConfig(overrides);
  if (!cfg.configured) {
    return { usedPythonService: false, fallbackReason: 'AI_SERVICE_URL not configured' };
  }

  const cleanQuery = String(query || '').trim();
  if (cleanQuery.length < 2) {
    return { usedPythonService: false, fallbackReason: 'Query too short for semantic retrieval' };
  }

  const headers = { 'Content-Type': 'application/json' };
  if (cfg.internalApiKey) {
    headers['x-ai-service-key'] = cfg.internalApiKey;
  }

  try {
    const res = await fetch(`${cfg.baseUrl}/retrieve`, {
      method: 'POST',
      headers,
      body: JSON.stringify({
        query: cleanQuery.slice(0, 4000),
        top_k: Number(options.topK) || 5,
        mode: options.mode || 'hybrid',
        alpha: options.alpha !== undefined ? Number(options.alpha) : 0.65,
        filters: options.filters || null,
        include_chunks: options.includeChunks !== false,
        chunk_top_k: Number(options.chunkTopK) || 3
      }),
      signal: AbortSignal.timeout(cfg.requestTimeoutMs)
    });

    if (!res.ok) {
      return { usedPythonService: false, fallbackReason: `Python retrieval returned HTTP ${res.status}` };
    }

    const data = await res.json();
    return { usedPythonService: true, data };
  } catch (err) {
    const isTimeout = err?.name === 'TimeoutError' || err?.name === 'AbortError';
    return {
      usedPythonService: false,
      fallbackReason: isTimeout ? 'Python retrieval timed out' : 'Python retrieval unavailable'
    };
  }
};

const callPythonJsonEndpoint = async (path, method = 'GET', body = null, overrides = {}) => {
  const cfg = getAiServiceConfig(overrides);
  if (!cfg.configured) {
    return { usedPythonService: false, fallbackReason: 'AI_SERVICE_URL not configured' };
  }

  const headers = { 'Content-Type': 'application/json' };
  if (cfg.internalApiKey) {
    headers['x-ai-service-key'] = cfg.internalApiKey;
  }

  try {
    const res = await fetch(`${cfg.baseUrl}${path}`, {
      method,
      headers,
      ...(body !== null ? { body: JSON.stringify(body) } : {}),
      signal: AbortSignal.timeout(cfg.requestTimeoutMs)
    });

    if (!res.ok) {
      return { usedPythonService: false, fallbackReason: `Python AI service returned HTTP ${res.status}` };
    }

    const data = await res.json();
    return { usedPythonService: true, data };
  } catch (err) {
    const isTimeout = err?.name === 'TimeoutError' || err?.name === 'AbortError';
    return {
      usedPythonService: false,
      fallbackReason: isTimeout ? 'Python AI service request timed out' : 'Python AI service unavailable'
    };
  }
};

export const classifyWithPythonService = (text, overrides = {}) =>
  callPythonJsonEndpoint('/ml/classify', 'POST', { text: String(text || '').slice(0, 15000) }, overrides);

export const ragQueryWithPythonService = (payload, overrides = {}) =>
  callPythonJsonEndpoint('/rag/query', 'POST', payload, overrides);

export const agentAnalyzeWithPythonService = (payload, overrides = {}) =>
  callPythonJsonEndpoint('/agent/analyze', 'POST', payload, overrides);

export const getExperimentsFromPythonService = (overrides = {}) =>
  callPythonJsonEndpoint('/ml/metrics', 'GET', null, { connectTimeoutMs: 1500, ...overrides });
