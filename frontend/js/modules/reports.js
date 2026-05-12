/* ===== 历史报告 ===== */
var reportState = {
    reports: [],
    reportsByWeek: {},
    selectedYear: new Date().getFullYear(),
    selectedWeek: null,
    currentReportContent: '',
};

async function loadReports() {
    var container = document.getElementById('report-calendar-container');
    if (!container) return;
    container.innerHTML = '<div class="loading-spinner"><div class="spinner"></div><p>加载中…</p></div>';

    try {
        var resp = await authFetch(API + "/reports");
        var data = await resp.json();

        if (data.status === 'ok') {
            reportState.reports = data.reports || [];
            // Parse reports by year+week
            reportState.reportsByWeek = {};
            reportState.reports.forEach(function(r, idx) {
                var info = parseReportFilename(r.filename);
                if (info) {
                    var key = info.year + '_W' + info.week;
                    reportState.reportsByWeek[key] = { report: r, index: idx, info: info };
                }
            });
            var e = document.getElementById('stat-reports');
            if (e) e.textContent = reportState.reports.length;

            renderReportCalendar();
            updateReportStats();
        } else {
            container.innerHTML = '<div class="empty-state"><div class="empty-icon">📂</div><p>暂无历史报告</p></div>';
        }
    } catch(e) {
        container.innerHTML = '<div class="empty-state"><p>加载失败: ' + escapeHtml(e.message) + '</p></div>';
    }
}

function parseReportFilename(filename) {
    // Parse filenames like "week_2026_W17.md"
    var match = (filename || '').match(/week_(\d{4})_W(\d{1,2})/);
    if (match) {
        return { year: parseInt(match[1]), week: parseInt(match[2]) };
    }
    return null;
}

function changeReportYear(delta) {
    reportState.selectedYear += delta;
    var label = document.getElementById('report-year-label');
    if (label) label.textContent = reportState.selectedYear;
    renderReportCalendar();
    updateReportStats();
}

function updateReportStats() {
    var totalReports = reportState.reports.length;
    var totalPapers = 0;
    var totalGaps = 0;
    var yearReports = 0;

    reportState.reports.forEach(function(r) {
        var info = parseReportFilename(r.filename);
        if (info && info.year === reportState.selectedYear) yearReports++;
        // Extract paper count from preview
        var paperMatch = (r.content || '').match(/共\s*(\d+)\s*篇/);
        if (paperMatch) totalPapers += parseInt(paperMatch[1]);
        // Count gap lines
        var gapLines = (r.content || '').match(/\*\*[^*]+\*\*\s*\([高中低]优先级\)/g);
        if (gapLines) totalGaps += gapLines.length;
    });

    var e;
    e = document.getElementById('report-stat-total'); if (e) e.textContent = totalReports;
    e = document.getElementById('report-stat-papers'); if (e) e.textContent = totalPapers;
    e = document.getElementById('report-stat-gaps'); if (e) e.textContent = totalGaps;
    e = document.getElementById('report-stat-year'); if (e) e.textContent = yearReports;
}

function getWeekDateRange(year, weekNum) {
    // Get date range for a Python-%W-style week number
    // Python %W: week 1 starts on the first Monday; days before that = week 0
    var jan1 = new Date(year, 0, 1);
    var jan1Day = jan1.getDay(); // 0=Sun ... 6=Sat
    var firstMondayDay;
    if (jan1Day === 1) { firstMondayDay = 1; }
    else { firstMondayDay = 1 + ((8 - jan1Day) % 7); }
    // week 1 starts at firstMondayDay, week N starts at firstMondayDay + (N-1)*7
    // week 0 covers Jan 1 to firstMondayDay-1
    var weekStartDay;
    if (weekNum === 0) {
        weekStartDay = 1;
    } else {
        weekStartDay = firstMondayDay + (weekNum - 1) * 7;
    }
    var weekStart = new Date(year, 0, weekStartDay);
    var weekEnd = new Date(weekStart);
    weekEnd.setDate(weekEnd.getDate() + 6);
    return { start: weekStart, end: weekEnd };
}

function renderReportCalendar() {
    var container = document.getElementById('report-calendar-container');
    if (!container) return;
    var year = reportState.selectedYear;

    // Determine which weeks have reports for this year
    var weeksWithReports = {};
    var yearReports = [];
    reportState.reports.forEach(function(r, idx) {
        var info = parseReportFilename(r.filename);
        if (info && info.year === year) {
            var wk = String(info.week); // force string key for consistency
            weeksWithReports[wk] = { report: r, index: idx, info: info };
            yearReports.push(r);
        }
    });

    // Build month-by-month grid
    var months = ['一月', '二月', '三月', '四月', '五月', '六月', '七月', '八月', '九月', '十月', '十一月', '十二月'];

    // Find the current week using Python-%W style
    var now = new Date();
    var currentYear = now.getFullYear();
    var currentWeek = getPythonWeekNumber(now);

    var html = '';

    // Summary line
    html += '<div class="report-calendar-summary">';
    html += '<span>📊 ' + year + ' 年共有 <strong>' + Object.keys(weeksWithReports).length + '</strong> 份周报</span>';
    html += '<div class="report-calendar-legend">';
    html += '<span class="report-legend-item"><span class="report-legend-block" style="background:var(--accent)"></span> 有报告</span>';
    html += '<span class="report-legend-item"><span class="report-legend-block" style="background:#f0f0f0"></span> 无报告</span>';
    html += '<span class="report-legend-item"><span class="report-legend-block" style="background:#f59e0b;border:2px solid #d97706"></span> 当前周</span>';
    html += '</div>';
    html += '</div>';

    // Monthly grid layout (4 columns x 3 rows = 12 months)
    html += '<div class="report-month-grid">';

    for (var m = 0; m < 12; m++) {
        html += '<div class="report-month-card">';
        html += '<div class="report-month-header">' + months[m] + '</div>';
        html += '<div class="report-week-grid">';

        // Get weeks that belong to this month (Python-%W style)
        var monthWeeks = getWeeksInMonthPython(year, m);

        monthWeeks.forEach(function(weekInfo) {
            var wk = String(weekInfo.week);
            var hasReport = weeksWithReports[wk] != null;
            var isCurrentWeek = (year === currentYear && weekInfo.week === currentWeek);
            var isSelected = (reportState.selectedWeek === year + '_W' + weekInfo.week);

            var cellClass = 'report-week-cell';
            if (hasReport) cellClass += ' has-report';
            if (isCurrentWeek) cellClass += ' current-week';
            if (isSelected) cellClass += ' selected';

            var dateRange = getWeekDateRange(year, weekInfo.week);
            var startDay = dateRange.start.getDate();
            var endDay = dateRange.end.getDate();
            var dateLabel = (m + 1) + '/' + startDay;

            var clickHandler = hasReport
                ? ' onclick="selectReportWeek(' + weekInfo.week + ')" style="cursor:pointer"'
                : '';

            html += '<div class="' + cellClass + '"' + clickHandler + ' title="第' + weekInfo.week + '周 (' + dateLabel + ')' + (hasReport ? ' - 点击查看报告' : ' - 无报告') + '">';
            html += '<div class="report-week-num">W' + weekInfo.week + '</div>';
            html += '<div class="report-week-date">' + dateLabel + '</div>';
            if (hasReport) {
                var reportObj = weeksWithReports[wk];
                if (reportObj && reportObj.report) {
                    var rpt = reportObj.report;
                    var paperMatch = (rpt.content || '').match(/共\s*(\d+)\s*篇/);
                    var paperCount = paperMatch ? paperMatch[1] : '?';
                    html += '<div class="report-week-badge">📄' + paperCount + '</div>';
                }
            }
            html += '</div>';
        });

        html += '</div>'; // report-week-grid
        html += '</div>'; // report-month-card
    }

    html += '</div>'; // report-month-grid

    // Timeline view below the grid
    if (yearReports.length > 0) {
        html += '<div class="report-timeline">';
        html += '<div class="report-timeline-title">📋 ' + year + '年报告时间线</div>';
        html += '<div class="report-timeline-items">';

        // Sort by week number descending
        var sortedWeeks = Object.keys(weeksWithReports).map(Number).sort(function(a, b) { return b - a; });
        sortedWeeks.forEach(function(weekNum) {
            var rptInfo = weeksWithReports[String(weekNum)];
            if (!rptInfo || !rptInfo.report) return;
            var rpt = rptInfo.report;
            var dateRange = getWeekDateRange(year, weekNum);
            var startStr = formatDateShort(dateRange.start);
            var endStr = formatDateShort(dateRange.end);
            var paperMatch = (rpt.content || '').match(/共\s*(\d+)\s*篇/);
            var paperCount = paperMatch ? paperMatch[1] : '?';

            var isSelectedTimeline = (reportState.selectedWeek === year + '_W' + weekNum);
            var tlClass = 'report-timeline-item' + (isSelectedTimeline ? ' active' : '');

            html += '<div class="' + tlClass + '" onclick="selectReportWeek(' + weekNum + ')" style="cursor:pointer">';
            html += '<div class="report-timeline-marker"></div>';
            html += '<div class="report-timeline-content">';
            html += '<div class="report-timeline-header">';
            html += '<span class="report-timeline-week">第 ' + weekNum + ' 周</span>';
            html += '<span class="report-timeline-date">' + startStr + ' ~ ' + endStr + '</span>';
            html += '</div>';
            html += '<div class="report-timeline-meta">📄 ' + paperCount + ' 篇文献 · ' + escapeHtml(rpt.filename || '') + '</div>';
            // Brief preview
            var previewText = (rpt.preview || '').substring(0, 120).replace(/[#*_\[\]]/g, '').trim();
            html += '<div class="report-timeline-preview">' + escapeHtml(previewText) + '</div>';
            html += '</div>';
            html += '</div>';
        });

        html += '</div>'; // report-timeline-items
        html += '</div>'; // report-timeline
    } else {
        html += '<div class="empty-state" style="padding:20px"><div class="empty-icon">📂</div><p>' + year + ' 年暂无报告</p></div>';
    }

    container.innerHTML = html;
}

/* Python-%W compatible week number calculation */
function getPythonWeekNumber(date) {
    var jan1 = new Date(date.getFullYear(), 0, 1);
    var jan1Day = jan1.getDay(); // 0=Sun, 1=Mon, ..., 6=Sat
    var firstMondayDay;
    if (jan1Day === 1) { firstMondayDay = 1; }
    else { firstMondayDay = 1 + ((8 - jan1Day) % 7); }
    var dayOfYear = Math.floor((date - jan1) / 86400000) + 1;
    if (dayOfYear < firstMondayDay) return 0;
    return Math.floor((dayOfYear - firstMondayDay) / 7) + 1;
}

function getWeeksInMonthPython(year, month) {
    var weeks = [];
    var seen = {};
    var daysInMonth = new Date(year, month + 1, 0).getDate();
    for (var d = 1; d <= daysInMonth; d++) {
        var date = new Date(year, month, d);
        var wk = getPythonWeekNumber(date);
        var key = String(wk);
        if (!seen[key]) {
            seen[key] = true;
            weeks.push({ week: wk, month: month });
        }
    }
    weeks.sort(function(a, b) { return a.week - b.week; });
    return weeks;
}

// Keep getISOWeek for the learning page heatmap
function getISOWeek(date) {
    var d = new Date(Date.UTC(date.getFullYear(), date.getMonth(), date.getDate()));
    d.setUTCDate(d.getUTCDate() + 4 - (d.getUTCDay() || 7));
    var yearStart = new Date(Date.UTC(d.getUTCFullYear(), 0, 1));
    return Math.ceil((((d - yearStart) / 86400000) + 1) / 7);
}

function formatDateShort(d) {
    return (d.getMonth() + 1) + '/' + d.getDate();
}

function selectReportWeek(weekNum) {
    var key = reportState.selectedYear + '_W' + weekNum;
    reportState.selectedWeek = key;

    var reportInfo = reportState.reportsByWeek[key];
    if (!reportInfo) return;

    var report = reportInfo.report;
    reportState.currentReportContent = report.content || '';

    // Show detail card
    var detailCard = document.getElementById('report-detail-card');
    var detailTitle = document.getElementById('report-detail-title');
    var detailBody = document.getElementById('report-detail-body');

    if (detailCard && detailTitle && detailBody) {
        var dateRange = getWeekDateRange(reportState.selectedYear, weekNum);
        var startStr = formatDateChinese(dateRange.start);
        var endStr = formatDateChinese(dateRange.end);
        detailTitle.textContent = '📄 第 ' + weekNum + ' 周报告 (' + startStr + ' ~ ' + endStr + ')';
        detailBody.innerHTML = '<div class="md-render">' + renderMarkdown(report.content || '') + '</div>';
        detailCard.style.display = 'block';
        detailCard.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
    }

    // Re-render calendar to show selection
    renderReportCalendar();
}

function formatDateChinese(d) {
    return d.getFullYear() + '/' + (d.getMonth() + 1) + '/' + d.getDate();
}

function closeReportDetail() {
    reportState.selectedWeek = null;
    var detailCard = document.getElementById('report-detail-card');
    if (detailCard) detailCard.style.display = 'none';
    renderReportCalendar();
}

function downloadCurrentReport() {
    if (!reportState.currentReportContent) return;
    // Find the filename
    var weekNum = parseInt((reportState.selectedWeek || '').split('W')[1]);
    var filename = 'week_' + reportState.selectedYear + '_W' + (weekNum < 10 ? '0' : '') + weekNum + '.md';
    var blob = new Blob([reportState.currentReportContent], { type: 'text/markdown;charset=utf-8' });
    var url = URL.createObjectURL(blob);
    var a = document.createElement('a');
    a.href = url; a.download = filename;
    document.body.appendChild(a); a.click(); document.body.removeChild(a);
    URL.revokeObjectURL(url);
}

// Legacy support
function openReport(idx) {
    var reports = reportState.reports || [];
    if (!reports[idx]) return;
    reportState.currentReportContent = reports[idx].content || '';
    var modal = document.getElementById('report-modal');
    var t = document.getElementById('modal-title');
    var b = document.getElementById('modal-body');
    if (!modal || !t || !b) return;
    t.textContent = '📄 ' + (reports[idx].filename || '报告');
    b.innerHTML = '<div class="md-render">' + renderMarkdown(reports[idx].content || '') + '</div>';
    modal.style.display = 'flex';
}

function closeModal() {
    var m = document.getElementById('report-modal');
    if (m) m.style.display = 'none';
}
