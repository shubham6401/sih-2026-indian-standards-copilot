import mongoose from 'mongoose';
import { SavedStandard } from '../models/SavedStandard.js';
import { INDIAN_STANDARDS_DATABASE } from '../services/standardsData.js';

const memorySavedStandards = [];

export const saveStandard = async (req, res) => {
  try {
    const { standardNumber, notes = '', tags = [] } = req.body;
    if (!standardNumber) {
      return res.status(400).json({ message: 'standardNumber is required.' });
    }

    const matchedStd = INDIAN_STANDARDS_DATABASE.find(s => s.standardNumber === standardNumber) || {
      standardNumber,
      title: standardNumber,
      category: 'General',
      status: 'Current'
    };

    const recordData = {
      userId: req.user?._id || null,
      standardNumber: matchedStd.standardNumber,
      title: matchedStd.title,
      category: matchedStd.category,
      status: matchedStd.status,
      edition: matchedStd.edition,
      notes,
      tags,
      standardDetails: matchedStd,
      createdAt: new Date()
    };

    let saved = null;
    if (mongoose.connection?.readyState === 1) {
      try {
        saved = await SavedStandard.create(recordData);
      } catch (e) {
        saved = { _id: 'saved_' + Date.now(), ...recordData };
        memorySavedStandards.unshift(saved);
      }
    } else {
      saved = { _id: 'saved_' + Date.now(), ...recordData };
      memorySavedStandards.unshift(saved);
    }

    return res.status(201).json({ success: true, savedStandard: saved });
  } catch (error) {
    return res.status(500).json({ message: 'Error saving standard: ' + error.message });
  }
};

export const getSavedStandards = async (req, res) => {
  try {
    const user = req.user;
    if (!user) {
      return res.json([]);
    }

    const userId = user._id;
    let list = [];

    if (mongoose.connection?.readyState === 1) {
      try {
        list = await SavedStandard.find({ userId }).sort({ createdAt: -1 });
      } catch (e) {
        list = [];
      }
    }

    if (!list || list.length === 0) {
      list = memorySavedStandards.filter(s => String(s.userId) === String(userId));
    }

    return res.json(list || []);
  } catch (error) {
    return res.status(500).json({ message: 'Error retrieving saved standards: ' + error.message });
  }
};

export const removeSavedStandard = async (req, res) => {
  try {
    const { id } = req.params;
    const userId = req.user?._id ? String(req.user._id) : null;

    let deleted = false;
    if (mongoose.connection?.readyState === 1) {
      try {
        const existing = await SavedStandard.findById(id);
        if (existing) {
          if (existing.userId && userId && String(existing.userId) !== userId) {
            return res.status(403).json({ message: 'Access denied: You cannot remove another user\'s saved standard.' });
          }
          await SavedStandard.findByIdAndDelete(id);
          deleted = true;
        }
      } catch (e) {
        // Fall through to in-memory store
      }
    }

    if (!deleted) {
      const idx = memorySavedStandards.findIndex(s => String(s._id) === String(id) || s.standardNumber === id);
      if (idx !== -1) {
        const memItem = memorySavedStandards[idx];
        if (memItem.userId && userId && String(memItem.userId) !== userId) {
          return res.status(403).json({ message: 'Access denied: You cannot remove another user\'s saved standard.' });
        }
        memorySavedStandards.splice(idx, 1);
        deleted = true;
      }
    }

    if (!deleted) {
      return res.status(404).json({ message: 'Saved standard not found.' });
    }

    return res.json({ success: true, message: 'Standard removed from saved library.' });
  } catch (error) {
    return res.status(500).json({ message: 'Error removing standard: ' + error.message });
  }
};
