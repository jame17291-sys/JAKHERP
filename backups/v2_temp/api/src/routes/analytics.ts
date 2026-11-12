import { Router, Request, Response } from 'express';
import jwt from 'jsonwebtoken';
import prisma from '../prisma';

const router = Router();
const JWT_SECRET = process.env.JWT_SECRET || 'secret';

// Send time spent
router.post('/time', async (req: Request, res: Response) => {
  try {
    const token = req.cookies.auth_token;
    let userId = null;

    // Analytics can potentially run anonymously depending on user settings
    if (token) {
      try {
        const payload = jwt.verify(token, JWT_SECRET) as { userId: string };
        userId = payload.userId;
      } catch (e) {
        // invalid token, but we still log anonymous analytics
      }
    }

    const { pageSlug, timeSpent } = req.body;

    if (!pageSlug || typeof timeSpent !== 'number') {
      return res.status(400).json({ error: 'Invalid analytics payload' });
    }

    // Only record substantive time chunks (e.g. at least 5 seconds, max 2 hours at once to stop abuse)
    if (timeSpent >= 5 && timeSpent <= 7200) {
      await prisma.pageAnalytics.create({
        data: {
          userId,
          pageSlug,
          timeSpent
        }
      });
    }

    res.json({ success: true });
  } catch (error) {
    console.error(error);
    res.status(500).json({ error: 'Internal server error' });
  }
});

export default router;
