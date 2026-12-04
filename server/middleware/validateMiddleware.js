/**
 * Request Input Validation Middleware
 * Enforces explicit types, length bounds, and required fields across API routes.
 */

const EMAIL_REGEX = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;

const ALLOWED_ACCOUNT_TYPES = new Set([
  'procurement_officer',
  'government_department',
  'psu',
  'organization_admin',
  'Procurement Officer',
  'Government Department',
  'PSU',
  'Organization/Admin'
]);

const ALLOWED_ROLES = [
  'Procurement Officer',
  'Government Department',
  'PSU',
  'Organization/Admin'
];

export const validateRegister = (req, res, next) => {
  const body = req.body || {};
  const name = typeof body.name === 'string' ? body.name.trim() : '';
  const email = typeof body.email === 'string' ? body.email.trim().toLowerCase() : '';
  const org = typeof (body.organizationName ?? body.organization) === 'string'
    ? String(body.organizationName ?? body.organization).trim()
    : '';
  const accountType = typeof (body.accountType ?? body.role) === 'string'
    ? String(body.accountType ?? body.role).trim()
    : '';
  const password = typeof body.password === 'string' ? body.password : '';

  if (!name || name.length > 120) {
    return res.status(400).json({ message: 'Please provide your full name (1–120 characters).' });
  }
  if (!email || email.length > 160 || !EMAIL_REGEX.test(email)) {
    return res.status(400).json({ message: 'Please provide a valid official email address.' });
  }
  if (!org || org.length > 200) {
    return res.status(400).json({ message: 'Please provide your organization or department name (1–200 characters).' });
  }
  if (!accountType || !ALLOWED_ACCOUNT_TYPES.has(accountType)) {
    return res.status(400).json({ message: 'Please select a valid Account Type.' });
  }
  if (!password || password.trim().length < 6 || password.length > 128) {
    return res.status(400).json({ message: 'Password must be between 6 and 128 characters long.' });
  }

  return next();
};

export const validateLogin = (req, res, next) => {
  const body = req.body || {};
  const email = typeof body.email === 'string' ? body.email.trim().toLowerCase() : '';
  const password = typeof body.password === 'string' ? body.password : '';

  if (!email || !password) {
    return res.status(400).json({ message: 'Please provide both email and password.' });
  }
  if (email.length > 160 || !EMAIL_REGEX.test(email)) {
    return res.status(400).json({ message: 'Please provide a valid email address.' });
  }
  if (password.length > 128) {
    return res.status(400).json({ message: 'Invalid password length.' });
  }

  return next();
};

export const validateAnalysisInput = (req, res, next) => {
  const body = req.body || {};
  const productName = body.productName !== undefined ? String(body.productName).trim() : '';
  const rawInput = body.rawInput !== undefined ? String(body.rawInput).trim() : '';
  const productCategory = body.productCategory !== undefined ? String(body.productCategory).trim() : '';
  const additionalRequirements = body.additionalRequirements !== undefined ? String(body.additionalRequirements).trim() : '';

  if (!rawInput && !productName) {
    return res.status(400).json({ message: 'Please provide a product name or technical specification.' });
  }
  if (productName.length > 300) {
    return res.status(400).json({ message: 'Product name must not exceed 300 characters.' });
  }
  if (rawInput.length > 25000) {
    return res.status(400).json({ message: 'Specification input must not exceed 25,000 characters.' });
  }
  if (productCategory.length > 150) {
    return res.status(400).json({ message: 'Product category must not exceed 150 characters.' });
  }
  if (additionalRequirements.length > 5000) {
    return res.status(400).json({ message: 'Additional requirements must not exceed 5,000 characters.' });
  }

  return next();
};

export const validateSavedStandard = (req, res, next) => {
  const body = req.body || {};
  const standardNumber = typeof body.standardNumber === 'string' ? body.standardNumber.trim() : '';
  if (!standardNumber || standardNumber.length > 120) {
    return res.status(400).json({ message: 'Valid standardNumber is required (1–120 characters).' });
  }
  if (body.notes !== undefined && (typeof body.notes !== 'string' || body.notes.length > 2000)) {
    return res.status(400).json({ message: 'Notes must be a string up to 2,000 characters.' });
  }
  if (body.tags !== undefined && (!Array.isArray(body.tags) || body.tags.length > 20)) {
    return res.status(400).json({ message: 'Tags must be an array of up to 20 strings.' });
  }
  return next();
};

export const validateRoleUpdate = (req, res, next) => {
  const role = req.body?.role;
  if (typeof role !== 'string' || !ALLOWED_ROLES.includes(role)) {
    return res.status(400).json({
      message: 'Invalid role. Must be one of: ' + ALLOWED_ROLES.join(', ')
    });
  }
  return next();
};
