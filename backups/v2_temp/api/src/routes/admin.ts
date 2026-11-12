import { Router, Request, Response, NextFunction } from 'express';
import jwt from 'jsonwebtoken';
import prisma from '../prisma';

const router = Router();
const JWT_SECRET = process.env.JWT_SECRET || 'secret';

// Strict Admin Middleware
const requireAdmin = async (req: Request, res: Response, next: NextFunction) => {
  const token = req.cookies.auth_token;
  if (!token) return res.status(401).json({ error: 'Unauthorized' });

  try {
    const payload = jwt.verify(token, JWT_SECRET) as { userId: string };
    
    // Fetch user natively to check credentials
    const user = await prisma.user.findUnique({
      where: { id: payload.userId }
    });

    if (!user) return res.status(401).json({ error: 'Invalid user' });

    // Hardcoded highly secure admin check
    if (user.username !== 'Jameel' || user.email !== 'jame17291@gmail.com') {
      return res.status(403).json({ error: 'Forbidden: Admin access tightly restricted.' });
    }

    next();
  } catch (error) {
    res.status(401).json({ error: 'Invalid token' });
  }
};

router.use(requireAdmin);

// Dashboard Overview
router.get('/dashboard', async (req: Request, res: Response) => {
  try {
    const [totalUsers, recentUsers, analyticsRaw] = await Promise.all([
      prisma.user.count(),
      prisma.user.findMany({
        orderBy: { createdAt: 'desc' },
        take: 10,
        select: { id: true, username: true, email: true, createdAt: true }
      }),
      prisma.pageAnalytics.groupBy({
        by: ['pageSlug'],
        _sum: { timeSpent: true },
        orderBy: { _sum: { timeSpent: 'desc' } }
      })
    ]);

    const categoryTimeSpent = analyticsRaw.map(record => ({
      page: record.pageSlug,
      totalSeconds: record._sum.timeSpent || 0
    }));

    res.json({
      metrics: {
        totalRegisteredUsers: totalUsers,
        totalAnalyticsEntries: await prisma.pageAnalytics.count()
      },
      recentUsers,
      categoryTimeSpent
    });

  } catch (error) {
    console.error('[Admin Dashboard]', error);
    res.status(500).json({ error: 'Internal server error while building dashboard' });
  }
});

// Delete User
router.delete('/user/:id', async (req: Request, res: Response) => {
  try {
    const { id } = req.params;
    
    // Prevent self-deletion for the admin
    const target = await prisma.user.findUnique({ where: { id } });
    if (target?.username === 'Jameel') {
       return res.status(400).json({ error: 'Cannot delete the main admin account.' });
    }

    await prisma.user.delete({ where: { id } });
    res.json({ success: true, message: 'User removed from database.' });
  } catch (error) {
    console.error('[Admin Delete]', error);
    res.status(500).json({ error: 'Failed to delete user.' });
  }
});

// AI Strategic Analysis Data Extraction
router.get('/ai-analysis', async (req: Request, res: Response) => {
  try {
    const recentActivity = await prisma.pageAnalytics.findMany({
      orderBy: { createdAt: 'desc' },
      take: 100
    });
    
    const usersWithProgress = await prisma.user.findMany({
      include: {
        _count: { select: { progress: true, favorites: true } }
      },
      take: 50
    });

    // We pass this raw context to the frontend where the AI Agent (me) will process it
    res.json({
      recentActivity,
      userEngagement: usersWithProgress.map(u => ({
        username: u.username,
        solved: u._count.progress,
        favorites: u._count.favorites
      }))
    });
  } catch (error) {
    res.status(500).json({ error: 'Analysis fetch failed' });
  }
});

export default router;
