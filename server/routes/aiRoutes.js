import express from 'express';
import {
  getAiCapabilities,
  semanticSearch,
  classifyProcurement,
  queryGroundedRag,
  runAgentWorkflow,
  getExperimentsReport
} from '../controllers/aiController.js';
import { optionalAuth } from '../middleware/authMiddleware.js';

const router = express.Router();

router.get('/capabilities', optionalAuth, getAiCapabilities);
router.get('/experiments', optionalAuth, getExperimentsReport);
router.post('/semantic-search', optionalAuth, semanticSearch);
router.post('/classify', optionalAuth, classifyProcurement);
router.post('/rag', optionalAuth, queryGroundedRag);
router.post('/agent', optionalAuth, runAgentWorkflow);

export default router;
