import { Router, Request, Response, NextFunction } from 'express';
import jwt from 'jsonwebtoken';
import prisma from '../prisma';

const router = Router();
const JWT_SECRET = process.env.JWT_SECRET || 'secret';

// Auth Middleware
const authenticate = (req: Request, res: Response, next: NextFunction) => {
  const token = req.cookies.auth_token;
  if (!token) return res.status(401).json({ error: 'Unauthorized' });

  try {
    const payload = jwt.verify(token, JWT_SECRET) as { userId: string };
    (req as any).userId = payload.userId;
    next();
  } catch (error) {
    res.status(401).json({ error: 'Invalid token' });
  }
};

// Apply auth middleware
router.use(authenticate);

// List My Teams
router.get('/my-teams', async (req: Request, res: Response) => {
  try {
    const userId = (req as any).userId;
    const userTeams = await prisma.userTeam.findMany({
      where: { userId },
      include: {
        team: {
          include: {
            members: {
              include: { user: { select: { username: true } } }
            }
          }
        }
      }
    });

    // Remap to match familiar structure for frontend app.js consumption
    const formattedTeams = userTeams.map(ut => ({
      id: ut.team.id,
      name: ut.team.name,
      score: ut.team.score,
      members: ut.team.members.map(m => m.user.username)
    }));

    res.json(formattedTeams);
  } catch (error) {
    console.error(error);
    res.status(500).json({ error: 'Internal server error' });
  }
});

// Create Team
router.post('/create', async (req: Request, res: Response) => {
  try {
    const userId = (req as any).userId;
    const { name } = req.body;

    if (!name?.trim()) {
      return res.status(400).json({ error: 'Team name is required' });
    }

    const team = await prisma.team.create({
      data: {
        name: name.trim(),
        score: 0,
        members: {
          create: { userId }
        }
      }
    });

    res.status(201).json({ success: true, teamId: team.id });
  } catch (error) {
    console.error(error);
    res.status(500).json({ error: 'Internal server error' });
  }
});

// Update Team Score
router.post('/score', async (req: Request, res: Response) => {
  try {
    const userId = (req as any).userId;
    const { teamId, points } = req.body;

    // Verify user is in team
    const membership = await prisma.userTeam.findUnique({
      where: { userId_teamId: { userId, teamId } }
    });

    if (!membership) {
      return res.status(403).json({ error: 'Not a member of this team' });
    }

    await prisma.team.update({
      where: { id: teamId },
      data: {
        score: {
          increment: points // supports negative decrement too
        }
      }
    });

    res.json({ success: true });
  } catch (error) {
    console.error(error);
    res.status(500).json({ error: 'Internal server error' });
  }
});

// Add Team Member (by username)
router.post('/add-member', async (req: Request, res: Response) => {
  try {
    const userId = (req as any).userId;
    const { teamId, username } = req.body;

    // Verify caller is in team
    const membership = await prisma.userTeam.findUnique({
      where: { userId_teamId: { userId, teamId } }
    });

    if (!membership) {
      return res.status(403).json({ error: 'Not a member of this team' });
    }

    // Find the requested user
    const targetUser = await prisma.user.findUnique({ where: { username } });
    if (!targetUser) {
      return res.status(404).json({ error: 'User does not exist' });
    }

    // Add them to team (ignore if already added)
    await prisma.userTeam.upsert({
      where: { userId_teamId: { userId: targetUser.id, teamId } },
      update: {},
      create: { userId: targetUser.id, teamId }
    });

    res.json({ success: true });
  } catch (error) {
    console.error(error);
    res.status(500).json({ error: 'Internal server error' });
  }
});

export default router;
