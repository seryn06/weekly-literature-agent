/* ============================================================
   知识测评功能
   ============================================================ */
var quizState = { questions: [], answers: [], evaluations: [], currentIdx: 0 };
var chatState = { history: [], gaps: [] };

/* --- 页面切换时加载清单 --- */
var origShowPage = showPage;
showPage = function(name) {
    origShowPage(name);
    if (name === 'assessment') loadChecklist();
};

/* --- 模式1: 问答测评 --- */
async function startQuiz() {
    var body = document.getElementById('quiz-body');
    var area = document.getElementById('quiz-area');
    var chatArea = document.getElementById('chat-area');
    chatArea.style.display = 'none';
    area.style.display = 'block';
    body.innerHTML = '<div class="loading-spinner"><div class="spinner"></div><p>正在生成测评题…</p></div>';

    try {
        var resp = await authFetch(API + "/assessment/questions", {
            method: "POST", headers: {"Content-Type":"application/json"}, body: JSON.stringify({})
        });
        var data = await resp.json();
        if (data.status === 'ok' && data.questions && data.questions.length > 0) {
            quizState.questions = data.questions;
            quizState.answers = new Array(data.questions.length).fill('');
            quizState.evaluations = new Array(data.questions.length).fill(null);
            quizState.currentIdx = 0;
            renderQuizQuestion();
        } else {
            body.innerHTML = '<div class="empty-state"><p>生成题目失败: ' + escapeHtml(data.message || '未知错误') + '</p></div>';
        }
    } catch(e) {
        body.innerHTML = '<div class="empty-state"><p>网络错误: ' + escapeHtml(e.message) + '</p></div>';
    }
}

function renderQuizQuestion() {
    var q = quizState.questions[quizState.currentIdx];
    var idx = quizState.currentIdx;
    var total = quizState.questions.length;
    var body = document.getElementById('quiz-body');
    var prevBtn = document.getElementById('btn-prev-q');
    var nextBtn = document.getElementById('btn-next-q');
    var submitBtn = document.getElementById('btn-submit-quiz');
    var progress = document.getElementById('quiz-progress');
    var scoreDisplay = document.getElementById('quiz-score-display');

    progress.textContent = '第 ' + (idx + 1) + ' / ' + total + ' 题 — ' + escapeHtml(q.dimension_name || '');

    var ev = quizState.evaluations[idx];
    var feedbackHtml = '';
    if (ev) {
        var fbClass = ev.score >= 70 ? 'good' : ev.score >= 40 ? 'ok' : 'bad';
        feedbackHtml = '<div class="quiz-feedback ' + fbClass + '">' +
            '<strong>' + escapeHtml(ev.level || '') + ' (' + ev.score + '分)</strong> — ' +
            escapeHtml(ev.feedback || '') +
            (ev.suggestion ? '<br><span style="color:#888">💡 ' + escapeHtml(ev.suggestion) + '</span>' : '') +
            '</div>';
    }

    // 已回答数统计
    var answered = quizState.evaluations.filter(function(x){ return x !== null; }).length;
    scoreDisplay.textContent = '已回答 ' + answered + ' / ' + total;

    body.innerHTML =
        '<div class="quiz-question">' + escapeHtml(q.question || '') + '</div>' +
        (q.hint ? '<div class="quiz-hint">💡 提示: ' + escapeHtml(q.hint) + '</div>' : '') +
        '<textarea class="quiz-answer" id="quiz-answer-input" placeholder="在此输入你的回答…" ' +
        (ev ? 'disabled style="background:#f5f5f5"' : '') + '>' + escapeHtml(quizState.answers[idx] || '') + '</textarea>' +
        (!ev ? '<button class="btn btn-primary" style="margin-top:10px" onclick="submitAnswer()">✅ 提交回答</button>' : '') +
        feedbackHtml;

    if (!ev) {
        // 自动保存输入
        var input = document.getElementById('quiz-answer-input');
        if (input) input.addEventListener('input', function() { quizState.answers[idx] = this.value; });
    }

    prevBtn.disabled = idx === 0;
    nextBtn.style.display = idx < total - 1 ? '' : 'none';
    submitBtn.style.display = idx === total - 1 ? '' : 'none';
}

function prevQuestion() {
    if (quizState.currentIdx > 0) { quizState.currentIdx--; renderQuizQuestion(); }
}

function nextQuestion() {
    if (quizState.currentIdx < quizState.questions.length - 1) { quizState.currentIdx++; renderQuizQuestion(); }
}

async function submitAnswer() {
    var idx = quizState.currentIdx;
    var answer = quizState.answers[idx];
    if (!answer || !answer.trim()) { alert('请先输入回答'); return; }

    var body = document.getElementById('quiz-body');
    body.innerHTML = '<div class="loading-spinner"><div class="spinner"></div><p>评估中…</p></div>';

    try {
        var resp = await authFetch(API + "/assessment/evaluate", {
            method: "POST", headers: {"Content-Type":"application/json"},
            body: JSON.stringify({ question: quizState.questions[idx], answer: answer })
        });
        var data = await resp.json();
        if (data.status === 'ok' && data.evaluation) {
            quizState.evaluations[idx] = data.evaluation;
            renderQuizQuestion();
        } else {
            body.innerHTML = '<div class="empty-state"><p>评估失败: ' + escapeHtml(data.message || '') + '</p></div>';
        }
    } catch(e) {
        body.innerHTML = '<div class="empty-state"><p>网络错误: ' + escapeHtml(e.message) + '</p></div>';
    }
}

async function submitQuiz() {
    var unanswered = quizState.evaluations.filter(function(x){ return x === null; }).length;
    if (unanswered > 0) {
        if (!confirm('还有 ' + unanswered + ' 道题未回答，确定要生成清单吗？未回答的将标记为"不会"。')) return;
    }

    var body = document.getElementById('quiz-body');
    body.innerHTML = '<div class="loading-spinner"><div class="spinner"></div><p>正在生成薄弱点清单…</p></div>';

    try {
        var resp = await authFetch(API + "/assessment/checklist", {
            method: "POST", headers: {"Content-Type":"application/json"},
            body: JSON.stringify({ results: quizState.evaluations, chat_gaps: [] })
        });
        var data = await resp.json();
        if (data.status === 'ok' && data.checklist) {
            document.getElementById('quiz-area').style.display = 'none';
            renderChecklist(data.checklist);
        } else {
            body.innerHTML = '<div class="empty-state"><p>生成失败: ' + escapeHtml(data.message || '') + '</p></div>';
        }
    } catch(e) {
        body.innerHTML = '<div class="empty-state"><p>网络错误: ' + escapeHtml(e.message) + '</p></div>';
    }
}

/* --- 模式2: 对话测评 --- */
function startChat() {
    document.getElementById('chat-area').style.display = 'block';
    document.getElementById('quiz-area').style.display = 'none';
    chatState.history = [];
    chatState.gaps = [];
    document.getElementById('chat-messages').innerHTML =
        '<div class="chat-msg agent-msg"><div class="chat-bubble">你好！我是你的 AI 知识测评导师。你可以向我提问任何关于 AI Agent、LLM 的问题，也可以回答我的问题。我会根据对话判断你的知识水平。准备好了吗？说说你最近在研究什么？</div></div>';
    document.getElementById('chat-input').focus();
}

async function sendChatMsg() {
    var input = document.getElementById('chat-input');
    var msg = (input.value || '').trim();
    if (!msg) return;
    input.value = '';

    var msgsEl = document.getElementById('chat-messages');

    // 显示用户消息
    msgsEl.innerHTML += '<div class="chat-msg user-msg"><div class="chat-bubble">' + escapeHtml(msg) + '</div></div>';
    msgsEl.innerHTML += '<div class="chat-msg agent-msg" id="chat-loading"><div class="chat-bubble"><div class="spinner" style="width:20px;height:20px;border-width:2px;display:inline-block;vertical-align:middle"></div> 思考中…</div></div>';
    msgsEl.scrollTop = msgsEl.scrollHeight;

    chatState.history.push({ role: "user", content: msg });

    try {
        var resp = await authFetch(API + "/assessment/chat", {
            method: "POST", headers: {"Content-Type":"application/json"},
            body: JSON.stringify({ message: msg, history: chatState.history })
        });
        var data = await resp.json();

        var loading = document.getElementById('chat-loading');
        if (loading) loading.remove();

        if (data.status === 'ok') {
            var reply = data.reply || '（无回复）';
            chatState.history.push({ role: "assistant", content: reply });
            msgsEl.innerHTML += '<div class="chat-msg agent-msg"><div class="chat-bubble">' + escapeHtml(reply) + '</div></div>';

            // 记录识别到的薄弱点
            if (data.gaps && data.gaps.length > 0) {
                data.gaps.forEach(function(g) { chatState.gaps.push(g); });
            }
            document.getElementById('chat-gaps-count').textContent = '已识别薄弱点: ' + chatState.gaps.length;
        } else {
            msgsEl.innerHTML += '<div class="chat-msg agent-msg"><div class="chat-bubble" style="color:#dc2626">出错了: ' + escapeHtml(data.message || '') + '</div></div>';
        }
    } catch(e) {
        var loading = document.getElementById('chat-loading');
        if (loading) loading.remove();
        msgsEl.innerHTML += '<div class="chat-msg agent-msg"><div class="chat-bubble" style="color:#dc2626">网络错误: ' + escapeHtml(e.message) + '</div></div>';
    }
    msgsEl.scrollTop = msgsEl.scrollHeight;
}

async function generateChecklistFromChat() {
    if (chatState.gaps.length === 0 && chatState.history.length === 0) {
        alert('还没有对话记录，请先和导师聊几句。');
        return;
    }

    var msgsEl = document.getElementById('chat-messages');
    msgsEl.innerHTML += '<div class="chat-msg agent-msg"><div class="chat-bubble">正在根据对话生成薄弱点清单…</div></div>';

    try {
        var resp = await authFetch(API + "/assessment/checklist", {
            method: "POST", headers: {"Content-Type":"application/json"},
            body: JSON.stringify({ results: [], chat_gaps: chatState.gaps })
        });
        var data = await resp.json();
        if (data.status === 'ok' && data.checklist) {
            renderChecklist(data.checklist);
        }
    } catch(e) {
        alert('生成失败: ' + e.message);
    }
}

/* --- 清单渲染（可编辑） --- */
var currentChecklist = null;

function renderChecklist(checklist) {
    currentChecklist = checklist;
    var area = document.getElementById('checklist-area');
    area.style.display = 'block';
    area.scrollIntoView({ behavior: 'smooth' });

    // === 左侧：维度总览（紧凑色块卡片） ===
    var summaryEl = document.getElementById('checklist-dimension-summary');
    var ds = checklist.dimension_summary || {};
    var dsKeys = Object.keys(ds);
    var goodC = 0, midC = 0, weakC = 0;
    dsKeys.forEach(function(dim) {
        var lv = ds[dim].level;
        if (lv === '熟练') goodC++; else if (lv === '一般') midC++; else weakC++;
    });

    var summaryHtml = '';
    // 统计摘要
    summaryHtml += '<div style="display:flex;gap:12px;margin-bottom:14px;flex-wrap:wrap">';
    summaryHtml += '<div style="flex:1;min-width:60px;text-align:center;padding:8px 0;background:#f0fdf4;border-radius:6px"><div style="font-size:20px;font-weight:700;color:#22c55e">' + goodC + '</div><div style="font-size:11px;color:#16a34a;margin-top:2px">熟练</div></div>';
    summaryHtml += '<div style="flex:1;min-width:60px;text-align:center;padding:8px 0;background:#fefce8;border-radius:6px"><div style="font-size:20px;font-weight:700;color:#eab308">' + midC + '</div><div style="font-size:11px;color:#a16207;margin-top:2px">一般</div></div>';
    summaryHtml += '<div style="flex:1;min-width:60px;text-align:center;padding:8px 0;background:#fef2f2;border-radius:6px"><div style="font-size:20px;font-weight:700;color:#ef4444">' + weakC + '</div><div style="font-size:11px;color:#dc2626;margin-top:2px">薄弱</div></div>';
    summaryHtml += '</div>';

    // 维度色块列表
    dsKeys.forEach(function(dim) {
        var info = ds[dim];
        var lv = info.level;
        var score = info.score !== undefined ? info.score : '-';
        var dotColor, tagBg, tagColor;
        if (lv === '熟练') {
            dotColor = '#22c55e'; tagBg = '#f0fdf4'; tagColor = '#16a34a';
        } else if (lv === '一般') {
            dotColor = '#eab308'; tagBg = '#fefce8'; tagColor = '#a16207';
        } else {
            dotColor = '#ef4444'; tagBg = '#fef2f2'; tagColor = '#dc2626';
        }
        summaryHtml += '<div style="display:flex;align-items:center;gap:8px;padding:6px 10px;border-radius:6px;background:' + tagBg + ';margin-bottom:4px">';
        summaryHtml += '<span style="width:8px;height:8px;border-radius:50%;background:' + dotColor + ';flex-shrink:0"></span>';
        summaryHtml += '<span style="flex:1;font-size:12px;color:var(--text-primary);white-space:nowrap;overflow:hidden;text-overflow:ellipsis" title="' + escapeHtml(dim) + '">' + escapeHtml(dim) + '</span>';
        summaryHtml += '<span style="font-size:11px;font-weight:600;color:' + tagColor + '">' + score + '</span>';
        summaryHtml += '</div>';
    });
    summaryEl.innerHTML = summaryHtml;

    // === 右侧：薄弱点列表（可折叠） ===
    var weakEl = document.getElementById('checklist-weak-points');
    var weakPoints = checklist.weak_points || [];
    if (weakPoints.length === 0) {
        weakEl.innerHTML = '<div class="empty-state"><div class="empty-icon">🎉</div><p>没有明显薄弱点，太棒了！</p></div>';
        return;
    }

    var wHtml = '<div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:12px">';
    wHtml += '<span style="font-size:14px;font-weight:600;color:var(--text-primary)">薄弱点详情（点击展开/收起）</span>';
    wHtml += '<div style="display:flex;gap:6px">';
    wHtml += '<button class="btn btn-sm btn-secondary" onclick="toggleAllWeakItems(true)">全部展开</button>';
    wHtml += '<button class="btn btn-sm btn-secondary" onclick="toggleAllWeakItems(false)">全部收起</button>';
    wHtml += '</div></div>';

    weakPoints.forEach(function(w, i) {
        var sev = w.severity || w.level || '';
        var sevClass = '';
        if ((sev || '').indexOf('高') >= 0) sevClass = 'sev-high';
        else if ((sev || '').indexOf('中') >= 0) sevClass = 'sev-mid';
        else sevClass = 'sev-low';

        wHtml += '<div class="weak-item" data-weak-idx="' + i + '">';
        // 标题行（可点击折叠）
        wHtml += '<div class="weak-item-toggle" onclick="toggleWeakItem(this)" style="display:flex;justify-content:space-between;align-items:center;cursor:pointer;user-select:none">';
        wHtml += '<div style="display:flex;align-items:center;gap:8px">';
        wHtml += '<span class="weak-toggle-arrow" style="display:inline-block;transition:transform .2s;font-size:11px;color:var(--text-tertiary)">▼</span>';
        wHtml += '<span class="weak-item-topic" style="margin:0">' + escapeHtml(w.topic || '') + '</span>';
        wHtml += '<span class="weak-sev-tag ' + sevClass + '">' + escapeHtml(sev) + '</span>';
        wHtml += '</div>';
        wHtml += '<span style="font-size:12px;color:var(--text-tertiary)">' + escapeHtml(w.source || '') + '</span>';
        wHtml += '</div>';
        // 详情区域（默认展开）
        wHtml += '<div class="weak-item-body" style="padding-top:10px;margin-top:10px;border-top:1px solid var(--border-color)">';
        wHtml += '<label class="weak-item-label">遗漏要点</label>';
        wHtml += '<input class="weak-item-input" data-field="missing_points" value="' + escapeHtml((w.missing_points || []).join('；')) + '">';
        wHtml += '<label class="weak-item-label">学习建议</label>';
        wHtml += '<input class="weak-item-input" data-field="suggestion" value="' + escapeHtml(w.suggestion || '') + '">';
        if (w.evidence) {
            wHtml += '<label class="weak-item-label">判断依据</label>';
            wHtml += '<input class="weak-item-input" data-field="evidence" value="' + escapeHtml(w.evidence) + '">';
        }
        wHtml += '<label class="weak-item-label">备注（自由填写）</label>';
        wHtml += '<input class="weak-item-input" data-field="note" value="' + escapeHtml(w.note || '') + '" placeholder="添加你的备注…">';
        wHtml += '</div>'; // end weak-item-body
        wHtml += '</div>'; // end weak-item
    });
    weakEl.innerHTML = wHtml;
}

function toggleWeakItem(toggleEl) {
    var body = toggleEl.nextElementSibling;
    var arrow = toggleEl.querySelector('.weak-toggle-arrow');
    if (!body) return;
    if (body.style.display === 'none') {
        body.style.display = 'block';
        if (arrow) arrow.style.transform = 'rotate(0deg)';
    } else {
        body.style.display = 'none';
        if (arrow) arrow.style.transform = 'rotate(-90deg)';
    }
}

function toggleAllWeakItems(expand) {
    document.querySelectorAll('.weak-item-body').forEach(function(body) {
        body.style.display = expand ? 'block' : 'none';
    });
    document.querySelectorAll('.weak-toggle-arrow').forEach(function(arrow) {
        arrow.style.transform = expand ? 'rotate(0deg)' : 'rotate(-90deg)';
    });
}



async function loadChecklist() {
    try {
        var resp = await authFetch(API + "/assessment/checklist");
        var data = await resp.json();
        if (data.status === 'ok' && data.checklist) {
            renderChecklist(data.checklist);
        }
    } catch(e) {}
}

async function saveChecklistEdit() {
    if (!currentChecklist) { alert('没有清单可保存'); return; }

    // 从编辑框收集修改
    var items = document.querySelectorAll('.weak-item');
    items.forEach(function(item) {
        var idx = parseInt(item.getAttribute('data-weak-idx'));
        if (isNaN(idx) || !currentChecklist.weak_points[idx]) return;
        var w = currentChecklist.weak_points[idx];
        item.querySelectorAll('.weak-item-input').forEach(function(input) {
            var field = input.getAttribute('data-field');
            if (field === 'missing_points') {
                w[field] = input.value.split(/[；;]/).map(function(s){ return s.trim(); }).filter(function(s){ return s; });
            } else {
                w[field] = input.value;
            }
        });
    });

    try {
        var resp = await authFetch(API + "/assessment/checklist", {
            method: "PUT", headers: {"Content-Type":"application/json"},
            body: JSON.stringify(currentChecklist)
        });
        var data = await resp.json();
        if (data.status === 'ok') {
            alert('清单已保存！');
        } else {
            alert('保存失败: ' + (data.message || ''));
        }
    } catch(e) {
        alert('网络错误: ' + e.message);
    }
}

async function downloadChecklist() {
    if (!currentChecklist) { alert('没有清单可下载'); return; }
    // 先同步编辑内容
    var items = document.querySelectorAll('.weak-item');
    items.forEach(function(item) {
        var idx = parseInt(item.getAttribute('data-weak-idx'));
        if (isNaN(idx) || !currentChecklist.weak_points[idx]) return;
        var w = currentChecklist.weak_points[idx];
        item.querySelectorAll('.weak-item-input').forEach(function(input) {
            var field = input.getAttribute('data-field');
            if (field === 'missing_points') {
                w[field] = input.value.split(/[；;]/).map(function(s){ return s.trim(); }).filter(function(s){ return s; });
            } else {
                w[field] = input.value;
            }
        });
    });

    try {
        var resp = await authFetch(API + "/assessment/checklist/download", {
            method: "POST", headers: {"Content-Type":"application/json"},
            body: JSON.stringify(currentChecklist)
        });
        var data = await resp.json();
        if (data.status === 'ok' && data.markdown) {
            var blob = new Blob([data.markdown], { type: 'text/markdown;charset=utf-8' });
            var url = URL.createObjectURL(blob);
            var a = document.createElement('a');
            a.href = url; a.download = data.filename || 'knowledge_checklist.md';
            document.body.appendChild(a); a.click(); document.body.removeChild(a);
            URL.revokeObjectURL(url);
        }
    } catch(e) {
        alert('下载失败: ' + e.message);
    }
}

function downloadChecklistJSON() {
    if (!currentChecklist) { alert('没有清单可下载'); return; }
    var blob = new Blob([JSON.stringify(currentChecklist, null, 2)], { type: 'application/json;charset=utf-8' });
    var url = URL.createObjectURL(blob);
    var a = document.createElement('a');
    a.href = url; a.download = 'knowledge_checklist.json';
    document.body.appendChild(a); a.click(); document.body.removeChild(a);
    URL.revokeObjectURL(url);
}

