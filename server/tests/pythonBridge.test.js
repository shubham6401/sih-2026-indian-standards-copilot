import { describe, it, before, after } from 'node:test';
import assert from 'node:assert/strict';
import http from 'node:http';
import fs from 'node:fs';
import path from 'node:path';
import { spawn } from 'node:child_process';
import { fileURLToPath } from 'node:url';
import { createApp } from '../app.js';
import { createRateLimiter } from '../middleware/securityMiddleware.js';

const __filename = fileURLToPath(import.meta.url);
const __dirname = path.dirname(__filename);
const REPO_ROOT = path.resolve(__dirname, '../..');
const PYTHON_BIN = path.join(REPO_ROOT, 'ai_service', '.venv', 'bin', 'python');
const AI_SERVICE_DIR = path.join(REPO_ROOT, 'ai_service');
const SAMPLE_PDF_PATH = path.join(REPO_ROOT, 'client', 'public', 'sample_tenders', 'sample_led_street_light_tender.pdf');

const getFreePort = () =>
  new Promise((resolve, reject) => {
    const srv = http.createServer();
    srv.listen(0, '127.0.0.1', () => {
      const { port } = srv.address();
      srv.close((err) => (err ? reject(err) : resolve(port)));
    });
  });

const waitForPythonReady = async (baseUrl, timeoutMs = 10000) => {
  const start = Date.now();
  while (Date.now() - start < timeoutMs) {
    try {
      const res = await fetch(`${baseUrl}/health`);
      if (res.ok) return true;
    } catch {}
    await new Promise((r) => setTimeout(r, 150));
  }
  throw new Error('Timed out waiting for FastAPI test server to start');
};

const startNodeServer = async () => {
  const app = createApp({
    apiLimiter: createRateLimiter({ windowMs: 60000, max: 500, keyPrefix: 'test-api-bridge' }),
    authLimiter: createRateLimiter({ windowMs: 60000, max: 100, keyPrefix: 'test-auth-bridge' })
  });
  const server = http.createServer(app);
  await new Promise((resolve) => server.listen(0, '127.0.0.1', resolve));
  const { port } = server.address();
  return { server, baseUrl: `http://127.0.0.1:${port}` };
};

describe('Phase B — Node.js to Python FastAPI Bridge & Graceful Fallback', () => {
  let nodeServer;
  let nodeUrl;
  let officerToken;
  let pyProcess;
  let pyUrl;
  const prevAiUrl = process.env.AI_SERVICE_URL;
  const prevReqTimeout = process.env.AI_SERVICE_REQUEST_TIMEOUT_MS;

  before(async () => {
    const pyPort = await getFreePort();
    pyUrl = `http://127.0.0.1:${pyPort}`;
    pyProcess = spawn(
      PYTHON_BIN,
      ['-m', 'uvicorn', 'app.main:app', '--host', '127.0.0.1', '--port', String(pyPort)],
      { cwd: AI_SERVICE_DIR, stdio: 'ignore' }
    );
    await waitForPythonReady(pyUrl);

    const started = await startNodeServer();
    nodeServer = started.server;
    nodeUrl = started.baseUrl;

    const reg = await fetch(`${nodeUrl}/api/auth/register`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        name: 'Bridge Tester',
        email: `bridge_${Date.now()}@cpwd.gov.in`,
        organizationName: 'CPWD Bridge Test',
        accountType: 'procurement_officer',
        password: 'Password@123'
      })
    });
    officerToken = (await reg.json()).token;
  });

  after(async () => {
    if (prevAiUrl !== undefined) process.env.AI_SERVICE_URL = prevAiUrl;
    else delete process.env.AI_SERVICE_URL;

    if (prevReqTimeout !== undefined) process.env.AI_SERVICE_REQUEST_TIMEOUT_MS = prevReqTimeout;
    else delete process.env.AI_SERVICE_REQUEST_TIMEOUT_MS;

    if (pyProcess) {
      pyProcess.kill('SIGTERM');
    }
    await new Promise((resolve) => nodeServer.close(resolve));
  });

  it('uses live Python FastAPI service for page-indexed extraction and reports live capabilities on /api/health', async () => {
    process.env.AI_SERVICE_URL = pyUrl;
    process.env.AI_SERVICE_REQUEST_TIMEOUT_MS = '10000';

    const healthRes = await fetch(`${nodeUrl}/api/health`);
    assert.equal(healthRes.status, 200);
    const health = await healthRes.json();
    assert.equal(health.capabilities.aiMicroserviceConfigured, true);
    assert.equal(health.capabilities.aiMicroserviceAvailable, true);
    assert.equal(health.capabilities.pageIndexedExtraction, true);

    const pdfBytes = fs.readFileSync(SAMPLE_PDF_PATH);
    const form = new FormData();
    form.append('document', new Blob([pdfBytes], { type: 'application/pdf' }), 'sample_led_street_light_tender.pdf');

    const uploadRes = await fetch(`${nodeUrl}/api/documents/upload`, {
      method: 'POST',
      headers: { Authorization: `Bearer ${officerToken}` },
      body: form
    });
    assert.equal(uploadRes.status, 201);
    const payload = await uploadRes.json();

    assert.equal(payload.success, true);
    assert.equal(payload.document.extractionEngine, 'python-fastapi');
    assert.equal(payload.document.pages, 8);
    assert.equal(payload.document.pageExtractions.length, 8);
    assert.ok(payload.document.structuredExtraction.indian_standards.length >= 3);
    assert.ok(payload.analysis.primaryStandards.length >= 1);
    assert.equal(payload.analysis.documentMetadata.extractionEngine, 'python-fastapi');
  });

  it('falls back gracefully to JavaScript parser on Python service timeout', async () => {
    const slowServer = http.createServer((req, res) => {
      if (req.url === '/extract') {
        setTimeout(() => {
          res.writeHead(200, { 'Content-Type': 'application/json' });
          res.end(JSON.stringify({ success: true }));
        }, 600);
      } else {
        res.writeHead(200);
        res.end('{}');
      }
    });
    await new Promise((resolve) => slowServer.listen(0, '127.0.0.1', resolve));
    const slowPort = slowServer.address().port;

    try {
      process.env.AI_SERVICE_URL = `http://127.0.0.1:${slowPort}`;
      process.env.AI_SERVICE_REQUEST_TIMEOUT_MS = '120';

      const pdfBytes = fs.readFileSync(SAMPLE_PDF_PATH);
      const form = new FormData();
      form.append('document', new Blob([pdfBytes], { type: 'application/pdf' }), 'sample_led_street_light_tender.pdf');

      const uploadRes = await fetch(`${nodeUrl}/api/documents/upload`, {
        method: 'POST',
        headers: { Authorization: `Bearer ${officerToken}` },
        body: form
      });
      assert.equal(uploadRes.status, 201);
      const payload = await uploadRes.json();
      assert.equal(payload.success, true);
      assert.equal(payload.document.extractionEngine, 'node-js-fallback');
      assert.ok(payload.analysis.primaryStandards.length >= 1);
      assert.ok(payload.document.warnings.some((w) => w.includes('Node.js parser')));
    } finally {
      await new Promise((resolve) => slowServer.close(resolve));
    }
  });

  it('falls back gracefully to JavaScript parser when Python service is unreachable', async () => {
    const closedPort = await getFreePort();
    process.env.AI_SERVICE_URL = `http://127.0.0.1:${closedPort}`;
    process.env.AI_SERVICE_REQUEST_TIMEOUT_MS = '2000';

    const pdfBytes = fs.readFileSync(SAMPLE_PDF_PATH);
    const form = new FormData();
    form.append('document', new Blob([pdfBytes], { type: 'application/pdf' }), 'sample_led_street_light_tender.pdf');

    const uploadRes = await fetch(`${nodeUrl}/api/documents/upload`, {
      method: 'POST',
      headers: { Authorization: `Bearer ${officerToken}` },
      body: form
    });
    assert.equal(uploadRes.status, 201);
    const payload = await uploadRes.json();
    assert.equal(payload.success, true);
    assert.equal(payload.document.extractionEngine, 'node-js-fallback');
    assert.ok(payload.analysis.primaryStandards.length >= 1);
  });

  it('surfaces sanitized 400 validation error from Python service on invalid PDF without leaking internal details', async () => {
    process.env.AI_SERVICE_URL = pyUrl;
    process.env.AI_SERVICE_REQUEST_TIMEOUT_MS = '5000';

    const form = new FormData();
    form.append('document', new Blob(['not a valid pdf'], { type: 'application/pdf' }), 'corrupt.pdf');

    const uploadRes = await fetch(`${nodeUrl}/api/documents/upload`, {
      method: 'POST',
      headers: { Authorization: `Bearer ${officerToken}` },
      body: form
    });
    assert.equal(uploadRes.status, 400);
    const errPayload = await uploadRes.json();
    assert.match(errPayload.message, /Invalid PDF/i);
    assert.equal(errPayload.message.includes('127.0.0.1'), false);
    assert.equal(errPayload.stack, undefined);
  });

  it('routes /api/standards/search?mode=hybrid to Python FAISS retrieval when available and falls back when down', async () => {
    process.env.AI_SERVICE_URL = pyUrl;
    process.env.AI_SERVICE_REQUEST_TIMEOUT_MS = '10000';

    const semRes = await fetch(`${nodeUrl}/api/standards/search?q=transient%20overvoltage%20roadway%20illumination&mode=hybrid`);
    assert.equal(semRes.status, 200);
    const semData = await semRes.json();
    assert.equal(semData.retrievalMode, 'hybrid');
    assert.ok(Array.isArray(semData.standards) && semData.standards.length >= 1);
    assert.ok(semData.standards[0].retrievalMeta);

    // Fallback check when AI service URL points to closed port
    const closedPort = await getFreePort();
    process.env.AI_SERVICE_URL = `http://127.0.0.1:${closedPort}`;
    const fbRes = await fetch(`${nodeUrl}/api/standards/search?q=cement&mode=hybrid`);
    assert.equal(fbRes.status, 200);
    const fbData = await fbRes.json();
    assert.ok(fbData.standards.some(s => s.standardNumber.includes('269')));
  });

  it('exposes /api/ai/* endpoints for ML classification, grounded RAG, LangGraph agent, and real experiment metrics', async () => {
    process.env.AI_SERVICE_URL = pyUrl;
    process.env.AI_SERVICE_REQUEST_TIMEOUT_MS = '10000';

    const clsRes = await fetch(`${nodeUrl}/api/ai/classify`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ text: '100W LED street light IP66 IS 10322 NABL test BIS CRS' })
    });
    assert.equal(clsRes.status, 200);
    const clsData = await clsRes.json();
    assert.equal(clsData.engine, 'python-sklearn');
    assert.equal(clsData.predicted_domain, 'Lighting & Luminaires');

    const ragRes = await fetch(`${nodeUrl}/api/ai/rag`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ query: 'catering buffet lunch boxes and banquet tents' })
    });
    assert.equal(ragRes.status, 200);
    const ragData = await ragRes.json();
    assert.equal(ragData.abstained, true);

    const agentRes = await fetch(`${nodeUrl}/api/ai/agent`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ query: '53 grade cement per IS 12269:1987', humanApprovedExport: false })
    });
    assert.equal(agentRes.status, 200);
    const agentData = await agentRes.json();
    assert.equal(agentData.status, 'awaiting_human_approval');
    assert.ok(agentData.agent_trace.length >= 3);

    const expRes = await fetch(`${nodeUrl}/api/ai/experiments`);
    assert.equal(expRes.status, 200);
    const expData = await expRes.json();
    assert.equal(expData.success, true);
    assert.ok(expData.experiments.retrieval);
    assert.ok(expData.experiments.classification_and_anomaly);
    assert.ok(expData.experiments.rag);
  });
});
