import express from 'express';
import {
  createAnalysis,
  getAnalyses,
  getAnalysisById,
  deleteAnalysis
} from '../controllers/analysisController.js';
import { optionalAuth } from '../middleware/authMiddleware.js';
import { validateAnalysisInput } from '../middleware/validateMiddleware.js';

const router = express.Router();

router.post('/', optionalAuth, validateAnalysisInput, createAnalysis);
router.get('/', optionalAuth, getAnalyses);
router.get('/:id', optionalAuth, getAnalysisById);
router.delete('/:id', optionalAuth, deleteAnalysis);

export default router;
