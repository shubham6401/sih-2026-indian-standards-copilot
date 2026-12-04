import dotenv from 'dotenv';
import { connectDB } from '../server/config/db.js';
import { seedStandardsIfEmpty } from '../server/controllers/standardController.js';
import { createApp } from '../server/app.js';

dotenv.config();

const app = createApp();
let dbInitialized = false;

export default async function handler(req, res) {
  if (!dbInitialized) {
    try {
      await connectDB();
      await seedStandardsIfEmpty();
    } catch (e) {
      console.warn('DB connect notice:', e.message);
    }
    dbInitialized = true;
  }
  return app(req, res);
}
