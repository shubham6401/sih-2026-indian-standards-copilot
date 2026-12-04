/**
 * Security Headers, CORS, and In-Memory Sliding-Window Rate Limiting Middleware
 */

export const securityHeaders = (req, res, next) => {
  res.setHeader('X-Content-Type-Options', 'nosniff');
  res.setHeader('X-Frame-Options', 'DENY');
  res.setHeader('Referrer-Policy', 'strict-origin-when-cross-origin');
  res.setHeader('X-XSS-Protection', '0');
  res.setHeader('Cross-Origin-Resource-Policy', 'same-site');
  res.setHeader('Permissions-Policy', 'camera=(), microphone=(self), geolocation=()');
  next();
};

export const getAllowedOrigins = () => {
  const raw = (process.env.CORS_ORIGIN || '').trim();
  if (!raw) return null;
  if (raw === '*') return '*';
  return raw
    .split(',')
    .map((o) => o.trim())
    .filter(Boolean);
};

export const corsOptionsDelegate = (req, callback) => {
  const allowed = getAllowedOrigins();
  const origin = req.header('Origin');

  // Same-origin / server-to-server / curl requests without Origin header
  if (!origin) {
    return callback(null, {
      origin: true,
      methods: ['GET', 'POST', 'PUT', 'PATCH', 'DELETE', 'OPTIONS'],
      allowedHeaders: ['Content-Type', 'Authorization', 'x-api-key']
    });
  }

  // Explicit allowlist
  if (Array.isArray(allowed)) {
    const isAllowed = allowed.includes(origin);
    return callback(isAllowed ? null : new Error(`Origin ${origin} not allowed by CORS policy`), {
      origin: isAllowed,
      methods: ['GET', 'POST', 'PUT', 'PATCH', 'DELETE', 'OPTIONS'],
      allowedHeaders: ['Content-Type', 'Authorization', 'x-api-key']
    });
  }

  // Wildcard or development default (allow localhost / vercel preview in dev)
  if (allowed === '*' || process.env.NODE_ENV !== 'production') {
    return callback(null, {
      origin: true,
      methods: ['GET', 'POST', 'PUT', 'PATCH', 'DELETE', 'OPTIONS'],
      allowedHeaders: ['Content-Type', 'Authorization', 'x-api-key']
    });
  }

  // Production without explicit CORS_ORIGIN: allow same host or *.vercel.app
  const isLocalOrVercel =
    /^https?:\/\/(localhost|127\.0\.0\.1)(:\d+)?$/i.test(origin) ||
    /^https:\/\/[a-z0-9-]+\.vercel\.app$/i.test(origin);

  return callback(null, {
    origin: isLocalOrVercel,
    methods: ['GET', 'POST', 'PUT', 'PATCH', 'DELETE', 'OPTIONS'],
    allowedHeaders: ['Content-Type', 'Authorization', 'x-api-key']
  });
};

/**
 * Create a lightweight sliding-window rate limiter middleware.
 */
export const createRateLimiter = ({
  windowMs = 15 * 60 * 1000,
  max = 200,
  keyPrefix = 'api',
  message = 'Too many requests. Please wait before retrying.'
} = {}) => {
  const hits = new Map();

  const cleanupInterval = setInterval(() => {
    const cutoff = Date.now() - windowMs;
    for (const [key, timestamps] of hits.entries()) {
      const recent = timestamps.filter((t) => t > cutoff);
      if (recent.length === 0) {
        hits.delete(key);
      } else {
        hits.set(key, recent);
      }
    }
  }, Math.min(windowMs, 60 * 1000));

  if (typeof cleanupInterval.unref === 'function') {
    cleanupInterval.unref();
  }

  return (req, res, next) => {
    if (process.env.DISABLE_RATE_LIMIT === 'true') {
      return next();
    }

    const clientIp =
      req.ip ||
      req.headers['x-forwarded-for']?.split(',')[0]?.trim() ||
      req.socket?.remoteAddress ||
      'unknown';

    const key = `${keyPrefix}:${clientIp}`;
    const now = Date.now();
    const cutoff = now - windowMs;

    const existing = hits.get(key) || [];
    const recent = existing.filter((ts) => ts > cutoff);

    const resetSeconds = Math.ceil(windowMs / 1000);
    res.setHeader('RateLimit-Limit', String(max));

    if (recent.length >= max) {
      res.setHeader('RateLimit-Remaining', '0');
      res.setHeader('RateLimit-Reset', String(resetSeconds));
      res.setHeader('Retry-After', String(resetSeconds));
      return res.status(429).json({
        error: true,
        message
      });
    }

    recent.push(now);
    hits.set(key, recent);
    res.setHeader('RateLimit-Remaining', String(Math.max(0, max - recent.length)));
    res.setHeader('RateLimit-Reset', String(resetSeconds));

    return next();
  };
};
