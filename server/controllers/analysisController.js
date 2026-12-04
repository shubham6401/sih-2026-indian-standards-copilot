import mongoose from 'mongoose';
import { Analysis } from '../models/Analysis.js';
import { findRelevantStandards } from '../services/aiService.js';
import { DEMO_ANALYSES } from '../seed/demoData.js';
import { normalizeRoleKey } from '../middleware/authMiddleware.js';

export const memoryAnalyses = DEMO_ANALYSES.map(a => ({
  _id: a._id || a.demoKey,
  id: a.id || a._id || a.demoKey,
  ...a
}));

export const createAnalysis = async (req, res) => {
  try {
    const {
      productName,
      productCategory = 'General',
      rawInput,
      quantity = '',
      additionalRequirements = '',
      language = 'en',
      customApiKey = '',
      inputType = 'specification',
      confirmedRequirements = null
    } = req.body;

    if (!rawInput && !productName) {
      return res.status(400).json({ message: 'Please provide a product name or technical specification.' });
    }

    const fullSpec = `${productName ? productName + '. ' : ''}${rawInput || ''} ${additionalRequirements || ''}`.trim();

    // Run AI / RAG Copilot Recommendation Engine
    const aiResult = await findRelevantStandards(fullSpec, productCategory, customApiKey, productName);

    // If ambiguous (Scenario 3 / Missing info), return full clarification payload
    if (aiResult.requiresClarification) {
      return res.status(200).json({
        success: true,
        requiresClarification: true,
        detectedLanguage: aiResult.detectedLanguage,
        clarificationMessage: aiResult.clarificationMessage || aiResult.ambiguityDetails?.reason,
        clarificationQuestions: aiResult.clarificationQuestions || aiResult.ambiguityDetails?.clarificationQuestions || [],
        detectedEntity: aiResult.detectedEntity || aiResult.ambiguityDetails?.detectedEntity || 'Procurement Item',
        ambiguityDetails: aiResult.ambiguityDetails
      });
    }

    if (!aiResult.success) {
      return res.status(200).json({
        success: false,
        detectedLanguage: aiResult.detectedLanguage,
        message: aiResult.message || 'No sufficiently relevant Indian Standards were identified.'
      });
    }

    const isDemo = Boolean(req.user?.isDemo || req.user?.email?.includes('@anveshak.demo'));
    const roleKey = normalizeRoleKey(req.user?.accountType || req.user?.role);
    const rolePrefix = roleKey === 'government_department' ? 'dept' : (roleKey === 'psu' ? 'psu' : (roleKey === 'admin' ? 'admin' : 'po'));
    const demoKey = isDemo ? `${rolePrefix}_analysis_${Date.now()}` : undefined;

    const resolvedConfidence = aiResult.overallConfidence ?? aiResult.confidenceScore ?? 85;
    const resolvedConfidenceLabel = aiResult.overallConfidenceLabel || aiResult.confidenceLabel || 'Relevant';

    const analysisData = {
      userId: req.user?._id || null,
      userEmail: req.user?.email || '',
      organization: req.user?.organizationName || req.user?.organization || '',
      accountType: req.user?.accountType || 'procurement_officer',
      isDemo,
      demoKey,
      productName: (productName || '').trim() || aiResult.detectedProduct || 'Procurement Item',
      productCategory: productCategory !== 'General' ? productCategory : (aiResult.detectedCategory || 'General'),
      rawInput: rawInput || fullSpec,
      quantity,
      additionalRequirements,
      language,
      detectedLanguage: aiResult.detectedLanguage || 'English',
      inputType,
      confidenceScore: resolvedConfidence,
      confidenceLabel: resolvedConfidenceLabel,
      explanation: aiResult.explanation || aiResult.aiExplanation?.summary || 'Analyzed against Bureau of Indian Standards corpus.',
      aiExplanation: aiResult.aiExplanation || null,
      requirementEvidence: aiResult.requirementEvidence || [],
      structuredRequirements: confirmedRequirements || aiResult.structuredRequirements || [],
      extractedRequirements: aiResult.extractedRequirements || [],
      primaryStandards: aiResult.primaryStandards || [],
      relatedStandards: aiResult.relatedStandards || [],
      alternativeStandards: aiResult.alternativeStandards || [],
      testingStandards: aiResult.testingStandards || [],
      safetyStandards: aiResult.safetyStandards || [],
      certifications: aiResult.certifications || aiResult.certificationRequirements || [],
      certificationRequirements: aiResult.certifications || aiResult.certificationRequirements || [],
      outdatedReferences: aiResult.outdatedReferences || [],
      tenderGaps: aiResult.tenderGaps || [],
      procurementReadiness: aiResult.procurementReadiness || { totalScore: 80, statusLabel: 'Readiness Evaluated', actionCount: 1 },
      improvedSpecification: aiResult.improvedSpecification || '',
      createdAt: new Date().toISOString()
    };

    let savedAnalysis = null;
    if (mongoose.connection?.readyState === 1) {
      try {
        savedAnalysis = await Analysis.create(analysisData);
        const plainSaved = savedAnalysis.toObject ? savedAnalysis.toObject() : savedAnalysis;
        memoryAnalyses.unshift(plainSaved);
      } catch (dbErr) {
        const memoryId = 'analysis_' + Date.now();
        savedAnalysis = { _id: memoryId, id: memoryId, ...analysisData };
        memoryAnalyses.unshift(savedAnalysis);
      }
    } else {
      const memoryId = 'analysis_' + Date.now();
      savedAnalysis = { _id: memoryId, id: memoryId, ...analysisData };
      memoryAnalyses.unshift(savedAnalysis);
    }

    return res.status(201).json({
      success: true,
      message: 'Analysis completed successfully',
      analysis: savedAnalysis
    });
  } catch (error) {
    console.error('Error creating analysis:', error);
    return res.status(500).json({ message: 'Error processing recommendation: ' + error.message });
  }
};

export const getAnalyses = async (req, res) => {
  try {
    const user = req.user;
    if (!user) {
      return res.json([]);
    }

    const roleKey = normalizeRoleKey(user.accountType || user.role);
    const userId = user._id ? String(user._id) : null;
    const userEmail = (user.email || '').toLowerCase().trim();
    const userOrg = (user.organizationName || user.organization || '').trim();
    const isDemo = Boolean(
      user.isDemo ||
      userEmail.includes('@anveshak.demo') ||
      (userId && userId.startsWith('user_demo_'))
    );

    let list = [];

    if (mongoose.connection?.readyState === 1) {
      try {
        let query = {};

        const userIdentityFilters = [];
        if (user._id) userIdentityFilters.push({ userId: user._id });
        if (userId) userIdentityFilters.push({ userId: userId });
        if (userEmail) userIdentityFilters.push({ userEmail: userEmail });

        if (isDemo) {
          if (roleKey === 'admin') {
            query = {
              $or: [
                { isDemo: true },
                ...userIdentityFilters
              ]
            };
          } else if (roleKey === 'government_department') {
            query = {
              $or: [
                { demoKey: { $regex: '^dept_', $options: 'i' } },
                ...userIdentityFilters
              ]
            };
          } else if (roleKey === 'psu') {
            query = {
              $or: [
                { demoKey: { $regex: '^psu_', $options: 'i' } },
                ...userIdentityFilters
              ]
            };
          } else {
            query = {
              $or: [
                { demoKey: { $regex: '^po_', $options: 'i' } },
                ...userIdentityFilters
              ]
            };
          }
        } else {
          if (roleKey === 'procurement_officer') {
            query = {
              $or: userIdentityFilters.length > 0 ? userIdentityFilters : [{ userId: user._id }],
              isDemo: { $ne: true }
            };
          } else if (roleKey === 'government_department' || roleKey === 'psu' || roleKey === 'admin') {
            const orgFilters = [...userIdentityFilters];
            if (userOrg) {
              orgFilters.push({ organization: userOrg });
            }
            query = {
              $or: orgFilters,
              isDemo: { $ne: true }
            };
          }
        }

        list = await Analysis.find(query).sort({ createdAt: -1 }).limit(200);
      } catch (dbErr) {
        list = [];
      }
    }

    if (!list || list.length === 0) {
      const matchesUser = (a) => {
        if (!a) return false;
        if (userEmail && a.userEmail && a.userEmail.toLowerCase() === userEmail) return true;
        if (userId && a.userId && String(a.userId) === userId) return true;
        return false;
      };

      if (isDemo) {
        if (roleKey === 'admin') {
          list = memoryAnalyses;
        } else if (roleKey === 'government_department') {
          list = memoryAnalyses.filter(a => a.demoKey?.startsWith('dept_') || matchesUser(a));
        } else if (roleKey === 'psu') {
          list = memoryAnalyses.filter(a => a.demoKey?.startsWith('psu_') || matchesUser(a));
        } else {
          list = memoryAnalyses.filter(a => a.demoKey?.startsWith('po_') || matchesUser(a));
        }
      } else {
        list = memoryAnalyses.filter(a => {
          if (a.isDemo) return false;
          if (matchesUser(a)) return true;
          if (roleKey !== 'procurement_officer' && userOrg && a.organization === userOrg) return true;
          return false;
        });
      }
    }

    return res.json(list || []);
  } catch (error) {
    return res.status(500).json({ message: 'Error retrieving analysis history: ' + error.message });
  }
};

export const getAnalysisById = async (req, res) => {
  try {
    const { id } = req.params;
    let analysis = null;

    if (mongoose.connection?.readyState === 1) {
      try {
        if (mongoose.Types.ObjectId.isValid(id)) {
          analysis = await Analysis.findById(id);
        }
      } catch (dbErr) {}

      if (!analysis) {
        try {
          analysis = await Analysis.findOne({
            $or: [{ _id: id }, { demoKey: id }]
          });
        } catch (e) {}
      }
    }

    if (!analysis) {
      analysis = memoryAnalyses.find(a => String(a._id) === String(id) || a.demoKey === id || String(a.id) === String(id));
    }

    if (!analysis) {
      return res.status(404).json({ message: 'Analysis report not found.' });
    }

    // Check authorization for non-demo records
    if (!analysis.isDemo && !analysis.demoKey) {
      if (!req.user) {
        return res.status(401).json({ message: 'Authentication required to view this report.' });
      }

      const userId = String(req.user._id);
      const isOwner = (analysis.userId && String(analysis.userId) === userId) ||
                      (analysis.userEmail && req.user.email && analysis.userEmail.toLowerCase() === req.user.email.toLowerCase());
      const userOrg = (req.user.organizationName || req.user.organization || '').trim();
      const userRoleKey = normalizeRoleKey(req.user.role || req.user.accountType);
      const isOrgMember = userOrg && analysis.organization === userOrg && userRoleKey !== 'procurement_officer';

      if (!isOwner && !isOrgMember && userRoleKey !== 'admin') {
        return res.status(403).json({ message: 'Access denied: You do not have permission to view this analysis.' });
      }
    }

    return res.json(analysis);
  } catch (error) {
    return res.status(500).json({ message: 'Error retrieving analysis: ' + error.message });
  }
};

export const deleteAnalysis = async (req, res) => {
  try {
    const { id } = req.params;
    const user = req.user;
    if (!user) {
      return res.status(401).json({ message: 'Authentication required.' });
    }

    let existing = null;
    if (mongoose.connection?.readyState === 1) {
      try {
        if (mongoose.Types.ObjectId.isValid(id)) {
          existing = await Analysis.findById(id);
        }
        if (!existing) {
          existing = await Analysis.findOne({ $or: [{ _id: id }, { demoKey: id }] });
        }
      } catch (e) {}
    }
    if (!existing) {
      existing = memoryAnalyses.find(a => String(a._id) === String(id) || a.demoKey === id || String(a.id) === String(id));
    }

    if (!existing) {
      return res.status(404).json({ message: 'Analysis record not found.' });
    }

    const userRoleKey = normalizeRoleKey(user.role || user.accountType);
    if (existing.isDemo || existing.demoKey) {
      if (!user.isDemo && userRoleKey !== 'admin') {
        return res.status(403).json({ message: 'Access denied: Only demo accounts or admins can delete demo records.' });
      }
    } else {
      const isOwner = (existing.userId && String(existing.userId) === String(user._id)) ||
                      (existing.userEmail && user.email && existing.userEmail.toLowerCase() === user.email.toLowerCase());
      const userOrg = (user.organizationName || user.organization || '').trim();
      const isOrgAdmin = userRoleKey === 'admin' || (userOrg && existing.organization === userOrg && userRoleKey !== 'procurement_officer');

      if (!isOwner && !isOrgAdmin) {
        return res.status(403).json({ message: 'Access denied: You cannot delete this analysis.' });
      }
    }

    if (mongoose.connection?.readyState === 1) {
      try {
        await Analysis.findByIdAndDelete(existing._id);
      } catch (dbErr) {}
    }

    const idx = memoryAnalyses.findIndex(a => String(a._id) === String(id) || a.demoKey === id || String(a.id) === String(id));
    if (idx !== -1) {
      memoryAnalyses.splice(idx, 1);
    }

    return res.json({ success: true, message: 'Analysis record deleted successfully' });
  } catch (error) {
    return res.status(500).json({ message: 'Error deleting analysis: ' + error.message });
  }
};
