import mongoose from 'mongoose';
import { parsePdfBuffer } from '../services/documentParser.js';
import { extractPdfWithPythonService } from '../services/aiClient.js';
import { findRelevantStandards, detectLanguage } from '../services/aiService.js';
import { Analysis } from '../models/Analysis.js';
import { TenderDocument } from '../models/TenderDocument.js';
import { memoryAnalyses } from './analysisController.js';
import { normalizeRoleKey } from '../middleware/authMiddleware.js';

export const memoryDocuments = [];

function mapPythonStructuredClauses(pyStructured = {}, fallbackPages = []) {
  const clauses = [];

  for (const item of pyStructured.indian_standards || []) {
    clauses.push({
      section: 'Indian Standards Citations',
      clause: item.normalized_code || item.standard_number,
      extractedRequirement: item.supporting_text || item.standard_number,
      sourcePage: item.source_page
    });
  }
  for (const spec of pyStructured.technical_specifications || []) {
    clauses.push({
      section: spec.parameter || 'Technical Specification',
      clause: `${spec.value}${spec.unit ? ' ' + spec.unit : ''}`,
      extractedRequirement: spec.supporting_text,
      sourcePage: spec.source_page
    });
  }
  for (const req of [
    ...(pyStructured.testing_requirements || []),
    ...(pyStructured.certification_requirements || []),
    ...(pyStructured.safety_requirements || []),
    ...(pyStructured.installation_requirements || [])
  ]) {
    clauses.push({
      section: req.category || 'Requirement',
      clause: `Page ${req.source_page}`,
      extractedRequirement: req.supporting_text || req.requirement,
      sourcePage: req.source_page
    });
  }

  if (clauses.length === 0) {
    for (const p of fallbackPages) {
      if (p.text && clauses.length < 15) {
        clauses.push({
          section: `Page ${p.page_number}`,
          clause: `Page ${p.page_number}`,
          extractedRequirement: p.text.slice(0, 220),
          sourcePage: p.page_number
        });
      }
    }
  }

  return clauses.slice(0, 40);
}

export const uploadAndAnalyzeDocument = async (req, res) => {
  try {
    if (!req.file) {
      return res.status(400).json({ message: 'No PDF file uploaded. Please upload a tender document in PDF format.' });
    }

    const { customApiKey = '', tenderTitle = '' } = req.body;
    const originalName = req.file.originalname;
    const fileSize = req.file.size;

    // Step 1: Attempt Python FastAPI page-indexed extraction first, with graceful JS fallback
    let extractedText = '';
    let totalPages = 1;
    let pages = [];
    let extractionEngine = 'node-js-fallback';
    let extractionStatus = 'extracted';
    let extractionMethodsUsed = ['pdf-parse'];
    let ocrUsed = false;
    let warnings = [];
    let structuredExtraction = null;
    let structuredClauses = [];
    let fallbackNotice = null;

    const pyAttempt = await extractPdfWithPythonService(req.file.buffer, originalName, tenderTitle);

    if (pyAttempt.validationError) {
      return res.status(pyAttempt.statusCode || 400).json({ message: pyAttempt.message });
    }

    if (pyAttempt.usedPythonService && pyAttempt.data) {
      const py = pyAttempt.data;
      extractionEngine = 'python-fastapi';
      extractionStatus = py.extraction_status || 'extracted';
      extractionMethodsUsed = py.extraction_methods_used || [];
      ocrUsed = Boolean(py.ocr_used);
      warnings = Array.isArray(py.warnings) ? py.warnings : [];
      totalPages = py.total_pages || py.pages?.length || 1;
      structuredExtraction = py.structured_extraction || null;

      pages = (py.pages || []).map((p) => ({
        pageNumber: p.page_number,
        text: p.text || '',
        charCount: p.char_count || 0,
        status: p.status || 'extracted',
        extractionMethod: p.extraction_method || 'pypdf',
        warnings: p.warnings || []
      }));

      extractedText = pages
        .filter((p) => p.text && p.text.trim().length > 0)
        .map((p) => `[Page ${p.pageNumber}]\n${p.text}`)
        .join('\n\n');

      structuredClauses = mapPythonStructuredClauses(structuredExtraction || {}, py.pages || []);
    } else {
      if (pyAttempt.fallbackReason && pyAttempt.fallbackReason !== 'AI_SERVICE_URL not configured') {
        fallbackNotice = 'Processed via local Node.js parser (AI microservice unavailable).';
        warnings.push(fallbackNotice);
      }

      // Graceful JavaScript fallback
      let parsed;
      try {
        parsed = await parsePdfBuffer(req.file.buffer);
      } catch (parseErr) {
        return res.status(400).json({ message: parseErr.message });
      }
      extractedText = parsed.text;
      totalPages = parsed.numPages || 1;
      structuredClauses = parsed.structuredRequirements || [];
      pages = [
        {
          pageNumber: 1,
          text: extractedText,
          charCount: extractedText.length,
          status: 'extracted',
          extractionMethod: 'pdf-parse',
          warnings: totalPages > 1 ? ['Node.js fallback parser does not split multi-page boundaries individually.'] : []
        }
      ];
    }

    if (!extractedText || extractedText.trim().length < 20) {
      return res.status(400).json({
        message: 'Could not extract sufficient text from the uploaded PDF. Please ensure the PDF is text-searchable (not a scanned image).',
        warnings
      });
    }

    // Step 2: Auto-detect product name or title from Python structured extraction or document text
    let inferredProductName = tenderTitle.trim();
    if (!inferredProductName && structuredExtraction?.product_name?.value && !structuredExtraction.product_name.uncertain) {
      inferredProductName = structuredExtraction.product_name.value;
    }
    if (!inferredProductName) {
      const lower = extractedText.toLowerCase();
      if (lower.includes('street light') || lower.includes('led luminaire')) inferredProductName = 'LED Street Lighting Equipment';
      else if (lower.includes('submersible') || lower.includes('pump')) inferredProductName = 'Borewell Submersible Pump Set';
      else if (lower.includes('transformer')) inferredProductName = 'Power & Distribution Transformer';
      else if (lower.includes('tmt') || lower.includes('rebar') || lower.includes('fe 500') || lower.includes('steel bar')) inferredProductName = 'High-Yield TMT Steel Reinforcement Bars';
      else if (lower.includes('cement') || lower.includes('concrete')) inferredProductName = 'Structural Cement & Concrete';
      else if (lower.includes('pipe') || lower.includes('hdpe')) inferredProductName = 'Water Supply HDPE Piping Network';
      else if (lower.includes('solar') || lower.includes('photovoltaic')) inferredProductName = 'Solar PV Power Modules';
      else if (lower.includes('cable') || lower.includes('wire')) inferredProductName = 'LT / HT Power Distribution Cables';
      else if (lower.includes('helmet') || lower.includes('ppe') || lower.includes('footwear')) inferredProductName = 'Industrial PPE & Safety Gear';
      else inferredProductName = originalName.replace(/\.pdf$/i, '').replace(/[-_]+/g, ' ');
    }

    const isDemo = Boolean(req.user?.isDemo || req.user?.email?.includes('@anveshak.demo'));
    const roleKey = normalizeRoleKey(req.user?.accountType || req.user?.role);
    const rolePrefix = roleKey === 'government_department' ? 'dept' : (roleKey === 'psu' ? 'psu' : (roleKey === 'admin' ? 'admin' : 'po'));
    const demoKey = isDemo ? `${rolePrefix}_doc_${Date.now()}` : undefined;

    // Step 3: Persist TenderDocument record immediately after parsing
    const docPayload = {
      userId: req.user?._id || null,
      userEmail: req.user?.email || '',
      organization: req.user?.organizationName || req.user?.organization || '',
      isDemo,
      originalName,
      mimeType: req.file.mimetype || 'application/pdf',
      size: fileSize,
      totalPages,
      extractionEngine,
      extractionStatus,
      extractionMethodsUsed,
      ocrUsed,
      warnings,
      pages,
      extractedText: extractedText.substring(0, 50000),
      structuredRequirements: structuredClauses,
      structuredExtraction,
      status: 'parsed',
      analysisId: null,
      createdAt: new Date().toISOString()
    };

    let savedDoc = null;
    if (mongoose.connection?.readyState === 1) {
      try {
        savedDoc = await TenderDocument.create(docPayload);
        const plainDoc = savedDoc.toObject ? savedDoc.toObject() : savedDoc;
        memoryDocuments.unshift(plainDoc);
      } catch (dbErr) {
        savedDoc = { _id: 'doc_' + Date.now(), ...docPayload };
        memoryDocuments.unshift(savedDoc);
      }
    } else {
      savedDoc = { _id: 'doc_' + Date.now(), ...docPayload };
      memoryDocuments.unshift(savedDoc);
    }

    // Step 4: Run AI Standards Recommendation Engine
    const detectedLang = detectLanguage(extractedText);
    const aiResult = await findRelevantStandards(extractedText, '', customApiKey, inferredProductName);

    if (!aiResult.success) {
      savedDoc.status = 'failed';
      return res.status(200).json({
        success: false,
        message: aiResult.message || 'No applicable Indian Standards found for this tender document.',
        extractedTextSnippet: extractedText.substring(0, 500),
        documentId: savedDoc._id
      });
    }

    // Step 5: Save Analysis Record linked to persisted TenderDocument
    const resolvedConfidence = aiResult.overallConfidence ?? aiResult.confidenceScore ?? 88;
    const resolvedConfidenceLabel = aiResult.overallConfidenceLabel || aiResult.confidenceLabel || 'Highly Relevant';

    const analysisData = {
      userId: req.user?._id || null,
      userEmail: req.user?.email || '',
      organization: req.user?.organizationName || req.user?.organization || '',
      accountType: req.user?.accountType || 'procurement_officer',
      isDemo,
      demoKey,
      inputType: 'tender_pdf',
      productName: inferredProductName,
      productCategory: aiResult.primaryStandards?.[0]?.category || aiResult.detectedCategory || 'General Procurement',
      quantity: 'As per Tender BOQ',
      rawInput: extractedText.substring(0, 4000),
      language: 'en',
      detectedLanguage: detectedLang,
      explanation: aiResult.explanation || aiResult.aiExplanation?.summary || '',
      requirementEvidence: aiResult.requirementEvidence || [],
      structuredRequirements: aiResult.structuredRequirements || [],
      extractedRequirements: aiResult.extractedRequirements || [],
      primaryStandards: aiResult.primaryStandards || [],
      relatedStandards: aiResult.relatedStandards || [],
      alternativeStandards: aiResult.alternativeStandards || [],
      testingStandards: aiResult.testingStandards || [],
      safetyStandards: aiResult.safetyStandards || [],
      certifications: aiResult.certifications || [],
      outdatedReferences: aiResult.outdatedReferences || [],
      tenderGaps: aiResult.tenderGaps || [],
      procurementReadiness: aiResult.procurementReadiness || { totalScore: 88, statusLabel: 'Readiness Evaluated', actionCount: 1 },
      improvedSpecification: aiResult.improvedSpecification || null,
      aiExplanation: aiResult.aiExplanation,
      confidenceScore: resolvedConfidence,
      confidenceLabel: resolvedConfidenceLabel,
      documentMetadata: {
        documentId: String(savedDoc._id),
        filename: originalName,
        fileSize,
        totalPages,
        extractedClausesCount: structuredClauses.length,
        extractionEngine,
        extractionStatus,
        ocrUsed
      },
      createdAt: new Date().toISOString()
    };

    let savedAnalysis = null;
    if (mongoose.connection?.readyState === 1) {
      try {
        savedAnalysis = await Analysis.create(analysisData);
        const plain = savedAnalysis.toObject ? savedAnalysis.toObject() : savedAnalysis;
        memoryAnalyses.unshift(plain);
      } catch (e) {
        const memoryId = 'analysis_doc_' + Date.now();
        savedAnalysis = { _id: memoryId, id: memoryId, ...analysisData };
        memoryAnalyses.unshift(savedAnalysis);
      }
    } else {
      const memoryId = 'analysis_doc_' + Date.now();
      savedAnalysis = { _id: memoryId, id: memoryId, ...analysisData };
      memoryAnalyses.unshift(savedAnalysis);
    }

    // Link persisted TenderDocument -> Analysis
    savedDoc.status = 'analyzed';
    savedDoc.analysisId = savedAnalysis._id;
    const memDoc = memoryDocuments.find(d => String(d._id) === String(savedDoc._id));
    if (memDoc) {
      memDoc.status = 'analyzed';
      memDoc.analysisId = savedAnalysis._id;
    }
    if (mongoose.connection?.readyState === 1 && mongoose.Types.ObjectId.isValid(savedDoc._id)) {
      try {
        await TenderDocument.findByIdAndUpdate(savedDoc._id, {
          status: 'analyzed',
          analysisId: savedAnalysis._id
        });
      } catch (e) {}
    }

    return res.status(201).json({
      success: true,
      analysis: savedAnalysis,
      document: {
        _id: savedDoc._id,
        filename: originalName,
        size: fileSize,
        pages: totalPages,
        pageExtractions: pages.map(({ pageNumber, charCount, status, extractionMethod, warnings: pw }) => ({
          pageNumber,
          charCount,
          status,
          extractionMethod,
          warnings: pw
        })),
        extractionEngine,
        extractionStatus,
        extractionMethodsUsed,
        ocrUsed,
        warnings,
        status: 'analyzed',
        analysisId: savedAnalysis._id,
        structuredClauses: structuredClauses.slice(0, 15),
        structuredExtraction
      }
    });
  } catch (error) {
    console.error('Document Upload & Analysis Error:', error);
    return res.status(500).json({ message: 'Tender document analysis failed: ' + error.message });
  }
};

export const getDocuments = async (req, res) => {
  try {
    const user = req.user;
    if (!user) {
      return res.json([]);
    }

    const userId = String(user._id || '');
    const userEmail = (user.email || '').toLowerCase().trim();
    const userOrg = (user.organizationName || user.organization || '').trim();
    const roleKey = normalizeRoleKey(user.accountType || user.role);
    const isDemo = Boolean(user.isDemo || userEmail.includes('@anveshak.demo'));

    let docs = [];
    if (mongoose.connection?.readyState === 1) {
      try {
        const filters = [];
        if (userId) filters.push({ userId: user._id }, { userId });
        if (userEmail) filters.push({ userEmail });
        if (roleKey !== 'procurement_officer' && userOrg) filters.push({ organization: userOrg });

        const query = roleKey === 'admin'
          ? {}
          : isDemo
            ? { $or: [{ isDemo: true }, ...filters] }
            : { $or: filters, isDemo: { $ne: true } };

        docs = await TenderDocument.find(query).select('-extractedText').sort({ createdAt: -1 }).limit(100);
      } catch (e) {
        docs = [];
      }
    }

    if (!docs || docs.length === 0) {
      docs = memoryDocuments.filter(d => {
        if (roleKey === 'admin') return true;
        if (isDemo && d.isDemo) return true;
        if (d.isDemo && !isDemo) return false;
        if (userId && d.userId && String(d.userId) === userId) return true;
        if (userEmail && d.userEmail && d.userEmail.toLowerCase() === userEmail) return true;
        if (roleKey !== 'procurement_officer' && userOrg && d.organization === userOrg) return true;
        return false;
      }).map(({ extractedText, ...meta }) => meta);
    }

    return res.json(docs);
  } catch (error) {
    return res.status(500).json({ message: 'Error retrieving documents: ' + error.message });
  }
};

export const getDocumentById = async (req, res) => {
  try {
    const { id } = req.params;
    let doc = null;

    if (mongoose.connection?.readyState === 1) {
      try {
        if (mongoose.Types.ObjectId.isValid(id)) {
          doc = await TenderDocument.findById(id);
        }
      } catch (e) {}
    }

    if (!doc) {
      doc = memoryDocuments.find(d => String(d._id) === String(id));
    }

    if (!doc) {
      return res.status(404).json({ message: 'Document not found.' });
    }

    if (!doc.isDemo) {
      if (!req.user) {
        return res.status(401).json({ message: 'Authentication required to view this document.' });
      }
      const userId = String(req.user._id || '');
      const userEmail = (req.user.email || '').toLowerCase().trim();
      const userOrg = (req.user.organizationName || req.user.organization || '').trim();
      const roleKey = normalizeRoleKey(req.user.role || req.user.accountType);

      const isOwner = (doc.userId && String(doc.userId) === userId) ||
                      (doc.userEmail && doc.userEmail.toLowerCase() === userEmail);
      const isOrgMember = userOrg && doc.organization === userOrg && roleKey !== 'procurement_officer';

      if (!isOwner && !isOrgMember && roleKey !== 'admin') {
        return res.status(403).json({ message: 'Access denied to this document.' });
      }
    }

    return res.json(doc);
  } catch (error) {
    return res.status(500).json({ message: 'Error retrieving document: ' + error.message });
  }
};
