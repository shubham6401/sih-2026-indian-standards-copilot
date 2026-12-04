import { describe, it, before, after } from 'node:test';
import assert from 'node:assert/strict';
import http from 'node:http';
import { createApp } from '../app.js';
import { createRateLimiter } from '../middleware/securityMiddleware.js';
import { getJwtSecret } from '../middleware/authMiddleware.js';

const startTestServer = async (appOptions = {}) => {
  const app = createApp(appOptions);
  const server = http.createServer(app);
  await new Promise((resolve) => server.listen(0, '127.0.0.1', resolve));
  const { port } = server.address();
  return {
    server,
    baseUrl: `http://127.0.0.1:${port}`
  };
};

describe('Phase A — Auth, JWT Secret, RBAC & Security Controls', () => {
  let server;
  let baseUrl;

  before(async () => {
    const started = await startTestServer({
      apiLimiter: createRateLimiter({ windowMs: 60000, max: 500, keyPrefix: 'test-api-auth' }),
      authLimiter: createRateLimiter({ windowMs: 60000, max: 50, keyPrefix: 'test-auth-main' })
    });
    server = started.server;
    baseUrl = started.baseUrl;
  });

  after(async () => {
    await new Promise((resolve) => server.close(resolve));
  });

  it('rejects missing JWT_SECRET in production and avoids hardcoded static secret in dev', () => {
    const prevNodeEnv = process.env.NODE_ENV;
    const prevSecret = process.env.JWT_SECRET;
    try {
      process.env.NODE_ENV = 'production';
      delete process.env.JWT_SECRET;
      assert.throws(() => getJwtSecret(), /JWT_SECRET must be set/);

      process.env.NODE_ENV = 'test';
      const secret = getJwtSecret();
      assert.equal(typeof secret, 'string');
      assert.ok(secret.length >= 32);
      assert.notEqual(secret, 'indian_standards_procurement_jwt_secret_key_2026');
    } finally {
      process.env.NODE_ENV = prevNodeEnv;
      if (prevSecret !== undefined) process.env.JWT_SECRET = prevSecret;
      else delete process.env.JWT_SECRET;
    }
  });

  it('validates registration payload and rejects invalid input with 400', async () => {
    const res = await fetch(`${baseUrl}/api/auth/register`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ name: 'Test', email: 'not-an-email', password: '123' })
    });
    assert.equal(res.status, 400);
    const data = await res.json();
    assert.ok(data.message);
  });

  it('registers, hashes password in memory store, logs in, and omits password fields', async () => {
    const uniqueEmail = `officer_${Date.now()}@cpwd.gov.in`;
    const regRes = await fetch(`${baseUrl}/api/auth/register`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        name: 'A. Sharma',
        email: uniqueEmail,
        organizationName: 'CPWD Test Division',
        accountType: 'procurement_officer',
        password: 'StrongPassword@123'
      })
    });
    assert.equal(regRes.status, 201);
    const regData = await regRes.json();
    assert.ok(regData.token);
    assert.equal(regData.password, undefined);
    assert.equal(regData.passwordHash, undefined);

    // Wrong password rejected
    const badLogin = await fetch(`${baseUrl}/api/auth/login`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ email: uniqueEmail, password: 'WrongPassword' })
    });
    assert.equal(badLogin.status, 401);

    // Correct password succeeds
    const goodLogin = await fetch(`${baseUrl}/api/auth/login`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ email: uniqueEmail, password: 'StrongPassword@123' })
    });
    assert.equal(goodLogin.status, 200);
    const loginData = await goodLogin.json();
    assert.ok(loginData.token);
    assert.equal(loginData.password, undefined);
  });

  it('enforces RBAC on /api/admin/users and never leaks demo passwords', async () => {
    const poLogin = await fetch(`${baseUrl}/api/auth/login`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ email: 'procurement@anveshak.demo', password: 'Demo@12345' })
    });
    assert.equal(poLogin.status, 200);
    const poData = await poLogin.json();

    const forbiddenRes = await fetch(`${baseUrl}/api/admin/users`, {
      headers: { Authorization: `Bearer ${poData.token}` }
    });
    assert.equal(forbiddenRes.status, 403);

    const adminLogin = await fetch(`${baseUrl}/api/auth/login`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ email: 'admin@anveshak.demo', password: 'Demo@12345' })
    });
    assert.equal(adminLogin.status, 200);
    const adminData = await adminLogin.json();

    const usersRes = await fetch(`${baseUrl}/api/admin/users`, {
      headers: { Authorization: `Bearer ${adminData.token}` }
    });
    assert.equal(usersRes.status, 200);
    const usersPayload = await usersRes.json();
    assert.ok(Array.isArray(usersPayload.users) && usersPayload.users.length > 0);
    for (const u of usersPayload.users) {
      assert.equal(u.password, undefined);
      assert.equal(u.passwordHash, undefined);
    }
  });

  it('sets security headers and enforces rate limits with HTTP 429', async () => {
    const limited = await startTestServer({
      apiLimiter: createRateLimiter({ windowMs: 60000, max: 100, keyPrefix: 'test-api-rl' }),
      authLimiter: createRateLimiter({ windowMs: 60000, max: 2, keyPrefix: 'test-auth-rl' })
    });
    try {
      const r1 = await fetch(`${limited.baseUrl}/api/auth/login`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ email: 'a@b.com', password: 'password1' })
      });
      assert.equal(r1.headers.get('x-content-type-options'), 'nosniff');
      assert.equal(r1.headers.get('x-frame-options'), 'DENY');
      assert.equal(r1.headers.get('x-powered-by'), null);

      await fetch(`${limited.baseUrl}/api/auth/login`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ email: 'a@b.com', password: 'password1' })
      });

      const r3 = await fetch(`${limited.baseUrl}/api/auth/login`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ email: 'a@b.com', password: 'password1' })
      });
      assert.equal(r3.status, 429);
      assert.ok(r3.headers.get('retry-after'));
    } finally {
      await new Promise((resolve) => limited.server.close(resolve));
    }
  });
});
