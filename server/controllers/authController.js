import crypto from 'node:crypto';
import bcrypt from 'bcryptjs';
import mongoose from 'mongoose';
import { User } from '../models/User.js';
import { generateToken } from '../middleware/authMiddleware.js';
import { DEMO_USERS, DEMO_PASSWORD } from '../seed/demoData.js';

// In-memory fallback user store (stores bcrypt hashes only, never plaintext passwords)
const memoryUsers = [];

const timingSafeEqualString = (a = '', b = '') => {
  const bufA = Buffer.from(String(a), 'utf8');
  const bufB = Buffer.from(String(b), 'utf8');
  if (bufA.length !== bufB.length) return false;
  return crypto.timingSafeEqual(bufA, bufB);
};

export const sanitizeUser = (user) => {
  if (!user) return null;
  const obj = user.toObject ? user.toObject() : { ...user };
  delete obj.password;
  delete obj.passwordHash;
  return obj;
};

export const registerUser = async (req, res) => {
  try {
    const {
      name,
      email,
      password,
      organizationName,
      organization,
      accountType,
      role
    } = req.body;

    const cleanOrg = (organizationName || organization || '').trim();
    const rawAccountType = (accountType || role || '').trim();

    const ACCOUNT_TYPE_MAP = {
      'procurement_officer': { role: 'Procurement Officer', type: 'procurement_officer', orgType: 'Central Government' },
      'government_department': { role: 'Government Department', type: 'government_department', orgType: 'Central Government' },
      'psu': { role: 'PSU', type: 'psu', orgType: 'PSU' },
      'organization_admin': { role: 'Organization/Admin', type: 'organization_admin', orgType: 'Private Institution' },
      'Procurement Officer': { role: 'Procurement Officer', type: 'procurement_officer', orgType: 'Central Government' },
      'Government Department': { role: 'Government Department', type: 'government_department', orgType: 'Central Government' },
      'PSU': { role: 'PSU', type: 'psu', orgType: 'PSU' },
      'Organization/Admin': { role: 'Organization/Admin', type: 'organization_admin', orgType: 'Private Institution' }
    };

    const matchedType = ACCOUNT_TYPE_MAP[rawAccountType];

    if (!name || !name.trim()) {
      return res.status(400).json({ message: 'Please provide your full name.' });
    }
    if (!email || !email.trim()) {
      return res.status(400).json({ message: 'Please provide your official email address.' });
    }

    const emailRegex = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;
    if (!emailRegex.test(email.trim())) {
      return res.status(400).json({ message: 'Please provide a valid official email address.' });
    }
    if (!cleanOrg) {
      return res.status(400).json({ message: 'Please provide your organization or department name.' });
    }
    if (!rawAccountType || !matchedType) {
      return res.status(400).json({ message: 'Please select a valid Account Type.' });
    }
    if (!password || password.trim().length < 6) {
      return res.status(400).json({ message: 'Password must be at least 6 characters long.' });
    }

    const cleanEmail = email.trim().toLowerCase();
    const cleanName = name.trim();
    const canonicalAccountType = matchedType.type;
    const canonicalRole = matchedType.role;
    const canonicalOrgType = matchedType.orgType;

    // Prevent registering over reserved demo addresses
    if (DEMO_USERS.some((u) => u.email.toLowerCase() === cleanEmail)) {
      return res.status(400).json({ message: 'This email is reserved for a demo account.' });
    }

    const passwordHash = await bcrypt.hash(password, 10);

    // Use MongoDB only if connected; otherwise cleanly use hashed in-memory store
    if (mongoose.connection?.readyState === 1) {
      try {
        const userExists = await User.findOne({ email: cleanEmail });
        if (userExists) {
          return res.status(400).json({ message: 'A user with this email address already exists.' });
        }

        const user = await User.create({
          name: cleanName,
          email: cleanEmail,
          password: passwordHash,
          organizationName: cleanOrg,
          organization: cleanOrg,
          accountType: canonicalAccountType,
          role: canonicalRole,
          organizationType: canonicalOrgType
        });

        const memRecord = {
          _id: user._id.toString(),
          name: cleanName,
          email: cleanEmail,
          passwordHash,
          organizationName: cleanOrg,
          organization: cleanOrg,
          organizationType: canonicalOrgType,
          accountType: canonicalAccountType,
          role: canonicalRole,
          createdAt: new Date()
        };
        const memIdx = memoryUsers.findIndex(u => u.email === cleanEmail);
        if (memIdx >= 0) memoryUsers[memIdx] = memRecord;
        else memoryUsers.push(memRecord);

        return res.status(201).json({
          _id: user._id,
          name: user.name,
          email: user.email,
          organizationName: user.organizationName || user.organization,
          organization: user.organization || user.organizationName,
          organizationType: user.organizationType || canonicalOrgType,
          accountType: user.accountType || canonicalAccountType,
          role: user.role,
          token: generateToken(user)
        });
      } catch (dbErr) {
        if (dbErr?.code === 11000) {
          return res.status(400).json({ message: 'A user with this email address already exists.' });
        }
        // Fall through to in-memory fallback only on connection/runtime errors
      }
    }

    const existing = memoryUsers.find(u => u.email === cleanEmail);
    if (existing) {
      return res.status(400).json({ message: 'A user with this email address already exists.' });
    }

    const newUser = {
      _id: 'mem_' + crypto.randomUUID(),
      name: cleanName,
      email: cleanEmail,
      passwordHash,
      organizationName: cleanOrg,
      organization: cleanOrg,
      organizationType: canonicalOrgType,
      accountType: canonicalAccountType,
      role: canonicalRole,
      createdAt: new Date()
    };
    memoryUsers.push(newUser);

    return res.status(201).json({
      _id: newUser._id,
      name: newUser.name,
      email: newUser.email,
      organizationName: newUser.organizationName,
      organization: newUser.organization,
      organizationType: newUser.organizationType,
      accountType: newUser.accountType,
      role: newUser.role,
      token: generateToken(newUser)
    });
  } catch (error) {
    return res.status(500).json({ message: 'Registration failed: ' + error.message });
  }
};

export const loginUser = async (req, res) => {
  try {
    const { email, password } = req.body;

    if (!email || !password) {
      return res.status(400).json({ message: 'Please provide both email and password.' });
    }

    const lowEmail = email.toLowerCase().trim();

    const roleToType = {
      'Procurement Officer': 'procurement_officer',
      'Government Department': 'government_department',
      'PSU': 'psu',
      'Organization/Admin': 'organization_admin'
    };

    // 1. Check demo accounts if enabled
    const demoEnabled = process.env.ENABLE_DEMO_ACCOUNTS !== 'false';
    const demoMatch = demoEnabled ? DEMO_USERS.find(u => u.email.toLowerCase() === lowEmail) : null;
    if (demoMatch) {
      const configuredDemoPass = process.env.DEMO_ACCOUNT_PASSWORD || demoMatch.password || DEMO_PASSWORD;
      if (timingSafeEqualString(password, configuredDemoPass)) {
        const demoUser = {
          _id: demoMatch.demoKey || demoMatch._id || 'user_demo_01',
          name: demoMatch.name,
          email: demoMatch.email,
          organizationName: demoMatch.organization,
          organization: demoMatch.organization,
          organizationType: demoMatch.organizationType || 'Central Government',
          accountType: roleToType[demoMatch.role] || 'procurement_officer',
          role: demoMatch.role,
          isDemo: true
        };
        return res.json({
          ...demoUser,
          token: generateToken(demoUser)
        });
      }
      return res.status(401).json({ message: 'Invalid password. Please check your credentials.' });
    }

    // 2. Try MongoDB lookup when connected
    let user = null;
    if (mongoose.connection?.readyState === 1) {
      try {
        user = await User.findOne({ email: lowEmail });
        if (user && (await user.matchPassword(password))) {
          const isDemo = Boolean(user.isDemo || lowEmail.includes('@anveshak.demo') || String(user._id).startsWith('user_demo_'));
          return res.json({
            _id: user._id,
            name: user.name,
            email: user.email,
            organizationName: user.organizationName || user.organization,
            organization: user.organization || user.organizationName,
            organizationType: user.organizationType || 'Central Government',
            accountType: user.accountType || roleToType[user.role] || 'procurement_officer',
            role: user.role,
            isDemo,
            token: generateToken(user)
          });
        }
      } catch (dbErr) {
        console.warn('[Auth] Database check bypassed for login:', dbErr.message);
      }
    }

    // 3. Check memory fallback using bcrypt hash verification
    const memUser = memoryUsers.find(u => u.email === lowEmail);
    if (memUser && memUser.passwordHash && (await bcrypt.compare(password, memUser.passwordHash))) {
      return res.json({
        _id: memUser._id,
        name: memUser.name,
        email: memUser.email,
        organizationName: memUser.organizationName || memUser.organization,
        organization: memUser.organization || memUser.organizationName,
        organizationType: memUser.organizationType || 'Central Government',
        accountType: memUser.accountType || roleToType[memUser.role] || 'procurement_officer',
        role: memUser.role,
        token: generateToken(memUser)
      });
    }

    if (user || memUser) {
      return res.status(401).json({ message: 'Invalid password. Please check your password.' });
    }

    return res.status(401).json({ message: 'Invalid official email or password.' });
  } catch (error) {
    return res.status(500).json({ message: 'Login failed: ' + error.message });
  }
};

export const getMe = async (req, res) => {
  if (req.user) {
    return res.json(sanitizeUser(req.user));
  }
  return res.status(401).json({ message: 'Not authenticated.' });
};
