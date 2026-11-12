import re

filepath = "/Users/jameelkhabaze/JAKH/site/app.js"
with open(filepath, 'r') as f:
    code = f.read()

# ---------------------------------------------------------
# 1. Update Auth Modal to Include Change Password & Admin Button
# ---------------------------------------------------------
new_auth_modal = """
function renderAuthModal(mode = 'signin') {
  if (!els.authModalBody) return;
  const account = getActiveUser();
  if (account) {
    const isAdmin = state.dbUser && state.dbUser.username === 'Jameel' && state.dbUser.email === 'jame17291@gmail.com';
    
    els.authModalBody.innerHTML = `
      <section class="auth-panel">
        <strong>${escapeHtml(fmt('signedInAs', {}))}: ${escapeHtml(account.username)}</strong>
        <p>Your progress is synced to the cloud.</p>
        <div class="stats-grid">
          <div class="stat-box"><span>${escapeHtml(t('score'))}</span><strong>${getScore()}</strong></div>
          <div class="stat-box"><span>${escapeHtml(t('solved'))}</span><strong>${Object.keys(account.solved).length}</strong></div>
          <div class="stat-box"><span>${escapeHtml(t('favorites'))}</span><strong>${account.favorites.length}</strong></div>
        </div>
        
        <hr style="margin:1.5rem 0;opacity:0.2;" />
        <strong style="display:block;margin-bottom:0.5rem;">Change Password</strong>
        <div class="form-row" style="margin-bottom:1rem;">
             <label>
               <span>Current Password</span>
               <input type="password" id="currentPassword" />
             </label>
             <label>
               <span>New Password</span>
               <input type="password" id="newPassword" />
             </label>
        </div>
        <button class="mini-btn" id="changePasswordBtn">Update Password</button>
        
        <div class="hero-actions" style="margin-top:2rem;">
          ${isAdmin ? `<button class="primary-btn" id="openAdminBtn" style="background:var(--accent);">Admin Dashboard</button>` : ''}
          <button class="primary-btn" id="logoutBtn" style="background:#555;">${escapeHtml(t('logout'))}</button>
        </div>
      </section>
    `;
    
    const logoutBtn = document.getElementById('logoutBtn');
    if (logoutBtn) logoutBtn.addEventListener('click', async () => {
      try { await apiFetch('/auth/logout', { method: 'POST' }); } catch(e){}
      state.dbUser = null;
      state.activeUserId = null;
      closeModal('auth');
      applyStaticCopy();
      rerender();
      showToast(t('signedOut'));
    });
    
    const cpBtn = document.getElementById('changePasswordBtn');
    if (cpBtn) cpBtn.addEventListener('click', async () => {
       const cur = document.getElementById('currentPassword').value;
       const neu = document.getElementById('newPassword').value;
       if (!cur || !neu) return showToast('Fill both passwords');
       cpBtn.textContent = '...';
       try {
          await apiFetch('/user/password', { method: 'POST', body: JSON.stringify({ currentPassword: cur, newPassword: neu }) });
          showToast('Password Updated!');
          document.getElementById('currentPassword').value = '';
          document.getElementById('newPassword').value = '';
       } catch (err) {
          showToast(err.message);
       } finally { 
          cpBtn.textContent = 'Update Password'; 
       }
    });
    
    const adminBtn = document.getElementById('openAdminBtn');
    if (adminBtn) adminBtn.addEventListener('click', () => { closeModal('auth'); openAdminModal(); });
    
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
           <span>Email (Required for Admin)</span>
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

# Regex out renderAuthModal
code = re.sub(r"function renderAuthModal\(mode = 'signin'\)\s*\{[\s\S]*?(?=async function openTeamsModal\(\))", new_auth_modal + "\n\n", code)

# ---------------------------------------------------------
# 2. Inject Admin Modal Logic
# ---------------------------------------------------------
admin_modal_code = """
// ================= ADMIN DASHBOARD =================
let adminModalEl = null;

async function openAdminModal() {
  if (!adminModalEl) {
     adminModalEl = document.createElement('div');
     adminModalEl.className = 'modal hidden';
     adminModalEl.id = 'adminModal';
     adminModalEl.setAttribute('role', 'dialog');
     adminModalEl.innerHTML = `
        <div class="modal-content" style="max-width: 800px;">
           <header class="modal-header">
              <h2 class="modal-title">Admin Dashboard</h2>
              <button class="icon-btn" onclick="document.getElementById('adminModal').classList.add('hidden')" aria-label="Close">×</button>
           </header>
           <div class="modal-body" id="adminModalBody" style="max-height: 70vh; overflow-y: auto;">
              Loading...
           </div>
        </div>
     `;
     document.body.appendChild(adminModalEl);
  }
  
  adminModalEl.classList.remove('hidden');
  const body = document.getElementById('adminModalBody');
  body.innerHTML = '<p style="text-align:center;padding:2rem;">Fetching secure data...</p>';
  
  try {
     const data = await apiFetch('/admin/dashboard');
     
     const metricsHtml = `
       <div class="stats-grid" style="margin-bottom:2rem;">
          <div class="stat-box"><span>Total Registered Users</span><strong>${data.metrics.totalRegisteredUsers}</strong></div>
       </div>
     `;
     
     const timeHtml = data.categoryTimeSpent.map(item => `
        <tr style="border-bottom:1px solid #ccc;">
           <td style="padding:0.5rem;">${escapeHtml(item.page)}</td>
           <td style="padding:0.5rem;text-align:right;">${item.totalSeconds}s</td>
        </tr>
     `).join('');
     
     const recentHtml = data.recentUsers.map(u => `
        <tr style="border-bottom:1px solid #ccc;">
           <td style="padding:0.5rem;">${escapeHtml(u.username)}</td>
           <td style="padding:0.5rem;">${escapeHtml(u.email || 'N/A')}</td>
           <td style="padding:0.5rem;">${new Date(u.createdAt).toLocaleDateString()}</td>
        </tr>
     `).join('');
     
     body.innerHTML = `
        ${metricsHtml}
        <h3>Recent Category Time Spent</h3>
        <table style="width:100%;text-align:left;border-collapse:collapse;margin-bottom:2rem;">
           <tr style="background:#eee;color:#333;"><th style="padding:0.5rem;">Category Slug</th><th style="padding:0.5rem;text-align:right;">Seconds Read</th></tr>
           ${timeHtml || '<tr><td colspan="2" style="padding:1rem;text-align:center;">No analytics yet</td></tr>'}
        </table>
        
        <h3>Recent User Registrations</h3>
        <table style="width:100%;text-align:left;border-collapse:collapse;">
           <tr style="background:#eee;color:#333;"><th style="padding:0.5rem;">Username</th><th style="padding:0.5rem;">Email</th><th style="padding:0.5rem;">Joined</th></tr>
           ${recentHtml || '<tr><td colspan="3" style="padding:1rem;text-align:center;">No users yet</td></tr>'}
        </table>
     `;
  } catch (err) {
     body.innerHTML = `<p style="color:red;text-align:center;">${escapeHtml(err.message)}</p>`;
  }
}
// ===================================================

"""

code += "\n" + admin_modal_code

with open(filepath, 'w') as f:
    f.write(code)

print("Done transforming Auth panel and injecting Admin functionality in app.js!")
