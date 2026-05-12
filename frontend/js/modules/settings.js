/* ===== 设置页面 ===== */
async function loadConfig() {
    try {
        var resp = await authFetch(API + "/config");
        var data = await resp.json();
        if (data.user) {
            var e;
            e = document.getElementById('cfg-name'); if (e) e.value = currentUser ? currentUser.username : (data.user.name || '');
            e = document.getElementById('cfg-direction'); if (e) e.value = data.user.research_direction || '';
            e = document.getElementById('cfg-level'); if (e) e.value = data.user.knowledge_level || '进阶';
            e = document.getElementById('cfg-interests'); if (e) e.value = (data.user.interests || []).join('\n');
            // SerpAPI key 状态（只显示是否已配置）
            var serpapiEl = document.getElementById('cfg-serpapi-key');
            if (serpapiEl) serpapiEl.value = data.serpapi_key || '';
            if (serpapiEl && data.serpapi_key) serpapiEl.placeholder = '已配置（留空保持不变）';
        }
        if (data.server) {
            var e = document.getElementById('sys-port'); if (e) e.textContent = data.server.port || '5000';
        }
        var e = document.getElementById('config-preview');
        if (e) e.textContent = JSON.stringify(data, null, 2);
    } catch(e) {
        var el = document.getElementById('config-preview');
        if (el) el.textContent = '加载失败: ' + e.message;
    }
    checkHealth();
    loadModelInfo();
    // SerpAPI 状态
    var serpapiStatus = document.getElementById('sys-serpapi');
    if (serpapiStatus) {
        try {
            var keysResp = await authFetch(API + '/config');
            var keysData = await keysResp.json();
            if (keysData.serpapi_key) {
                serpapiStatus.textContent = '已配置';
                serpapiStatus.className = 'info-value status-ok';
            } else {
                serpapiStatus.textContent = '未配置';
                serpapiStatus.className = 'info-value status-err';
            }
        } catch(e) {
            serpapiStatus.textContent = '未知';
        }
    }
}

async function saveConfig() {
    var statusEl = document.getElementById('save-status');
    if (!statusEl) return;

    var interests = (document.getElementById('cfg-interests') || {}).value || '';
    interests = interests.split('\n').map(function(s){ return s.trim(); }).filter(function(s){ return s; });

    var serpapiKey = (document.getElementById('cfg-serpapi-key') || {}).value || '';

    var body = {
        name: (document.getElementById('cfg-name') || {}).value || '',
        research_direction: (document.getElementById('cfg-direction') || {}).value || '',
        knowledge_level: (document.getElementById('cfg-level') || {}).value || '进阶',
        interests: interests,
    };
    if (serpapiKey) body.serpapi_key = serpapiKey;

    try {
        statusEl.textContent = '保存中…'; statusEl.style.color = '#888';

        // 1. 保存配置
        await authFetch(API + "/config", { method:"PUT", headers:{"Content-Type":"application/json"}, body: JSON.stringify(body) });

        // 2. 如果用户名发生变化，同步更新登录用户名
        var newName = body.name.trim();
        if (newName && currentUser && newName !== currentUser.username) {
            var renameResp = await authFetch(API + "/auth/rename", {
                method: "POST",
                headers: {"Content-Type": "application/json"},
                body: JSON.stringify({ username: newName })
            });
            var renameData = await renameResp.json();
            if (renameData.status === 'ok' && renameData.user) {
                currentUser.username = renameData.user.username;
                localStorage.setItem("auth_user", JSON.stringify(currentUser));
                var nameEl = document.getElementById('nav-username');
                if (nameEl) nameEl.textContent = currentUser.username;
            } else {
                statusEl.textContent = '配置已保存，但用户名修改失败: ' + (renameData.message || ''); statusEl.style.color = '#d97706';
                setTimeout(function(){ statusEl.textContent = ''; }, 5000);
                return;
            }
        }

        statusEl.textContent = '配置已保存'; statusEl.style.color = '#16a34a';
        var resp = await authFetch(API + "/config");
        var data = await resp.json();
        var e = document.getElementById('config-preview');
        if (e) e.textContent = JSON.stringify(data, null, 2);
        setTimeout(function(){ statusEl.textContent = ''; }, 3000);
    } catch(e) {
        statusEl.textContent = '保存失败: ' + e.message; statusEl.style.color = '#dc2626';
    }
}

async function checkHealth() {
    var el = document.getElementById('sys-status');
    if (!el) return;
    try {
        var resp = await authFetch(API + "/health");
        var data = await resp.json();
        el.textContent = data.status === 'ok' ? '● 运行中' : '● 异常';
        el.className = 'info-value ' + (data.status === 'ok' ? 'status-ok' : 'status-err');
    } catch(e) {
        el.textContent = '● 离线'; el.className = 'info-value status-err';
    }
}

async function loadModelInfo() {
    try {
        var resp = await authFetch(API + "/config");
        var data = await resp.json();
        var e = document.getElementById('sys-model');
        if (e) e.textContent = (data.llm && data.llm.model) ? data.llm.model : 'GLM (智谱)';
    } catch(e) {
        var el = document.getElementById('sys-model');
        if (el) el.textContent = '-';
    }
}

/* ===== 弹窗关闭 ===== */
document.addEventListener('click', function(e) {
    if (e.target === document.getElementById('report-modal')) closeModal();
    if (e.target === document.getElementById('interpret-modal')) closeInterpretModal();
    if (e.target === document.getElementById('cnblogs-config-modal')) closeCnblogsConfigModal();
    if (e.target === document.getElementById('cnblogs-sync-options-modal')) closeCnblogsSyncOptions();
});
document.addEventListener('keydown', function(e) {
    if (e.key === 'Escape') { closeModal(); closeInterpretModal(); closeCnblogsConfigModal(); closeCnblogsSyncOptions(); }
});

/* ===== 初始化 ===== */
document.addEventListener('DOMContentLoaded', function() {
    checkAuth();
    // Setup Enter key for login/register
    document.getElementById('login-password').addEventListener('keydown', function(e) {
        if (e.key === 'Enter') handleLogin();
    });
    document.getElementById('register-password2').addEventListener('keydown', function(e) {
        if (e.key === 'Enter') handleRegister();
    });
});
