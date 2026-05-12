/* ============================================================
   核心功能：运行每周分析
   ============================================================ */
async function runWeekly() {
    var btn = document.getElementById('btn-run');
    var status = document.getElementById('run-status');
    var progressContainer = document.getElementById('run-progress');
    var progressFill = document.getElementById('progress-fill');
    var resultsArea = document.getElementById('results-area');

    if (!btn || !status || !progressContainer || !progressFill) return;

    btn.disabled = true;
    status.style.display = 'block';
    status.className = 'status-box';
    status.textContent = '⏳ 正在启动分析流程…（首次运行约 1-2 分钟）';
    progressContainer.style.display = 'block';
    progressFill.style.width = '0%';

    for (var i = 1; i <= 5; i++) {
        var stepEl = document.getElementById('step-' + i);
        if (stepEl) stepEl.className = 'step';
    }

    var steps = [
        {id:0, text:'聚合学习数据'},
        {id:1, text:'获取文献'},
        {id:2, text:'解读文献'},
        {id:3, text:'知识分析'},
        {id:4, text:'学习建议'},
        {id:5, text:'生成报告'},
    ];

    var currentStep = 0;
    var timer = setInterval(function() {
        if (currentStep < steps.length) {
            var s = steps[currentStep];
            var el = document.getElementById('step-' + s.id);
            if (el && !el.classList.contains('done')) {
                el.classList.add('active');
                status.textContent = '⏳ 步骤 ' + (s.id+1) + '/6: ' + s.text + '…';
            }
        }
    }, 600);

    try {
        var resp = await authFetch(API + "/weekly/run", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({})
        });
        var data = await resp.json();
        clearInterval(timer);

        if (data.status !== "ok") {
            status.className = 'status-box error';
            status.textContent = '❌ 分析失败: ' + (data.message || '未知错误');
            progressContainer.style.display = 'none';
            btn.disabled = false;
            return;
        }

        var r = data.report;

        // 完成所有步骤
        steps.forEach(function(s) {
            var el = document.getElementById('step-' + s.id);
            if (el) el.className = 'step done';
        });
        progressFill.style.width = '100%';
        status.className = 'status-box';
        status.textContent = '✅ 分析完成！共获取 ' + (r.papers_count || 0) + ' 篇文献，报告已保存。';

        // 更新统计
        var e;
        e = document.getElementById('stat-papers'); if (e) e.textContent = r.papers_count || 0;
        e = document.getElementById('stat-reports'); if (e) e.textContent = (e.textContent|0) + 1;
        if (r.advice && r.advice.reading_pace) {
            e = document.getElementById('stat-pace'); if (e) e.textContent = r.advice.reading_pace.papers_per_week || '-';
        }

        // ========== 渲染每个 Agent 的结果 ==========
        if (resultsArea) resultsArea.style.display = 'block';
        renderAgent1Result(r);
        renderAgent2Result(r);
        renderAgent3Result(r);
        renderAgent4Result(r);
        renderAgent5Result(r);
        renderLearningResult(r);
        renderTrendsResult(r);

        setTimeout(function(){ progressContainer.style.display = 'none'; }, 2000);

    } catch (err) {
        clearInterval(timer);
        status.className = 'status-box error';
        status.textContent = '❌ 网络错误: ' + err.message + '\n请确认后端已启动 (python run.py)';
        progressContainer.style.display = 'none';
    }

    btn.disabled = false;
}

/* ===== Agent 1 结果：文献获取（分组显示） ===== */
function renderAgent1Result(report) {
    var summary = document.getElementById('result-fetch-summary');
    var body = document.getElementById('result-fetch-body');
    var interpretations = report.interpretations || [];
    var allPapers = interpretations.map(function(x){ return x.paper || x; });

    var interestPapers = report.interest_papers || allPapers.filter(function(p){ return p.search_purpose !== 'weak_topic'; });
    var weakPapers = report.weak_papers || allPapers.filter(function(p){ return p.search_purpose === 'weak_topic'; });
    var hasWeak = weakPapers.length > 0;

    var summaryText = '共获取 ' + allPapers.length + ' 篇文献';
    if (hasWeak) {
        summaryText += '（兴趣 ' + interestPapers.length + ' 篇 + 薄弱点 ' + weakPapers.length + ' 篇）';
    }
    if (summary) summary.textContent = summaryText;

    if (!body || allPapers.length === 0) {
        if (body) body.innerHTML = '<div class="empty-state"><p>未获取到文献</p></div>';
        return;
    }

    var html = '<div style="max-height:500px;overflow-y:auto">';

    // --- 兴趣方向文献 ---
    html += '<h4 style="font-size:14px;color:var(--accent);margin-bottom:8px;border-bottom:1px solid var(--accent-bg);padding-bottom:6px">兴趣方向文献（' + interestPapers.length + ' 篇）</h4>';
    interestPapers.forEach(function(p, i) {
        html += '<div class="paper-card" style="margin-bottom:8px">' +
            '<h4>' + (i+1) + '. ' + escapeHtml(p.title || 'N/A') + '</h4>' +
            '<div class="meta">' +
            '<span class="tag tag-source">' + escapeHtml(p.source || '') + '</span>' +
            '<span class="tag tag-year">' + (p.year || 'N/A') + '</span>' +
            (p.citations ? '<span class="tag tag-citations">引用 ' + p.citations + '</span>' : '') +
            '<span class="tag" style="background:var(--accent-bg);color:var(--accent)">' + escapeHtml(p.search_keyword || '') + '</span>' +
            '</div>' +
            '<div class="summary">' + escapeHtml((p.abstract || '').substring(0, 200)) +
            (p.abstract && p.abstract.length > 200 ? '…' : '') + '</div>' +
            (p.url ? '<a href="' + escapeHtml(p.url) + '" target="_blank" class="btn btn-sm btn-secondary" style="margin-top:6px">🔗 查看原文</a>' : '') +
            '</div>';
    });

    // --- 薄弱点定向文献 ---
    if (hasWeak) {
        html += '<h4 style="font-size:14px;color:#a08080;margin:16px 0 8px;border-bottom:1px solid #e0c8c8;padding-bottom:6px">🎯 薄弱点定向文献（' + weakPapers.length + ' 篇）<span style="font-weight:400;font-size:12px;color:#999;margin-left:8px">根据测评薄弱点定向搜索</span></h4>';
        weakPapers.forEach(function(p, i) {
            html += '<div class="paper-card" style="margin-bottom:8px;background:#fdf8f8">' +
                '<h4>🎯 ' + (i+1) + '. ' + escapeHtml(p.title || 'N/A') + '</h4>' +
                '<div class="meta">' +
                '<span class="tag tag-source">' + escapeHtml(p.source || '') + '</span>' +
                '<span class="tag tag-year">' + (p.year || 'N/A') + '</span>' +
                (p.citations ? '<span class="tag tag-citations">引用 ' + p.citations + '</span>' : '') +
                '<span class="tag" style="background:#f5eded;color:#a08080">📌 薄弱点: ' + escapeHtml(p.search_keyword || '') + '</span>' +
                '</div>' +
                '<div class="summary">' + escapeHtml((p.abstract || '').substring(0, 200)) +
                (p.abstract && p.abstract.length > 200 ? '…' : '') + '</div>' +
                (p.url ? '<a href="' + escapeHtml(p.url) + '" target="_blank" class="btn btn-sm btn-secondary" style="margin-top:6px">🔗 查看原文</a>' : '') +
                '</div>';
        });
    }

    html += '</div>';
    body.innerHTML = html;
}

/* ===== Agent 2 结果：文献解读 ===== */
function renderAgent2Result(report) {
    var summary = document.getElementById('result-interpret-summary');
    var body = document.getElementById('result-interpret-body');
    var interps = report.interpretations || [];
    if (summary) summary.textContent = '完成 ' + interps.length + ' 篇深度解读';

    if (!body || interps.length === 0) {
        if (body) body.innerHTML = '<div class="empty-state"><p>无解读结果</p></div>';
        return;
    }

    var html = '<div style="max-height:400px;overflow-y:auto">';
    interps.forEach(function(interp, i) {
        var paper = interp.paper || {};
        var isWeak = paper.search_purpose === 'weak_topic';
        var cardBg = isWeak ? 'background:#fdf8f8;border-color:#e0c8c8' : 'background:#fafaff';
        var titlePrefix = isWeak ? '🎯 ' : '';
        var weakLabel = isWeak ? '<span style="display:inline-block;padding:2px 8px;border-radius:4px;font-size:11px;background:#f5eded;color:#a08080;margin-left:8px">薄弱点: ' + escapeHtml(paper.search_keyword || '') + '</span>' : '';
        html += '<div style="padding:12px;border:1px solid #eee;border-radius:8px;margin-bottom:10px;' + cardBg + '">' +
            '<h4 style="color:' + (isWeak ? '#a08080' : 'var(--accent)') + ';margin-bottom:6px">' + titlePrefix + (i+1) + '. ' + escapeHtml(paper.title || 'N/A') + weakLabel + '</h4>' +
            '<table style="width:100%;font-size:13px;border-collapse:collapse">' +
            '<tr><td style="width:100px;color:#888;padding:3px 8px">📄 摘要</td><td style="padding:3px 8px">' + escapeHtml(interp.summary || '-') + '</td></tr>' +
            '<tr><td style="color:#888;padding:3px 8px">🎯 为什么要读</td><td style="padding:3px 8px">' + escapeHtml(interp.why_read || '-') + '</td></tr>' +
            (interp.methods ? '<tr><td style="color:#888;padding:3px 8px">🔧 核心方法</td><td style="padding:3px 8px">' + escapeHtml(interp.methods) + '</td></tr>' : '') +
            (interp.architecture ? '<tr><td style="color:#888;padding:3px 8px">🏗️ 系统架构</td><td style="padding:3px 8px">' + escapeHtml(interp.architecture) + '</td></tr>' : '') +
            '<tr><td style="color:#888;padding:3px 8px">📊 难度</td><td style="padding:3px 8px"><strong>' + escapeHtml(interp.difficulty || 'N/A') + '</strong> ｜ 预计 ' + (interp.reading_time_minutes || '?') + ' 分钟</td></tr>' +
            (interp.key_findings && interp.key_findings.length > 0 ?
                '<tr><td style="color:#888;padding:3px 8px">🔑 关键发现</td><td style="padding:3px 8px">' + (Array.isArray(interp.key_findings) ? interp.key_findings.map(escapeHtml).join('；') : escapeHtml(interp.key_findings)) + '</td></tr>' : '') +
            (interp.datasets_benchmarks ? '<tr><td style="color:#888;padding:3px 8px">📈 数据集</td><td style="padding:3px 8px">' + escapeHtml(interp.datasets_benchmarks) + '</td></tr>' : '') +
            (interp.hot_topics && interp.hot_topics.length > 0 ?
                '<tr><td style="color:#888;padding:3px 8px">🔥 热门方向</td><td style="padding:3px 8px">' + interp.hot_topics.map(escapeHtml).join(' / ') + '</td></tr>' : '') +
            (interp.prerequisites && interp.prerequisites.length > 0 ?
                '<tr><td style="color:#888;padding:3px 8px">📚 前置知识</td><td style="padding:3px 8px">' + (Array.isArray(interp.prerequisites) ? interp.prerequisites.map(escapeHtml).join('；') : escapeHtml(interp.prerequisites)) + '</td></tr>' : '') +
            '</table></div>';
    });
    html += '</div>';
    body.innerHTML = html;
}

/* ===== Agent 3 结果：知识分析 ===== */
function renderAgent3Result(report) {
    var summary = document.getElementById('result-knowledge-summary');
    var body = document.getElementById('result-knowledge-body');
    var gaps = report.knowledge_gaps || {};

    var llm = gaps.llm_fundamentals_gaps || [];
    var agent = gaps.agent_technique_gaps || [];
    var eng = gaps.engineering_gaps || [];
    var assessed = gaps.assessed_gaps || [];
    var basic = gaps.basic_knowledge_gaps || [];
    var adv = gaps.advanced_knowledge_gaps || [];
    var total = llm.length + agent.length + eng.length + basic.length + adv.length + assessed.length;

    var hasAssessment = report.has_assessment || assessed.length > 0;
    if (summary) summary.textContent = '发现 ' + total + ' 个薄弱点' + (hasAssessment ? '（含测评验证）' : '');
    var statGaps = document.getElementById('stat-gaps');
    if (statGaps) statGaps.textContent = total;

    if (!body) return;

    // ===== 知识掌握度热力图 =====
    var html = '';
    var km = gaps.knowledge_map || {};
    var kmKeys = Object.keys(km);
    if (kmKeys.length > 0) {
        // 统计各类数量
        var goodCount = 0, midCount = 0, weakCount = 0;
        kmKeys.forEach(function(k) {
            var v = km[k];
            if (v === '良好') goodCount++; else if (v === '一般') midCount++; else weakCount++;
        });

        html += '<div style="margin-bottom:16px">';
        html += '<div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:10px">';
        html += '<strong style="font-size:15px;color:#333">🗺️ 知识掌握度热力图</strong>';
        html += '<div style="display:flex;gap:12px;font-size:12px;color:#888">';
        html += '<span style="display:flex;align-items:center;gap:3px"><span style="display:inline-block;width:14px;height:14px;background:#22c55e;border-radius:3px"></span> 良好 ' + goodCount + '</span>';
        html += '<span style="display:flex;align-items:center;gap:3px"><span style="display:inline-block;width:14px;height:14px;background:#eab308;border-radius:3px"></span> 一般 ' + midCount + '</span>';
        html += '<span style="display:flex;align-items:center;gap:3px"><span style="display:inline-block;width:14px;height:14px;background:#d4a0a0;border-radius:3px"></span> 薄弱 ' + weakCount + '</span>';
        html += '</div></div>';

        // 热力图表格
        html += '<table style="width:100%;border-collapse:separate;border-spacing:6px">';
        kmKeys.forEach(function(k, idx) {
            var v = km[k];
            var barColor, barBg, labelColor, labelText, barWidth;
            if (v === '良好') {
                barColor = '#22c55e'; barBg = '#dcfce7'; labelColor = '#15803d'; labelText = '✅ 良好'; barWidth = 90;
            } else if (v === '一般') {
                barColor = '#eab308'; barBg = '#fef9c3'; labelColor = '#a16207'; labelText = '△ 一般'; barWidth = 55;
            } else {
                barColor = '#c9908e'; barBg = '#f5eded'; labelColor = '#b86e6e'; labelText = '✗ 薄弱'; barWidth = 25;
            }
            // 检查测评数据中是否有分数
            var assessed = gaps.assessed_gaps || [];
            var assessedScore = null;
            assessed.forEach(function(ag) {
                if (ag.topic === k && ag.score !== undefined) assessedScore = ag.score;
            });
            // 如果 dimension_summary 中有分数
            if (assessedScore === null && report.knowledge_gaps) {
                var dimSum = (report.knowledge_gaps.dimension_summary_from_checklist || {});
                // 尝试匹配
            }
            var scoreText = assessedScore !== null ? ' <span style="font-size:11px;color:#999">(' + assessedScore + '分)</span>' : '';

            html += '<tr>';
            html += '<td style="width:160px;padding:6px 10px;font-size:13px;font-weight:600;color:#333;white-space:nowrap">' + escapeHtml(k) + '</td>';
            html += '<td style="padding:4px 0;width:calc(100% - 260px)">';
            html += '<div style="position:relative;height:28px;background:' + barBg + ';border-radius:6px;overflow:hidden">';
            html += '<div style="position:absolute;left:0;top:0;height:100%;width:' + barWidth + '%;background:' + barColor + ';border-radius:6px;opacity:0.35"></div>';
            html += '<div style="position:absolute;left:0;top:0;height:100%;width:' + barWidth + '%;background:linear-gradient(90deg,' + barColor + ',' + barColor + 'cc);border-radius:6px;display:flex;align-items:center;padding-left:10px">';
            html += '<span style="font-size:12px;font-weight:600;color:#fff">' + labelText + '</span>';
            html += scoreText.replace(/<span/, '<span style="font-size:11px;color:rgba(255,255,255,0.8)"');
            html += '</div></div></td>';
            html += '</tr>';
        });
        html += '</table>';
        html += '</div>';
    }

    // 薄弱点列表
    function renderGapList(title, items, cssClass) {
        if (items.length === 0) return '';
        var s = '<h4 style="margin:10px 0 6px;font-size:14px">' + title + '</h4>';
        items.forEach(function(g) {
            s += '<div class="knowledge-item ' + cssClass + '">' +
                '<div class="gap-topic">' + escapeHtml(g.topic || '') + '</div>' +
                '<div class="gap-desc">' + escapeHtml(g.description || '') + '</div>' +
                (g.learning_path ? '<div class="gap-desc" style="margin-top:3px">📚 学习路径: ' + escapeHtml(g.learning_path) + '</div>' : '') +
                '<div class="gap-urgency ' + urgencyClass(g.urgency) + '">优先级: ' + escapeHtml(g.urgency || '未知') + '</div>' +
                '</div>';
        });
        return s;
    }

    html += '<div style="max-height:360px;overflow-y:auto">';
    // 测评验证的薄弱点（优先显示）
    if (assessed.length > 0) {
        html += '<div style="margin-bottom:14px;padding:12px;background:#fdf8f8;border-radius:8px">';
        html += '<strong style="font-size:13px;color:#a08080">📝 测评验证的薄弱点（真实测评，非推测）</strong>';
        assessed.forEach(function(g) {
            html += '<div class="knowledge-item" style="background:#fdf8f8">' +
                '<div class="gap-topic">' + escapeHtml(g.topic || '') +
                (g.score !== undefined ? ' <span style="color:#a08080">(' + g.score + '分)</span>' : '') +
                ' <span style="font-size:11px;color:#999">[' + escapeHtml(g.source || '测评') + ']</span></div>' +
                '<div class="gap-desc">' + escapeHtml(g.description || '') + '</div>' +
                (g.suggestion ? '<div class="gap-desc" style="margin-top:3px">💡 ' + escapeHtml(g.suggestion) + '</div>' : '') +
                '</div>';
        });
        html += '</div>';
    }

    html += renderGapList('🧠 LLM 基础知识薄弱点', llm, 'llm');
    html += renderGapList('🤖 Agent 技术薄弱点', agent, 'agent');
    html += renderGapList('⚙️ 工程实践薄弱点', eng, 'engineering');
    html += renderGapList('📌 基础知识薄弱点', basic, 'basic');
    html += renderGapList('📘 高阶知识补充', adv, 'advanced');
    html += '</div>';

    if (gaps.overall_assessment) {
        html += '<div style="margin-top:10px;padding:10px;background:#f8f9fb;border-radius:8px;font-size:13px;color:#555">' +
            '<strong>📝 总体评估：</strong>' + escapeHtml(gaps.overall_assessment) + '</div>';
    }

    body.innerHTML = html || '<div class="empty-state"><p>暂无分析结果</p></div>';
}

/* ===== Agent 4 结果：学习建议 ===== */
function renderAgent4Result(report) {
    var summary = document.getElementById('result-advisor-summary');
    var body = document.getElementById('result-advisor-body');
    var advice = report.advice || {};

    if (summary) summary.textContent = advice.milestone || '学习建议已生成';
    if (!body) return;

    var html = '';

    // 阅读节奏
    var pace = advice.reading_pace || {};
    html += '<div style="display:flex;gap:16px;flex-wrap:wrap;margin-bottom:14px">';
    if (pace.papers_per_week) {
        html += '<div style="background:#f0f7ff;padding:10px 16px;border-radius:8px">' +
            '<div style="font-size:22px;font-weight:700;color:var(--accent)">' + pace.papers_per_week + '</div>' +
            '<div style="font-size:12px;color:#888">建议篇/周</div></div>';
    }
    if (pace.distribution) {
        html += '<div style="background:#faf5ff;padding:10px 16px;border-radius:8px;flex:1">' +
            '<div style="font-size:13px;color:var(--accent);font-weight:600">阅读分配</div>' +
            '<div style="font-size:13px;color:#555;margin-top:4px">' + escapeHtml(pace.distribution) + '</div></div>';
    }
    html += '</div>';

    // 测评驱动的优先补强方案
    var assessedFocus = advice.assessed_weak_focus || [];
    if (assessedFocus.length > 0) {
        html += '<div style="margin-bottom:14px;padding:12px;background:#fdf8f8;border-radius:8px">';
        html += '<strong style="font-size:13px;color:#a08080">🎯 测评驱动的优先补强方案</strong>';
        assessedFocus.forEach(function(af) {
            html += '<div style="padding:8px;margin-top:6px;border-radius:6px;background:#fff">' +
                '<strong style="font-size:13px;color:#7c5a5a">' + escapeHtml(af.topic || '') + '</strong>' +
                '<div style="font-size:12px;color:#666;margin-top:3px">行动: ' + escapeHtml(af.action || '') + '</div>' +
                (af.resource ? '<div style="font-size:12px;color:var(--accent);margin-top:2px">资源: ' + escapeHtml(af.resource) + '</div>' : '') +
                '</div>';
        });
        html += '</div>';
    }

    // 关注方向
    var focus = advice.focus_areas || [];
    if (focus.length > 0) {
        html += '<div style="margin-bottom:12px"><strong style="font-size:13px;color:#555">🎯 本周关注方向：</strong>';
        html += '<div style="display:flex;flex-wrap:wrap;gap:6px;margin-top:6px">';
        focus.forEach(function(f) {
            html += '<span style="display:inline-block;padding:4px 12px;border-radius:16px;font-size:12px;background:#ecfdf5;color:#059669">' + escapeHtml(f) + '</span>';
        });
        html += '</div></div>';
    }

    // ===== 精选学习资源（本地 COURSE_DB） =====
    var courses = advice.recommended_courses || [];
    if (courses.length > 0) {
        html += '<h4 style="font-size:14px;margin:10px 0 6px">📚 精选学习资源（人工验证）</h4>';
        html += '<div style="max-height:200px;overflow-y:auto">';
        courses.forEach(function(c) {
            html += '<div style="padding:6px 0;border-bottom:1px solid #f5f5f5;font-size:13px">' +
                '<a href="' + escapeHtml(c.course_url || '#') + '" target="_blank" style="color:var(--accent);font-weight:500">' + escapeHtml(c.course_name || '') + '</a>' +
                '<span style="color:#999;margin-left:8px">补充: ' + escapeHtml(c.gap || '') + '</span>' +
                '</div>';
        });
        html += '</div>';
    }

    // ===== 网络搜索资源（实时） =====
    var webResults = advice.web_search_results || [];
    if (webResults.length > 0) {
        html += '<h4 style="font-size:14px;margin:14px 0 6px;color:#0891b2">🌐 网络搜索资源（实时搜索）</h4>';
        html += '<div style="max-height:300px;overflow-y:auto">';
        webResults.forEach(function(group) {
            html += '<div style="margin-bottom:12px">';
            html += '<div style="font-size:13px;font-weight:600;color:#0891b2;margin-bottom:4px;padding-left:8px">关于「' + escapeHtml(group.topic || '') + '」</div>';
            group.resources.forEach(function(r, ri) {
                html += '<div style="padding:5px 0 5px 12px;border-bottom:1px solid #f0f0f0;font-size:13px">' +
                    (ri + 1) + '. <a href="' + escapeHtml(r.url || '#') + '" target="_blank" style="color:#0891b2">' + escapeHtml(r.title || r.url) + '</a>' +
                    (r.snippet ? '<div style="font-size:12px;color:#888;margin-top:2px;padding-left:16px">' + escapeHtml(r.snippet.substring(0, 120)) + '</div>' : '') +
                    '</div>';
            });
            html += '</div>';
        });
        html += '</div>';
    }

    // 阅读计划表
    var schedule = advice.this_week_reading_schedule || [];
    if (schedule.length > 0) {
        html += '<h4 style="font-size:14px;margin:12px 0 6px">📅 本周阅读计划</h4>';
        html += '<table style="width:100%;border-collapse:collapse;font-size:13px">' +
            '<tr style="background:#f7f8fa"><th style="padding:6px 10px;text-align:left;border:1px solid #eee">日期</th><th style="padding:6px 10px;text-align:left;border:1px solid #eee">任务</th><th style="padding:6px 10px;text-align:left;border:1px solid #eee">重点</th><th style="padding:6px 10px;text-align:left;border:1px solid #eee">时间</th></tr>';
        schedule.forEach(function(s) {
            html += '<tr><td style="padding:6px 10px;border:1px solid #eee">' + escapeHtml(s.day || '') + '</td>' +
                '<td style="padding:6px 10px;border:1px solid #eee">' + escapeHtml(s.task || '') + '</td>' +
                '<td style="padding:6px 10px;border:1px solid #eee">' + escapeHtml(s.focus || '') + '</td>' +
                '<td style="padding:6px 10px;border:1px solid #eee">' + (s.expected_duration_minutes || '?') + '分钟</td></tr>';
        });
        html += '</table>';
    }

    // 练手项目
    var projects = advice.project_suggestions || [];
    if (projects.length > 0) {
        html += '<h4 style="font-size:14px;margin:12px 0 6px">🛠️ 练手项目推荐</h4>';
        projects.forEach(function(p) {
            html += '<div style="padding:8px 12px;border-radius:8px;background:#fffbeb;margin-bottom:6px">' +
                '<strong style="font-size:13px">' + escapeHtml(p.name || '') + '</strong>' +
                '<div style="font-size:12px;color:#666;margin-top:3px">' + escapeHtml(p.description || '') + '</div>' +
                (p.skills ? '<div style="font-size:11px;color:#999;margin-top:3px">技能: ' + (Array.isArray(p.skills) ? p.skills.join(', ') : escapeHtml(p.skills)) + '</div>' : '') +
                '</div>';
        });
    }

    body.innerHTML = html || '<div class="empty-state"><p>暂无建议</p></div>';
}

/* ===== Agent 5 结果：完整报告 ===== */
function renderAgent5Result(report) {
    var summary = document.getElementById('result-report-summary');
    var body = document.getElementById('result-report-body');

    if (summary) summary.textContent = '报告已保存 → ' + (report.filepath || '');
    if (!body) return;

    body.innerHTML = '<div style="max-height:500px;overflow-y:auto">' +
        '<div class="md-render">' + renderMarkdown(report.markdown || '') + '</div></div>';
}

/* ===== 学习数据总结渲染 ===== */
function renderLearningResult(report) {
    var summary = document.getElementById('result-learning-summary');
    var body = document.getElementById('result-learning-body');
    var wl = report.weekly_learning;

    if (!wl) {
        if (summary) summary.textContent = '暂无学习数据';
        if (body) body.innerHTML = '<div class="empty-state"><p>本周暂无学习计划或总结数据</p></div>';
        return;
    }

    var plans = wl.plans || {};
    var summaries = wl.summaries || {};
    var timeline = wl.daily_timeline || [];
    var highlights = wl.highlights || {};

    if (summary) {
        summary.textContent = '任务完成率 ' + ((plans.task_completion_rate || 0) * 100).toFixed(0) + '% | 计划完成 ' + plans.completed + '/' + plans.total + ' | 总结 ' + summaries.total + ' 篇 | 连续 ' + highlights.completion_streak + ' 天';
    }

    if (!body) return;

    var html = '<div style="max-height:400px;overflow-y:auto">';

    // 概览
    html += '<div style="display:grid;grid-template-columns:repeat(4,1fr);gap:12px;margin-bottom:16px">';
    html += '<div style="text-align:center;padding:12px;background:#f0fdf4;border-radius:8px"><div style="font-size:24px;font-weight:700;color:#059669">' + plans.total + '</div><div style="font-size:12px;color:#6b7280">学习计划</div></div>';
    html += '<div style="text-align:center;padding:12px;background:var(--accent-bg);border-radius:8px"><div style="font-size:24px;font-weight:700;color:var(--accent)">' + ((plans.task_completion_rate || 0) * 100).toFixed(0) + '%</div><div style="font-size:12px;color:#6b7280">任务完成率</div></div>';
    html += '<div style="text-align:center;padding:12px;background:#fffbeb;border-radius:8px"><div style="font-size:24px;font-weight:700;color:#f59e0b">' + plans.completed + '/' + plans.total + '</div><div style="font-size:12px;color:#6b7280">计划完成</div></div>';
    html += '<div style="text-align:center;padding:12px;background:#fef2f2;border-radius:8px"><div style="font-size:24px;font-weight:700;color:#ef4444">' + highlights.completion_streak + '</div><div style="font-size:12px;color:#6b7280">连续天数</div></div>';
    html += '</div>';

    // 时间线
    if (timeline.length > 0) {
        html += '<table style="width:100%;border-collapse:collapse;font-size:13px">';
        html += '<tr style="background:#f3f4f6"><th style="padding:6px">日期</th><th style="padding:6px">星期</th><th style="padding:6px">计划</th><th style="padding:6px">任务进度</th><th style="padding:6px">总结</th></tr>';
        timeline.forEach(function(day) {
            var planIcon = day.plan_status === 'completed' ? '✅' : (day.has_plan ? '🔄' : '⬜');
            var taskStr = day.has_plan ? (day.tasks_done + '/' + day.tasks_total) : '-';
            var summaryStr = day.has_summary ? ('📝 ' + day.summary_words + '字') : '⬜';
            html += '<tr style="border-bottom:1px solid #f3f4f6">';
            html += '<td style="padding:6px;text-align:center">' + day.date.slice(5) + '</td>';
            html += '<td style="padding:6px;text-align:center">' + day.weekday + '</td>';
            html += '<td style="padding:6px;text-align:center">' + planIcon + '</td>';
            html += '<td style="padding:6px;text-align:center">' + taskStr + '</td>';
            html += '<td style="padding:6px;text-align:center">' + summaryStr + '</td>';
            html += '</tr>';
        });
        html += '</table>';
    }

    // 总结摘要
    var previews = summaries.previews || [];
    if (previews.length > 0) {
        html += '<div style="margin-top:12px;padding:10px;background:#fffbeb;border-radius:8px">';
        html += '<div style="font-weight:600;margin-bottom:6px">📝 本周总结摘要</div>';
        previews.forEach(function(sp) {
            html += '<div style="margin-bottom:6px;font-size:12px;color:#78716c"><strong>' + sp.date + '</strong> (' + sp.word_count + '字): ' + escapeHtml(sp.preview) + '</div>';
        });
        html += '</div>';
    }

    html += '</div>';
    body.innerHTML = html;
}

/* ===== 行业动态渲染 ===== */
function renderTrendsResult(report) {
    var summary = document.getElementById('result-trends-summary');
    var body = document.getElementById('result-trends-body');
    var trends = report.industry_trends || [];

    if (summary) summary.textContent = trends.length + ' 条动态';

    if (!body || trends.length === 0) {
        if (body) body.innerHTML = '<div class="empty-state"><p>暂无行业动态数据</p></div>';
        return;
    }

    var html = '<div style="max-height:400px;overflow-y:auto">';
    trends.forEach(function(t, i) {
        var categoryIcon = {
            'industry_news': '📢',
            'tech_breakthrough': '🔬',
            'open_source': '🔧',
            'product_update': '🚀',
        }[t.category] || '📌';

        html += '<div style="padding:10px;border-bottom:1px solid #f3f4f6;display:flex;gap:10px">';
        html += '<div style="font-size:18px">' + categoryIcon + '</div>';
        html += '<div style="flex:1">';
        html += '<div style="font-weight:600;font-size:13px;margin-bottom:3px"><a href="' + escapeHtml(t.url || '#') + '" target="_blank">' + escapeHtml(t.title || 'N/A') + '</a></div>';
        html += '<div style="font-size:11px;color:#9ca3af">来源: ' + escapeHtml(t.source || '') + ' | ' + (t.date || '') + '</div>';
        if (t.snippet) {
            html += '<div style="font-size:12px;color:#6b7280;margin-top:3px">' + escapeHtml(t.snippet.substring(0, 150)) + '</div>';
        }
        html += '</div>';
        html += '</div>';
    });
    html += '</div>';

    body.innerHTML = html;
}

/* ============================================================
   仪表盘 - 加载学习数据 / 统计 / 趋势 / 总结 / 热门文献
   ============================================================ */
async function loadDashboardStats() {
    try {
        var resp = await authFetch(API + "/reports");
        var data = await resp.json();
        if (data.status === 'ok') {
            var e = document.getElementById('stat-reports');
            if (e) e.textContent = data.reports.length;
        }
    } catch(e) {}
}

async function loadLatestReport() {
    try {
        var resp = await authFetch(API + "/reports");
        var data = await resp.json();
        if (data.status === 'ok' && data.reports.length > 0) {
            var e = document.getElementById('stat-reports');
            if (e) e.textContent = data.reports.length;
        }
    } catch(e) {}
}

/* ===== 仪表盘数据加载 ===== */
async function loadDashboardData() {
    loadDashboardWeeklyLearning();
    loadDashboardTrends();
    loadDashboardRecentSummaries();
    loadDashboardTrendingPapers();
    loadDashboardLastReport();
}

async function loadDashboardWeeklyLearning() {
    try {
        var resp = await authFetch(API + "/dashboard/weekly-learning");
        var data = await resp.json();
        if (data.status !== 'ok') return;

        var wl = data.weekly_learning;
        var plans = wl.plans || {};
        var summaries = wl.summaries || {};
        var week = wl.week || {};
        var timeline = wl.daily_timeline || [];
        var highlights = wl.highlights || {};

        // 更新统计卡片
        var e;
        e = document.getElementById('stat-weekly-plans');
        if (e) e.textContent = plans.total + ' 个';
        e = document.getElementById('stat-weekly-completion');
        if (e) e.textContent = ((plans.task_completion_rate || 0) * 100).toFixed(0) + '%';
        e = document.getElementById('stat-weekly-summaries');
        if (e) e.textContent = summaries.total + ' 篇';
        e = document.getElementById('stat-weekly-papers');
        if (e) e.textContent = '-';
        e = document.getElementById('dashboard-week-label');
        if (e) e.textContent = week.week_label || '';

        // 渲染时间线
        var timelineEl = document.getElementById('dashboard-timeline');
        if (timelineEl && timeline.length > 0) {
            var html = '<table class="dashboard-timeline-table">';
            html += '<tr><th>日期</th><th>星期</th><th>计划</th><th>任务</th><th>总结</th></tr>';
            timeline.forEach(function(day) {
                var planIcon = day.plan_status === 'completed' ? '✅' : (day.has_plan ? '🔄' : '⬜');
                var taskStr = day.has_plan ? (day.tasks_done + '/' + day.tasks_total) : '-';
                var summaryStr = day.has_summary ? ('📝 ' + day.summary_words + '字') : '⬜';
                html += '<tr class="' + (day.date === new Date().toISOString().slice(0,10) ? 'timeline-today' : '') + '">';
                html += '<td>' + day.date.slice(5) + '</td>';
                html += '<td>' + day.weekday + '</td>';
                html += '<td>' + planIcon + '</td>';
                html += '<td>' + taskStr + '</td>';
                html += '<td>' + summaryStr + '</td>';
                html += '</tr>';
            });
            html += '</table>';

            // 底部汇总
            var taskRate = plans.task_completion_rate || 0;
            var planRate = plans.completion_rate || 0;
            html += '<div class="timeline-summary">';
            html += '📊 连续学习 <strong>' + (highlights.completion_streak || 0) + '</strong> 天';
            html += ' | 任务完成率 <strong>' + (taskRate * 100).toFixed(0) + '%</strong>';
            html += '（计划完成 <strong>' + plans.completed + '/' + plans.total + '</strong>）';
            html += ' | 总结 <strong>' + summaries.total + '</strong> 篇/' + summaries.total_words + '字';
            html += '</div>';

            timelineEl.innerHTML = html;
        } else if (timelineEl) {
            timelineEl.innerHTML = '<div class="empty-state"><div class="empty-icon">📅</div><p>本周暂无学习记录</p></div>';
        }
    } catch(e) {
        console.error('loadDashboardWeeklyLearning error:', e);
    }
}

async function loadDashboardTrends() {
    try {
        var resp = await authFetch(API + "/dashboard/trends?n=4");
        var data = await resp.json();
        if (data.status !== 'ok') return;

        var trends = data.trends || [];
        var el = document.getElementById('dashboard-trends');
        if (!el) return;

        if (trends.length === 0) {
            el.innerHTML = '<div class="empty-state"><div class="empty-icon">📈</div><p>暂无趋势数据</p></div>';
            return;
        }

        var html = '<div class="trend-chart">';
        trends.forEach(function(t) {
            var rate = t.completion_rate || 0;
            var summaries = t.summaries_count || 0;
            var barHeight = Math.max(rate * 100, 5);

            html += '<div class="trend-bar-group">';
            html += '<div class="trend-bar" style="height:' + barHeight + '%;background:linear-gradient(to top, var(--accent), var(--accent-light))"></div>';
            html += '<div class="trend-label">' + t.week_label.replace('2026年 ', '') + '</div>';
            html += '<div class="trend-value">' + (rate * 100).toFixed(0) + '%</div>';
            html += '<div class="trend-detail">📝' + summaries + '篇</div>';
            html += '</div>';
        });
        html += '</div>';
        html += '<div class="trend-legend">';
        html += '<span>📊 柱高 = 任务完成率</span> | <span>📝 = 总结篇数</span>';
        html += '</div>';

        el.innerHTML = html;
    } catch(e) {
        console.error('loadDashboardTrends error:', e);
    }
}

async function loadDashboardRecentSummaries() {
    try {
        var resp = await authFetch(API + "/dashboard/recent-summaries?limit=5");
        var data = await resp.json();
        if (data.status !== 'ok') return;

        var summaries = data.summaries || [];
        var el = document.getElementById('dashboard-summaries');
        if (!el) return;

        if (summaries.length === 0) {
            el.innerHTML = '<div class="empty-state"><div class="empty-icon">📝</div><p>暂无学习总结</p></div>';
            return;
        }

        var html = '<div class="summary-list">';
        summaries.forEach(function(s) {
            html += '<div class="summary-item">';
            html += '<div class="summary-date">📅 ' + s.date + ' <span style="color:#888">(' + s.word_count + '字)</span></div>';
            html += '<div class="summary-preview">' + escapeHtml(s.preview) + '</div>';
            html += '</div>';
        });
        html += '</div>';

        el.innerHTML = html;
    } catch(e) {
        console.error('loadDashboardRecentSummaries error:', e);
    }
}

async function loadDashboardTrendingPapers(forceRefresh) {
    try {
        var limitEl = document.getElementById('trending-limit');
        var limit = limitEl ? parseInt(limitEl.value) : 5;
        var el = document.getElementById('dashboard-trending');
        if (!el) return;

        el.innerHTML = '<div class="empty-state" style="padding:16px"><div class="spinner" style="width:20px;height:20px;border-width:2px;display:inline-block;vertical-align:middle"></div> <span style="font-size:13px;color:#aaa">加载中…</span></div>';

        var url = "/dashboard/trending-papers?limit=" + limit;
        if (forceRefresh) url += "&force=1";
        var resp = await authFetch(API + url);
        var data = await resp.json();
        if (data.status !== 'ok') {
            el.innerHTML = '<div class="empty-state"><p>加载失败</p></div>';
            return;
        }
        renderTrendingPapers(data.papers || []);
    } catch(e) {
        console.error('loadDashboardTrendingPapers error:', e);
    }
}

function renderTrendingPapers(papers) {
    var el = document.getElementById('dashboard-trending');
    if (!el) return;

    if (papers.length === 0) {
        el.innerHTML = '<div class="empty-state"><p>暂无热门文献</p></div>';
        return;
    }

    var html = '<div class="trending-list">';
    papers.forEach(function(p, i) {
        html += '<div class="trending-item">';
        html += '<div class="trending-rank">' + (i + 1) + '</div>';
        html += '<div class="trending-info">';
        html += '<div class="trending-title"><a href="' + escapeHtml(p.url || '#') + '" target="_blank">' + escapeHtml(p.title || 'N/A') + '</a></div>';
        var sourceLabel = p.source || '';
        if (sourceLabel === 'semantic_scholar') sourceLabel = 'S2';
        else if (sourceLabel === 'google_scholar') sourceLabel = 'Scholar';
        else if (sourceLabel === 'youtube') sourceLabel = 'YouTube';
        html += '<div class="trending-meta">引用: ' + (p.citations || 0) + ' | ' + escapeHtml(sourceLabel) + ' | ' + (p.year || '') + '</div>';
        html += '</div>';
        html += '</div>';
    });
    html += '</div>';

    el.innerHTML = html;

    var e = document.getElementById('stat-weekly-papers');
    if (e) e.textContent = papers.length + ' 篇';
}

async function loadDashboardLastReport() {
    try {
        var resp = await authFetch(API + "/dashboard/last-report");
        var data = await resp.json();
        if (data.status !== 'ok' || !data.report) return;

        var card = document.getElementById('dashboard-last-report');
        var body = document.getElementById('dashboard-last-report-body');
        if (!card || !body) return;

        card.style.display = 'block';
        body.innerHTML = renderMarkdown(data.report.preview);
    } catch(e) {
        console.error('loadDashboardLastReport error:', e);
    }
}
