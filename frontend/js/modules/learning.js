/* ============================================================
   学习管理功能 - 热力图 + 日历 + 计划 + 总结
   ============================================================ */
var learningState = {
    selectedDate: null,    // 'YYYY-MM-DD'
    calendarYear: new Date().getFullYear(),
    calendarMonth: new Date().getMonth(), // 0-based
    heatmapYear: new Date().getFullYear(),
    heatmapData: {},
    currentPlans: [],
    currentSummary: null,
    summaryEditing: false,
};

// Override showPage to init learning page
var _origShowPage2 = showPage;
showPage = function(name) {
    _origShowPage2(name);
    if (name === 'learning') {
        var today = new Date();
        learningState.calendarYear = today.getFullYear();
        learningState.calendarMonth = today.getMonth();
        learningState.heatmapYear = today.getFullYear();
        selectDate(_formatDate(today));
        renderCalendar();
        loadHeatmap();
        loadRecommendedPapers();
    }
};

function _formatDate(d) {
    var m = (d.getMonth() + 1);
    var day = d.getDate();
    return d.getFullYear() + '-' + (m < 10 ? '0' : '') + m + '-' + (day < 10 ? '0' : '') + day;
}

/* ===== 热力图 ===== */
function changeHeatmapYear(delta) {
    learningState.heatmapYear += delta;
    var label = document.getElementById('heatmap-year-label');
    if (label) label.textContent = learningState.heatmapYear;
    loadHeatmap();
}

async function loadHeatmap() {
    var container = document.getElementById('heatmap-container');
    if (!container) return;
    container.innerHTML = '<div class="loading-spinner"><div class="spinner"></div><p>加载中…</p></div>';
    try {
        var resp = await authFetch(API + '/heatmap?year=' + learningState.heatmapYear);
        var data = await resp.json();
        if (data.status === 'ok') {
            learningState.heatmapData = data.heatmap || {};
            renderHeatmap();
        }
    } catch(e) {
        container.innerHTML = '<div class="empty-state"><p>加载热力图失败</p></div>';
    }
}

function renderHeatmap() {
    var container = document.getElementById('heatmap-container');
    if (!container) return;
    var year = learningState.heatmapYear;
    var hmData = learningState.heatmapData;

    // 计算该年第一天是星期几（周一=0）
    var firstDay = new Date(year, 0, 1);
    var startWeekday = (firstDay.getDay() + 6) % 7; // Mon=0
    // 计算该年有多少天
    var totalDays = ((year % 4 === 0 && year % 100 !== 0) || year % 400 === 0) ? 366 : 365;

    // 构建周数组
    var weeks = [];
    var currentWeek = [];
    // 填充第一周空白
    for (var i = 0; i < startWeekday; i++) currentWeek.push(null);
    for (var d = 1; d <= totalDays; d++) {
        var dateObj = new Date(year, 0, d);
        var dateStr = _formatDate(dateObj);
        var score = (hmData[dateStr] || {}).total_score || 0;
        currentWeek.push({ date: dateStr, score: score });
        if (currentWeek.length === 7) {
            weeks.push(currentWeek);
            currentWeek = [];
        }
    }
    if (currentWeek.length > 0) {
        while (currentWeek.length < 7) currentWeek.push(null);
        weeks.push(currentWeek);
    }

    // 月份标签
    var monthLabels = ['1月','2月','3月','4月','5月','6月','7月','8月','9月','10月','11月','12月'];
    var monthPositions = [];
    var lastMonth = -1;
    for (var w = 0; w < weeks.length; w++) {
        for (var dd = 0; dd < 7; dd++) {
            if (weeks[w][dd] && weeks[w][dd].date) {
                var m = parseInt(weeks[w][dd].date.split('-')[1]) - 1;
                if (m !== lastMonth) {
                    monthPositions.push({ month: m, week: w });
                    lastMonth = m;
                }
                break;
            }
        }
    }

    function scoreColor(s) {
        if (s === 0) return '#ebedf0';
        if (s <= 2) return '#9be9a8';
        if (s <= 4) return '#40c463';
        if (s <= 6) return '#30a14e';
        return '#216e39';
    }

    // 统计数据
    var activeDays = 0, longestStreak = 0, currentStreak = 0, tempStreak = 0;
    var allDates = [];
    for (var d2 = 1; d2 <= totalDays; d2++) {
        var dObj = new Date(year, 0, d2);
        var dStr = _formatDate(dObj);
        var dScore = (hmData[dStr] || {}).total_score || 0;
        if (dScore > 0) { activeDays++; tempStreak++; if (tempStreak > longestStreak) longestStreak = tempStreak; } else { tempStreak = 0; }
        allDates.push({ date: dStr, score: dScore });
    }
    // 当前连续：从今天往回数
    var todayStr = _formatDate(new Date());
    currentStreak = 0;
    for (var ai = allDates.length - 1; ai >= 0; ai--) {
        if (allDates[ai].date > todayStr) continue;
        if (allDates[ai].score > 0) currentStreak++; else break;
    }

    // 固定格子大小 + 居中布局
    var cellSize = 13;
    var cellGap = 3;
    var html = '<div style="overflow-x:auto;padding:4px 0;display:flex;justify-content:center">';
    html += '<div style="display:inline-block">';
    // 月份标签行
    html += '<div style="display:flex;margin-bottom:4px;font-size:11px;color:#888">';
    html += '<div style="min-width:28px;margin-right:4px"></div>';
    for (var ci = 0; ci < weeks.length; ci++) {
        var label = '';
        for (var mpi = 0; mpi < monthPositions.length; mpi++) {
            if (monthPositions[mpi].week === ci) { label = monthLabels[monthPositions[mpi].month]; break; }
        }
        html += '<div style="width:' + cellSize + 'px;margin-right:' + cellGap + 'px;white-space:nowrap;overflow:visible;text-align:left;font-size:10px">' + label + '</div>';
    }
    html += '</div>';

    // 日标签 + 格子
    var dayLabels = ['', '周一', '', '周三', '', '周五', ''];
    html += '<div style="display:flex">';
    html += '<div style="display:flex;flex-direction:column;gap:' + cellGap + 'px;margin-right:4px;font-size:10px;color:#888;justify-content:flex-start">';
    for (var di = 0; di < 7; di++) {
        html += '<div style="height:' + cellSize + 'px;line-height:' + cellSize + 'px">' + dayLabels[di] + '</div>';
    }
    html += '</div>';

    for (var wi = 0; wi < weeks.length; wi++) {
        html += '<div style="display:flex;flex-direction:column;gap:' + cellGap + 'px;margin-right:' + cellGap + 'px">';
        for (var dii = 0; dii < 7; dii++) {
            var cell = weeks[wi][dii];
            if (!cell) {
                html += '<div style="width:' + cellSize + 'px;height:' + cellSize + 'px"></div>';
            } else {
                var bg = scoreColor(cell.score);
                var cursor = cell.score > 0 ? 'pointer' : 'default';
                html += '<div class="heatmap-cell" data-date="' + cell.date + '" data-score="' + cell.score + '" style="width:' + cellSize + 'px;height:' + cellSize + 'px;border-radius:2px;background:' + bg + ';cursor:' + cursor + '" onmouseenter="showHeatmapTooltip(event)" onmouseleave="hideHeatmapTooltip()" onclick="selectDate(\'' + cell.date + '\')"></div>';
            }
        }
        html += '</div>';
    }
    html += '</div></div>';

    // 统计信息栏
    html += '<div style="display:flex;gap:20px;margin-top:12px;font-size:13px;color:#555;flex-wrap:wrap;align-items:center">';
    html += '<span>最近一年学习：<strong style="color:#216e39">' + activeDays + '</strong> 天</span>';
    html += '<span>最长连续贡献：<strong style="color:#dc2626">' + longestStreak + '</strong> 天</span>';
    html += '<span>最近连续学习：<strong style="color:var(--accent)">' + currentStreak + '</strong> 天</span>';
    // 图例
    html += '<span style="margin-left:auto;display:flex;align-items:center;gap:4px;font-size:11px;color:#888">少';
    html += '<span style="display:inline-block;width:12px;height:12px;border-radius:2px;background:#ebedf0"></span>';
    html += '<span style="display:inline-block;width:12px;height:12px;border-radius:2px;background:#9be9a8"></span>';
    html += '<span style="display:inline-block;width:12px;height:12px;border-radius:2px;background:#40c463"></span>';
    html += '<span style="display:inline-block;width:12px;height:12px;border-radius:2px;background:#30a14e"></span>';
    html += '<span style="display:inline-block;width:12px;height:12px;border-radius:2px;background:#216e39"></span>';
    html += '多</span>';
    html += '</div>';

    html += '</div>';
    container.innerHTML = html;
}

function showHeatmapTooltip(e) {
    var el = e.target;
    var date = el.getAttribute('data-date');
    var score = el.getAttribute('data-score');
    var tooltip = document.getElementById('heatmap-tooltip');
    if (!tooltip) return;
    var info = learningState.heatmapData[date] || {};
    var summaryWords = info.summary_words || 0;
    var html = '<strong>' + date + '</strong><br>';
    html += '活动分数: <strong>' + score + '</strong><br>';
    html += '📋 计划: ' + (info.plans_count || 0) + ' 个';
    html += '（完成 ' + (info.completed_count || 0) + ' 个）';
    if (summaryWords > 0) {
        html += '<br>📝 总结: ' + summaryWords + ' 字';
    }
    tooltip.innerHTML = html;
    tooltip.style.display = 'block';
    // 定位：避免超出视口
    var rect = el.getBoundingClientRect();
    var tooltipW = tooltip.offsetWidth;
    var tooltipH = tooltip.offsetHeight;
    var left = rect.left + rect.width / 2 - tooltipW / 2;
    var top = rect.top - tooltipH - 8;
    // 如果顶部超出，则显示在下方
    if (top < 0) top = rect.bottom + 8;
    // 如果左右超出，则调整
    if (left < 4) left = 4;
    if (left + tooltipW > window.innerWidth - 4) left = window.innerWidth - tooltipW - 4;
    tooltip.style.left = left + 'px';
    tooltip.style.top = top + 'px';
}

function hideHeatmapTooltip() {
    var tooltip = document.getElementById('heatmap-tooltip');
    if (tooltip) tooltip.style.display = 'none';
}

/* ===== 月度日历 ===== */
function changeCalendarMonth(delta) {
    learningState.calendarMonth += delta;
    if (learningState.calendarMonth > 11) { learningState.calendarMonth = 0; learningState.calendarYear++; }
    if (learningState.calendarMonth < 0) { learningState.calendarMonth = 11; learningState.calendarYear--; }
    renderCalendar();
}

function jumpToToday() {
    var today = new Date();
    learningState.calendarYear = today.getFullYear();
    learningState.calendarMonth = today.getMonth();
    learningState.heatmapYear = today.getFullYear();
    var label = document.getElementById("heatmap-year-label");
    if (label) label.textContent = learningState.heatmapYear;
    selectDate(today.getFullYear() + "-" + String(today.getMonth()+1).padStart(2,"0") + "-" + String(today.getDate()).padStart(2,"0"));
    renderCalendar();
    loadHeatmap();
}

function renderCalendar() {
    var grid = document.getElementById('calendar-grid');
    var label = document.getElementById('calendar-month-label');
    if (!grid || !label) return;
    var y = learningState.calendarYear;
    var m = learningState.calendarMonth;
    label.textContent = y + '年' + (m + 1) + '月';

    // 清除旧日期格子
    grid.innerHTML = '<div class="calendar-weekday">一</div><div class="calendar-weekday">二</div><div class="calendar-weekday">三</div><div class="calendar-weekday">四</div><div class="calendar-weekday">五</div><div class="calendar-weekday">六</div><div class="calendar-weekday">日</div>';

    var firstDay = new Date(y, m, 1);
    var startWeekday = (firstDay.getDay() + 6) % 7;
    var daysInMonth = new Date(y, m + 1, 0).getDate();
    var today = _formatDate(new Date());

    // 空白
    for (var i = 0; i < startWeekday; i++) {
        grid.innerHTML += '<div class="calendar-day empty"></div>';
    }

    for (var d = 1; d <= daysInMonth; d++) {
        var dateStr = y + '-' + ((m+1) < 10 ? '0' : '') + (m+1) + '-' + (d < 10 ? '0' : '') + d;
        var isSelected = dateStr === learningState.selectedDate;
        var isToday = dateStr === today;
        var hmInfo = learningState.heatmapData[dateStr] || {};
        var hasActivity = (hmInfo.total_score || 0) > 0;

        var classes = 'calendar-day';
        if (isSelected) classes += ' selected';
        if (isToday) classes += ' today';
        if (hasActivity) classes += ' has-activity';

        grid.innerHTML += '<div class="' + classes + '" onclick="selectDate(\'' + dateStr + '\')">' + d + '</div>';
    }
}

function selectDate(dateStr) {
    learningState.selectedDate = dateStr;
    renderCalendar();
    loadDayPlans(dateStr);
    loadDaySummary(dateStr);
    // Update date labels
    var plansDate = document.getElementById('learning-plans-date');
    var summaryDate = document.getElementById('learning-summary-date');
    if (plansDate) plansDate.textContent = '(' + dateStr + ')';
    if (summaryDate) summaryDate.textContent = '(' + dateStr + ')';
}

/* ===== 推荐文献（日历下方） ===== */
function loadRecommendedPapers(forceRefresh) {
    var el = document.getElementById('recommended-papers-list');
    if (!el) return;

    el.innerHTML = '<div class="empty-state" style="padding:14px 8px"><div class="spinner" style="width:20px;height:20px;border-width:2px;display:inline-block;vertical-align:middle"></div> <span style="font-size:12px;color:#aaa">加载中…</span></div>';

    var url = '/papers/recommended?limit=5';
    if (forceRefresh) url += '&force=1';
    authFetch(API + url)
        .then(function(r) { return r.json(); })
        .then(function(data) {
            if (data.status === 'ok' && data.papers && data.papers.length > 0) {
                renderRecommendedPapers(data.papers);
            } else {
                el.innerHTML = '<div class="empty-state" style="padding:14px 8px"><p style="font-size:12px;color:#bbb">暂无推荐文献</p></div>';
            }
        })
        .catch(function(e) {
            el.innerHTML = '<div class="empty-state" style="padding:14px 8px"><p style="font-size:12px;color:#dc2626">加载失败</p></div>';
        });
}

function renderRecommendedPapers(papers) {
    var el = document.getElementById('recommended-papers-list');
    if (!el) return;
    var html = '';
    papers.forEach(function(p, idx) {
        // 来源标签样式
        var sourceTag = '';
        if ((p.source || '').includes('youtube')) {
            sourceTag = '<span class="rec-paper-source-tag tag-youtube">YouTube</span>';
        } else if ((p.source || '').includes('scholar')) {
            sourceTag = '<span class="rec-paper-source-tag tag-google-scholar">Scholar</span>';
        } else if ((p.source || '').includes('arxiv')) {
            sourceTag = '<span class="rec-paper-source-tag tag-arxiv">arXiv</span>';
        } else if ((p.source || '').includes('classic')) {
            sourceTag = '<span class="rec-paper-source-tag tag-classic">经典</span>';
        } else {
            sourceTag = '<span class="rec-paper-source-tag tag-s2">S2</span>';
        }

        // 作者（最多显示3个）
        var authors = p.authors || [];
        var authorStr = '';
        if (authors.length > 0) {
            authorStr = authors.slice(0, 3).join(', ');
            if (authors.length > 3) authorStr += ' et al.';
        }

        // 日期
        var pubDate = p.publicationDate || p.year || '';

        // 期刊
        var journal = p.journal || '';

        // 跳转链接
        var link = p.url || '#';
        var doiLink = p.doi ? 'https://doi.org/' + p.doi : '';
        var bestLink = link || doiLink || '#';

        html += '<div class="rec-paper-item">';
        // 标题（可点击跳转）
        html += '<div class="rec-paper-title" onclick="window.open(\'' + escapeHtml(bestLink) + '\', \'_blank\')" title="' + escapeHtml(p.title || '') + '">' + escapeHtml(p.title || 'N/A') + '</div>';
        // 元数据行1：来源 + 日期
        html += '<div class="rec-paper-meta">' + sourceTag + ' <span>📅 ' + escapeHtml(pubDate) + '</span>' +
            (p.citations ? ' <span>引用 ' + p.citations + '</span>' : '') + '</div>';
        // 元数据行2：作者
        if (authorStr) {
            html += '<div class="rec-paper-meta" style="margin-bottom:2px"><span>✍️ ' + escapeHtml(authorStr) + '</span></div>';
        }
        // 元数据行3：期刊
        if (journal) {
            html += '<div class="rec-paper-meta" style="margin-bottom:2px"><span>📖 ' + escapeHtml(journal) + '</span></div>';
        }
        // 跳转链接
        if (bestLink && bestLink !== '#') {
            html += '<a href="' + escapeHtml(bestLink) + '" target="_blank" class="rec-paper-link">🔗 查看原文</a>';
        }
        html += '</div>';
    });
    el.innerHTML = html;
}

/* ===== 学习计划 CRUD ===== */
async function loadDayPlans(dateStr) {
    var el = document.getElementById('learning-plans-list');
    if (!el) return;
    el.innerHTML = '<div class="loading-spinner"><div class="spinner"></div><p>加载中…</p></div>';
    try {
        var resp = await authFetch(API + '/plans?date=' + dateStr);
        var data = await resp.json();
        if (data.status === 'ok') {
            learningState.currentPlans = data.plans || [];
            renderPlans();
        }
    } catch(e) {
        el.innerHTML = '<div class="empty-state"><p>加载失败</p></div>';
    }
}

function renderPlans() {
    var el = document.getElementById('learning-plans-list');
    if (!el) return;
    var plans = learningState.currentPlans;
    if (plans.length === 0) {
        el.innerHTML = '<div class="empty-state"><div class="empty-icon">📋</div><p>当日暂无学习计划</p></div>';
        return;
    }
    var html = '';
    plans.forEach(function(p) {
        var isCompleted = p.status === 'completed';
        var priorityClass = p.priority === 'high' ? 'plan-priority-high' : (p.priority === 'low' ? 'plan-priority-low' : '');
        var sourceLabel = p.source === 'ai_recommend' ? '🤖 AI推荐' : '✋ 手动';
        html += '<div class="plan-item' + (isCompleted ? ' plan-completed' : '') + '">';
        html += '<div class="plan-item-header">';
        html += '<div class="plan-item-title"><input type="checkbox" ' + (isCompleted ? 'checked' : '') + ' onchange="togglePlanStatus(\'' + p.id + '\', this.checked)"> ' + escapeHtml(p.title) + '</div>';
        html += '<div class="plan-item-meta">' + sourceLabel + ' · ' + (p.estimated_minutes || 30) + '分钟 <span class="plan-priority-tag ' + priorityClass + '">' + (p.priority || 'medium') + '</span></div>';
        html += '</div>';
        if (p.description) {
            html += '<div class="plan-item-desc">' + escapeHtml(p.description) + '</div>';
        }
        // 子任务
        if (p.tasks && p.tasks.length > 0) {
            html += '<div class="plan-tasks">';
            p.tasks.forEach(function(t, ti) {
                html += '<label class="plan-task-item"><input type="checkbox" ' + (t.done ? 'checked' : '') + ' onchange="toggleSubTask(\'' + p.id + '\',' + ti + ', this.checked)"> <span' + (t.done ? ' style="text-decoration:line-through;color:#aaa"' : '') + '>' + escapeHtml(t.content) + '</span></label>';
            });
            html += '</div>';
        }
        // 推荐学习资源
        if (p.resources && p.resources.length > 0) {
            html += '<div class="plan-resources">';
            html += '<div class="plan-resources-title">📚 推荐学习资源</div>';
            p.resources.forEach(function(r) {
                var icon = '';
                var tagClass = 'tag-blog';
                var tagText = r.platform || '链接';
                if (r.type === 'video') {
                    icon = '🎬';
                    tagClass = (tagText || '').indexOf('Bilibili') >= 0 ? 'tag-bilibili' : 'tag-youtube';
                } else if (r.type === 'code') {
                    icon = '💻';
                    tagClass = 'tag-github';
                } else {
                    icon = '📄';
                }
                html += '<div class="plan-resource-item">';
                html += '<a href="' + escapeHtml(r.url || '#') + '" target="_blank" class="plan-resource-link">';
                html += icon + ' ' + escapeHtml(r.title || r.url || '资源链接');
                html += '</a>';
                html += '<span class="plan-resource-tag ' + tagClass + '">' + escapeHtml(tagText) + '</span>';
                if (r.snippet) {
                    html += '<div class="plan-resource-snippet">' + escapeHtml(r.snippet) + '</div>';
                }
                html += '</div>';
            });
            html += '</div>';
        }
        html += '<div class="plan-item-actions">';
        html += '<button class="btn btn-sm btn-secondary" onclick="editPlan(\'' + p.id + '\')">✏️ 编辑</button>';
        html += '<button class="btn btn-sm btn-secondary" style="color:#dc2626" onclick="deletePlanConfirm(\'' + p.id + '\')">🗑️ 删除</button>';
        html += '</div>';
        html += '</div>';
    });
    el.innerHTML = html;
}

function togglePlanStatus(planId, completed) {
    var status = completed ? 'completed' : 'pending';
    authFetch(API + '/plans/' + planId, {
        method: 'PUT',
        headers: {'Content-Type': 'application/json'},
        body: JSON.stringify({ date: learningState.selectedDate, status: status })
    }).then(function(r) { return r.json(); }).then(function(data) {
        if (data.status === 'ok') {
            loadDayPlans(learningState.selectedDate);
            loadHeatmap();
            loadDashboardWeeklyLearning();
        }
    });
}

function toggleSubTask(planId, taskIdx, done) {
    var plan = learningState.currentPlans.find(function(p) { return p.id === planId; });
    if (!plan || !plan.tasks[taskIdx]) return;
    plan.tasks[taskIdx].done = done;
    authFetch(API + '/plans/' + planId, {
        method: 'PUT',
        headers: {'Content-Type': 'application/json'},
        body: JSON.stringify({ date: learningState.selectedDate, tasks: plan.tasks })
    }).then(function(r) { return r.json(); }).then(function(data) {
        if (data.status === 'ok') {
            renderPlans();
            loadHeatmap();
            loadDashboardWeeklyLearning();
        }
    });
}

function showAddPlanModal() {
    if (!learningState.selectedDate) { alert('请先选择日期'); return; }
    var title = prompt('计划标题：');
    if (!title) return;
    var desc = prompt('计划描述（可选）：') || '';
    authFetch(API + '/plans', {
        method: 'POST',
        headers: {'Content-Type': 'application/json'},
        body: JSON.stringify({ date: learningState.selectedDate, title: title, description: desc, tasks: [{ content: title, done: false }] })
    }).then(function(r) { return r.json(); }).then(function(data) {
        if (data.status === 'ok') {
            loadDayPlans(learningState.selectedDate);
            loadHeatmap();
        } else {
            alert('添加失败: ' + (data.message || ''));
        }
    });
}

function editPlan(planId) {
    var plan = learningState.currentPlans.find(function(p) { return p.id === planId; });
    if (!plan) return;
    var newTitle = prompt('修改标题：', plan.title);
    if (newTitle === null) return;
    var newDesc = prompt('修改描述：', plan.description || '');
    authFetch(API + '/plans/' + planId, {
        method: 'PUT',
        headers: {'Content-Type': 'application/json'},
        body: JSON.stringify({ date: learningState.selectedDate, title: newTitle, description: newDesc })
    }).then(function(r) { return r.json(); }).then(function(data) {
        if (data.status === 'ok') loadDayPlans(learningState.selectedDate);
    });
}

function deletePlanConfirm(planId) {
    if (!confirm('确定删除这个计划吗？')) return;
    authFetch(API + '/plans/' + planId, {
        method: 'DELETE',
        headers: {'Content-Type': 'application/json'},
        body: JSON.stringify({ date: learningState.selectedDate })
    }).then(function(r) { return r.json(); }).then(function(data) {
        if (data.status === 'ok') {
            loadDayPlans(learningState.selectedDate);
            loadHeatmap();
        }
    });
}

async function generateAIPlans() {
    if (!learningState.selectedDate) { alert('请先选择日期'); return; }
    var el = document.getElementById('learning-plans-list');

    // 渲染进度 UI（步骤指示器 + 动态状态）
    el.innerHTML =
        '<div class="loading-spinner" style="text-align:left;padding:20px">' +
        '<div style="display:flex;align-items:center;gap:10px;margin-bottom:16px">' +
        '<div class="spinner" style="width:22px;height:22px;border-width:2px;flex-shrink:0"></div>' +
        '<strong style="font-size:15px;color:#333" id="ai-plan-status">🤖 正在准备...</strong>' +
        '</div>' +
        '<div id="ai-plan-steps" style="padding-left:4px">' +
        '<div class="ai-step" id="ai-step-1" style="padding:6px 0;font-size:13px;color:#aaa;padding-left:10px;margin-bottom:4px">① 分析知识薄弱点与近期学习情况</div>' +
        '<div class="ai-step" id="ai-step-2" style="padding:6px 0;font-size:13px;color:#aaa;padding-left:10px;margin-bottom:4px">② 生成具体可执行的学习任务</div>' +
        '<div class="ai-step" id="ai-step-3" style="padding:6px 0;font-size:13px;color:#aaa;padding-left:10px;margin-bottom:4px">③ 搜索视频/博客/GitHub 学习资源</div>' +
        '<div class="ai-step" id="ai-step-4" style="padding:6px 0;font-size:13px;color:#aaa;padding-left:10px">④ 保存并返回</div>' +
        '</div>' +
        '<div id="ai-plan-detail" style="font-size:12px;color:#bbb;margin-top:10px;padding-left:14px;min-height:18px"></div>' +
        '</div>';

    var statusEl = document.getElementById('ai-plan-status');
    var detailEl = document.getElementById('ai-plan-detail');

    function updateStep(stepNum, status, detail) {
        // status: 'active' | 'done' | 'error'
        var stepEl = document.getElementById('ai-step-' + stepNum);
        if (!stepEl) return;
        if (status === 'active') {
            stepEl.style.color = 'var(--accent)';
            stepEl.style.borderLeftColor = 'var(--accent)';
            stepEl.style.fontWeight = '600';
        } else if (status === 'done') {
            stepEl.style.color = '#16a34a';
            stepEl.style.borderLeftColor = '#16a34a';
            stepEl.innerHTML = stepEl.innerHTML.replace(/^./, '✅');
        }
        if (detail && detailEl) detailEl.textContent = detail;
    }

    try {
        var resp = await authFetch(API + '/plans/generate', {
            method: 'POST',
            headers: {'Content-Type': 'application/json'},
            body: JSON.stringify({ date: learningState.selectedDate })
        });

        var reader = resp.body.getReader();
        var decoder = new TextDecoder();
        var buffer = '';

        while (true) {
            var result = await reader.read();
            if (result.done) break;
            buffer += decoder.decode(result.value, { stream: true });

            // 解析 SSE data 行
            var lines = buffer.split('\n');
            buffer = lines.pop(); // 保留未完成的行

            for (var i = 0; i < lines.length; i++) {
                var line = lines[i].trim();
                if (line.indexOf('data:') !== 0) continue;
                var jsonStr = line.substring(5).trim();
                if (!jsonStr) continue;

                try {
                    var event = JSON.parse(jsonStr);
                } catch(e) { continue; }

                if (event.type === 'progress') {
                    var step = event.step || 1;
                    if (statusEl) statusEl.textContent = event.message || '';
                    // 将当前步骤标记为 active，之前的标记为 done
                    for (var s = 1; s <= 4; s++) {
                        if (s < step) updateStep(s, 'done');
                        else if (s === step) updateStep(s, 'active', event.detail || '');
                    }
                } else if (event.type === 'done') {
                    for (var s2 = 1; s2 <= 4; s2++) updateStep(s2, 'done');
                    if (statusEl) statusEl.textContent = '✅ 推荐完成！';
                    // 短暂展示后加载计划
                    setTimeout(function() {
                        loadDayPlans(learningState.selectedDate);
                        loadHeatmap();
                    }, 500);
                } else if (event.type === 'error') {
                    if (statusEl) statusEl.textContent = '❌ ' + (event.message || '生成失败');
                    updateStep(event.step || 1, 'error');
                }
            }
        }
    } catch(e) {
        if (statusEl) statusEl.textContent = '❌ 网络错误: ' + e.message;
    }
}

/* ===== 学习总结 CRUD ===== */
async function loadDaySummary(dateStr) {
    var el = document.getElementById('learning-summary-content');
    if (!el) return;
    learningState.summaryEditing = false;
    try {
        var resp = await authFetch(API + '/summaries?date=' + dateStr);
        var data = await resp.json();
        if (data.status === 'ok' && data.summary) {
            learningState.currentSummary = data.summary;
            renderSummary();
        } else {
            learningState.currentSummary = null;
            el.innerHTML = '<div class="empty-state"><div class="empty-icon">📝</div><p>当日暂无学习总结，点击「编写」创建</p></div>';
        }
    } catch(e) {
        el.innerHTML = '<div class="empty-state"><p>加载失败</p></div>';
    }
}

function renderSummary() {
    var el = document.getElementById('learning-summary-content');
    if (!el || !learningState.currentSummary) return;
    var s = learningState.currentSummary;
    var sourceLabel = s.source === 'upload' ? '上传' : '在线编写';
    var cnblogsSynced = s.cnblogs_post_id ? '<span style="color:#16a34a;font-size:12px;margin-left:6px" title="已同步到博客园">博客园已同步</span>' : '';
    var html = '<div class="summary-meta">' + escapeHtml(s.title || '学习总结') + ' · ' + sourceLabel + ' · 更新于 ' + escapeHtml((s.updated_at || '').substring(0, 16)) + cnblogsSynced + '</div>';
    html += '<div class="md-render" style="max-height:400px;overflow-y:auto">' + renderMarkdown(s.content || '') + '</div>';
    html += '<div style="margin-top:10px;display:flex;gap:6px;flex-wrap:wrap">';
    html += '<button class="btn btn-sm btn-secondary" style="color:#0ea5e9;border-color:#0ea5e9" onclick="syncToCnblogs()">同步到博客园</button>';
    html += '<button class="btn btn-sm btn-secondary" onclick="deleteSummaryConfirm()">删除</button>';
    html += '</div>';
    html += '<div id="cnblogs-banner-slot"></div>';
    el.innerHTML = html;
}

function showSummaryEditor() {
    if (!learningState.selectedDate) { alert('请先选择日期'); return; }
    learningState.summaryEditing = true;
    var el = document.getElementById('learning-summary-content');
    var existingContent = learningState.currentSummary ? learningState.currentSummary.content || '' : '';
    var existingTitle = learningState.currentSummary ? learningState.currentSummary.title || '' : '';
    var html = '<div class="form-group"><label>标题</label><input type="text" id="summary-title-input" value="' + escapeHtml(existingTitle) + '" placeholder="总结标题" class="search-input"></div>';
    html += '<div class="summary-editor-layout">';
    html += '<div style="flex:1"><label style="font-size:13px;color:#888;display:block;margin-bottom:4px">编辑（Markdown）</label>';
    html += '<textarea id="summary-content-input" class="quiz-answer" style="min-height:300px;font-family:monospace;font-size:13px" placeholder="在此编写学习总结（支持 Markdown 格式）…">' + escapeHtml(existingContent) + '</textarea></div>';
    html += '<div style="flex:1"><label style="font-size:13px;color:#888;display:block;margin-bottom:4px">预览</label>';
    html += '<div id="summary-preview" class="md-render" style="min-height:300px;padding:12px;border:1px solid #eee;border-radius:8px;background:#fafbfc;overflow-y:auto"></div></div>';
    html += '</div>';
    html += '<div style="margin-top:10px;display:flex;gap:8px">';
    html += '<button class="btn btn-primary" onclick="saveSummary()">保存</button>';
    html += '<button class="btn btn-secondary" onclick="cancelSummaryEdit()">取消</button>';
    html += '</div>';
    el.innerHTML = html;
    // Live preview
    var input = document.getElementById('summary-content-input');
    var preview = document.getElementById('summary-preview');
    function updatePreview() {
        if (preview) preview.innerHTML = renderMarkdown(input.value || '');
    }
    if (input) input.addEventListener('input', updatePreview);
    updatePreview();
}

function saveSummary() {
    var title = (document.getElementById('summary-title-input') || {}).value || '';
    var content = (document.getElementById('summary-content-input') || {}).value || '';
    if (!content.trim()) { alert('内容不能为空'); return; }

    var url, method, body;
    if (learningState.currentSummary) {
        url = API + '/summaries/' + learningState.selectedDate;
        method = 'PUT';
        body = JSON.stringify({ title: title, content: content });
    } else {
        url = API + '/summaries';
        method = 'POST';
        body = JSON.stringify({ date: learningState.selectedDate, title: title, content: content });
    }
    authFetch(url, { method: method, headers: {'Content-Type': 'application/json'}, body: body })
        .then(function(r) { return r.json(); })
        .then(function(data) {
            if (data.status === 'ok') {
                loadDaySummary(learningState.selectedDate);
                loadHeatmap();
            } else {
                alert('保存失败: ' + (data.message || ''));
            }
        });
}

function cancelSummaryEdit() {
    learningState.summaryEditing = false;
    if (learningState.currentSummary) {
        renderSummary();
    } else {
        var el = document.getElementById('learning-summary-content');
        if (el) el.innerHTML = '<div class="empty-state"><div class="empty-icon">📝</div><p>当日暂无学习总结</p></div>';
    }
}

function deleteSummaryConfirm() {
    if (!confirm('确定删除这份学习总结吗？')) return;
    authFetch(API + '/summaries/' + learningState.selectedDate, { method: 'DELETE' })
        .then(function(r) { return r.json(); })
        .then(function(data) {
            if (data.status === 'ok') {
                learningState.currentSummary = null;
                loadDaySummary(learningState.selectedDate);
                loadHeatmap();
            }
        });
}

/* ===== 博客园同步 ===== */
var cnblogsState = {
    configured: false,
    syncing: false,
};

function showCnblogsConfigModal() {
    var modal = document.getElementById('cnblogs-config-modal');
    if (!modal) return;
    modal.style.display = 'flex';
    // 加载已有配置
    authFetch(API + '/cnblogs/config')
        .then(function(r) { return r.json(); })
        .then(function(data) {
            if (data.status === 'ok' && data.cnblogs) {
                var el1 = document.getElementById('cnblogs-username-input');
                var el2 = document.getElementById('cnblogs-token-input');
                if (el1) el1.value = data.cnblogs.username || '';
                if (el2) {
                    el2.value = '';
                    el2.placeholder = data.cnblogs.has_token ? '已配置（留空保持不变）' : '请输入 API Token';
                }
            }
        });
}

function closeCnblogsConfigModal() {
    var modal = document.getElementById('cnblogs-config-modal');
    if (modal) modal.style.display = 'none';
}

function saveCnblogsConfigAndSync() {
    var username = (document.getElementById('cnblogs-username-input') || {}).value || '';
    var token = (document.getElementById('cnblogs-token-input') || {}).value || '';
    var statusEl = document.getElementById('cnblogs-config-status');

    if (!username.trim()) {
        if (statusEl) { statusEl.textContent = '请填写博客园用户名'; statusEl.style.color = '#dc2626'; }
        return;
    }

    var body = { username: username.trim() };
    if (token.trim()) body.api_token = token.trim();

    if (statusEl) { statusEl.textContent = '保存配置中…'; statusEl.style.color = '#888'; }

    authFetch(API + '/cnblogs/config', {
        method: 'PUT',
        headers: {'Content-Type': 'application/json'},
        body: JSON.stringify(body)
    }).then(function(r) { return r.json(); }).then(function(data) {
        if (data.status === 'ok') {
            cnblogsState.configured = true;
            closeCnblogsConfigModal();
            // 保存成功后弹出同步选项
            showCnblogsSyncOptions();
        } else {
            if (statusEl) { statusEl.textContent = '保存失败: ' + (data.message || ''); statusEl.style.color = '#dc2626'; }
        }
    }).catch(function(e) {
        if (statusEl) { statusEl.textContent = '网络错误: ' + e.message; statusEl.style.color = '#dc2626'; }
    });
}

function testCnblogsConnection() {
    var statusEl = document.getElementById('cnblogs-config-status');
    if (statusEl) { statusEl.textContent = '⏳ 测试连接中…'; statusEl.style.color = '#888'; }
    authFetch(API + '/cnblogs/test', { method: 'POST' })
        .then(function(r) { return r.json(); })
        .then(function(data) {
            if (data.success) {
                if (statusEl) { statusEl.textContent = '✅ ' + data.message; statusEl.style.color = '#16a34a'; }
                // 保存 blog_url
                if (data.blog_url) {
                    authFetch(API + '/cnblogs/config', {
                        method: 'PUT',
                        headers: {'Content-Type': 'application/json'},
                        body: JSON.stringify({ blog_url: data.blog_url })
                    });
                }
            } else {
                if (statusEl) { statusEl.textContent = '❌ ' + data.message; statusEl.style.color = '#dc2626'; }
            }
        }).catch(function(e) {
            if (statusEl) { statusEl.textContent = '连接失败: ' + e.message; statusEl.style.color = '#dc2626'; }
        });
}

function syncToCnblogs() {
    if (!learningState.currentSummary) {
        alert('请先创建学习总结');
        return;
    }
    if (cnblogsState.syncing) return;

    // 先检查是否已配置
    authFetch(API + '/cnblogs/config')
        .then(function(r) { return r.json(); })
        .then(function(data) {
            if (data.status === 'ok' && data.cnblogs && data.cnblogs.has_token) {
                cnblogsState.configured = true;
                // 已配置 → 弹出同步选项（权限选择）
                showCnblogsSyncOptions();
            } else {
                // 未配置，弹出配置弹窗
                showCnblogsConfigModal();
            }
        });
}

function showCnblogsSyncOptions() {
    var modal = document.getElementById('cnblogs-sync-options-modal');
    if (!modal) return;
    var s = learningState.currentSummary;
    var isUpdate = !!s.cnblogs_post_id;
    var titleEl = document.getElementById('cnblogs-sync-options-title');
    if (titleEl) titleEl.textContent = isUpdate ? '更新博客园博文' : '发布到博客园';
    // 恢复默认选择：公开
    var selectEl = document.getElementById('cnblogs-access-select');
    if (selectEl) selectEl.value = '0';
    modal.style.display = 'flex';
}

function closeCnblogsSyncOptions() {
    var modal = document.getElementById('cnblogs-sync-options-modal');
    if (modal) modal.style.display = 'none';
}

function confirmCnblogsSync() {
    var selectEl = document.getElementById('cnblogs-access-select');
    var access = selectEl ? parseInt(selectEl.value, 10) : 0;
    closeCnblogsSyncOptions();
    doCnblogsSync(access);
}

function _showCnblogsBanner(icon, text, url, bgColor, borderColor, textColor, autoClose) {
    // 移除旧 banner
    var old = document.getElementById('cnblogs-sync-banner');
    if (old) old.remove();

    // 找到总结卡片，插入到 card-header 下方
    var slot = document.getElementById('cnblogs-banner-slot');
    if (!slot) return;

    var banner = document.createElement('div');
    banner.id = 'cnblogs-sync-banner';
    banner.style.cssText = 'padding:8px 14px;border-radius:6px;font-size:13px;line-height:1.5;transition:all .3s ease;border:1px solid ' + borderColor + ';background:' + bgColor + ';color:' + textColor + ';display:flex;align-items:center;gap:8px';

    banner.innerHTML = '<span style="font-size:15px;flex-shrink:0">' + icon + '</span>'
        + '<span style="flex:1">' + text + '</span>';
    if (url && url !== '' && url !== '#') {
        banner.innerHTML += '<a href="' + escapeHtml(url) + '" target="_blank" style="flex-shrink:0;padding:2px 10px;border-radius:5px;font-size:12px;font-weight:500;text-decoration:none;color:#fff;background:#2563eb">查看博文</a>';
    }
    banner.innerHTML += '<button onclick="this.parentElement.remove()" style="flex-shrink:0;background:none;border:none;font-size:14px;cursor:pointer;color:' + textColor + ';opacity:0.4;padding:0;line-height:1">✕</button>';
    slot.appendChild(banner);

    // 自动关闭
    if (autoClose !== false) {
        setTimeout(function() {
            var b = document.getElementById('cnblogs-sync-banner');
            if (b) {
                b.style.opacity = '0';
                b.style.maxHeight = '0';
                b.style.padding = '0 14px';
                b.style.overflow = 'hidden';
                setTimeout(function() { if (b.parentNode) b.remove(); }, 300);
            }
        }, 30000);
    }
}

function doCnblogsSync(access) {
    if (!learningState.selectedDate || !learningState.currentSummary) return;
    cnblogsState.syncing = true;
    var s = learningState.currentSummary;
    var isUpdate = !!s.cnblogs_post_id;
    var actionText = isUpdate ? '更新博客园博文…' : '发布到博客园…';

    // 显示进度 banner
    _showCnblogsBanner(
        '', actionText, '',
        '#fffbeb', '#fcd34d', '#92400e', false
    );

    authFetch(API + '/cnblogs/push', {
        method: 'POST',
        headers: {'Content-Type': 'application/json'},
        body: JSON.stringify({ date: learningState.selectedDate, access: access || 0 })
    }).then(function(r) { return r.json(); }).then(function(data) {
        cnblogsState.syncing = false;
        if (data.success || data.status === 'ok') {
            // 先重新加载总结以更新 cnblogs_post_id 和 slot
            loadDaySummary(learningState.selectedDate).then(function() {
                // 总结渲染完成后再插入成功 banner
                _showCnblogsBanner(
                    '', '<strong>' + (data.message || '同步成功') + '</strong>',
                    data.url || '',
                    '#f0fdf4', '#86efac', '#166534'
                );
            });
        } else {
            _showCnblogsBanner(
                '', data.message || '同步失败', '',
                '#fef2f2', '#fca5a5', '#991b1b'
            );
        }
    }).catch(function(e) {
        cnblogsState.syncing = false;
        _showCnblogsBanner(
            '', '网络错误: ' + e.message, '',
            '#fef2f2', '#fca5a5', '#991b1b'
        );
    });
}

function triggerSummaryUpload() {
    if (!learningState.selectedDate) { alert('请先选择日期'); return; }
    document.getElementById('summary-upload-input').click();
}

function handleSummaryUpload(input) {
    var file = input.files[0];
    if (!file) return;
    var formData = new FormData();
    formData.append('file', file);
    formData.append('date', learningState.selectedDate);
    var el = document.getElementById('learning-summary-content');
    el.innerHTML = '<div class="loading-spinner"><div class="spinner"></div><p>上传中…</p></div>';
    authFetch(API + '/summaries/upload', { method: 'POST', body: formData })
        .then(function(r) { return r.json(); })
        .then(function(data) {
            if (data.status === 'ok') {
                loadDaySummary(learningState.selectedDate);
                loadHeatmap();
            } else {
                alert('上传失败: ' + (data.message || ''));
            }
            input.value = '';
        });
}

function downloadSummary() {
    if (!learningState.selectedDate) return;
    authFetch(API + '/summaries/' + learningState.selectedDate + '/download')
        .then(function(r) { return r.json(); })
        .then(function(data) {
            if (data.status === 'ok' && data.markdown) {
                var blob = new Blob([data.markdown], { type: 'text/markdown;charset=utf-8' });
                var url = URL.createObjectURL(blob);
                var a = document.createElement('a');
                a.href = url; a.download = data.filename || 'summary.md';
                document.body.appendChild(a); a.click(); document.body.removeChild(a);
                URL.revokeObjectURL(url);
            } else {
                alert('暂无可下载的总结');
            }
        });
}
