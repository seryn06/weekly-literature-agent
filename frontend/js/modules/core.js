/* ===== AI Agent 文献学习助手 - 前端应用 ===== */
const API = "/api";

/* ============================================================
   认证管理
   ============================================================ */
var authToken = localStorage.getItem("auth_token") || null;
var currentUser = JSON.parse(localStorage.getItem("auth_user") || "null");

function authHeaders() {
    return authToken ? { "Authorization": "Bearer " + authToken } : {};
}

function authFetch(url, options) {
    options = options || {};
    options.headers = Object.assign({}, options.headers || {}, authHeaders());
    return fetch(url, options).then(function(resp) {
        if (resp.status === 401) {
            // Token expired, redirect to login
            authToken = null;
            currentUser = null;
            localStorage.removeItem('auth_token');
            localStorage.removeItem('auth_user');
            showAuthPage();
            throw new Error('登录已过期，请重新登录');
        }
        return resp;
    });
}

function checkAuth() {
    if (authToken && currentUser) {
        showMainApp();
    } else {
        showAuthPage();
    }
}

function showAuthPage() {
    document.getElementById("auth-page").style.display = "flex";
    document.getElementById("main-app").style.display = "none";
}

function showMainApp() {
    document.getElementById("auth-page").style.display = "none";
    document.getElementById("main-app").style.display = "block";
    var nameEl = document.getElementById("nav-username");
    if (nameEl && currentUser) nameEl.textContent = currentUser.username || "";
}

function switchAuthTab(tab) {
    document.getElementById("tab-login").classList.toggle("active", tab === "login");
    document.getElementById("tab-register").classList.toggle("active", tab === "register");
    document.getElementById("auth-login-form").style.display = tab === "login" ? "flex" : "none";
    document.getElementById("auth-register-form").style.display = tab === "register" ? "flex" : "none";
    document.getElementById("login-error").style.display = "none";
    document.getElementById("register-error").style.display = "none";
    document.getElementById("register-success").style.display = "none";
}

async function handleLogin() {
    var username = document.getElementById("login-username").value.trim();
    var password = document.getElementById("login-password").value;
    var errEl = document.getElementById("login-error");
    errEl.style.display = "none";

    if (!username || !password) {
        errEl.textContent = "请输入用户名和密码";
        errEl.style.display = "block";
        return;
    }

    document.getElementById("btn-login").disabled = true;
    try {
        var resp = await fetch(API + "/auth/login", {
            method: "POST", headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ username: username, password: password })
        });
        var data = await resp.json();
        if (data.status === "ok") {
            authToken = data.token;
            currentUser = data.user;
            localStorage.setItem("auth_token", authToken);
            localStorage.setItem("auth_user", JSON.stringify(currentUser));
            showMainApp();
            showPage(restorePageFromHash(), false);
        } else {
            errEl.textContent = data.message || "登录失败";
            errEl.style.display = "block";
        }
    } catch(e) {
        errEl.textContent = "网络错误: " + e.message;
        errEl.style.display = "block";
    }
    document.getElementById("btn-login").disabled = false;
}

async function handleRegister() {
    var username = document.getElementById("register-username").value.trim();
    var password = document.getElementById("register-password").value;
    var password2 = document.getElementById("register-password2").value;
    var errEl = document.getElementById("register-error");
    var sucEl = document.getElementById("register-success");
    errEl.style.display = "none";
    sucEl.style.display = "none";

    if (!username || !password) {
        errEl.textContent = "请输入用户名和密码"; errEl.style.display = "block"; return;
    }
    if (password !== password2) {
        errEl.textContent = "两次密码不一致"; errEl.style.display = "block"; return;
    }

    document.getElementById("btn-register").disabled = true;
    try {
        var resp = await fetch(API + "/auth/register", {
            method: "POST", headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ username: username, password: password })
        });
        var data = await resp.json();
        if (data.status === "ok") {
            sucEl.textContent = "✅ 注册成功！请切换到登录页面登录";
            sucEl.style.display = "block";
            // 自动填充登录表单
            document.getElementById("login-username").value = username;
            document.getElementById("login-password").value = password;
        } else {
            errEl.textContent = data.message || "注册失败";
            errEl.style.display = "block";
        }
    } catch(e) {
        errEl.textContent = "网络错误: " + e.message;
        errEl.style.display = "block";
    }
    document.getElementById("btn-register").disabled = false;
}

async function handleLogout() {
    try {
        await authFetch(API + "/auth/logout", { method: "POST" });
    } catch(e) {}
    authToken = null;
    currentUser = null;
    localStorage.removeItem("auth_token");
    localStorage.removeItem("auth_user");
    showAuthPage();
}

/* ===== 主题颜色 ===== */
var THEME_COLORS_DEFAULT = '#3b82f6';

function hexToRgb(hex) {
    hex = hex.replace('#','');
    if (hex.length === 3) hex = hex[0]+hex[0]+hex[1]+hex[1]+hex[2]+hex[2];
    var r = parseInt(hex.substring(0,2),16);
    var g = parseInt(hex.substring(2,4),16);
    var b = parseInt(hex.substring(4,6),16);
    return {r:r, g:g, b:b};
}

function lightenHex(hex, amount) {
    var rgb = hexToRgb(hex);
    var r = Math.min(255, rgb.r + Math.round((255-rgb.r)*amount));
    var g = Math.min(255, rgb.g + Math.round((255-rgb.g)*amount));
    var b = Math.min(255, rgb.b + Math.round((255-rgb.b)*amount));
    return '#' + [r,g,b].map(function(c){return c.toString(16).padStart(2,'0');}).join('');
}

function applyThemeColor(hex) {
    var root = document.documentElement;
    root.style.setProperty('--accent', hex);
    root.style.setProperty('--accent-light', lightenHex(hex, 0.3));
    var rgb = hexToRgb(hex);
    root.style.setProperty('--accent-bg', 'rgba(' + rgb.r + ',' + rgb.g + ',' + rgb.b + ',0.06)');
    // Update button shadow
    root.style.setProperty('--btn-shadow', '0 2px 8px rgba(' + rgb.r + ',' + rgb.g + ',' + rgb.b + ',0.25)');
    // Update active picker
    document.querySelectorAll('.theme-color-option').forEach(function(el){
        el.classList.toggle('active', el.getAttribute('data-color') === hex);
    });
}

function setThemeColor(el) {
    var hex = el.getAttribute('data-color');
    if (!hex) return;
    applyThemeColor(hex);
    localStorage.setItem('theme_color', hex);
    document.getElementById('theme-custom-color').value = hex;
}

function setThemeColorCustom(hex) {
    applyThemeColor(hex);
    localStorage.setItem('theme_color', hex);
    document.querySelectorAll('.theme-color-option').forEach(function(el){
        el.classList.toggle('active', false);
    });
}

// Load saved theme color
(function(){
    var saved = localStorage.getItem('theme_color');
    if (saved) applyThemeColor(saved);
})();

/* ===== 页面切换 ===== */
function showPage(name, pushState) {
    document.querySelectorAll('.page').forEach(p => p.classList.remove('active'));
    document.querySelectorAll('.nav-links a').forEach(a => a.classList.remove('active'));
    var pageEl = document.getElementById('page-' + name);
    var navEl = document.getElementById('nav-' + name);
    if (pageEl) pageEl.classList.add('active');
    if (navEl) navEl.classList.add('active');
    if (name === 'dashboard') { loadDashboardStats(); loadDashboardData(); }
    if (name === 'reports') loadReports();
    if (name === 'settings') loadConfig();
    if (name === 'papers') loadCachedPapers();
    // URL hash 路由
    if (pushState !== false) {
        history.pushState({ page: name }, '', '#' + name);
    }
}

// 浏览器后退/前进
document.addEventListener('DOMContentLoaded', function() {
    window.addEventListener('popstate', function(e) {
        var page = (e.state && e.state.page) || 'dashboard';
        showPage(page, false);
    });
});

// 页面刷新后恢复位置
function restorePageFromHash() {
    var hash = location.hash.replace('#', '');
    var validPages = ['dashboard', 'assessment', 'learning', 'papers', 'reports', 'settings'];
    if (hash && validPages.indexOf(hash) !== -1) {
        return hash;
    }
    return 'dashboard';
}

/* ===== 工具 ===== */
function escapeHtml(text) {
    var d = document.createElement('div');
    d.textContent = text || '';
    return d.innerHTML;
}

function renderMarkdown(md) {
    if (!md) return '';
    var html = escapeHtml(md);
    html = html.replace(/^### (.+)$/gm, '<h3>$1</h3>');
    html = html.replace(/^## (.+)$/gm, '<h2>$1</h2>');
    html = html.replace(/^# (.+)$/gm, '<h1>$1</h1>');
    html = html.replace(/\*\*(.+?)\*\*/g, '<strong>$1</strong>');
    html = html.replace(/\[(.+?)\]\((.+?)\)/g, '<a href="$2" target="_blank">$1</a>');
    html = html.replace(/^---$/gm, '<hr>');
    html = html.replace(/^\|(.+)\|$/gm, function(m) {
        var cells = m.split('|').filter(function(c){ return c.trim() !== ''; });
        if (cells.every(function(c){ return /^[\s-]+$/.test(c); })) return '';
        return '<tr>' + cells.map(function(c){ return '<td>' + c.trim() + '</td>'; }).join('') + '</tr>';
    });
    html = html.replace(/((<tr>.*<\/tr>\n?)+)/g, '<table>$1</table>');
    html = html.replace(/^- (.+)$/gm, '<li>$1</li>');
    html = html.replace(/((<li>.*<\/li>\n?)+)/g, '<ul>$1</ul>');
    html = html.replace(/\n\n/g, '<br><br>');
    html = html.replace(/\n/g, '<br>');
    return html;
}

function urgencyClass(u) {
    if ((u || '').includes('高')) return 'urgency-high';
    if ((u || '').includes('中')) return 'urgency-medium';
    return 'urgency-low';
}
