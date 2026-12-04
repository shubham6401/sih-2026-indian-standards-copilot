import { describe, it, before, after } from 'node:test';
import assert from 'node:assert/strict';
import http from 'node:http';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { createApp } from '../app.js';
import { createRateLimiter } from '../middleware/securityMiddleware.js';
import { INDIAN_STANDARDS_DATABASE } from '../services/standardsData.js';

const __filename = fileURLToPath(import.meta.url);
const __dirname = path.dirname(__filename);
const SAMPLE_PDF_PATH = path.resolve(__dirname, '../../client/public/sample_tenders/sample_led_street_light_tender.pdf');

const startTestServer = async () => {
  const app = createApp({
    apiLimiter: createRateLimiter({ windowMs: 60000, max: 500, keyPrefix: 'test-api-docs' }),
    authLimiter: createRateLimiter({ windowMs: 60000, max: 100, keyPrefix: 'test-auth-docs' })
  });
  const server = http.createServer(app);
  await new Promise((resolve) => server.listen(0, '127.0.0.1', resolve));
  const { port } = server.address();
  return { server, baseUrl: `http://127.0.0.1:${port}` };
};

describe('Phase A — Document Persistence & Honest Telemetry', () => {
  let server;
  let baseUrl;
  let adminToken;
  let officerToken;

  before(async () => {
    const started = await startTestServer();
    server = started.server;
    baseUrl = started.baseUrl;

    const adminRes = await fetch(`${baseUrl}/api/auth/login`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ email: 'admin@anveshak.demo', password: 'Demo@12345' })
    });
    adminToken = (await adminRes.json()).token;

    const officerRes = await fetch(`${baseUrl}/api/auth/register`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        name: 'Doc Officer',
        email: `doc_officer_${Date.now()}@cpwd.gov.in`,
        organizationName: 'CPWD Docs',
        accountType: 'procurement_officer',
        password: 'Password@123'
      })
    });
    officerToken = (await officerRes.json()).token;
  });

  after(async () => {
    await new Promise((resolve) => server.close(resolve));
  });

  it('reports accurate standards count and honest OCR capability on /api/health and /api/admin/stats', async () => {
    const healthRes = await fetch(`${baseUrl}/api/health`);
    assert.equal(healthRes.status, 200);
    const health = await healthRes.json();
    assert.equal(health.standardsCount, INDIAN_STANDARDS_DATABASE.length);
    assert.equal(health.capabilities.ocr, false);
    assert.equal(health.capabilities.pdfTextExtraction, true);

    const statsRes = await fetch(`${baseUrl}/api/admin/stats`, {
      headers: { Authorization: `Bearer ${adminToken}` }
    });
    assert.equal(statsRes.status, 200);
    const statsPayload = await statsRes.json();
    assert.equal(statsPayload.stats.standardsIndexed, INDIAN_STANDARDS_DATABASE.length);
    assert.match(statsPayload.stats.systemStatus.documentOCR, /Unavailable/i);
  });

  it('rejects non-PDF upload cleanly with HTTP 400', async () => {
    const form = new FormData();
    form.append('document', new Blob(['plain text file'], { type: 'text/plain' }), 'notes.txt');

    const res = await fetch(`${baseUrl}/api/documents/upload`, {
      method: 'POST',
      headers: { Authorization: `Bearer ${officerToken}` },
      body: form
    });
    assert.equal(res.status, 400);
    const payload = await res.json();
    assert.match(payload.message, /Only PDF/i);
  });

  it('uploads real sample tender PDF, persists TenderDocument, and retrieves it via GET /api/documents', async () => {
    assert.ok(fs.existsSync(SAMPLE_PDF_PATH), 'Sample LED tender PDF must exist');
    const pdfBytes = fs.readFileSync(SAMPLE_PDF_PATH);

    const form = new FormData();
    form.append('document', new Blob([pdfBytes], { type: 'application/pdf' }), 'sample_led_street_light_tender.pdf');
    form.append('tenderTitle', 'CPWD LED Street Lighting Test');

    const uploadRes = await fetch(`${baseUrl}/api/documents/upload`, {
      method: 'POST',
      headers: { Authorization: `Bearer ${officerToken}` },
      body: form
    });
    assert.equal(uploadRes.status, 201);
    const uploadData = await uploadRes.json();
    assert.equal(uploadData.success, true);
    assert.ok(uploadData.document?._id);
    assert.equal(uploadData.document.status, 'analyzed');
    assert.equal(String(uploadData.document.analysisId), String(uploadData.analysis._id));

    const listRes = await fetch(`${baseUrl}/api/documents`, {
      headers: { Authorization: `Bearer ${officerToken}` }
    });
    assert.equal(listRes.status, 200);
    const docs = await listRes.json();
    assert.ok(docs.some(d => String(d._id) === String(uploadData.document._id)));

    const detailRes = await fetch(`${baseUrl}/api/documents/${uploadData.document._id}`, {
      headers: { Authorization: `Bearer ${officerToken}` }
    });
    assert.equal(detailRes.status, 200);
    const detail = await detailRes.json();
    assert.equal(detail.originalName, 'sample_led_street_light_tender.pdf');
    assert.ok(detail.extractedText.length > 50);
  });
});
