import express from 'express';
import { uploadPdf } from '../middleware/uploadMiddleware.js';
import { uploadAndAnalyzeDocument, getDocuments, getDocumentById } from '../controllers/documentController.js';
import { optionalAuth } from '../middleware/authMiddleware.js';

const router = express.Router();

router.post('/upload', optionalAuth, uploadPdf.single('document'), uploadAndAnalyzeDocument);
router.get('/', optionalAuth, getDocuments);
router.get('/:id', optionalAuth, getDocumentById);

export default router;
