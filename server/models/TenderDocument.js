import mongoose from 'mongoose';

const pageExtractionSchema = new mongoose.Schema({
  pageNumber: Number,
  text: String,
  charCount: Number,
  status: String,
  extractionMethod: String,
  warnings: [String]
}, { _id: false });

const tenderDocumentSchema = new mongoose.Schema({
  userId: {
    type: mongoose.Schema.Types.Mixed,
    ref: 'User',
    required: false,
    index: true,
  },
  userEmail: {
    type: String,
    trim: true,
    default: '',
    index: true,
  },
  organization: {
    type: String,
    default: '',
  },
  isDemo: {
    type: Boolean,
    default: false,
    index: true,
  },
  originalName: {
    type: String,
    required: true,
  },
  mimeType: {
    type: String,
    default: 'application/pdf',
  },
  size: {
    type: Number,
    required: true,
  },
  totalPages: {
    type: Number,
    default: 1,
  },
  extractionEngine: {
    type: String,
    default: 'node-js-fallback',
  },
  extractionStatus: {
    type: String,
    default: 'extracted',
  },
  extractionMethodsUsed: [String],
  ocrUsed: {
    type: Boolean,
    default: false,
  },
  warnings: [String],
  pages: [pageExtractionSchema],
  extractedText: {
    type: String,
    required: true,
  },
  structuredRequirements: [{
    section: String,
    clause: String,
    extractedRequirement: String,
    sourcePage: Number
  }],
  structuredExtraction: {
    type: mongoose.Schema.Types.Mixed,
    default: null,
  },
  status: {
    type: String,
    enum: ['uploaded', 'parsed', 'analyzed', 'failed'],
    default: 'uploaded',
  },
  analysisId: {
    type: mongoose.Schema.Types.Mixed,
    ref: 'Analysis',
    default: null,
  }
}, { timestamps: true });

export const TenderDocument = mongoose.models.TenderDocument || mongoose.model('TenderDocument', tenderDocumentSchema);
