import { describe, it, before, after } from 'node:test';
import assert from 'node:assert/strict';
import http from 'node:http';
import { createApp } from '../app.js';
import { createRateLimiter } from '../middleware/securityMiddleware.js';

const startTestServer = async () => {
  const app = createApp({
    apiLimiter: createRateLimiter({ windowMs: 60000, max: 500, keyPrefix: 'test-api-analysis' }),
    authLimiter: createRateLimiter({ windowMs: 60000, max: 100, keyPrefix: 'test-auth-analysis' })
  });
  const server = http.createServer(app);
  await new Promise((resolve) => server.listen(0, '127.0.0.1', resolve));
  const { port } = server.address();
  return { server, baseUrl: `http://127.0.0.1:${port}` };
};

describe('Phase A — Analysis & AI Service Contract Alignment', () => {
  let server;
  let baseUrl;
  let userToken;
  let otherUserToken;

  before(async () => {
    const started = await startTestServer();
    server = started.server;
    baseUrl = started.baseUrl;

    const r1 = await fetch(`${baseUrl}/api/auth/register`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        name: 'Officer One',
        email: `officer1_${Date.now()}@pwd.gov.in`,
        organizationName: 'PWD Alpha',
        accountType: 'procurement_officer',
        password: 'Password@123'
      })
    });
    userToken = (await r1.json()).token;

    const r2 = await fetch(`${baseUrl}/api/auth/register`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        name: 'Officer Two',
        email: `officer2_${Date.now()}@pwd.gov.in`,
        organizationName: 'PWD Beta',
        accountType: 'procurement_officer',
        password: 'Password@123'
      })
    });
    otherUserToken = (await r2.json()).token;
  });

  after(async () => {
    await new Promise((resolve) => server.close(resolve));
  });

  it('rejects empty analysis input with HTTP 400', async () => {
    const res = await fetch(`${baseUrl}/api/analysis`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        Authorization: `Bearer ${userToken}`
      },
      body: JSON.stringify({ productName: '', rawInput: '' })
    });
    assert.equal(res.status, 400);
  });

  it('returns complete clarification contract for ambiguous "Water pump" query', async () => {
    const res = await fetch(`${baseUrl}/api/analysis`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        Authorization: `Bearer ${userToken}`
      },
      body: JSON.stringify({
        productName: 'Water Pump',
        productCategory: 'Pumps & Water Equipment',
        rawInput: 'We need a water pump.'
      })
    });
    assert.equal(res.status, 200);
    const data = await res.json();
    assert.equal(data.requiresClarification, true);
    assert.ok(data.clarificationMessage);
    assert.ok(Array.isArray(data.clarificationQuestions) && data.clarificationQuestions.length >= 2);
    assert.equal(data.detectedEntity, 'Water Pump');
    assert.ok(data.ambiguityDetails?.title);
    assert.ok(data.ambiguityDetails?.reason);
  });

  it('maps aiResult fields accurately on analysis creation and enforces ownership on read/delete', async () => {
    const specText = 'Supply of 100W Outdoor LED Street Light luminaires with IP66 waterproof enclosure, 10kV surge protection, and luminous efficacy >= 120 lm/W for municipal roads.';
    const res = await fetch(`${baseUrl}/api/analysis`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        Authorization: `Bearer ${userToken}`
      },
      body: JSON.stringify({
        productName: '100W Outdoor LED Street Light',
        productCategory: 'LED Lighting',
        rawInput: specText
      })
    });
    assert.equal(res.status, 201);
    const payload = await res.json();
    const analysis = payload.analysis;
    assert.ok(analysis._id);
    assert.ok(Array.isArray(analysis.primaryStandards) && analysis.primaryStandards.length >= 1);
    assert.ok(analysis.primaryStandards.some(s => s.standardNumber.includes('10322')));
    assert.ok(analysis.aiExplanation && analysis.aiExplanation.summary);
    assert.ok(analysis.explanation && analysis.explanation.includes('matched'));
    assert.ok(Array.isArray(analysis.requirementEvidence) && analysis.requirementEvidence.length >= 1);
    assert.ok(specText.includes(analysis.requirementEvidence[0].excerpt));
    assert.ok(Array.isArray(analysis.testingStandards));
    assert.ok(Array.isArray(analysis.safetyStandards));
    assert.ok(analysis.confidenceScore >= 85);

    const analysisId = analysis._id;

    // Cross-user access denied
    const forbiddenGet = await fetch(`${baseUrl}/api/analysis/${analysisId}`, {
      headers: { Authorization: `Bearer ${otherUserToken}` }
    });
    assert.equal(forbiddenGet.status, 403);

    // Owner access allowed for both analysis & formal report
    const ownerGet = await fetch(`${baseUrl}/api/analysis/${analysisId}`, {
      headers: { Authorization: `Bearer ${userToken}` }
    });
    assert.equal(ownerGet.status, 200);

    const reportGet = await fetch(`${baseUrl}/api/reports/${analysisId}`, {
      headers: { Authorization: `Bearer ${userToken}` }
    });
    assert.equal(reportGet.status, 200);
    const reportData = await reportGet.json();
    assert.ok(reportData.reportId.startsWith('REP-BIS-'));

    // Cross-user delete denied
    const forbiddenDel = await fetch(`${baseUrl}/api/analysis/${analysisId}`, {
      method: 'DELETE',
      headers: { Authorization: `Bearer ${otherUserToken}` }
    });
    assert.equal(forbiddenDel.status, 403);

    // Owner delete succeeds, second delete returns 404
    const ownerDel = await fetch(`${baseUrl}/api/analysis/${analysisId}`, {
      method: 'DELETE',
      headers: { Authorization: `Bearer ${userToken}` }
    });
    assert.equal(ownerDel.status, 200);

    const missingDel = await fetch(`${baseUrl}/api/analysis/${analysisId}`, {
      method: 'DELETE',
      headers: { Authorization: `Bearer ${userToken}` }
    });
    assert.equal(missingDel.status, 404);
  });
});
