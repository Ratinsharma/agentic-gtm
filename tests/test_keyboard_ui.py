"""Keyboard and rendering tests for the pilot UI in ``web/``.

Three layers, because each catches a different class of regression:

1. Static structure of ``web/index.html`` -- no inline script, no inline handlers, no
   ``javascript:`` URLs, every shortcut in the help dialog is a real advertised
   affordance, and the source-pinpoint region exists in the markup.
2. Static rules for ``web/app.js`` -- it must never assign HTML.
3. Behaviour, driven through Node. A minimal DOM shim is loaded with the real
   ``web/app.js`` and real key events are dispatched, so the shortcut handlers, the
   channel behaviour, the clarify/no-results state, and ``textContent``-only rendering
   are exercised rather than assumed.

Node is required for layer 3. Layers 1 and 2 run anywhere; the behavioural tests skip
if ``node`` is not on PATH.
"""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
WEB_ROOT = REPO_ROOT / "web"
INDEX_HTML = WEB_ROOT / "index.html"
APP_JS = WEB_ROOT / "app.js"

NODE = shutil.which("node")

#: Set in CI so a missing Node fails the build instead of quietly skipping the
#: behavioural layer. Locally the skip stays friendly, because a contributor
#: without Node should not be blocked from running the rest of the suite.
NODE_REQUIRED = os.environ.get("CI", "").lower() in {"true", "1"}


def _require_node() -> None:
    """Fail loudly in CI when the behavioural UI layer cannot run.

    Skipping is the wrong default here. A green build in which the shortcut
    claims went unverified reads exactly like a green build in which they were
    verified, and the docs tell the reader they are asserted.
    """
    if NODE is None:
        if NODE_REQUIRED:
            pytest.fail(
                "node is required for the behavioural UI layer and is absent; "
                "CI must not report these tests as passing"
            )
        pytest.skip("node is not on PATH")


# --------------------------------------------------------------------------- #
# Layer 1: static structure of index.html
# --------------------------------------------------------------------------- #

SCRIPT_TAG_RE = re.compile(r"<script\b([^>]*)>(.*?)</script>", re.IGNORECASE | re.DOTALL)
HANDLER_ATTR_RE = re.compile(r"""\son[a-z]+\s*=\s*["']""", re.IGNORECASE)
KBD_RE = re.compile(r"<kbd>(.*?)</kbd>", re.IGNORECASE | re.DOTALL)


@pytest.fixture(scope="module")
def index_html() -> str:
    return INDEX_HTML.read_text(encoding="utf-8")


@pytest.fixture(scope="module")
def app_js() -> str:
    return APP_JS.read_text(encoding="utf-8")


def test_no_inline_script_in_the_page(index_html: str):
    for attributes, body in SCRIPT_TAG_RE.findall(index_html):
        assert "src=" in attributes, f"inline <script> found: {body[:80]!r}"
        assert body.strip() == "", f"inline script body found: {body[:80]!r}"


def test_script_tag_is_same_origin_and_loaded_before_body_end(index_html: str):
    scripts = SCRIPT_TAG_RE.findall(index_html)
    assert len(scripts) == 1
    attributes = scripts[0][0]
    assert re.search(r'src\s*=\s*"/app\.js"', attributes)
    assert index_html.rstrip().endswith("</html>")
    assert index_html.index('<script src="/app.js"></script>') < index_html.index("</body>")


def test_no_inline_event_handler_attributes(index_html: str):
    for tag in re.findall(r"<[a-zA-Z][^>]*>", index_html):
        assert not HANDLER_ATTR_RE.search(tag), f"inline handler in {tag[:90]!r}"


def test_no_javascript_urls(index_html: str):
    assert not re.search(r"""(href|action|src)\s*=\s*["']\s*javascript:""", index_html, re.I)


def test_every_stylesheet_and_script_reference_is_a_local_path(index_html: str):
    for match in re.findall(r'(?:href|src)\s*=\s*"([^"]+)"', index_html):
        if match.startswith("#"):
            continue
        assert match.startswith("/"), f"non-local asset reference {match!r}"
        assert (WEB_ROOT / match.lstrip("/")).exists(), f"missing asset {match!r}"


def test_dialog_and_result_regions_exist(index_html: str):
    for element_id in (
        "help-dialog",
        "shortcut-list",
        "no-results",
        "no-results-options",
        "result",
        "sources",
        "class-override",
        "channel",
        "match-score",
        "score-basis",
        "primary-block",
        "secondary-block",
    ):
        assert f'id="{element_id}"' in index_html, element_id


def test_advertised_shortcuts_are_declared_once(index_html: str):
    block = re.search(r'<dl id="shortcut-list">(.*?)</dl>', index_html, re.DOTALL)
    assert block, "help dialog shortcut list not found"
    entries = re.findall(r"<dt>(.*?)</dt>\s*<dd>(.*?)</dd>", block.group(1), re.DOTALL)
    keys = [re.sub(r"<[^>]+>", "", dt).strip() for dt, _ in entries]
    descriptions = [re.sub(r"<[^>]+>", "", dd).strip() for _, dd in entries]
    assert len(keys) == len(set(keys)), f"duplicate shortcut advertised: {keys}"
    assert all(descriptions), "every advertised shortcut needs a description"
    assert keys == [
        "/",
        "o",
        "n",
        "c",
        "k",
        "Ctrl+Enter",
        "r",
        "?",
        "Esc",
    ]


def test_shortcut_hints_in_the_composer_match_the_help_dialog(index_html: str):
    block = re.search(r'<dl id="shortcut-list">(.*?)</dl>', index_html, re.DOTALL)
    assert block
    keys = {
        re.sub(r"<[^>]+>", "", dt).strip()
        for dt in re.findall(r"<dt>(.*?)</dt>", block.group(1), re.DOTALL)
    }
    for key in ("/", "o", "n", "c", "k", "r", "?"):
        assert f"<kbd>{key}</kbd>" in index_html, key
        assert key in keys, key


# --------------------------------------------------------------------------- #
# Layer 2: static rendering rules for app.js
# --------------------------------------------------------------------------- #


def _strip_js_comments(source: str) -> str:
    """Remove /* */ and // comments and string literals.

    The rendering rules below are about executable code, so the prose in the file
    header -- which has to *name* the forbidden sinks in order to forbid them -- must
    not be what the assertions read.
    """
    without_block = re.sub(r"/\*.*?\*/", " ", source, flags=re.DOTALL)
    without_line = re.sub(r"(?m)^\s*//.*$", " ", without_block)
    return re.sub(r'"(?:[^"\\]|\\.)*"|\'(?:[^\'\\]|\\.)*\'|`(?:[^`\\]|\\.)*`', '""', without_line)


def test_app_js_never_assigns_html(app_js: str):
    code = _strip_js_comments(app_js)
    for forbidden in (
        "innerHTML",
        "outerHTML",
        "insertAdjacentHTML",
        "document.write",
        "createContextualFragment",
        "eval(",
        "new Function(",
        "dangerouslySetInnerHTML",
    ):
        assert forbidden not in code, f"app.js uses {forbidden}"


def test_app_js_never_builds_markup_from_data(app_js: str):
    """A template literal used as markup is the usual way innerHTML leaks back in."""
    for match in re.findall(r"`([^`]*)`", _strip_js_comments(app_js)):
        assert "<" not in match or "</" not in match, f"markup in template literal: {match[:60]!r}"


def test_app_js_renders_api_values_through_textcontent(app_js: str):
    api_fields = (
        "classification.objection_id",
        "classification.match_score",
        "classification.score_basis",
        "primary.primary_text",
        "response.discovery_question",
        "response.next_step",
        "response.crm_note",
        "legal_notice",
        "source.locator",
        "source.reference_id",
        "source.verification_note",
    )
    for field in api_fields:
        assert field in app_js, f"{field} is never rendered"
    assignments = re.findall(r"\$(\([\"'][\w-]+[\"']\))\.(textContent)\s*=", app_js)
    assert len(assignments) >= 12, "too few textContent assignments for an API-driven view"


def test_app_js_never_labels_the_score_a_confidence(app_js: str):
    code = _strip_js_comments(app_js)
    assert "confidence" not in code.casefold()
    assert "Uncalibrated ranking signal, not a probability." in app_js


def test_app_js_uses_no_console_or_debugger(app_js: str):
    code = _strip_js_comments(app_js)
    assert "console." not in code
    assert "debugger" not in code


# --------------------------------------------------------------------------- #
# Layer 3: behaviour, driven through Node
# --------------------------------------------------------------------------- #

DOM_SHIM = r"""
'use strict';
// Minimal DOM shim. It is deliberately dumb: it exists so the real web/app.js can be
// executed and its key handlers driven, and so any attempt to write HTML is recorded
// as a hard failure instead of silently working.

const fs = require('fs');
const vm = require('vm');

const ELEMENT_IDS = [
  'account', 'login-panel', 'app-panel', 'login-form', 'email', 'access-code',
  'login-status', 'objection-form', 'objection', 'channel', 'market', 'role',
  'persona', 'offering', 'desired-next-step', 'class-override', 'catalog-status',
  'request-status', 'empty-result', 'no-results', 'no-results-detail',
  'no-results-options', 'result', 'result-heading', 'classification', 'match-score',
  'score-basis', 'quality-banner', 'primary-block', 'primary-heading', 'primary-text',
  'secondary-block', 'secondary-heading', 'secondary-text', 'question',
  'next-step-output', 'crm-note', 'legal-notice', 'sources', 'history',
  'refresh-history', 'rating', 'feedback-comment', 'feedback-form', 'feedback-status',
  'help-dialog', 'close-help',
];

const htmlViolations = [];

class ClassList {
  constructor(node) { this.node = node; this.set = new Set(); }
  add(...names) { names.forEach((n) => n && this.set.add(n)); this.sync(); }
  remove(...names) { names.forEach((n) => this.set.delete(n)); this.sync(); }
  contains(name) { return this.set.has(name); }
  toggle(name, force) {
    const on = force === undefined ? !this.set.has(name) : Boolean(force);
    if (on) this.set.add(name); else this.set.delete(name);
    this.sync();
    return on;
  }
  sync() { this.node.attributes['class'] = [...this.set].join(' '); }
  values() { return [...this.set]; }
}

class TextNode {
  constructor(text) { this.nodeType = 3; this.data = String(text); this.parent = null; }
  get textContent() { return this.data; }
  set textContent(v) { this.data = String(v); }
}

class Element {
  constructor(tagName) {
    this.nodeType = 1;
    this.tagName = tagName.toUpperCase();
    this.id = '';
    this.childNodes = [];
    this.parentNode = null;
    this.attributes = {};
    this.dataset = {};
    this.style = {};
    this.listeners = {};
    this.classList = new ClassList(this);
    this.value = '';
    this.checked = false;
    this.open = false;
    this.focusCount = 0;
    this.type = '';
  }
  get className() { return this.attributes['class'] || ''; }
  set className(v) { this.attributes['class'] = v; this.classList.set = new Set(String(v).split(/\s+/).filter(Boolean)); }
  get firstChild() { return this.childNodes[0] || null; }
  get textContent() {
    if (this.childNodes.length === 0) return this._text || '';
    return this.childNodes.map((n) => n.textContent).join('');
  }
  set textContent(value) {
    this._text = String(value);
    this.childNodes = [];
  }
  get innerHTML() { htmlViolations.push(`${this.tagName}#${this.id}.innerHTML read`); return this.textContent; }
  set innerHTML(v) { htmlViolations.push(`${this.tagName}#${this.id}.innerHTML = ${v}`); this.textContent = ''; }
  get outerHTML() { htmlViolations.push(`${this.tagName}#${this.id}.outerHTML read`); return this.textContent; }
  set outerHTML(v) { htmlViolations.push(`${this.tagName}#${this.id}.outerHTML = ${v}`); }
  insertAdjacentHTML(pos, v) { htmlViolations.push(`${this.tagName}#${this.id}.insertAdjacentHTML`); this.textContent = ''; }
  append(...nodes) { nodes.forEach((n) => { n.parentNode = this; this.childNodes.push(n); }); }
  appendChild(node) { node.parentNode = this; this.childNodes.push(node); return node; }
  removeChild(node) { this.childNodes = this.childNodes.filter((n) => n !== node); return node; }
  replaceChildren(...nodes) { this.childNodes = []; nodes.forEach((n) => this.appendChild(n)); }
  remove() { if (this.parentNode) this.parentNode.removeChild(this); }
  addEventListener(type, handler) { (this.listeners[type] = this.listeners[type] || []).push(handler); }
  removeEventListener(type, handler) {
    this.listeners[type] = (this.listeners[type] || []).filter((h) => h !== handler);
  }
  dispatchEvent(event) {
    event.target = event.target || this;
    event.currentTarget = this;
    event.preventDefault = event.preventDefault || (() => { event.defaultPrevented = true; });
    const handlers = (this.listeners[event.type] || []).slice();
    return Promise.all(handlers.map((h) => h.call(this, event)));
  }
  focus() { document.activeElement = this; this.focusCount += 1; }
  click() { return this.dispatchEvent({ type: 'click' }); }
  showModal() { this.open = true; this.modalCount = (this.modalCount || 0) + 1; }
  close() { this.open = false; this.closeCount = (this.closeCount || 0) + 1; }
  querySelectorAll() { return []; }
  querySelector(sel) { return document._matching(sel)[0] || null; }
}

const byId = new Map();
ELEMENT_IDS.forEach((id) => {
  const el = new Element(id === 'help-dialog' ? 'dialog' : 'div');
  el.id = id;
  if (id === 'objection') el.tagName = 'TEXTAREA';
  if (id === 'channel' || id === 'role' || id === 'rating' || id === 'class-override') el.tagName = 'SELECT';
  if (id === 'email' || id === 'access-code' || id === 'market' || id === 'persona' || id === 'offering' || id === 'desired-next-step') el.tagName = 'INPUT';
  if (id === 'feedback-comment') el.tagName = 'TEXTAREA';
  byId.set(id, el);
});

const listeners = {};
const document = {
  activeElement: null,
  getElementById: (id) => byId.get(id) || null,
  createElement: (tag) => new Element(tag),
  createTextNode: (t) => new TextNode(t),
  querySelector: (sel) => document._matching(sel)[0] || null,
  querySelectorAll: (sel) => document._matching(sel),
  addEventListener: (type, handler) => { (listeners[type] = listeners[type] || []).push(handler); },
  removeEventListener: () => {},
  _matching: (sel) => {
    if (sel === '[data-copy="primary"]') return [copyButtons.primary];
    if (sel === '[data-copy="secondary"]') return [copyButtons.secondary];
    if (sel === '[data-copy="crm"]') return [copyButtons.crm];
    if (sel === '[data-check]') return checkBoxes;
    if (sel === '[data-copy]') return [copyButtons.primary, copyButtons.secondary, copyButtons.crm];
    return [];
  },
};

const copyButtons = {
  primary: (() => { const e = new Element('button'); e.dataset.copy = 'primary'; e.textContent = 'Copy response'; return e; })(),
  secondary: (() => { const e = new Element('button'); e.dataset.copy = 'secondary'; e.textContent = 'Copy other format'; return e; })(),
  crm: (() => { const e = new Element('button'); e.dataset.copy = 'crm'; e.textContent = 'Copy CRM note'; return e; })(),
};
const checkBoxes = ['de-identified', 'source-checked', 'no-conclusion', 'recipient-confirmed']
  .map((name) => { const e = new Element('input'); e.dataset.check = name; return e; });

const clipboardWrites = [];

const CATALOG = [
  { objection_id: '2.1', category: 'Risk Classification', title: 'How do we know your AI system is not classified as high-risk?' },
  { objection_id: '3.1', category: 'Penalties & Risk', title: 'Penalties can be EUR 35 million or 7% of global turnover' },
  { objection_id: '7.3', category: 'Deployer Obligations', title: 'Do we have to complete a Fundamental Rights Impact Assessment?' },
];

function result(overrides) {
  const base = {
    run_id: 'run-1',
    status: 'ready_for_ae_review',
    classification: {
      objection_id: '2.1',
      category: 'Risk Classification',
      match_score: 0.6,
      match_method: 'keywords',
      score_basis: 'text:2x3 = 6 (uncalibrated; not a probability)',
      score_is_calibrated: false,
    },
    response: {
      spoken: 'SPOKEN-CARD-TEXT',
      written: 'WRITTEN-CARD-TEXT with detail.',
      channel: 'both',
      primary: { channel: 'both', primary_label: 'Written follow-up', primary_text: 'WRITTEN-CARD-TEXT with detail.' },
      discovery_question: 'DISCOVERY-QUESTION?',
      next_step: 'NEXT-STEP',
      crm_note: 'CRM-NOTE',
    },
    sources: [
      {
        reference_id: 'EU-2024-1689-ART-6-ANNEX-III',
        instrument: 'Regulation (EU) 2024/1689 (Artificial Intelligence Act)',
        locator: 'Art 6(1), (2), (3) (classification rules); Annex III (high-risk use-case categories)',
        url: 'https://eur-lex.europa.eu/eli/reg/2024/1689/oj',
        as_of: '2026-09-22',
        verification: 'verified',
        verification_note: 'Read from the published act.',
        counsel_status: 'pending',
      },
      {
        reference_id: 'EU-2026-1744-ART-1-POINT-2',
        instrument: 'Regulation (EU) 2026/1744 (Digital Omnibus on AI)',
        locator: 'Art 1, point (2) (Article 2(2) replaced and Article 2(13) inserted)',
        url: 'https://eur-lex.europa.eu/eli/reg/2026/1744/oj',
        as_of: '2026-09-22',
        verification: 'unverified',
        verification_note: 'Counsel must confirm it before the card is used externally.',
        counsel_status: 'pending',
      },
    ],
    legal_notice: 'Sales enablement only; not legal advice.',
    knowledge_version: 'kb-test',
    quality: {
      publishable_for_review: true,
      counsel_status: 'pending',
      blocking_reasons: [],
      advisory_reasons: ['counsel_approval_pending', 'score_is_uncalibrated'],
      checks: [
        { check_id: 'spoken_length', passed: true, detail: 'ok' },
        { check_id: 'written_length', passed: true, detail: 'ok' },
      ],
      measured: { spoken_words: 37 },
      response_source: 'approved_card',
    },
    clarification: null,
    feedback_url: '/v1/objections/run-1/feedback',
  };
  return Object.assign(base, overrides || {});
}

const scenarios = { posts: [], fetches: [] };
let loginState = 'anonymous';

async function fakeFetch(url, options) {
  const opts = options || {};
  scenarios.fetches.push({
    url: String(url),
    method: opts.method || 'GET',
    csrf: Boolean(opts.headers && opts.headers['X-CSRF-Token']),
    idempotency: Boolean(opts.headers && opts.headers['Idempotency-Key']),
  });
  const json = (status, body) => ({ ok: status >= 200 && status < 300, status, json: async () => body });

  if (String(url) === '/v1/auth/me') {
    return loginState === 'in' ? json(200, { email: 'ae@example.com' }) : json(401, { code: 'UNAUTHORIZED' });
  }
  if (String(url) === '/v1/auth/login') {
    loginState = 'in';
    return json(200, { email: 'ae@example.com', csrf_token: 'csrf-1' });
  }
  if (String(url) === '/v1/catalog') return json(200, { cards: CATALOG });
  if (String(url).startsWith('/v1/objections?')) return json(200, { items: [] });
  if (String(url).startsWith('/v1/objections/')) {
    if (String(url).endsWith('/feedback')) return json(201, { feedback_id: 'f1' });
    return json(200, scenarios.lastResult);
  }
  if (String(url) === '/v1/objections' && opts.method === 'POST') {
    const body = JSON.parse(opts.body);
    scenarios.posts.push(body);
    if (scenarios.nextPostError) {
      const err = scenarios.nextPostError;
      scenarios.nextPostError = null;
      return json(err.status, { code: err.code, message: err.message });
    }
    const id = body.objection.class_override;
    if (id === '3.1') {
      const overridden = JSON.parse(JSON.stringify(scenarios.baseResult));
      overridden.classification.objection_id = '3.1';
      overridden.classification.category = 'Penalties & Risk';
      overridden.classification.match_method = 'override';
      overridden.classification.match_score = 1;
      scenarios.lastResult = overridden;
      return json(202, overridden);
    }
    if (id === '7.3') {
      const clarified = result({
        status: 'needs_human_review',
        classification: {
          objection_id: '', category: 'unresolved', match_score: 0.43, match_method: 'clarify',
          score_basis: 'text:1x3 = 3', score_is_calibrated: false,
        },
        response: {
          spoken: 'Which category is this?', written: 'No draft released.', channel: 'both',
          primary: { channel: 'both', primary_label: 'Written follow-up', primary_text: 'No draft released.' },
          discovery_question: 'Which category?', next_step: 'Pick one below.', crm_note: 'CRM-NOTE',
        },
        sources: [],
        clarification: { reason: 'weak_match', question: 'Which category?', hint: 'Pick one.', candidates: [] },
      });
      scenarios.lastResult = clarified;
      return json(202, clarified);
    }
    const channel = body.objection.channel || 'both';
    const shaped = JSON.parse(JSON.stringify(scenarios.baseResult));
    shaped.response.channel = channel;
    shaped.response.primary = channel === 'spoken'
      ? { channel: 'spoken', primary_label: 'Spoken response', primary_text: shaped.response.spoken }
      : { channel, primary_label: 'Written follow-up', primary_text: shaped.response.written };
    scenarios.lastResult = shaped;
    return json(202, shaped);
  }
  return json(404, { code: 'NOT_FOUND', message: 'missing route' });
}

const window = {
  scrollTo: () => {},
  crypto: { randomUUID: () => 'uuid-1' },
  addEventListener: document.addEventListener,
};

const context = {
  document,
  window,
  navigator: { clipboard: { writeText: async (t) => { clipboardWrites.push(t); } } },
  fetch: fakeFetch,
  crypto: window.crypto,
  setTimeout: (fn) => { fn(); return 0; },
  clearTimeout: () => {},
  console: { log: () => {}, warn: () => {}, error: () => {} },
  Promise,
  JSON,
  Object,
  Array,
  Number,
  String,
  Boolean,
  Math,
  Error,
  Promise,
};

context.globalThis = context;

function press(key, init) {
  const event = Object.assign(
    { key, defaultPrevented: false, preventDefault() { this.defaultPrevented = true; } },
    init || {}
  );
  event.target = event.target || document.activeElement;
  return Promise.all((listeners['keydown'] || []).map((h) => h(event))).then(() => event);
}

function submitForm(id) {
  return byId.get(id).dispatchEvent({ type: 'submit' });
}

function setValue(id, value) { byId.get(id).value = value; }

const results = {};

async function main() {
  const appPath = process.argv[2];
  const source = fs.readFileSync(appPath, 'utf8');
  scenarios.baseResult = result();

  const script = new vm.Script(source, { filename: 'app.js' });
  script.runInNewContext(context);
  await new Promise((resolve) => setImmediate(resolve));

  results.signedInAs = byId.get('account').textContent;
  results.loginPanelVisible = !byId.get('login-panel').classList.contains('hidden');

  // Sign in through the real form so the catalog and history load on the real path.
  setValue('email', 'ae@example.com');
  setValue('access-code', 'pilot-code');
  await submitForm('login-form');
  await new Promise((resolve) => setImmediate(resolve));
  results.signedInAs = byId.get('account').textContent;
  results.loginPanelHidden = byId.get('login-panel').classList.contains('hidden');
  results.loginPosted = scenarios.fetches.filter((f) => f.url === '/v1/auth/login' && f.method === 'POST').length;
  results.catalogOptions = byId.get('class-override').childNodes.length;
  results.catalogStatus = byId.get('catalog-status').textContent;

  // --- advertised focus shortcuts -----------------------------------------
  const focusKeys = { '/': 'objection', o: 'offering', n: 'desired-next-step', c: 'channel', k: 'class-override' };
  results.focusShortcuts = {};
  for (const [key, target] of Object.entries(focusKeys)) {
    document.activeElement = null;
    const ev = await press(key);
    results.focusShortcuts[key] = {
      focused: document.activeElement ? document.activeElement.id : null,
      expected: target,
      prevented: ev.defaultPrevented,
    };
  }

  // --- shortcuts must be inert while typing in a field --------------------
  results.shortcutsWhileTyping = {};
  for (const field of ['objection', 'persona', 'channel']) {
    document.activeElement = byId.get(field);
    const ev = await press('o');
    results.shortcutsWhileTyping[field] = {
      focused: document.activeElement.id,
      prevented: ev.defaultPrevented,
    };
  }

  // --- help dialog -------------------------------------------------------
  document.activeElement = byId.get('app-panel');
  const help = await press('?');
  results.helpOpened = byId.get('help-dialog').open;
  results.helpPrevented = help.defaultPrevented;
  await press('Escape');
  results.helpClosedByEscape = byId.get('help-dialog').open === false;

  // --- Ctrl+Enter submits ------------------------------------------------
  byId.get('app-panel').classList.remove('hidden');
  setValue('objection', 'How do we know this is not high-risk?');
  setValue('channel', 'both');
  setValue('class-override', '');
  setValue('market', 'IE');
  setValue('role', 'deployer');
  setValue('persona', 'compliance lead');
  setValue('offering', 'AI-assisted support');
  setValue('desired-next-step', 'annex iii session');
  const before = scenarios.posts.length;
  const ctrlEnter = await press('Enter', { ctrlKey: true });
  await new Promise((resolve) => setImmediate(resolve));
  const lastPostFetch = scenarios.fetches[scenarios.fetches.length - 1];
  results.ctrlEnter = {
    prevented: ctrlEnter.defaultPrevented,
    submitted: scenarios.posts.length - before,
    csrfHeader: lastPostFetch.csrf,
    idempotencyHeader: lastPostFetch.idempotency,
    body: scenarios.posts[scenarios.posts.length - 1],
  };

  // --- rendered result ---------------------------------------------------
  results.render = {
    heading: byId.get('result-heading').textContent,
    classification: byId.get('classification').textContent,
    matchScore: byId.get('match-score').textContent,
    scoreBasis: byId.get('score-basis').textContent,
    quality: byId.get('quality-banner').textContent,
    primaryHeading: byId.get('primary-heading').textContent,
    primaryText: byId.get('primary-text').textContent,
    secondaryHidden: byId.get('secondary-block').classList.contains('hidden'),
    secondaryHeading: byId.get('secondary-heading').textContent,
    secondaryText: byId.get('secondary-text').textContent,
    question: byId.get('question').textContent,
    nextStep: byId.get('next-step-output').textContent,
    crmNote: byId.get('crm-note').textContent,
    legalNotice: byId.get('legal-notice').textContent,
    resultHidden: byId.get('result').classList.contains('hidden'),
    noResultsHidden: byId.get('no-results').classList.contains('hidden'),
    emptyHidden: byId.get('empty-result').classList.contains('hidden'),
    checkboxesReset: checkBoxes.every((box) => box.checked === false),
  };
  results.render.sources = byId.get('sources').childNodes.map((node) => node.textContent);

  // --- channel: spoken only ---------------------------------------------
  setValue('channel', 'spoken');
  await press('Enter', { ctrlKey: true });
  await new Promise((resolve) => setImmediate(resolve));
  results.channelSpoken = {
    primaryHeading: byId.get('primary-heading').textContent,
    primaryText: byId.get('primary-text').textContent,
    secondaryHidden: byId.get('secondary-block').classList.contains('hidden'),
  };

  // --- channel: written only --------------------------------------------
  setValue('channel', 'written');
  await press('Enter', { ctrlKey: true });
  await new Promise((resolve) => setImmediate(resolve));
  results.channelWritten = {
    primaryHeading: byId.get('primary-heading').textContent,
    primaryText: byId.get('primary-text').textContent,
    secondaryHidden: byId.get('secondary-block').classList.contains('hidden'),
  };

  // --- class override ----------------------------------------------------
  setValue('class-override', '3.1');
  setValue('channel', 'both');
  await press('Enter', { ctrlKey: true });
  await new Promise((resolve) => setImmediate(resolve));
  results.classOverride = {
    body: scenarios.posts[scenarios.posts.length - 1].objection,
    classification: byId.get('classification').textContent,
  };

  // --- clarify result ----------------------------------------------------
  setValue('class-override', '7.3');
  await press('Enter', { ctrlKey: true });
  await new Promise((resolve) => setImmediate(resolve));
  results.clarify = {
    status: scenarios.lastResult.status,
    classification: byId.get('classification').textContent,
    heading: byId.get('result-heading').textContent,
    sourcesRendered: byId.get('sources').childNodes.length,
    noResultsHidden: byId.get('no-results').classList.contains('hidden'),
    requestStatus: byId.get('request-status').textContent,
  };

  // --- no-results state on 422 ------------------------------------------
  setValue('class-override', '');
  scenarios.nextPostError = {
    status: 422,
    code: 'UNSUPPORTED_OBJECTION',
    message: 'No approved objection card matched this objection. Choose a category.',
  };
  await press('Enter', { ctrlKey: true });
  await new Promise((resolve) => setImmediate(resolve));
  results.noResults = {
    visible: !byId.get('no-results').classList.contains('hidden'),
    resultHidden: byId.get('result').classList.contains('hidden'),
    emptyHidden: byId.get('empty-result').classList.contains('hidden'),
    heading: byId.get('result-heading').textContent,
    detail: byId.get('no-results-detail').textContent,
    requestStatus: byId.get('request-status').textContent,
    optionCount: byId.get('no-results-options').childNodes.length,
    optionLabels: byId.get('no-results-options').childNodes.map((n) => n.textContent),
    focusedTag: document.activeElement ? document.activeElement.tagName : null,
  };

  // --- choosing a candidate re-runs with the override -------------------
  const firstOption = byId.get('no-results-options').childNodes[0];
  await firstOption.dispatchEvent({ type: 'click' });
  await new Promise((resolve) => setImmediate(resolve));
  results.candidatePick = {
    overrideValue: byId.get('class-override').value,
    lastPostOverride: scenarios.posts[scenarios.posts.length - 1].objection.class_override,
    classification: byId.get('classification').textContent,
  };

  // --- r reloads history -------------------------------------------------
  const beforeHistory = scenarios.fetches.filter((f) => f.url.indexOf('/v1/objections?') === 0).length;
  document.activeElement = byId.get('app-panel');
  const reloadEvent = await press('r');
  await new Promise((resolve) => setImmediate(resolve));
  const afterHistory = scenarios.fetches.filter((f) => f.url.indexOf('/v1/objections?') === 0).length;
  results.historyReload = { delta: afterHistory - beforeHistory, prevented: reloadEvent.defaultPrevented };

  // --- r must be inert while typing in a field -------------------------
  document.activeElement = byId.get('persona');
  const beforeTypedReload = scenarios.fetches.filter(
    (f) => f.url.indexOf('/v1/objections?') === 0
  ).length;
  const typedReload = await press('r');
  await new Promise((resolve) => setImmediate(resolve));
  results.historyReloadWhileTyping = {
    delta:
      scenarios.fetches.filter((f) => f.url.indexOf('/v1/objections?') === 0).length -
      beforeTypedReload,
    prevented: typedReload.defaultPrevented,
  };

  // --- copy button -------------------------------------------------------
  await copyButtons.crm.dispatchEvent({ type: 'click' });
  results.clipboard = clipboardWrites.slice();

  results.htmlViolations = htmlViolations;
  results.hasKeyboardListener = (listeners['keydown'] || []).length > 0;

  process.stdout.write(JSON.stringify(results));
}

main().catch((error) => {
  process.stdout.write(JSON.stringify({ fatal: String(error && error.stack ? error.stack : error) }));
  process.exitCode = 1;
});
"""

HARNESS = Path(__file__).parent / "_keyboard_ui_harness.js"


@pytest.fixture(scope="module")
def harness(tmp_path_factory) -> Path:
    _require_node()
    path = tmp_path_factory.mktemp("keyboard-ui") / "harness.js"
    path.write_text(DOM_SHIM, encoding="utf-8")
    return path


@pytest.fixture(scope="module")
def ui(harness) -> dict:
    completed = subprocess.run(
        [NODE, str(harness), str(APP_JS)],
        capture_output=True,
        text=True,
        timeout=60,
        cwd=str(REPO_ROOT),
    )
    assert completed.returncode == 0, completed.stderr or completed.stdout
    payload = json.loads(completed.stdout)
    assert "fatal" not in payload, payload["fatal"]
    return payload


def test_harness_drives_the_real_app(ui: dict):
    assert ui["hasKeyboardListener"] is True
    assert ui["signedInAs"] == "Signed in as ae@example.com"


def test_login_form_signs_in_and_unlocks_the_workspace(ui: dict):
    assert ui["loginPosted"] == 1
    assert ui["loginPanelHidden"] is True
    assert ui["signedInAs"] == "Signed in as ae@example.com"


# --- advertised shortcuts ------------------------------------------------- #


def test_catalog_populates_the_category_override(ui: dict):
    assert ui["catalogOptions"] == 4  # "Let the Copilot match" plus three cards
    assert ui["catalogStatus"] == "3 approved categories loaded."


@pytest.mark.parametrize(
    ("key", "target"),
    [("/", "objection"), ("o", "offering"), ("n", "desired-next-step"), ("c", "channel"), ("k", "class-override")],
)
def test_advertised_focus_shortcuts_work(ui: dict, key: str, target: str):
    observed = ui["focusShortcuts"][key]
    assert observed["focused"] == observed["expected"] == target
    assert observed["prevented"] is True


@pytest.mark.parametrize("field", ["objection", "persona", "channel"])
def test_single_letter_shortcuts_do_not_fire_while_typing(ui: dict, field: str):
    observed = ui["shortcutsWhileTyping"][field]
    assert observed["focused"] == field
    assert observed["prevented"] is False


def test_history_reload_is_inert_while_typing(ui: dict):
    assert ui["historyReloadWhileTyping"]["delta"] == 0
    assert ui["historyReloadWhileTyping"]["prevented"] is False


def test_question_mark_opens_help_and_escape_closes_it(ui: dict):
    assert ui["helpOpened"] is True
    assert ui["helpPrevented"] is True
    assert ui["helpClosedByEscape"] is True


def test_ctrl_enter_submits_the_form_with_csrf_and_idempotency(ui: dict):
    assert ui["ctrlEnter"]["prevented"] is True
    assert ui["ctrlEnter"]["submitted"] == 1
    assert ui["ctrlEnter"]["csrfHeader"] is True
    assert ui["ctrlEnter"]["idempotencyHeader"] is True
    body = ui["ctrlEnter"]["body"]
    assert body["objection"]["text"] == "How do we know this is not high-risk?"
    assert body["objection"]["channel"] == "both"
    assert "class_override" not in body["objection"]
    assert body["context"] == {
        "market": "IE",
        "role": "deployer",
        "persona": "compliance lead",
        "offering": "AI-assisted support",
        "desired_next_step": "annex iii session",
    }


def test_r_reloads_history(ui: dict):
    assert ui["historyReload"]["delta"] == 1
    assert ui["historyReload"]["prevented"] is True


# --- channel behaviour ---------------------------------------------------- #


def test_both_channel_shows_written_as_primary_and_spoken_as_secondary(ui: dict):
    render = ui["render"]
    assert render["primaryHeading"] == "Written follow-up"
    assert render["primaryText"].startswith("WRITTEN-CARD-TEXT")
    assert render["secondaryHidden"] is False
    assert render["secondaryHeading"] == "Spoken response"
    assert render["secondaryText"] == "SPOKEN-CARD-TEXT"


def test_spoken_channel_hides_the_written_block(ui: dict):
    assert ui["channelSpoken"]["primaryHeading"] == "Spoken response"
    assert ui["channelSpoken"]["primaryText"] == "SPOKEN-CARD-TEXT"
    assert ui["channelSpoken"]["secondaryHidden"] is True


def test_written_channel_keeps_the_written_block_primary(ui: dict):
    assert ui["channelWritten"]["primaryHeading"] == "Written follow-up"
    assert ui["channelWritten"]["primaryText"].startswith("WRITTEN-CARD-TEXT")
    assert ui["channelWritten"]["secondaryHidden"] is True


# --- override, clarify, no-results ---------------------------------------- #


def test_class_override_is_sent_when_selected(ui: dict):
    assert ui["classOverride"]["body"]["class_override"] == "3.1"
    assert ui["classOverride"]["classification"].startswith("3.1")


def test_clarify_result_releases_no_card_content(ui: dict):
    clarify = ui["clarify"]
    assert clarify["status"] == "needs_human_review"
    assert clarify["classification"] == "Unresolved - no category selected"
    assert clarify["heading"] == "Needs human review"
    assert clarify["sourcesRendered"] == 0
    assert clarify["noResultsHidden"] is True
    assert "category" in clarify["requestStatus"].lower()


def test_no_results_state_is_real(ui: dict):
    no_results = ui["noResults"]
    assert no_results["visible"] is True
    assert no_results["resultHidden"] is True
    assert no_results["emptyHidden"] is True
    assert no_results["heading"] == "No approved card matched"
    assert "No approved objection card matched" in no_results["detail"]
    assert no_results["optionCount"] == 3
    assert no_results["optionLabels"][0].startswith("2.1")
    assert no_results["focusedTag"] == "BUTTON"


def test_choosing_a_candidate_reruns_with_the_override(ui: dict):
    assert ui["candidatePick"]["overrideValue"] == "2.1"
    assert ui["candidatePick"]["lastPostOverride"] == "2.1"
    assert ui["candidatePick"]["classification"].startswith("2.1")


# --- rendering ------------------------------------------------------------ #


def test_result_render_populates_every_region(ui: dict):
    render = ui["render"]
    assert render["resultHidden"] is False
    assert render["noResultsHidden"] is True
    assert render["emptyHidden"] is True
    assert render["heading"] == "Draft ready for your review"
    assert render["classification"] == "2.1 - Risk Classification"
    assert render["question"] == "DISCOVERY-QUESTION?"
    assert render["nextStep"] == "NEXT-STEP"
    assert render["crmNote"] == "CRM-NOTE"
    assert "not legal advice" in render["legalNotice"]
    assert render["checkboxesReset"] is True


def test_match_score_is_labelled_uncalibrated(ui: dict):
    assert ui["render"]["matchScore"] == "Match score 0.60 (keywords)"
    basis = ui["render"]["scoreBasis"]
    assert "Uncalibrated ranking signal, not a probability." in basis
    assert "text:2x3 = 6" in basis
    assert "%" not in ui["render"]["matchScore"]


def test_quality_banner_reports_the_measured_checks(ui: dict):
    quality = ui["render"]["quality"]
    assert "2/2 content checks passed" in quality
    assert "counsel_approval_pending" in quality
    assert "score_is_uncalibrated" in quality


def test_source_pinpoint_is_displayed(ui: dict):
    rendered = "\n".join(ui["render"]["sources"])
    assert "Art 6(1), (2), (3) (classification rules)" in rendered
    assert "Annex III (high-risk use-case categories)" in rendered
    assert "Art 1, point (2) (Article 2(2) replaced" in rendered
    assert "EU-2024-1689-ART-6-ANNEX-III" in rendered
    assert "EU-2026-1744-ART-1-POINT-2" in rendered
    assert "Regulation (EU) 2026/1744 (Digital Omnibus on AI)" in rendered
    assert "Counsel status: pending" in rendered
    # The state is rendered as a plain-English gloss, not a bare word: an AE
    # cannot act on "unverified" or "contested" without knowing which is which.
    assert "Pinpoint: not confirmed against the consolidated text" in rendered
    assert "Counsel must confirm" in rendered
    assert "As of: 2026-09-22" in rendered


def test_contested_pinpoints_are_explained_not_just_named(ui: dict):
    """`contested` means review found it wrong and corrected it.

    Rendering the bare state name would read like a softer `unverified` and
    understate what is known about it.
    """
    rendered = "\n".join(ui["render"]["sources"])
    assert "Pinpoint: reviewed this citation inconsistent" not in rendered  # sanity
    if "contested" in rendered:
        raise AssertionError("the raw state name leaked into the UI")
    glosses = {
        "Pinpoint: checked against the amending act's text",
        "Pinpoint: not confirmed against the consolidated text",
        "Pinpoint: review found this citation inconsistent with the amending act",
    }
    assert any(gloss in rendered for gloss in glosses)


def test_copy_button_writes_the_rendered_text(ui: dict):
    assert ui["clipboard"] == ["CRM-NOTE"]


def test_app_js_never_touched_an_html_sink_at_runtime(ui: dict):
    assert ui["htmlViolations"] == []


def test_node_reports_no_syntax_error():
    _require_node()
    completed = subprocess.run(
        [NODE, "--check", str(APP_JS)], capture_output=True, text=True, timeout=60
    )
    assert completed.returncode == 0, completed.stderr


# --------------------------------------------------------------------------- #
# Packaging: the assets have to survive a non-editable install
# --------------------------------------------------------------------------- #


def test_web_root_ships_every_asset_the_server_serves():
    from orchestrator.web_app import WEB_ROOT

    assert WEB_ROOT == REPO_ROOT / "web"
    for name in ("index.html", "app.js", "styles.css"):
        assert (WEB_ROOT / name).is_file(), name


def test_pyproject_ships_the_web_assets_and_eval_data_as_package_data():
    pyproject = (REPO_ROOT / "pyproject.toml").read_text(encoding="utf-8")
    package_data = pyproject.split("[tool.setuptools.package-data]", 1)[1]
    package_data = package_data.split("[tool.", 1)[0]
    assert 'web = [' in package_data
    for asset in ("index.html", "app.js", "styles.css"):
        assert f'"{asset}"' in package_data, asset
    # The eval package reads these at import time; a wheel without them cannot import.
    assert '"orchestrator.evals" = [' in package_data
    assert '"*.json"' in package_data
    # `orchestrator/compliance_checker.py` reads legal/ai-act-excerpts.json at
    # import time, so legal must be a shipped package too. This was found by
    # actually installing the wheel, not by reading pyproject.
    assert "legal = [" in package_data
    packages_find = pyproject.split("[tool.setuptools.packages.find]", 1)[1]
    packages_find = packages_find.split("[tool.", 1)[0]
    assert '"legal*"' in packages_find
    assert '"web*"' in packages_find


def test_every_json_read_at_import_time_is_a_committed_file():
    """Import-time data that is not committed is a runtime failure on a clean checkout.

    These are read during `import orchestrator`, so a missing or renamed file
    breaks the package rather than one code path.
    """
    for relative in (
        "orchestrator/evals/taxonomy.json",
        "orchestrator/evals/adversarial_fixtures.json",
        "orchestrator/evals/out_of_scope_probes.json",
        "legal/ai-act-excerpts.json",
    ):
        assert (REPO_ROOT / relative).is_file(), relative


def test_requirements_and_pyproject_declare_the_same_runtime_dependencies():
    """requirements.txt and pyproject are both installable; they must not drift."""
    pyproject = (REPO_ROOT / "pyproject.toml").read_text(encoding="utf-8").replace("\r\n", "\n")
    # The runtime dependency list is the first `dependencies = [` block, which is the
    # one inside [project]; the optional extras come later.
    start = pyproject.index("dependencies = [")
    declared = pyproject[start:].split("\n]", 1)[0]
    def normalise(line: str) -> str:
        return re.sub(r"\s+", "", line).strip('",')

    project_deps = {
        normalise(line) for line in declared.splitlines() if line.strip().startswith('"')
    }
    requirements = (REPO_ROOT / "requirements.txt").read_text(encoding="utf-8")
    requirement_deps = {
        normalise(line)
        for line in requirements.splitlines()
        if line.strip() and not line.strip().startswith("#")
    }
    assert project_deps == requirement_deps, sorted(project_deps ^ requirement_deps)
    for pin in ("asyncpg", "defusedxml", "pydantic"):
        assert any(item.startswith(pin) for item in requirement_deps), pin


def test_github_actions_are_pinned_to_commit_shas():
    """A tag is a mutable name; a commit is not.

    An action referenced by tag executes with this repository's token, so a
    re-pointed or compromised upstream release is a supply-chain foothold. The
    pin table lives in a script and is re-verified against the GitHub API when a
    SHA changes, so this asserts the workflows are actually pinned and that the
    script still passes on them.
    """
    import importlib.util
    import re

    workflows = REPO_ROOT / ".github" / "workflows"
    references = []
    for path in sorted(workflows.glob("*.yml")):
        for action, ref in re.findall(r"uses:\s*([\w.-]+/[\w.-]+)@(\S+)", path.read_text(encoding="utf-8")):
            references.append((path.name, action, ref))
    assert references, "expected at least one action reference"
    for filename, action, ref in references:
        assert re.fullmatch(r"[0-9a-f]{40}", ref), (
            f"{filename}: {action} is not pinned to a commit SHA"
        )

    spec = importlib.util.spec_from_file_location(
        "pin_actions", REPO_ROOT / ".github" / "scripts" / "pin_actions.py"
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    assert module.main(write=False) == 0, "pin_actions.py reports drifted references"
    for action, (tag, sha) in module.PINNED.items():
        assert re.fullmatch(r"[0-9a-f]{40}", sha), action
        assert tag.startswith("v"), f"{action}: keep the major tag in the table"


def test_the_hash_pinned_lock_covers_every_runtime_dependency():
    """The lock is what a reproducible deploy installs, so it must be complete.

    A lock that silently omits a dependency is worse than no lock: it reads as
    reproducibility it does not deliver.
    """
    lock = (REPO_ROOT / "requirements.lock").read_text(encoding="utf-8")
    requirements = (REPO_ROOT / "requirements.txt").read_text(encoding="utf-8")
    assert "--hash=sha256:" in lock, "the lock must be hash-pinned"
    # One pinned stanza per resolved distribution.
    pinned = {
        name.lower().replace("_", "-") for name in re.findall(r"^([A-Za-z0-9._-]+)==", lock, re.MULTILINE)
    }
    assert len(pinned) == len(re.findall(r"^([A-Za-z0-9._-]+)==", lock, re.MULTILINE)), (
        "duplicate stanza in the lock"
    )
    for name in re.findall(r"^([A-Za-z0-9._-]+)[><=]", requirements, re.MULTILINE):
        # PEP 503 normalisation: the lock may spell a project differently.
        assert name.lower().replace("_", "-") in pinned, (
            f"{name} is in requirements.txt but not pinned in the lock"
        )
    # The header records how it was produced, so a reader can reproduce it.
    assert "pip-compile --generate-hashes" in lock


def test_the_secret_scan_allowlist_is_shape_scoped_not_file_scoped():
    """A gate that accepts a whole file accepts a pasted key in that file.

    Two shapes are sanctioned: a provider env-var *name* in models.py, and an
    Action *commit SHA* in the pin table. Both are genuinely what they look
    like, and both look exactly like credentials to a scanner. Everything else
    in those files must still fail.
    """
    import importlib.util

    spec = importlib.util.spec_from_file_location(
        "secret_scan_postprocess",
        REPO_ROOT / ".github" / "scripts" / "secret_scan_postprocess.py",
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)

    pin_report = {
        "results": {
            ".github/scripts/pin_actions.py": [
                {"line_number": 30, "type": "Hex High Entropy String"}
            ]
        }
    }
    assert module.real_findings(pin_report, REPO_ROOT) == [], (
        "a real Action commit SHA in the pin table must be allowlisted"
    )

    # The env-var name shape is allowlisted; the same line with a real secret is not.
    models = (REPO_ROOT / "orchestrator" / "models.py").read_text(encoding="utf-8").splitlines()
    key_line = next(
        index for index, line in enumerate(models) if "API_KEY" in line and "=" not in line
    )
    reference = {
        "results": {
            "orchestrator/models.py": [
                {"line_number": key_line + 1, "type": "Secret Keyword"}
            ]
        }
    }
    assert module.real_findings(reference, REPO_ROOT) == []

    probe_dir = REPO_ROOT / "orchestrator" / ".tmp_credential_probe"
    probe_dir.mkdir(exist_ok=True)
    try:
        # Same file suffix, so the file-based lookup applies, but the line is a
        # credential. The allowlist must not rescue it.
        (probe_dir / "models.py").write_text(
            '    "groq_api_key": "sk-live-NOTAREALKEY1234567890"\n', encoding="utf-8"
        )
        credential = {
            "results": {
                "orchestrator/.tmp_credential_probe/models.py": [
                    {"line_number": 1, "type": "Secret Keyword"}
                ]
            }
        }
        assert module.real_findings(credential, REPO_ROOT), (
            "a credential pasted into an allowlisted file must still fail the gate"
        )
    finally:
        shutil.rmtree(probe_dir, ignore_errors=True)


def test_the_allowlist_script_holds_no_credential_shaped_literal():
    """The script that defines the allowlist must not match the allowlist.

    Its first version reproduced the env-var pattern verbatim in its own
    docstring, and the scanner flagged the file that exists to explain the
    scanner. A test now keeps that from recurring: the pattern is documented,
    not demonstrated.
    """
    import importlib.util

    spec = importlib.util.spec_from_file_location(
        "secret_scan_postprocess",
        REPO_ROOT / ".github" / "scripts" / "secret_scan_postprocess.py",
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    # The behavioural guarantee: this file is not allowlisted, so a
    # credential-shaped literal in it -- which is what the first version's
    # docstring contained -- is reported rather than excused.
    own = {
        "results": {
            ".github/scripts/secret_scan_postprocess.py": [
                {"line_number": 10, "type": "Secret Keyword"}
            ]
        }
    }
    assert module.real_findings(own, REPO_ROOT) != []
    assert not any(
        name.endswith("secret_scan_postprocess.py")
        for name in (
            module.ENV_NAME_FILE_SUFFIX,
            module.ACTION_PIN_FILE_SUFFIX,
            module.BASE_COMMIT_FILE_SUFFIX,
        )
    ), "the allowlist script must not allowlist itself"


def test_the_console_entry_point_is_declared():
    pyproject = (REPO_ROOT / "pyproject.toml").read_text(encoding="utf-8")
    scripts = pyproject.split("[project.scripts]", 1)[1].split("[tool.", 1)[0]
    assert "agentic-gtm-copilot = \"orchestrator.web_app:main\"" in scripts



def test_the_secret_scan_allows_trace_digests_but_not_credentials_in_traces():
    """Published demo traces hold *_sha256 content digests; nothing else is excused."""
    import importlib.util

    spec = importlib.util.spec_from_file_location(
        "secret_scan_postprocess",
        REPO_ROOT / ".github" / "scripts" / "secret_scan_postprocess.py",
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)

    trace = REPO_ROOT / "site" / "traces" / "harbourline-scripted-naive.json"
    lines = trace.read_text(encoding="utf-8").splitlines()
    digest_lines = [
        index + 1 for index, line in enumerate(lines) if module.TRACE_DIGEST.match(line)
    ]
    assert digest_lines, "the demo trace should carry sha256 digests"
    report = {
        "results": {
            "site/traces/harbourline-scripted-naive.json": [
                {"line_number": number, "type": "Hex High Entropy String"}
                for number in digest_lines
            ]
        }
    }
    assert module.real_findings(report, REPO_ROOT) == []

    probe = REPO_ROOT / "site" / "traces" / "_credential_probe.json"
    try:
        probe.write_text(
            '{\n  "api_key": "sk-live-NOTAREALKEY1234567890"\n}\n', encoding="utf-8"
        )
        credential = {
            "results": {
                "site/traces/_credential_probe.json": [
                    {"line_number": 2, "type": "Secret Keyword"}
                ]
            }
        }
        assert module.real_findings(credential, REPO_ROOT), (
            "a credential in a trace file must still fail the gate"
        )
    finally:
        probe.unlink(missing_ok=True)


def test_the_secret_scan_allows_the_baseline_commit_sha_only():
    """A recorded git SHA in the firewall baseline is not a secret.

    Any other line in that file still fails the gate.
    """
    import importlib.util

    spec = importlib.util.spec_from_file_location(
        "secret_scan_postprocess",
        REPO_ROOT / ".github" / "scripts" / "secret_scan_postprocess.py",
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)

    baseline = REPO_ROOT / "evals" / "firewall-dev" / "baseline.json"
    lines = baseline.read_text(encoding="utf-8").splitlines()
    commit_lines = [
        index + 1 for index, line in enumerate(lines) if module.BASE_COMMIT.match(line)
    ]
    assert commit_lines
    report = {
        "results": {
            "evals/firewall-dev/baseline.json": [
                {"line_number": number, "type": "Hex High Entropy String"}
                for number in commit_lines
            ]
        }
    }
    assert module.real_findings(report, REPO_ROOT) == []

    other = {
        "results": {
            "evals/firewall-dev/baseline.json": [
                {"line_number": 1, "type": "Hex High Entropy String"}
            ]
        }
    }
    assert module.real_findings(other, REPO_ROOT)


def test_the_secret_scan_allows_the_public_model_revision_only():
    """The shipped model pin is a public git SHA, not a credential.

    The allowlist is the assignment and that model's snapshot_download line.
    A different line in the same file still fails.
    """
    import importlib.util

    spec = importlib.util.spec_from_file_location(
        "secret_scan_postprocess",
        REPO_ROOT / ".github" / "scripts" / "secret_scan_postprocess.py",
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)

    for name in (
        "orchestrator/firewall/entailment.py",
        "README.md",
        "pyproject.toml",
    ):
        text = (REPO_ROOT / name).read_text(encoding="utf-8").splitlines()
        hits = [
            index + 1
            for index, line in enumerate(text)
            if module.NLI_REVISION_PIN.search(line)
        ]
        assert hits, name
        report = {
            "results": {
                name: [
                    {"line_number": number, "type": "Hex High Entropy String"}
                    for number in hits
                ]
            }
        }
        assert module.real_findings(report, REPO_ROOT) == [], name

    other = {
        "results": {
            "orchestrator/firewall/entailment.py": [
                {"line_number": 1, "type": "Hex High Entropy String"}
            ]
        }
    }
    assert module.real_findings(other, REPO_ROOT)

    probe = REPO_ROOT / "orchestrator" / "firewall" / "_revision_probe.py"
    try:
        probe.write_text('token = "sk-live-NOTAREALKEY1234567890"\n', encoding="utf-8")
        credential = {
            "results": {
                "orchestrator/firewall/_revision_probe.py": [
                    {"line_number": 1, "type": "Secret Keyword"}
                ]
            }
        }
        assert module.real_findings(credential, REPO_ROOT)
    finally:
        probe.unlink(missing_ok=True)
