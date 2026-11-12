import re

filepath = "/Users/jameelkhabaze/JAKH/site/app.js"
with open(filepath, 'r') as f:
    code = f.read()

# ---------------------------------------------------------
# 1. Inject Analytics Polling
# ---------------------------------------------------------
analytics_code = """
// ================= ANALYTICS TRACKING =================
let analyticsTimerActive = false;

function startAnalyticsHeartbeat() {
  if (analyticsTimerActive) return;
  analyticsTimerActive = true;
  
  setInterval(async () => {
    // Only track if tab is actively focused and user is looking at a category
    if (document.hidden || state.page !== 'category' || !state.categorySlug) return;
    
    try {
      await apiFetch('/analytics/time', {
         method: 'POST',
         body: JSON.stringify({ pageSlug: state.categorySlug, timeSpent: 30 })
      });
    } catch (err) {
      // Silently fail analytics on network errors to not spam the user
    }
  }, 30000); // 30 seconds
}
// ======================================================

"""

# Inject analytics function above init
code = code.replace("async function init() {", analytics_code + "\nasync function init() {")
# Start it inside init
code = code.replace("await checkCloudSession();", "await checkCloudSession();\n  startAnalyticsHeartbeat();")


# ---------------------------------------------------------
# 2. Overhaul Teams Modal
# ---------------------------------------------------------
new_teams_modal_code = """
async function openTeamsModal() {
  const account = getActiveUser();
  if (!account) {
    if (els.teamsModalBody) {
       els.teamsModalBody.innerHTML = `
        <section class="auth-panel">
          <strong>${escapeHtml(t('guestTitle'))}</strong>
          <p>${escapeHtml(t('loginNeeded'))}</p>
          <div class="hero-actions"><button class="primary-btn" id="teamLoginBtn">${escapeHtml(t('authOpen'))}</button></div>
        </section>
      `;
      const btn = document.getElementById('teamLoginBtn');
      if (btn) btn.addEventListener('click', () => { closeModal('teams'); openAuthModal(); });
    }
    openModal('teams');
    return;
  }
  
  if (els.teamsModalBody) els.teamsModalBody.innerHTML = '<p style="padding: 2rem;text-align:center;">Loading cloud teams...</p>';
  openModal('teams');
  
  try {
     const myTeams = await apiFetch('/team/my-teams');
     state.dbUser.teams = myTeams; // Sync local state
     renderTeamsModal(); // Build actual UI
  } catch (err) {
     if (els.teamsModalBody) els.teamsModalBody.innerHTML = '<p style="padding: 2rem;text-align:center;color:red;">Error loading teams</p>';
  }
}

function renderTeamsModal() {
  if (!els.teamsModalBody) return;
  const account = getActiveUser();
  if (!account) return;
  
  // Use teams from dbUser as source of truth
  const teamsList = state.dbUser.teams || [];
  const totalTeamScore = teamsList.reduce((sum, team) => sum + (team.score || 0), 0);
  
  const boardMarkup = teamsList.map((team) => `
    <section class="team-card ${account.activeTeamId === team.id ? 'is-active' : ''}" data-team-id="${escapeHtml(team.id)}">
      <div class="row-between">
        <strong>${escapeHtml(team.name || t('teamName'))}</strong>
        <div class="hero-actions">
           ${account.activeTeamId === team.id ? `<span class="badge">${escapeHtml(t('activeBadge'))}</span>` : ''}
           <button class="mini-btn" data-team-action="activate" data-team-id="${escapeHtml(team.id)}">${escapeHtml(account.activeTeamId === team.id ? '✓' : t('setActive'))}</button>
        </div>
      </div>

      <div class="team-stats-row">
        <span class="badge">${escapeHtml(t('memberCount'))}: ${team.members.length}</span>
        <span class="badge">${escapeHtml(t('teamScore'))}: ${team.score}</span>
      </div>

      <div class="team-members-block" style="margin-top:1rem;">
        <span>${escapeHtml(t('participants'))}</span>
        <div class="team-members">
          ${(team.members || []).length
            ? team.members.map((member) => `<span class="member-chip">${escapeHtml(member)}</span>`).join('')
            : `<p class="muted">${escapeHtml(t('noMembersYet'))}</p>`}
        </div>
        <div class="member-composer">
          <input data-team-field="new-member" data-team-id="${escapeHtml(team.id)}" placeholder="Username to add..." />
          <button class="mini-btn" data-team-action="add-member" data-team-id="${escapeHtml(team.id)}">${escapeHtml(t('addMember'))}</button>
        </div>
      </div>

      <div class="score-tools">
        <span>${escapeHtml(t('scoreTools'))}</span>
        <div class="hero-actions">
          <button class="mini-btn" data-team-action="score" data-points="-1" data-team-id="${escapeHtml(team.id)}">-1</button>
          <button class="mini-btn" data-team-action="score" data-points="1" data-team-id="${escapeHtml(team.id)}">+1</button>
          <button class="mini-btn" data-team-action="score" data-points="5" data-team-id="${escapeHtml(team.id)}">+5</button>
        </div>
      </div>
    </section>
  `).join('');

  els.teamsModalBody.innerHTML = `
    <div class="row-between">
      <div>
        <p class="muted">${escapeHtml(t('signedInAs'))}: ${escapeHtml(account.username)}</p>
        <p class="muted">${escapeHtml(t('teamScore'))}: ${totalTeamScore}</p>
      </div>
      <div>
         <input id="newTeamName" placeholder="New Team Name" style="padding: 0.4rem; border-radius: 4px; border: 1px solid #ccc;"/>
         <button class="primary-btn" id="addTeamBtn">${escapeHtml(t('createTeam'))}</button>
      </div>
    </div>
    <div class="team-list" style="margin-top:1rem;">${boardMarkup || `<section class="auth-panel"><p>${escapeHtml(t('noTeamYet'))}</p></section>`}</div>
  `;

  // Create Team Action
  const addTeamBtn = document.getElementById('addTeamBtn');
  if (addTeamBtn) {
    addTeamBtn.addEventListener('click', async () => {
      const nameInput = document.getElementById('newTeamName');
      const name = nameInput ? nameInput.value.trim() : '';
      if (!name) return showToast('Enter team name');
      
      addTeamBtn.textContent = '...';
      try {
         await apiFetch('/team/create', { method: 'POST', body: JSON.stringify({ name }) });
         showToast(t('teamAdded'));
         openTeamsModal(); // Re-fetch and re-render
      } catch (err) {
         showToast(err.message);
      }
    });
  }

  // Row Actions
  els.teamsModalBody.querySelectorAll('[data-team-action]').forEach((button) => {
    button.addEventListener('click', async () => {
      const teamId = button.dataset.teamId;
      const action = button.dataset.teamAction;
      
      if (action === 'activate') {
         state.dbUser.activeTeamId = teamId;
         state.activeUserId = state.dbUser.id; // force reactiveness
         renderTeamsModal();
         rerender();
      } 
      else if (action === 'add-member') {
         const memberInput = els.teamsModalBody.querySelector(`[data-team-field="new-member"][data-team-id="${CSS.escape(teamId)}"]`);
         const username = memberInput ? memberInput.value.trim() : '';
         if (!username) return;
         
         try {
            await apiFetch('/team/add-member', { method: 'POST', body: JSON.stringify({ teamId, username }) });
            showToast('Member added!');
            openTeamsModal(); // Re-fetch
         } catch(err) {
            showToast(err.message);
         }
      }
      else if (action === 'score') {
         const points = parseInt(button.dataset.points);
         try {
            await apiFetch('/team/score', { method: 'POST', body: JSON.stringify({ teamId, points }) });
            showToast('Score updated!');
            openTeamsModal(); // Re-fetch
         } catch(err) {
            showToast(err.message);
         }
      }
    });
  });
}
"""

# Regex out openTeamsModal and renderTeamsModal, replace with our new robust API versions.
# We match from 'function openTeamsModal()' down until 'async function loadCatalog()'
code = re.sub(r"function openTeamsModal\(\).*?(?=async function loadCatalog\(\))", new_teams_modal_code + "\n\n", code, flags=re.DOTALL)

with open(filepath, 'w') as f:
    f.write(code)

print("Done transforming Teams and Analytics functionality in app.js!")
