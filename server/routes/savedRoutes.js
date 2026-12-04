import express from 'express';
import {
  saveStandard,
  getSavedStandards,
  removeSavedStandard
} from '../controllers/savedStandardsController.js';
import { optionalAuth } from '../middleware/authMiddleware.js';
import { validateSavedStandard } from '../middleware/validateMiddleware.js';

const router = express.Router();

router.post('/', optionalAuth, validateSavedStandard, saveStandard);
router.get('/', optionalAuth, getSavedStandards);
router.delete('/:id', optionalAuth, removeSavedStandard);

export default router;
