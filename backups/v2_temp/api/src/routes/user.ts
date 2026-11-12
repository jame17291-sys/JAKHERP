import { Router, Request, Response, NextFunction, RequestHandler } from 'express';
import jwt from 'jsonwebtoken';
import bcrypt from 'bcryptjs';
import prisma from '../prisma';

const router = Router();
const JWT_SECRET = process.env.JWT_SECRET || 'secret';

interface AuthRequest extends Request {
  userId?: string;
}

// Auth Middleware
const authenticate: RequestHandler = (req: AuthRequest, res: Response, next: NextFunction) => {
  const token = req.cookies.auth_token;
  if (!token) return res.status(401).json({ error: 'Unauthorized' });

  try {
    const payload = jwt.verify(token, JWT_SECRET) as { userId: string };
    req.userId = payload.userId;
    next();
  } catch (error) {
    res.status(401).json({ error: 'Invalid token' });
  }
};

// Apply auth middleware to all user routes
router.use(authenticate);

// Get User Profile with Stats
router.get('/profile', async (req: AuthRequest, res: Response) => {
  try {
    const userId = req.userId;
    if (!userId) return res.status(401).json({ error: 'Not authenticated' });

    const user = await prisma.user.findUnique({
      where: { id: userId },
      include: {
        progress: true,
        favorites: true,
      }
    });

    if (!user) return res.status(404).json({ error: 'User not found' });

    res.json({
      id: user.id,
      username: user.username,
      email: user.email,
      stats: {
        solvedCount: user.progress.length,
        favoritesCount: user.favorites.length
      },
      progress: user.progress,
      favorites: user.favorites
    });
  } catch (error) {
    res.status(500).json({ error: 'Internal server error' });
  }
});

// Toggle Favorite
router.post('/favorite', async (req: AuthRequest, res: Response) => {
  try {
    const userId = req.userId;
    if (!userId) return res.status(401).json({ error: 'Not authenticated' });

    const { categoryId, cardId, action } = req.body;

    if (action === 'add') {
      await prisma.userFavorite.upsert({
        where: { userId_categoryId_cardId: { userId, categoryId, cardId } },
        update: {},
        create: { userId, categoryId, cardId }
      });
    } else {
      await prisma.userFavorite.deleteMany({
        where: { userId, categoryId, cardId }
      });
    }
    
    res.json({ success: true });
  } catch (error) {
    res.status(500).json({ error: 'Internal server error' });
  }
});

// Sync Progress
router.post('/sync', async (req: AuthRequest, res: Response) => {
  try {
    const userId = req.userId;
    if (!userId) return res.status(401).json({ error: 'Not authenticated' });

    const { progress, favorites } = req.body;

    // Bulk Add Progress
    if (progress && progress.length > 0) {
        for (const item of progress) {
            await prisma.userProgress.upsert({
                where: { userId_categoryId_cardId: { userId, categoryId: item.categoryId, cardId: item.cardId } },
                update: { status: item.status },
                create: { userId, categoryId: item.categoryId, cardId: item.cardId, status: item.status }
            });
        }
    }

    // Bulk Add Favorites
    if (favorites && favorites.length > 0) {
         for (const item of favorites) {
            await prisma.userFavorite.upsert({
                where: { userId_categoryId_cardId: { userId, categoryId: item.categoryId, cardId: item.cardId } },
                update: {},
                create: { userId, categoryId: item.categoryId, cardId: item.cardId }
            });
        }
    }

    res.json({ success: true, message: 'Sync complete' });
  } catch (error) {
    res.status(500).json({ error: 'Internal server error' });
  }
});

// Update Password
router.post('/password', async (req: AuthRequest, res: Response) => {
  try {
    const userId = req.userId;
    if (!userId) return res.status(401).json({ error: 'Not authenticated' });

    const { currentPassword, newPassword } = req.body;

    if (!currentPassword || !newPassword || newPassword.length < 4) {
      return res.status(400).json({ error: 'Invalid password input' });
    }

    const user = await prisma.user.findUnique({ where: { id: userId } });
    if (!user) return res.status(404).json({ error: 'User not found' });

    const isMatch = await bcrypt.compare(currentPassword, user.password);
    if (!isMatch) {
      return res.status(401).json({ error: 'Current password is incorrect' });
    }

    const hashedPassword = await bcrypt.hash(newPassword, 10);
    await prisma.user.update({
      where: { id: userId },
      data: { password: hashedPassword }
    });

    res.json({ success: true, message: 'Password updated successfully' });
  } catch (error) {
    res.status(500).json({ error: 'Internal server error' });
  }
});

export default router;
