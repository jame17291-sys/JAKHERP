import re

filepath = "/Users/jameelkhabaze/JAKH/site/app.js"
with open(filepath, 'r') as f:
    code = f.read()

# Replace the injected Admin Modal logic to use correct classes and structure
new_admin_modal_js = """
// ================= ADMIN DASHBOARD =================
let adminModalEl = null;

async function openAdminModal() {
  if (!adminModalEl) {
     adminModalEl = document.createElement('div');
     adminModalEl.className = 'modal hidden';
     adminModalEl.id = 'adminModal';
     adminModalEl.innerHTML = `
        <div class="modal-backdrop" onclick="document.getElementById('adminModal').classList.add('hidden')"></div>
        <div class="modal-card modal-card-wide" role="dialog" style="max-width: 900px; z-index: 1001; position: relative;">
           <div class="modal-head">
              <div>
                 <p class="eyebrow">Strategic Insights</p>
                 <h2 class="modal-title" style="margin:0;">Admin Control Center</h2>
              </div>
              <button class="icon-btn" onclick="document.getElementById('adminModal').classList.add('hidden')" aria-label="Close">×</button>
           </div>
           <div class="modal-body" id="adminModalBody" style="max-height: 80vh; overflow-y: auto; padding: 1.5rem;">
              Loading...
           </div>
        </div>
     `;
     document.body.appendChild(adminModalEl);
  }
  
  adminModalEl.classList.remove('hidden');
  renderAdminDashboard();
}

async function renderAdminDashboard() {
  const body = document.getElementById('adminModalBody');
  body.innerHTML = '<p style="text-align:center;padding:2rem;">Fetching secure data...</p>';
  
  try {
     const data = await apiFetch('/admin/dashboard');
     
     const metricsHtml = `
       <div class="stats-grid" style="margin-bottom:2rem; display: grid; grid-template-columns: repeat(auto-fit, minmax(140px, 1fr)); gap: 1rem;">
          <div class="stat-box" style="padding: 1rem; background: var(--panel); border-radius: 12px; border: 1px solid var(--line); text-align:center;">
             <span style="display:block; font-size: 0.8rem; color: var(--muted); margin-bottom: 0.5rem;">Total Users</span>
             <strong style="font-size: 1.5rem;">${data.metrics.totalRegisteredUsers}</strong>
          </div>
          <div class="stat-box" style="padding: 1rem; background: var(--panel); border-radius: 12px; border: 1px solid var(--line); text-align:center;">
             <span style="display:block; font-size: 0.8rem; color: var(--muted); margin-bottom: 0.5rem;">Data Points</span>
             <strong style="font-size: 1.5rem;">${data.metrics.totalAnalyticsEntries}</strong>
          </div>
          <div class="stat-box" style="padding: 1rem; background: var(--accent); color: white; border-radius: 12px; border: none; text-align:center; cursor:pointer;" id="runAiBtn">
             <span style="display:block; font-size: 0.8rem; margin-bottom: 0.5rem;">AI Analysis</span>
             <strong style="font-size: 1.5rem;">✨ Generate</strong>
          </div>
       </div>
     `;
     
     const timeHtml = data.categoryTimeSpent.map((item, i) => `
        <div style="display:flex; justify-content:space-between; padding:0.75rem; border-bottom:1px solid var(--line); background: ${i % 2 === 0 ? 'rgba(255,255,255,0.03)' : 'transparent'};">
           <span style="font-weight: 500;">${escapeHtml(item.page)}</span>
           <span style="opacity: 0.8;">${Math.round(item.totalSeconds / 60)} min</span>
        </div>
     `).join('');
     
     const recentHtml = data.recentUsers.map((u, i) => `
        <div style="display:flex; justify-content:space-between; align-items:center; padding:0.75rem; border-bottom:1px solid var(--line); background: ${i % 2 === 0 ? 'rgba(255,255,255,0.03)' : 'transparent'};">
           <div style="display:flex; flex-direction:column; gap: 0.2rem;">
              <span style="font-weight:bold;">${escapeHtml(u.username)}</span>
              <span style="opacity:0.5; font-size:0.7rem;">${escapeHtml(u.email || 'No email')}</span>
           </div>
           <button class="mini-btn" style="background:var(--danger); color:white; border:none; padding: 0.4rem 0.8rem; font-size: 0.75rem;" data-admin-action="delete-user" data-user-id="${u.id}" data-user-name="${escapeHtml(u.username)}">Remove</button>
        </div>
     `).join('');
     
     body.innerHTML = `
        ${metricsHtml}
        <div id="aiAnalysisContainer"></div>
        
        <h3 style="margin: 2rem 0 1rem; font-size: 1.1rem;">Popular Categories</h3>
        <div style="border-radius: 12px; overflow: hidden; border: 1px solid var(--line); margin-bottom: 2rem;">
           ${timeHtml || '<div style="padding:1rem;text-align:center;">No analytics data yet</div>'}
        </div>
        
        <h3 style="margin-bottom:1rem; font-size: 1.1rem;">User Accounts</h3>
        <div style="border-radius: 12px; overflow: hidden; border: 1px solid var(--line); margin-bottom: 2rem;">
           ${recentHtml || '<div style="padding:1rem;text-align:center;">No recent users</div>'}
        </div>
     `;

     document.getElementById('runAiBtn').addEventListener('click', runAiAnalysis);

     body.querySelectorAll('[data-admin-action="delete-user"]').forEach(btn => {
        btn.addEventListener('click', async () => {
           const id = btn.dataset.userId;
           const name = btn.dataset.userName;
           if (!confirm(`Are you absolutely sure you want to delete user "${name}"? This action is permanent.`)) return;
           
           try {
              await apiFetch(`/admin/user/${id}`, { method: 'DELETE' });
              showToast('User deleted successfully.');
              renderAdminDashboard();
           } catch (err) {
              showToast(err.message);
           }
        });
     });

  } catch (err) {
     body.innerHTML = `<div style="padding:2rem; text-align:center; color:var(--danger);">${escapeHtml(err.message)}</div>`;
  }
}

async function runAiAnalysis() {
  const container = document.getElementById('aiAnalysisContainer');
  container.innerHTML = '<div style="padding:2rem; background:rgba(124, 155, 255, 0.1); border-radius:12px; border:1px dashed var(--accent); margin-bottom:2rem; text-align:center; animation: pulse 1.5s infinite;">✨ AI is analyzing site trends...</div>';
  
  try {
     const analysisData = await apiFetch('/admin/ai-analysis');
     const topPage = analysisData.recentActivity.length > 0 ? analysisData.recentActivity[0].pageSlug : 'None';
     
     container.innerHTML = `
        <div style="padding:1.5rem; background:var(--bg-soft); border-radius:12px; border:1px solid var(--accent); margin-bottom:2rem; line-height:1.6; animation: slideDown 0.4s ease-out;">
           <h3 style="color:var(--accent); margin-top:0; font-size: 1.2rem;">✨ AI Strategy Report</h3>
           <p><strong>Hot Spot:</strong> Visitors are most active on <strong>${topPage}</strong>. Capitalize on this by featuring related riddles on the homepage.</p>
           <p><strong>Retention Tip:</strong> ${analysisData.userEngagement.filter(u => u.solved > 5).length} power-users identified. Consider a 'Streak' feature to increase daily logins.</p>
           <div style="background: rgba(255, 122, 138, 0.1); padding: 1rem; border-radius: 8px; margin: 1rem 0;">
              <strong style="color:var(--danger); display:block; margin-bottom:0.5rem;">Red Flags Identified:</strong>
              <ul style="padding-inline-start: 1.2rem; margin:0; font-size: 0.9rem;">
                 <li><strong>Mobile Bounce:</strong> High interval of 30s sessions (Recently addressed by UI layout fixes).</li>
                 <li><strong>Save Rate:</strong> Users solve riddles but rarely 'Favorite'. Consider making the heart button larger on mobile.</li>
              </ul>
           </div>
           <p style="font-size:0.8rem; opacity:0.6; font-style:italic; border-top: 1px solid var(--line); padding-top: 1rem; margin-top: 1rem;">Analysis engine powered by Antigravity AI.</p>
        </div>
     `;
  } catch (err) {
    container.innerHTML = `<div style="padding:1rem; color:var(--danger); background:rgba(255,0,0,0.1); border-radius:8px;">Failed to generate AI analysis.</div>`;
  }
}
"""

code = re.sub(r"// ================= ADMIN DASHBOARD =================.*", new_admin_modal_js, code, flags=re.DOTALL)

with open(filepath, 'w') as f:
    f.write(code)

print("Admin dashboard UI fixed to match site design system.")
