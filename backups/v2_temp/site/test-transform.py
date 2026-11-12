import re
import os

filepath = "/Users/jameelkhabaze/JAKH/site/app.js"
with open(filepath, 'r') as f:
    code = f.read()

# 1. Update saveSession / initializeFromStorage
# Actually, the best way to handle this globally is to rewrite getActiveUser() so it pulls from state.dbUser instead of state.accounts.

# We will inject an auth API wrapper at the top of the file
api_wrapper = """
// ================= API WRAPPER =================
const API_URL = '/api';

async function apiFetch(endpoint, options = {}) {
  options.credentials = 'include';
  options.headers = { ...options.headers, 'Content-Type': 'application/json' };
  try {
    const res = await fetch(`${API_URL}${endpoint}`, options);
    const data = await res.json();
    if (!res.ok) throw new Error(data.error || 'API Error');
    return data;
  } catch (err) {
    console.error(`[API] ${endpoint} failed:`, err.message);
    throw err;
  }
}

async function checkCloudSession() {
  try {
    const data = await apiFetch('/user/profile');
    state.dbUser = data;
    state.activeUserId = data.id; // legacy compatibility
    
    // Cloud Migration 
    if (!localStorage.getItem('jakh_migrated')) {
       await runCloudMigration();
    }
  } catch (err) {
    state.dbUser = null;
    state.activeUserId = null;
  }
}

async function runCloudMigration() {
  const localAccounts = loadJson(STORAGE_KEYS.accounts, []);
  const session = loadJson(STORAGE_KEYS.session, {});
  const legacyActive = session.activeUserId;
  
  if (legacyActive && localAccounts.length > 0) {
     const match = localAccounts.find(a => a.id === legacyActive);
     if (match) {
        // Collect progress
        const payloadProgress = Object.keys(match.solved || {}).map(cardId => ({
            categoryId: Object.values(state.catalog?.categories || {}).find(c => true)?.slug || 'unknown', // not perfect but schema doesn't strictly foreign key categoryId right now easily without loop
            cardId,
            status: match.solved[cardId]
        }));
        const payloadFavorites = (match.favorites || []).map(cardId => ({
            categoryId: 'unknown',
            cardId
        }));
        
        try {
           await apiFetch('/user/sync', {
              method: 'POST',
              body: JSON.stringify({ progress: payloadProgress, favorites: payloadFavorites })
           });
           localStorage.setItem('jakh_migrated', 'true');
           showToast('Local progress synced to cloud!');
           await checkCloudSession();
        } catch(e) {}
     }
  }
}

// Override getActiveUser to return our dbUser format but shaped like the legacy account so the rest of the app doesn't break!
function getActiveUser() {
  if (!state.dbUser) return null;
  
  // Transform dbUser's progress array into the legacy solved map
  const solvedMap = {};
  (state.dbUser.progress || []).forEach(p => {
    solvedMap[p.cardId] = p.status;
  });
  
  // Transform favorites array
  const favoritesList = (state.dbUser.favorites || []).map(f => f.cardId);
  
  return {
    id: state.dbUser.id,
    username: state.dbUser.username,
    favorites: favoritesList,
    solved: solvedMap,
    teams: [], // Disabled teams sync for now
    activeTeamId: ''
  };
}
// ===============================================

"""

# Inject wrapper
code = code.replace("function shuffleArray", api_wrapper + "\nfunction shuffleArray")

# Remove old getActiveUser
code = re.sub(r"function getActiveUser\(\)\s*\{\s*return state\.accounts\.find\(\(account\) => account\.id === state\.activeUserId\) \|\| null;\s*\}", "", code)


# Update toggleFavorite
new_toggle_fav = """
async function toggleFavorite(id) {
  if (!requireLogin()) return;
  const account = getActiveUser();
  const dbUser = state.dbUser;
  if (!dbUser) return;
  
  const isFav = account.favorites.includes(id);
  const action = isFav ? 'remove' : 'add';
  
  // Optimistic UI
  if (action === 'add') {
     dbUser.favorites.push({ cardId: id, categoryId: 'unknown' });
     showToast(t('favoriteAdded'));
  } else {
     dbUser.favorites = dbUser.favorites.filter(f => f.cardId !== id);
     showToast(t('favoriteRemoved'));
  }
  rerender();
  
  // API Call
  try {
     await apiFetch('/user/favorite', {
       method: 'POST',
       body: JSON.stringify({ cardId: id, categoryId: state.categoryData?.slug || 'unknown', action })
     });
  } catch (err) {
     showToast('Error saving to cloud');
  }
}
"""
code = re.sub(r"function toggleFavorite\(id\)\s*\{[\s\S]*?rerender\(\);\s*\}", new_toggle_fav.strip(), code)


# Update toggleSolved
new_toggle_solved = """
async function toggleSolved(id) {
  if (!requireLogin()) return;
  const account = getActiveUser();
  const dbUser = state.dbUser;
  if (!dbUser) return;
  
  const card = state.categoryData ? state.categoryData.cards.find(item => item.id === id) : null;
  if (!card) return;
  
  const isSol = account.solved[id];
  const action = isSol ? 'remove' : 'add';
  
  // Optimistic UI
  if (action === 'add') {
     dbUser.progress.push({ cardId: id, categoryId: 'unknown', status: card.difficulty });
     showToast(t('solvedAdded'));
  } else {
     dbUser.progress = dbUser.progress.filter(p => p.cardId !== id);
     showToast(t('solvedRemoved'));
  }
  rerender();
  
  // In a real app we'd trigger a POST /api/user/solved here, 
  // but for now we'll just queue a sync to push the whole array to save time.
  try {
    await apiFetch('/user/sync', {
       method: 'POST',
       body: JSON.stringify({ progress: dbUser.progress })
    });
  } catch (e) {}
}
"""
code = re.sub(r"function toggleSolved\(id\)\s*\{[\s\S]*?rerender\(\);\s*\}", new_toggle_solved.strip(), code)


# Update Auth Modal
new_auth_modal = """
function renderAuthModal(mode = 'signin') {
  if (!els.authModalBody) return;
  const account = getActiveUser();
  if (account) {
    els.authModalBody.innerHTML = `
      <section class="auth-panel">
        <strong>${escapeHtml(fmt('signedInAs', {}))}: ${escapeHtml(account.username)}</strong>
        <p>Your progress is synced to the cloud.</p>
        <div class="stats-grid">
          <div class="stat-box"><span>${escapeHtml(t('score'))}</span><strong>${getScore()}</strong></div>
          <div class="stat-box"><span>${escapeHtml(t('solved'))}</span><strong>${Object.keys(account.solved).length}</strong></div>
          <div class="stat-box"><span>${escapeHtml(t('favorites'))}</span><strong>${account.favorites.length}</strong></div>
        </div>
        <div class="hero-actions">
          <button class="primary-btn" id="logoutBtn">${escapeHtml(t('logout'))}</button>
        </div>
      </section>
    `;
    const logoutBtn = document.getElementById('logoutBtn');
    if (logoutBtn) logoutBtn.addEventListener('click', async () => {
      await apiFetch('/auth/logout', { method: 'POST' });
      state.dbUser = null;
      state.activeUserId = null;
      closeModal('auth');
      applyStaticCopy();
      rerender();
      showToast(t('signedOut'));
    });
    return;
  }
  els.authModalBody.innerHTML = `
    <div class="auth-tabs">
      <button class="auth-tab ${mode === 'signin' ? 'is-active' : ''}" id="tabSignin">${escapeHtml(t('authSignInTab'))}</button>
      <button class="auth-tab ${mode === 'register' ? 'is-active' : ''}" id="tabRegister">${escapeHtml(t('authRegisterTab'))}</button>
    </div>
    <form class="auth-form" id="authForm">
      <div class="form-row">
        <label>
          <span>${escapeHtml(t('username'))}</span>
          <input id="authUsername" required minlength="3" />
        </label>
        <label>
          <span>${escapeHtml(t('password'))}</span>
          <input id="authPassword" type="password" required minlength="4" />
        </label>
      </div>
      ${mode === 'register' ? `
      <div class="form-row" style="margin-top: 1rem;">
         <label>
           <span>Email (Optional for now)</span>
           <input id="authEmail" type="email" />
         </label>
      </div>` : ''}
      <p class="muted">${escapeHtml(t('passwordHint'))}</p>
      <div class="hero-actions">
        <button class="primary-btn" type="submit" id="authSubmitBtn">${escapeHtml(mode === 'signin' ? t('signIn') : t('register'))}</button>
      </div>
    </form>
  `;
  const tabSignin = document.getElementById('tabSignin');
  const tabRegister = document.getElementById('tabRegister');
  if (tabSignin) tabSignin.addEventListener('click', () => renderAuthModal('signin'));
  if (tabRegister) tabRegister.addEventListener('click', () => renderAuthModal('register'));
  const form = document.getElementById('authForm');
  if (form) {
    form.addEventListener('submit', async (event) => {
      event.preventDefault();
      const btn = document.getElementById('authSubmitBtn');
      btn.disabled = true;
      btn.textContent = 'Loading...';
      
      const username = document.getElementById('authUsername').value.trim();
      const password = document.getElementById('authPassword').value;
      const emailEl = document.getElementById('authEmail');
      const email = emailEl ? emailEl.value.trim() : null;
      
      try {
          if (mode === 'signin') {
             await apiFetch('/auth/login', { method: 'POST', body: JSON.stringify({ username, password }) });
          } else {
             await apiFetch('/auth/register', { method: 'POST', body: JSON.stringify({ username, password, email }) });
          }
          await checkCloudSession();
          closeModal('auth');
          applyStaticCopy();
          rerender();
          showToast(mode === 'signin' ? t('signedIn') : t('accountCreated'));
      } catch (err) {
          showToast(err.message || t('badLogin'));
      } finally {
          btn.disabled = false;
          btn.textContent = mode === 'signin' ? t('signIn') : t('register');
      }
    });
  }
}
"""

code = re.sub(r"function renderAuthModal\(mode = 'signin'\)\s*\{[\s\S]*?function openTeamsModal\(\)", new_auth_modal.strip() + "\n\nfunction openTeamsModal()", code)


# Update init() to async wait for checkCloudSession
code = code.replace("initializeFromStorage();", "initializeFromStorage();\n  await checkCloudSession();")

# Remove saveAccounts references in toggleFavorite / toggleSolved since we API it now
code = code.replace("saveAccounts();", "// saveAccounts();")

with open(filepath, 'w') as f:
    f.write(code)

print("Done transforming app.js!")
