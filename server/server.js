import dotenv from 'dotenv';
import { connectDB } from './config/db.js';
import { seedStandardsIfEmpty } from './controllers/standardController.js';
import { createApp } from './app.js';

dotenv.config();

const app = createApp();
const PORT = process.env.PORT || 5001;

const startServer = async () => {
  await connectDB();
  await seedStandardsIfEmpty();

  app.listen(PORT, () => {
    console.log(`=======================================================`);
    console.log(`🚀 Indian Standards Recommendation Engine API running`);
    console.log(`📡 Port: http://localhost:${PORT}`);
    console.log(`🏛️ Bureau of Indian Standards Knowledge Base: Active`);
    console.log(`=======================================================`);
  });
};

if (process.env.NODE_ENV !== 'production' || process.env.VERCEL !== '1') {
  startServer();
}

export default app;
export { app, startServer };
