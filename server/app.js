import express from 'express';
import cors from 'cors';
import multer from 'multer';
import { getDBStatus } from './config/db.js';
import { INDIAN_STANDARDS_DATABASE } from './services/standardsData.js';
import { getAiServiceCapabilities } from './services/aiClient.js';
import { securityHeaders, corsOptionsDelegate, createRateLimiter } from './middleware/securityMiddleware.js';

import authRoutes from './routes/authRoutes.js';
import analysisRoutes from './routes/analysisRoutes.js';
import documentRoutes from './routes/documentRoutes.js';
import standardRoutes from './routes/standardRoutes.js';
import savedRoutes from './routes/savedRoutes.js';
import reportRoutes from './routes/reportRoutes.js';
import adminRoutes from './routes/adminRoutes.js';
import aiRoutes from './routes/aiRoutes.js';

/**
 * Construct and configure the shared Express application.
 * Reused across standalone server (server.js), Vercel serverless (api/index.js), and automated tests.
 */
export const createApp = (options = {}) => {
  const app = express();

  app.disable('x-powered-by');
  app.use(securityHeaders);
  app.use(cors(corsOptionsDelegate));

  const apiLimiter = options.apiLimiter || createRateLimiter({
    windowMs: Number(process.env.RATE_LIMIT_WINDOW_MS) || 15 * 60 * 1000,
    max: Number(process.env.RATE_LIMIT_MAX) || 300,
    keyPrefix: 'api'
  });

  const authLimiter = options.authLimiter || createRateLimiter({
    windowMs: Number(process.env.AUTH_RATE_LIMIT_WINDOW_MS) || 15 * 60 * 1000,
    max: Number(process.env.AUTH_RATE_LIMIT_MAX) || 40,
    keyPrefix: 'auth',
    message: 'Too many authentication attempts. Please try again later.'
  });

  app.use(express.json({ limit: '10mb' }));
  app.use(express.urlencoded({ extended: true, limit: '10mb' }));

  app.use('/api', apiLimiter);
  app.use('/api/auth/login', authLimiter);
  app.use('/api/auth/register', authLimiter);

  // Health Check & Honest Capability Telemetry
  app.get('/api/health', async (req, res) => {
    const pyCaps = await getAiServiceCapabilities({ connectTimeoutMs: 1000 });
    res.json({
      status: 'online',
      timestamp: new Date().toISOString(),
      service: 'AI Indian Standards Recommendation Engine API',
      database: getDBStatus(),
      standardsCount: INDIAN_STANDARDS_DATABASE.length,
      capabilities: {
        pdfTextExtraction: true,
        pageIndexedExtraction: Boolean(pyCaps.available && pyCaps.pdf_extraction?.page_indexed),
        ocr: Boolean(pyCaps.available && pyCaps.ocr?.available),
        semanticRetrieval: Boolean(pyCaps.available && pyCaps.semantic_retrieval?.faiss_available),
        llmConfigured: Boolean(process.env.GEMINI_API_KEY),
        aiMicroserviceConfigured: pyCaps.configured,
        aiMicroserviceAvailable: pyCaps.available
      },
      aiMicroservice: {
        configured: pyCaps.configured,
        available: pyCaps.available,
        version: pyCaps.version || null,
        ocrReason: pyCaps.ocr?.reason || pyCaps.reason || null
      },
      responsibleAIDisclaimer: 'Decision-support only. Always verify active BIS standards and QCO mandates before issuing tenders.'
    });
  });

  // API Routes
  app.use('/api/auth', authRoutes);
  app.use('/api/analysis', analysisRoutes);
  app.use('/api/documents', documentRoutes);
  app.use('/api/standards', standardRoutes);
  app.use('/api/saved-standards', savedRoutes);
  app.use('/api/reports', reportRoutes);
  app.use('/api/admin', adminRoutes);
  app.use('/api/ai', aiRoutes);

  // 404 Route handler
  app.use('*', (req, res) => {
    res.status(404).json({ message: `Endpoint ${req.originalUrl} not found.` });
  });

  // Centralized error handling middleware
  app.use((err, req, res, next) => {
    if (err instanceof multer.MulterError) {
      const msg = err.code === 'LIMIT_FILE_SIZE'
        ? 'Uploaded file exceeds the 20 MB maximum limit.'
        : `File upload error: ${err.message}`;
      return res.status(400).json({ error: true, message: msg });
    }

    if (err && err.type === 'entity.parse.failed') {
      return res.status(400).json({ error: true, message: 'Malformed JSON request body.' });
    }

    const status = err?.status || (err?.message?.includes('Only PDF documents') ? 400 : 500);
    if (status >= 500) {
      console.error('[API Error]:', err?.message || err);
    }

    return res.status(status).json({
      error: true,
      message: err?.message || 'Internal Server Error',
      disclaimer: 'System encountered an exception while processing the request.'
    });
  });

  return app;
};

export default createApp;
