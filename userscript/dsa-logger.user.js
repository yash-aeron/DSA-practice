// ==UserScript==
// @name         DSA Logger
// @namespace    dsa-solutions
// @version      0.2.2
// @description  Capture accepted solutions and log them to your local dsa-solutions repo (python -m dsa serve).
// @match        https://leetcode.com/problems/*
// @match        https://codeforces.com/contest/*/submit*
// @match        https://codeforces.com/contest/*/problem/*
// @match        https://codeforces.com/problemset/submit*
// @match        https://codeforces.com/problemset/problem/*
// @match        https://codeforces.com/contest/*/my*
// @match        https://codeforces.com/contest/*/status*
// @match        https://codeforces.com/problemset/status*
// @match        https://atcoder.jp/contests/*/submit*
// @match        https://atcoder.jp/contests/*/tasks/*
// @match        https://atcoder.jp/contests/*/submissions/me*
// @match        https://cses.fi/problemset/result/*
// @match        https://www.geeksforgeeks.org/problems/*
// @match        https://www.hackerrank.com/challenges/*
// @match        https://www.hackerrank.com/contests/*/challenges/*
// @grant        GM_xmlhttpRequest
// @grant        GM_getValue
// @grant        GM_setValue
// @grant        unsafeWindow
// @connect      127.0.0.1
// @run-at       document-idle
// ==/UserScript==

(function () {
  'use strict';

  const ENDPOINT = 'http://127.0.0.1:8765/log';
  const QUEUE_KEY = 'dsa_queue_v1';
  const SENT_KEY = 'dsa_sent_v1';
  const PENDING_CF = 'dsa_pending_cf_v1';
  const PENDING_AC = 'dsa_pending_ac_v1';
  const SENT_TTL_MS = 7 * 24 * 60 * 60 * 1000;

  // ---------- storage / queue -------------------------------------------------

  const store = {
    get(key, fallback) {
      try {
        const value = GM_getValue(key, undefined);
        return value === undefined ? fallback : value;
      } catch (e) {
        try {
          const raw = localStorage.getItem(key);
          return raw === null ? fallback : JSON.parse(raw);
        } catch (e2) {
          return fallback;
        }
      }
    },
    set(key, value) {
      try {
        GM_setValue(key, value);
      } catch (e) {
        try {
          localStorage.setItem(key, JSON.stringify(value));
        } catch (e2) { /* ignore */ }
      }
    },
  };

  function hashText(text) {
    let hash = 0;
    const value = String(text || '');
    for (let i = 0; i < value.length; i++) {
      hash = (hash * 31 + value.charCodeAt(i)) | 0;
    }
    return (hash >>> 0).toString(36);
  }

  function payloadKey(payload) {
    return [
      payload.platform || '',
      String(payload.url || '').replace(/\/+$/, ''),
      payload.code ? hashText(payload.code) : 'meta',
      payload.notes ? hashText(payload.notes) : '',
    ].join('|');
  }

  function wasSent(payload) {
    const sent = store.get(SENT_KEY, {}) || {};
    const ts = sent[payloadKey(payload)];
    return Boolean(ts) && Date.now() - ts < SENT_TTL_MS;
  }

  function markSent(payload) {
    const sent = store.get(SENT_KEY, {}) || {};
    sent[payloadKey(payload)] = Date.now();
    // Prune old entries so storage stays small.
    for (const key of Object.keys(sent)) {
      if (Date.now() - sent[key] > SENT_TTL_MS) delete sent[key];
    }
    store.set(SENT_KEY, sent);
  }

  function enqueue(payload) {
    const queue = store.get(QUEUE_KEY, []) || [];
    const key = payloadKey(payload);
    if (!queue.some((item) => payloadKey(item) === key)) {
      queue.push(payload);
      if (queue.length > 50) queue.shift();
      store.set(QUEUE_KEY, queue);
    }
  }

  function postOnce(payload) {
    return new Promise((resolve) => {
      GM_xmlhttpRequest({
        method: 'POST',
        url: ENDPOINT,
        headers: { 'Content-Type': 'application/json' },
        data: JSON.stringify(payload),
        timeout: 15000,
        onload: (resp) => {
          let body = null;
          try { body = JSON.parse(resp.responseText); } catch (e) { /* ignore */ }
          resolve({ ok: resp.status >= 200 && resp.status < 300 && Boolean(body && body.ok), status: resp.status, body });
        },
        onerror: () => resolve({ ok: false, status: 0, error: 'daemon unreachable' }),
        ontimeout: () => resolve({ ok: false, status: 0, error: 'timeout' }),
      });
    });
  }

  async function flushQueue() {
    const queue = store.get(QUEUE_KEY, []) || [];
    if (!queue.length) return;
    const remaining = [];
    let stopped = false;
    for (const payload of queue) {
      if (stopped) { remaining.push(payload); continue; }
      if (wasSent(payload)) continue;
      const result = await postOnce(payload);
      if (result.ok) {
        markSent(payload);
        const title = (result.body && result.body.title) || payload.title || payload.url;
        toast(`Flushed queued solve: ${title}`, 'ok');
      } else {
        stopped = true;
        remaining.push(payload);
      }
    }
    store.set(QUEUE_KEY, remaining);
  }

  async function sendPayload(payload) {
    if (!payload || !payload.url || !payload.platform) return false;
    if (wasSent(payload)) return false;
    const result = await postOnce(payload);
    if (result.ok) {
      markSent(payload);
      const title = (result.body && result.body.title) || payload.title || payload.url;
      const state = result.body && result.body.created ? 'new' : 'updated';
      toast(`Logged (${state}): ${title}`, 'ok', payload);
      return true;
    }
    enqueue(payload);
    toast(`DSA daemon offline - queued "${payload.title || payload.url}". Start: python -m dsa serve`, 'warn', null, 8000);
    return false;
  }

  // ---------- UI --------------------------------------------------------------

  function toast(message, kind, payload, ttl) {
    let host = document.getElementById('dsa-toast-host');
    if (!host) {
      host = document.createElement('div');
      host.id = 'dsa-toast-host';
      host.style.cssText = 'position:fixed;z-index:2147483647;right:16px;bottom:16px;display:flex;flex-direction:column;gap:8px;max-width:400px;font-family:system-ui,-apple-system,sans-serif;';
      document.documentElement.appendChild(host);
    }
    const box = document.createElement('div');
    const bg = kind === 'ok' ? '#065f46' : kind === 'warn' ? '#92400e' : '#1f2937';
    box.style.cssText = `background:${bg};color:#fff;padding:10px 12px;border-radius:8px;font-size:13px;line-height:1.4;box-shadow:0 4px 14px rgba(0,0,0,.3);display:flex;gap:10px;align-items:center;`;
    const text = document.createElement('span');
    text.textContent = message;
    text.style.flex = '1';
    box.appendChild(text);
    if (payload) {
      const btn = document.createElement('button');
      btn.textContent = 'Add note';
      btn.style.cssText = 'background:#fff;color:#111827;border:0;border-radius:6px;padding:4px 8px;font-size:12px;cursor:pointer;white-space:nowrap;';
      btn.addEventListener('click', () => {
        const note = window.prompt(`Notes / approach for ${payload.title || 'this problem'}:`);
        if (note && note.trim()) {
          sendPayload(Object.assign({}, payload, { notes: note.trim() }));
        }
      });
      box.appendChild(btn);
    }
    host.appendChild(box);
    setTimeout(() => box.remove(), ttl || 5000);
  }

  // ---------- editor / metadata extraction -------------------------------------

  function unsafe() {
    return typeof unsafeWindow !== 'undefined' ? unsafeWindow : window;
  }

  function getMonacoModels() {
    try {
      const monaco = unsafe().monaco;
      if (monaco && monaco.editor && typeof monaco.editor.getModels === 'function') {
        const models = monaco.editor.getModels();
        const out = [];
        for (const model of models) {
          try {
            const code = model.getValue();
            if (code && code.trim()) {
              out.push({ code, lang: typeof model.getLanguageId === 'function' ? model.getLanguageId() : null });
            }
          } catch (e) { /* ignore model */ }
        }
        return out;
      }
    } catch (e) { /* ignore */ }
    return [];
  }

  function getCodeMirrorMode() {
    for (const el of document.querySelectorAll('.CodeMirror')) {
      try {
        const cm = el.CodeMirror;
        if (cm && typeof cm.getOption === 'function') {
          const mode = cm.getOption('mode');
          if (typeof mode === 'string' && mode) return mode;
          if (mode && typeof mode.name === 'string') return mode.name;
        }
      } catch (e) { /* ignore */ }
    }
    return null;
  }

  function getEditorCode() {
    const models = getMonacoModels();
    if (models.length) {
      models.sort((a, b) => b.code.length - a.code.length);
      return { code: models[0].code, monacoLang: models[0].lang, cmMode: null };
    }
    let best = null;
    for (const el of document.querySelectorAll('.CodeMirror')) {
      try {
        const cm = el.CodeMirror;
        if (cm && typeof cm.getValue === 'function') {
          const value = cm.getValue();
          if (value && value.trim() && (!best || value.length > best.length)) best = value;
        }
      } catch (e) { /* ignore */ }
    }
    if (best) return { code: best, monacoLang: null, cmMode: getCodeMirrorMode() };
    try {
      const ace = unsafe().ace;
      if (ace) {
        for (const el of document.querySelectorAll('.ace_editor')) {
          try {
            const value = ace.edit(el).getValue();
            if (value && value.trim() && (!best || value.length > best.length)) best = value;
          } catch (e) { /* ignore */ }
        }
      }
    } catch (e) { /* ignore */ }
    if (best) return { code: best, monacoLang: null, cmMode: null };
    const cm6 = document.querySelector('.cm-content');
    if (cm6 && cm6.innerText && cm6.innerText.trim().length > 5) {
      return { code: cm6.innerText, monacoLang: null, cmMode: null };
    }
    let textareaBest = null;
    for (const ta of document.querySelectorAll('textarea')) {
      const value = ta.value || '';
      if (value.trim().length > 10 && (!textareaBest || value.length > textareaBest.length)) textareaBest = value;
    }
    if (textareaBest) return { code: textareaBest, monacoLang: null, cmMode: null };
    return null;
  }

  const MONACO_LANG = {
    python: 'Python3', python3: 'Python3', cpp: 'C++', c: 'C', csharp: 'C#', java: 'Java',
    javascript: 'JavaScript', typescript: 'TypeScript', golang: 'Go', go: 'Go', rust: 'Rust',
    kotlin: 'Kotlin', swift: 'Swift', ruby: 'Ruby', php: 'PHP', scala: 'Scala', dart: 'Dart',
    elixir: 'Elixir', erlang: 'Erlang', racket: 'Racket', clojure: 'Clojure', haskell: 'Haskell',
    lua: 'Lua', perl: 'Perl',
  };

  const LANG_RE = /(python|pypy|c\+\+|g\+\+|cpp|\bjava\b|javascript|typescript|kotlin|rust|golang|\bgo\b|c#|csharp|ruby|swift|scala|dart|php|haskell|elixir|erlang|racket|clojure|\bc\b|gcc)/i;

  function detectLanguageFromDom() {
    for (const select of document.querySelectorAll('select')) {
      const option = select.options[select.selectedIndex];
      if (!option) continue;
      const text = (option.textContent || '').trim();
      if (text && text.length <= 60 && LANG_RE.test(text) && !/^(auto|select|language|text)$/i.test(text)) return text;
    }
    const candidates = document.querySelectorAll('[class*="lang" i], [id*="lang" i], [data-testid*="lang" i]');
    for (const el of candidates) {
      if (el.children.length > 3) continue;
      const text = (el.textContent || '').trim();
      if (text && text.length <= 40 && LANG_RE.test(text)) return text;
    }
    return null;
  }

  function simpleLanguageName(raw) {
    const text = String(raw || '').toLowerCase();
    if (!text) return null;
    if (/python|pypy/.test(text)) return 'Python3';
    if (/c\+\+|cpp|g\+\+/.test(text)) return 'C++';
    if (/c#|csharp/.test(text)) return 'C#';
    if (/javascript|node/.test(text)) return 'JavaScript';
    if (/typescript/.test(text)) return 'TypeScript';
    if (/java/.test(text)) return 'Java';
    if (/kotlin/.test(text)) return 'Kotlin';
    if (/rust/.test(text)) return 'Rust';
    if (/\bgo(lang)?\b/.test(text)) return 'Go';
    if (/ruby/.test(text)) return 'Ruby';
    if (/swift/.test(text)) return 'Swift';
    if (/scala/.test(text)) return 'Scala';
    if (/dart/.test(text)) return 'Dart';
    if (/php/.test(text)) return 'PHP';
    if (/haskell/.test(text)) return 'Haskell';
    if (/elixir/.test(text)) return 'Elixir';
    if (/\bc\b|gcc/.test(text)) return 'C';
    return null;
  }

  function languageFor(editor) {
    if (!editor) return detectLanguageFromDom();
    if (editor.monacoLang) {
      const key = String(editor.monacoLang).toLowerCase();
      const mapped = MONACO_LANG[key] || MONACO_LANG[key.replace(/[0-9.]+$/, '')];
      if (mapped) return mapped;
    }
    return detectLanguageFromDom() || simpleLanguageName(editor.cmMode) || null;
  }

  function cleanTitle(raw) {
    return String(raw || '')
      .replace(/^CSES\s*[-–|]\s*/i, '')
      .replace(/\s*[|\-–]\s*(Practice\s*[|\-–]\s*)?(LeetCode|GeeksforGeeks|HackerRank|Codeforces|AtCoder|CSES).*$/i, '')
      .trim();
  }

  function currentTitle(fallback) {
    const og = document.querySelector('meta[property="og:title"]');
    const h1 = document.querySelector('h1');
    const title = cleanTitle((og && og.content) || (h1 && h1.textContent) || document.title || '');
    return title || fallback || '';
  }

  // ---------- LeetCode ---------------------------------------------------------

  function initLeetCode() {
    let lastSignature = null;
    setInterval(async () => {
      const match = location.pathname.match(/\/problems\/([^/]+)/);
      if (!match) return;
      const resultEl = document.querySelector('[data-e2e-locator="submission-result"]');
      if (!resultEl) return;
      const status = (resultEl.textContent || '').trim();
      if (!/^Accepted/i.test(status)) return;
      const editor = getEditorCode();
      if (!editor || !editor.code || editor.code.trim().length < 5) return;
      const slug = match[1];
      const payload = {
        platform: 'leetcode',
        url: `${location.origin}/problems/${slug}/`,
        title: currentTitle(slug),
        language: languageFor(editor),
        code: editor.code,
      };
      const signature = payloadKey(payload);
      if (signature === lastSignature) return;
      lastSignature = signature;
      await sendPayload(payload);
    }, 1200);
  }

  // ---------- Codeforces -------------------------------------------------------

  function initCodeforcesSubmit() {
    const inContest = /\/contest\/\d+\/(submit|problem\/)/.test(location.pathname);
    const inProblemset = /\/problemset\/(submit|problem\/)/.test(location.pathname);
    if (!inContest && !inProblemset) return;

    document.addEventListener('submit', (event) => {
      const form = event.target;
      if (!(form instanceof HTMLFormElement)) return;
      if (!/submit/.test(form.getAttribute('action') || '')) return;
      const textarea = form.querySelector('textarea[name="source"], textarea[name="program"], textarea');
      const editor = getEditorCode();
      const code = ((editor && editor.code && editor.code.trim()) ? editor.code : (textarea ? textarea.value : ''));
      if (!code.trim()) return;

      const urlContest = location.pathname.match(/\/contest\/(\d+)(?:\/problem\/([A-Za-z0-9]+))?/);
      const urlProblemset = location.pathname.match(/\/problemset\/problem\/(\d+)\/([A-Za-z0-9]+)/);
      let contestId = (urlContest && urlContest[1]) || (urlProblemset && urlProblemset[1]) || '';
      let problemIndex = (urlContest && urlContest[2]) || (urlProblemset && urlProblemset[2]) || '';
      const codeInput = form.querySelector('[name="submittedProblemCode"]');
      const indexInput = form.querySelector('[name="submittedProblemIndex"]');
      if (codeInput && codeInput.value) {
        const m = String(codeInput.value).match(/^(\d+)([A-Za-z][A-Za-z0-9]*)$/);
        if (m) {
          contestId = contestId || m[1];
          problemIndex = problemIndex || m[2];
        }
      }
      if (!problemIndex && indexInput && indexInput.value) problemIndex = indexInput.value;
      if (!contestId || !problemIndex) return;

      const langSelect = form.querySelector('select[name="programTypeId"]');
      const langOption = langSelect && langSelect.options[langSelect.selectedIndex];
      const language = langOption ? (langOption.textContent || '').trim() : null;
      let title = '';
      if (codeInput && codeInput.options && codeInput.selectedIndex >= 0) {
        title = cleanTitle((codeInput.options[codeInput.selectedIndex].textContent || '').replace(/^\s*\d+[A-Za-z0-9]*\s*[-–]\s*/, ''));
      }
      if (!title) title = currentTitle(`${contestId}${problemIndex}`);

      store.set(PENDING_CF, {
        contestId,
        problemIndex,
        code,
        language,
        title,
        url: `https://codeforces.com/contest/${contestId}/problem/${problemIndex}`,
        ts: Date.now(),
      });
    }, true);
  }

  function initCodeforcesResults() {
    if (!/(\/contest\/\d+\/(my|status)|\/problemset\/status)/.test(location.pathname)) return;
    setInterval(async () => {
      const pending = store.get(PENDING_CF, null);
      if (!pending) return;
      if (Date.now() - (pending.ts || 0) > 30 * 60 * 1000) {
        store.set(PENDING_CF, null);
        return;
      }
      const rows = document.querySelectorAll('tr[data-submission-id], table.status-frame tr, .status-frame-datatable tr');
      for (const row of rows) {
        const text = row.textContent || '';
        if (!/Accepted/i.test(text)) continue;
        const links = row.querySelectorAll('a[href*="/problem/"]');
        let matchesProblem = false;
        for (const link of links) {
          const href = link.getAttribute('href') || '';
          if (
            href.includes(`/contest/${pending.contestId}/problem/${pending.problemIndex}`) ||
            href.includes(`/problemset/problem/${pending.contestId}/${pending.problemIndex}`)
          ) {
            matchesProblem = true;
            break;
          }
        }
        if (!matchesProblem) continue;
        await sendPayload({
          platform: 'codeforces',
          url: pending.url,
          title: pending.title,
          language: pending.language,
          code: pending.code,
        });
        store.set(PENDING_CF, null);
        break;
      }
    }, 2000);
  }

  // ---------- AtCoder ----------------------------------------------------------

  function initAtCoderSubmit() {
    const match = location.pathname.match(/\/contests\/([^/]+)\/(?:submit|tasks\/([^/]+))/);
    if (!match) return;
    const contest = match[1];
    const urlTaskId = match[2] || '';

    document.addEventListener('submit', (event) => {
      const form = event.target;
      if (!(form instanceof HTMLFormElement)) return;
      const textarea = form.querySelector('textarea[name="sourceCode"], textarea[name="source_code"], textarea');
      const editor = getEditorCode();
      const code = ((editor && editor.code && editor.code.trim()) ? editor.code : (textarea ? textarea.value : ''));
      if (!code.trim()) return;

      const langSelect = form.querySelector('select[name="data.LanguageId"], select[name="language_id"]');
      const langOption = langSelect && langSelect.options[langSelect.selectedIndex];
      const language = langOption ? (langOption.textContent || '').trim() : null;

      const taskField = form.querySelector('select[name="data.TaskScreenName"], select[name="task_id"], input[name="data.TaskScreenName"]');
      let taskId = urlTaskId || '';
      let taskLabel = '';
      if (taskField) {
        if (!taskId) taskId = taskField.value || '';
        if (taskField.options && taskField.selectedIndex >= 0) {
          taskLabel = (taskField.options[taskField.selectedIndex].textContent || '').trim();
        }
      }
      if (!taskId) {
        const params = new URLSearchParams(location.search);
        taskId = params.get('task') || '';
      }
      if (!taskId) return;
      const title = cleanTitle(taskLabel.replace(/^[^-–]+[-–]\s*/, '') || currentTitle(taskId)) || taskId;

      store.set(PENDING_AC, {
        contest,
        taskId,
        code,
        language,
        title,
        url: `https://atcoder.jp/contests/${contest}/tasks/${taskId}`,
        ts: Date.now(),
      });
    }, true);
  }

  function initAtCoderResults() {
    const match = location.pathname.match(/\/contests\/([^/]+)\/submissions\/me/);
    if (!match) return;
    setInterval(async () => {
      const pending = store.get(PENDING_AC, null);
      if (!pending) return;
      if (Date.now() - (pending.ts || 0) > 30 * 60 * 1000) {
        store.set(PENDING_AC, null);
        return;
      }
      const rows = document.querySelectorAll('table tr');
      for (const row of rows) {
        const text = row.textContent || '';
        if (!/\bAC\b/.test(text)) continue;
        const link = row.querySelector(`a[href*="/contests/${pending.contest}/tasks/${pending.taskId}"]`);
        if (!link) continue;
        await sendPayload({
          platform: 'atcoder',
          url: pending.url,
          title: pending.title,
          language: pending.language,
          code: pending.code,
        });
        store.set(PENDING_AC, null);
        break;
      }
    }, 2000);
  }

  // ---------- CSES -------------------------------------------------------------

  function extractCsesCode(pre) {
    if (!pre) return '';
    const lineEls = pre.querySelectorAll('ol.linenums > li, div.linenums > div');
    if (lineEls.length) {
      return Array.from(lineEls, (el) => el.textContent || '').join('\n').replace(/^\r?\n+|\r?\n+$/g, '');
    }
    return (pre.textContent || '').replace(/^\r?\n+|\r?\n+$/g, '');
  }

  function initCSES() {
    const match = location.pathname.match(/\/problemset\/result\/(\d+)/);
    if (!match) return;
    const submissionId = match[1];
    let attempts = 0;
    let timer = null;

    const readSummary = () => {
      const tables = document.querySelectorAll('table.summary-table');
      const candidates = tables.length ? tables : document.querySelectorAll('.content table');
      for (const table of candidates) {
        const rows = {};
        for (const tr of table.querySelectorAll('tr')) {
          const cells = tr.querySelectorAll('th, td');
          if (cells.length < 2) continue;
          const key = (cells[0].textContent || '').trim().replace(/:$/, '').trim().toLowerCase();
          if (key) rows[key] = { text: (cells[1].textContent || '').trim(), cell: cells[1] };
        }
        if (rows.task || rows.language || rows.result || rows.status) return rows;
      }
      return {};
    };

    const check = async () => {
      attempts += 1;
      const rows = readSummary();
      const status = (rows.status && rows.status.text) || '';
      const verdict = (rows.result && rows.result.text) || '';
      if (/pending|compiling|testing|waiting|running/i.test(status)) {
        if (attempts >= 40 && timer) clearInterval(timer);
        return;
      }
      const rejected = /wrong|time|memory|error|exceeded/i.test(verdict);
      if (rejected || !/\bACCEPTED\b/i.test(verdict)) {
        if ((/ready/i.test(status) || verdict) || attempts >= 40) {
          if (timer) clearInterval(timer);
        }
        return;
      }
      const taskLink =
        (rows.task && rows.task.cell.querySelector('a[href*="/problemset/task/"]')) ||
        document.querySelector('a[href*="/problemset/task/"]');
      const taskMatch = taskLink && (taskLink.getAttribute('href') || '').match(/\/problemset\/task\/(\d+)/);
      const taskId = taskMatch ? taskMatch[1] : '';
      const pre = document.querySelector('pre.linenums, pre.prettyprint');
      const code = extractCsesCode(pre);
      if (!taskId || !code.trim()) {
        if (attempts >= 40 && timer) clearInterval(timer);
        return;
      }
      if (timer) clearInterval(timer);
      const title = cleanTitle(
        (taskLink && taskLink.textContent) || (rows.task && rows.task.text) || currentTitle(taskId)
      ) || `CSES ${taskId}`;
      const language = (rows.language && rows.language.text) || null;
      await sendPayload({
        platform: 'cses',
        problem_id: taskId,
        url: `https://cses.fi/problemset/task/${taskId}`,
        title,
        language,
        code,
        submission_id: submissionId,
      });
    };

    timer = setInterval(check, 1500);
    check();
  }

  // ---------- GFG / HackerRank (DOM watcher) ----------------------------------

  function watchAccepted(acceptPattern, isSubmitLabel, buildPayload) {
    let armedAt = 0;
    document.addEventListener('click', (event) => {
      const el = event.target instanceof Element
        ? event.target.closest('button, a, [role="button"], input[type="submit"], input[type="button"]')
        : null;
      if (!el) return;
      const label = ((el.textContent || el.value || '') + '').trim();
      if (isSubmitLabel(label)) armedAt = Date.now();
    }, true);

    const seen = new WeakSet();
    const maybeTrigger = (node) => {
      if (!armedAt) return;
      if (Date.now() - armedAt > 15 * 60 * 1000) { armedAt = 0; return; }
      const el = node instanceof Element ? node : node && node.parentElement;
      if (!el || seen.has(el)) return;
      const text = el.textContent || '';
      if (text.length > 6000) return;
      if (!acceptPattern.test(text)) return;
      seen.add(el);
      armedAt = 0;
      const payload = buildPayload();
      if (payload) sendPayload(payload);
    };

    const observer = new MutationObserver((mutations) => {
      if (!armedAt) return;
      for (const mutation of mutations) {
        if (mutation.type === 'characterData') {
          maybeTrigger(mutation.target.parentElement);
          continue;
        }
        for (const node of mutation.addedNodes) {
          if (!(node instanceof Element)) continue;
          if (acceptPattern.test(node.textContent || '')) {
            maybeTrigger(node);
            continue;
          }
          for (const child of node.querySelectorAll('*')) {
            if ((child.textContent || '').length <= 6000 && acceptPattern.test(child.textContent || '')) {
              maybeTrigger(child);
              break;
            }
          }
        }
      }
    });
    observer.observe(document.documentElement, { childList: true, subtree: true, characterData: true });
  }

  function initGeeksforGeeks() {
    if (!/\/problems\//.test(location.pathname)) return;
    const acceptPattern = /Problem Solved Successfully|Correct Answer|All test cases passed/i;
    const isSubmit = (label) => /^submit/i.test(label) || /\bsubmit\b/i.test(label);
    watchAccepted(acceptPattern, isSubmit, () => {
      const slugMatch = location.pathname.match(/\/problems\/([^/]+)/);
      if (!slugMatch) return null;
      const editor = getEditorCode();
      if (!editor || !editor.code) return null;
      return {
        platform: 'geeksforgeeks',
        url: `${location.origin}/problems/${slugMatch[1]}/`,
        title: currentTitle(slugMatch[1]),
        language: languageFor(editor),
        code: editor.code,
      };
    });
  }

  function initHackerRank() {
    if (!/\/(challenges|contests)\//.test(location.pathname)) return;
    const acceptPattern = /All test cases passed|Accepted|Congratulations/i;
    const isSubmit = (label) => /^submit(\s+code)?$/i.test(label);
    watchAccepted(acceptPattern, isSubmit, () => {
      const slugMatch = location.pathname.match(/\/challenges\/([^/]+)/);
      if (!slugMatch) return null;
      const editor = getEditorCode();
      if (!editor || !editor.code) return null;
      return {
        platform: 'hackerrank',
        url: `${location.origin}/challenges/${slugMatch[1]}/problem`,
        title: currentTitle(slugMatch[1]),
        language: languageFor(editor),
        code: editor.code,
      };
    });
  }

  // ---------- boot -------------------------------------------------------------

  function boot() {
    flushQueue();
    setInterval(flushQueue, 60000);

    const host = location.hostname;
    if (host.endsWith('leetcode.com')) {
      initLeetCode();
    } else if (host.endsWith('codeforces.com')) {
      initCodeforcesSubmit();
      initCodeforcesResults();
    } else if (host.endsWith('atcoder.jp')) {
      initAtCoderSubmit();
      initAtCoderResults();
    } else if (host.endsWith('cses.fi')) {
      initCSES();
    } else if (host.endsWith('geeksforgeeks.org')) {
      initGeeksforGeeks();
    } else if (host.endsWith('hackerrank.com')) {
      initHackerRank();
    }
  }

  boot();
})();
