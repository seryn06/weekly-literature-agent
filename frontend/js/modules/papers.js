/* ============================================================
   文献浏览页面
   ============================================================ */
window._papersCache = [];
window._papersView = localStorage.getItem('papers_view') || 'card';

function switchPapersView(mode) {
    window._papersView = mode;
    localStorage.setItem('papers_view', mode);
    // 更新按钮状态
    var btnCard = document.getElementById('btn-view-card');
    var btnList = document.getElementById('btn-view-list');
    if (btnCard) {
        btnCard.style.background = mode === 'card' ? 'var(--accent)' : 'transparent';
        btnCard.style.color = mode === 'card' ? '#fff' : 'var(--text-tertiary)';
    }
    if (btnList) {
        btnList.style.background = mode === 'list' ? 'var(--accent)' : 'transparent';
        btnList.style.color = mode === 'list' ? '#fff' : 'var(--text-tertiary)';
    }
    // 更新容器 class
    var el = document.getElementById('papers-list');
    if (el) {
        if (mode === 'card') {
            el.classList.add('papers-grid');
        } else {
            el.classList.remove('papers-grid');
        }
    }
    // 重新渲染
    if (window._papersCache && window._papersCache.length > 0) {
        var countEl = document.getElementById('papers-count');
        if (el) renderPapersList(window._papersCache, el, countEl);
    }
}

function loadCachedPapers() {
    // 恢复视图按钮状态
    switchPapersView(window._papersView);

    var el = document.getElementById('papers-list');
    var countEl = document.getElementById('papers-count');
    if (!el) return;

    if (window._papersCache && window._papersCache.length > 0) {
        renderPapersList(window._papersCache, el, countEl);
        return;
    }

    el.innerHTML = '<div class="loading-spinner"><div class="spinner"></div><p>加载中…</p></div>';
    authFetch(API + '/papers/fetch', {
        method: 'POST',
        headers: {'Content-Type': 'application/json'},
        body: JSON.stringify({})
    }).then(function(r) { return r.json(); }).then(function(data) {
        if (data.status === 'ok' && data.papers && data.papers.length > 0) {
            window._papersCache = data.papers;
            renderPapersList(data.papers, el, countEl);
        } else {
            el.innerHTML = '<div class="empty-state"><p>暂无文献，点击「获取文献」开始搜索</p></div>';
            if (countEl) countEl.style.display = 'none';
        }
    }).catch(function() {
        el.innerHTML = '<div class="empty-state"><p>点击「获取文献」开始搜索</p></div>';
    });
}

function _paperCardHtml(p, idx) {
    var sourceLabel = p.source || '';
    if (sourceLabel === 'semantic_scholar') sourceLabel = 'S2';
    else if (sourceLabel === 'google_scholar') sourceLabel = 'Scholar';
    else if (sourceLabel === 'youtube') sourceLabel = 'YouTube';
    else if (sourceLabel === 'arxiv') sourceLabel = 'arXiv';

    return '<div class="paper-card">' +
        '<h4>' + escapeHtml(p.title || 'N/A') + '</h4>' +
        '<div class="meta">' +
        '<span class="tag tag-source">' + escapeHtml(sourceLabel) + '</span>' +
        '<span class="tag tag-year">' + (p.year || 'N/A') + '</span>' +
        (p.citations ? '<span class="tag tag-citations">引用 ' + p.citations + '</span>' : '') +
        '</div>' +
        '<div class="summary">' + escapeHtml((p.abstract || '').substring(0, 400)) +
        (p.abstract && p.abstract.length > 400 ? '…' : '') + '</div>' +
        '<div class="paper-actions">' +
        (p.url ? '<a href="' + escapeHtml(p.url) + '" target="_blank" class="btn btn-sm btn-secondary">原文</a>' : '') +
        '<button class="btn btn-sm btn-primary" data-paper-idx="' + idx + '">解读</button>' +
        '</div></div>';
}

function _paperListHtml(p, idx) {
    var sourceLabel = p.source || '';
    if (sourceLabel === 'semantic_scholar') sourceLabel = 'S2';
    else if (sourceLabel === 'google_scholar') sourceLabel = 'Scholar';
    else if (sourceLabel === 'youtube') sourceLabel = 'YouTube';
    else if (sourceLabel === 'arxiv') sourceLabel = 'arXiv';

    var title = escapeHtml(p.title || 'N/A');
    var shortTitle = title.length > 80 ? title.substring(0, 80) + '…' : title;

    return '<div class="paper-list-row" data-paper-idx="' + idx + '">' +
        '<span class="paper-list-idx">' + (idx + 1) + '</span>' +
        '<span class="paper-list-title" title="' + title + '">' + shortTitle + '</span>' +
        '<span class="paper-list-meta">' +
        '<span class="tag tag-source" style="font-size:10px">' + escapeHtml(sourceLabel) + '</span>' +
        '<span style="color:var(--text-tertiary);font-size:12px">' + (p.year || '') + '</span>' +
        (p.citations ? '<span style="color:var(--accent-orange);font-size:12px">引用 ' + p.citations + '</span>' : '') +
        '</span>' +
        '<span class="paper-list-actions">' +
        (p.url ? '<a href="' + escapeHtml(p.url) + '" target="_blank" class="btn btn-sm btn-secondary" style="padding:2px 8px;font-size:12px" onclick="event.stopPropagation()">原文</a>' : '') +
        '<button class="btn btn-sm btn-primary" style="padding:2px 8px;font-size:12px" data-paper-idx="' + idx + '" onclick="event.stopPropagation()">解读</button>' +
        '</span>' +
        '</div>';
}

function renderPapersList(papers, el, countEl) {
    if (!el) return;
    if (countEl) {
        countEl.style.display = 'block';
        countEl.textContent = '共 ' + papers.length + ' 篇文献';
    }
    var mode = window._papersView || 'card';
    var renderFn = mode === 'list' ? _paperListHtml : _paperCardHtml;

    // 切换容器 class
    if (mode === 'card') {
        el.classList.add('papers-grid');
    } else {
        el.classList.remove('papers-grid');
    }

    el.innerHTML = papers.map(function(p, idx) {
        return renderFn(p, idx);
    }).join('');

    _bindPaperEvents(el);
}

function _bindPaperEvents(el) {
    // 解读按钮
    el.querySelectorAll('button[data-paper-idx]').forEach(function(b) {
        b.addEventListener('click', function(e) {
            e.stopPropagation();
            interpretPaper(parseInt(this.getAttribute('data-paper-idx')));
        });
    });
    // 列表行点击 → 解读
    el.querySelectorAll('.paper-list-row').forEach(function(row) {
        row.addEventListener('click', function() {
            var idx = parseInt(this.getAttribute('data-paper-idx'));
            if (!isNaN(idx)) interpretPaper(idx);
        });
    });
}

async function fetchPapers(forceRefresh) {
    var el = document.getElementById('papers-list');
    var countEl = document.getElementById('papers-count');
    var btn = document.getElementById('btn-fetch');
    var searchInput = document.getElementById('paper-search');
    if (!el || !countEl || !btn || !searchInput) return;

    var searchText = searchInput.value.trim();
    btn.disabled = true;
    el.innerHTML = '<div class="loading-spinner"><div class="spinner"></div><p>正在获取文献…</p></div>';

    var body = {};
    if (searchText) {
        body.topics = searchText.split(/[，,\n]/).map(function(s){ return s.trim(); }).filter(function(s){ return s; });
    }

    try {
        var resp = await authFetch(API + "/papers/fetch", {
            method: "POST", headers: {"Content-Type":"application/json"}, body: JSON.stringify(body)
        });
        var data = await resp.json();

        if (data.status === 'ok' && data.papers && data.papers.length > 0) {
            countEl.style.display = 'block';
            countEl.textContent = '共获取到 ' + data.papers.length + ' 篇文献';
            window._papersCache = data.papers;

            var mode = window._papersView || 'card';
            var renderFn = mode === 'list' ? _paperListHtml : _paperCardHtml;

            el.innerHTML = data.papers.map(function(p, idx) {
                return renderFn(p, idx);
            }).join('');

            _bindPaperEvents(el);
        } else {
            countEl.style.display = 'none';
            el.innerHTML = '<div class="empty-state"><div class="empty-icon">📭</div><p>未获取到文献</p></div>';
        }
    } catch(e) {
        countEl.style.display = 'none';
        el.innerHTML = '<div class="empty-state"><p>获取失败: ' + escapeHtml(e.message) + '</p></div>';
    }
    btn.disabled = false;
}

/* ===== 文献解读弹窗 ===== */
async function interpretPaper(idxOrPaper) {
    var paper;
    if (typeof idxOrPaper === 'number') {
        paper = (window._papersCache || [])[idxOrPaper];
        if (!paper) return;
    } else {
        paper = idxOrPaper;
    }

    var modal = document.getElementById('interpret-modal');
    var title = document.getElementById('interpret-title');
    var body = document.getElementById('interpret-body');
    if (!modal || !title || !body) return;

    title.textContent = '解读  ' + (paper.title || '');
    body.innerHTML = '<div class="loading-spinner"><div class="spinner"></div><p>正在解读…</p></div>';
    modal.style.display = 'flex';

    try {
        var resp = await authFetch(API + "/papers/interpret", {
            method: "POST", headers: {"Content-Type":"application/json"},
            body: JSON.stringify({paper: paper})
        });
        var data = await resp.json();

        if (data.status === 'ok' && data.interpretation) {
            var interp = data.interpretation;
            var html = '<div class="md-render">';
            html += '<h3>文献摘要</h3><p>' + escapeHtml(interp.summary || '-') + '</p>';
            html += '<h3>为什么读这篇</h3><p>' + escapeHtml(interp.why_read || '-') + '</p>';
            if (interp.methods) html += '<h3>核心方法</h3><p>' + escapeHtml(interp.methods) + '</p>';
            if (interp.architecture) html += '<h3>系统架构</h3><p>' + escapeHtml(interp.architecture) + '</p>';
            html += '<h3>难度与时间</h3><p>难度: <strong>' + escapeHtml(interp.difficulty || 'N/A') + '</strong> | 预计: <strong>' + (interp.reading_time_minutes || '?') + ' 分钟</strong></p>';
            if (interp.key_findings) html += '<h3>关键发现</h3><p>' + escapeHtml(Array.isArray(interp.key_findings) ? interp.key_findings.join('；') : interp.key_findings) + '</p>';
            if (interp.datasets_benchmarks) html += '<h3>数据集/基准</h3><p>' + escapeHtml(interp.datasets_benchmarks) + '</p>';
            if (interp.hot_topics && interp.hot_topics.length) html += '<h3>热门方向</h3><p>' + escapeHtml(interp.hot_topics.join(' / ')) + '</p>';
            if (interp.reproducibility) html += '<h3>复现性</h3><p>' + escapeHtml(interp.reproducibility) + '</p>';
            html += '</div>';
            body.innerHTML = html;
        } else {
            body.innerHTML = '<div class="empty-state"><p>解读失败: ' + escapeHtml(data.message || '未知错误') + '</p></div>';
        }
    } catch(e) {
        body.innerHTML = '<div class="empty-state"><p>网络错误: ' + escapeHtml(e.message) + '</p></div>';
    }
}

function closeInterpretModal() {
    var m = document.getElementById('interpret-modal');
    if (m) m.style.display = 'none';
}
