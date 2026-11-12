import { Router, Request, Response } from 'express';
import prisma from '../prisma';

const router = Router();

const POINTS: Record<string, number> = { easy: 1, medium: 2, hard: 3, 'very-advanced': 5 };

router.get('/', async (_req: Request, res: Response) => {
  try {
    const all = await prisma.userProgress.findMany({
      select: { userId: true, status: true },
    });

    const scoreMap: Record<string, number> = {};
    for (const p of all) {
      if (p.status.startsWith('wrong-')) continue;
      scoreMap[p.userId] = (scoreMap[p.userId] || 0) + (POINTS[p.status] || 0);
    }

    const sorted = Object.entries(scoreMap)
      .sort(([, a], [, b]) => b - a)
      .slice(0, 20);

    if (!sorted.length) return res.json({ leaderboard: [] });

    const users = await prisma.user.findMany({
      where: { id: { in: sorted.map(([id]) => id) } },
      select: { id: true, username: true },
    });

    const nameMap = Object.fromEntries(users.map(u => [u.id, u.username]));

    const leaderboard = sorted.map(([userId, score], i) => ({
      rank: i + 1,
      username: nameMap[userId] || 'Unknown',
      score,
    }));

    res.json({ leaderboard });
  } catch (error) {
    res.status(500).json({ error: 'Internal server error' });
  }
});

export default router;
