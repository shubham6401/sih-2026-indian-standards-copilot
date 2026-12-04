import crypto from 'node:crypto';
import jwt from 'jsonwebtoken';
import { User } from '../models/User.js';

let ephemeralDevSecret = null;
let warnedMissingSecret = false;

/**
 * Resolve JWT signing secret without relying on an insecure hardcoded fallback.
 * - Production/Vercel: requires process.env.JWT_SECRET (>= 16 chars).
 * - Development/Test: generates a random per-process ephemeral secret if unset.
 */
export const getJwtSecret = () => {
  const configured = process.env.JWT_SECRET ? process.env.JWT_SECRET.trim() : '';
  if (configured.length >= 16) {
    return configured;
  }

  const isProd = process.env.NODE_ENV === 'production' || process.env.VERCEL === '1';
  if (isProd) {
    throw new Error('Server configuration error: JWT_SECRET must be set (minimum 16 characters) in production.');
  }

  if (!ephemeralDevSecret) {
    ephemeralDevSecret = crypto.randomBytes(32).toString('hex');
    if (!warnedMissingSecret) {
      warnedMissingSecret = true;
      console.warn('[Security] JWT_SECRET not set or < 16 chars; using an ephemeral random secret for this process.');
    }
  }

  return ephemeralDevSecret;
};

export const normalizeRoleKey = (role = '') => {
  const r = String(role).trim().toLowerCase();
  if (r.includes('admin') || r === 'organization_admin' || r === 'admin') return 'admin';
  if (r.includes('department') || r === 'government_department') return 'government_department';
  if (r.includes('psu') || r.includes('public sector')) return 'psu';
  return 'procurement_officer';
};

export const isDemoEmailOrId = (email = '', id = '') => {
  const e = String(email).toLowerCase();
  const i = String(id).toLowerCase();
  return e.includes('@anveshak.demo') || i.startsWith('user_demo_');
};

export const generateToken = (user) => {
  const roleToType = {
    'Procurement Officer': 'procurement_officer',
    'Government Department': 'government_department',
    'PSU': 'psu',
    'Organization/Admin': 'organization_admin'
  };
  const typeToRole = {
    'procurement_officer': 'Procurement Officer',
    'government_department': 'Government Department',
    'psu': 'PSU',
    'organization_admin': 'Organization/Admin'
  };

  const accountType = user.accountType || roleToType[user.role] || 'procurement_officer';
  const role = user.role || typeToRole[user.accountType] || 'Procurement Officer';
  const isDemo = Boolean(user.isDemo || isDemoEmailOrId(user.email, user._id));

  return jwt.sign(
    {
      id: String(user._id),
      name: user.name,
      email: user.email,
      accountType,
      role,
      organization: user.organizationName || user.organization || '',
      isDemo
    },
    getJwtSecret(),
    { expiresIn: '30d' }
  );
};

export const protect = async (req, res, next) => {
  let token;

  if (req.headers.authorization && req.headers.authorization.startsWith('Bearer')) {
    try {
      token = req.headers.authorization.split(' ')[1];
      const decoded = jwt.verify(token, getJwtSecret());

      if (decoded) {
        let dbUser = null;
        try {
          if (User && decoded.id) {
            dbUser = await User.findById(decoded.id).select('-password');
          }
        } catch (err) {}

        if (dbUser) {
          req.user = dbUser.toObject ? dbUser.toObject() : dbUser;
          delete req.user.password;
          delete req.user.passwordHash;
          if (isDemoEmailOrId(req.user.email, req.user._id)) {
            req.user.isDemo = true;
          }
          return next();
        }

        // Cryptographically verified token for demo account or memory store
        req.user = {
          _id: decoded.id,
          name: decoded.name,
          email: decoded.email,
          organization: decoded.organization || '',
          organizationName: decoded.organization || '',
          accountType: decoded.accountType || 'procurement_officer',
          role: decoded.role || 'Procurement Officer',
          isDemo: Boolean(decoded.isDemo || isDemoEmailOrId(decoded.email, decoded.id))
        };

        return next();
      }
    } catch (error) {
      if (error.message?.includes('Server configuration error')) {
        return res.status(500).json({ message: error.message });
      }
      return res.status(401).json({ message: 'Not authorized, invalid token' });
    }
  }

  return res.status(401).json({ message: 'Not authorized, no token provided' });
};

export const optionalAuth = async (req, res, next) => {
  if (req.headers.authorization && req.headers.authorization.startsWith('Bearer')) {
    try {
      const token = req.headers.authorization.split(' ')[1];
      const decoded = jwt.verify(token, getJwtSecret());
      if (decoded) {
        let dbUser = null;
        try {
          if (User && decoded.id) {
            dbUser = await User.findById(decoded.id).select('-password');
          }
        } catch (e) {}

        if (dbUser) {
          req.user = dbUser.toObject ? dbUser.toObject() : dbUser;
          delete req.user.password;
          delete req.user.passwordHash;
        } else {
          req.user = {
            _id: decoded.id,
            name: decoded.name,
            email: decoded.email,
            organization: decoded.organization || '',
            organizationName: decoded.organization || '',
            accountType: decoded.accountType || 'procurement_officer',
            role: decoded.role || 'Procurement Officer',
            isDemo: Boolean(decoded.isDemo)
          };
        }
      }
    } catch (e) {
      // Ignore invalid token in optional auth
    }
  }
  next();
};

export const authorizeRoles = (...allowedRoles) => {
  return (req, res, next) => {
    if (!req.user) {
      return res.status(401).json({ message: 'Authentication required' });
    }
    const userRoleKey = normalizeRoleKey(req.user.role || req.user.accountType);
    const normalizedAllowed = allowedRoles.map(r => normalizeRoleKey(r));
    if (!normalizedAllowed.includes(userRoleKey)) {
      return res.status(403).json({
        message: `Forbidden: role '${req.user.role || req.user.accountType}' does not have authorization to access this resource`
      });
    }
    next();
  };
};
