"use strict";

/*
 * Objection Copilot pilot UI.
 *
 * Rendering rules this file must keep:
 *   1. Every value that came from the API is written with textContent. No innerHTML,
 *      no insertAdjacentHTML, no document.write, no template strings into markup.
 *   2. No inline script and no inline event handlers; the page loads this file with a
 *      strict CSP, so anything else would not run anyway.
 *   3. The whole flow is reachable from the keyboard. Candidate pickers and copy
 *      buttons are real <button> elements, and every shortcut below is advertised in
 *      the help dialog in index.html.
 */

const state = {
  csrf: "",
  runId: "",
  lastResponse: null,
  channel: "both",
  catalog: [],
};

const SHORTCUT_TARGETS = {
  "/": "objection",
  o: "offering",
  n: "desired-next-step",
  c: "channel",
  k: "class-override",
};

const $ = (id) => document.getElementById(id);
// Single-key shortcuts must never steal a keystroke from a field the AE is typing in.
// Reach those fields with Tab, which is why every shortcut in the help dialog also has
// a visible label next to its input.
const isTextEntry = (element) =>
  !!element &&
  (element.tagName === "INPUT" || element.tagName === "TEXTAREA" || element.tagName === "SELECT");

const jsonHeaders = (write = false) => {
  const headers = { "Content-Type": "application/json" };
  if (write && state.csrf) headers["X-CSRF-Token"] = state.csrf;
  return headers;
};

const request = async (url, options = {}) => {
  const response = await fetch(url, { credentials: "same-origin", ...options });
  let data = {};
  try {
    data = await response.json();
  } catch (_) {
    data = {};
  }
  if (!response.ok) {
    const error = new Error(data.message || "Request failed");
    error.code = data.code || "";
    error.status = response.status;
    throw error;
  }
  return data;
};

const setStatus = (id, message, error = false) => {
  const element = $(id);
  element.textContent = message;
  element.classList.toggle("is-error", Boolean(error));
};

const newIdempotencyKey = () => {
  if (window.crypto && crypto.randomUUID) return crypto.randomUUID();
  return `${Date.now()}-${Math.random().toString(16).slice(2)}`;
};

const clearNode = (node) => {
  while (node.firstChild) node.removeChild(node.firstChild);
};

const showApp = (email) => {
  $("login-panel").classList.add("hidden");
  $("app-panel").classList.remove("hidden");
  $("account").textContent = `Signed in as ${email}`;
  $("objection").focus();
  loadCatalog();
  loadHistory();
};

const showLogin = () => {
  $("app-panel").classList.add("hidden");
  $("login-panel").classList.remove("hidden");
  $("account").textContent = "";
};

const populateOverride = (cards) => {
  const select = $("class-override");
  clearNode(select);
  const auto = document.createElement("option");
  auto.value = "";
  auto.textContent = "Let the Copilot match";
  select.appendChild(auto);
  cards.forEach((card) => {
    const option = document.createElement("option");
    option.value = card.objection_id;
    option.textContent = `${card.objection_id} - ${card.category}`;
    select.appendChild(option);
  });
  select.value = "";
};

const loadCatalog = async () => {
  try {
    const data = await request("/v1/catalog");
    state.catalog = data.cards || [];
    populateOverride(state.catalog);
    $("catalog-status").textContent = `${state.catalog.length} approved categories loaded.`;
  } catch (error) {
    $("catalog-status").textContent = `Categories unavailable: ${error.message}`;
  }
};

const renderSources = (sources) => {
  const container = $("sources");
  clearNode(container);
  sources.forEach((source) => {
    const card = document.createElement("div");
    card.className = "source";

    const heading = document.createElement("p");
    heading.className = "source-title";
    heading.textContent = source.instrument;

    const link = document.createElement("a");
    link.href = source.url;
    link.target = "_blank";
    link.rel = "noreferrer noopener";
    link.textContent = source.locator;

    const detail = document.createElement("p");
    detail.className = "source-detail";
    detail.textContent = [
      `Reference: ${source.reference_id}`,
      `As of: ${source.as_of}`,
      `Counsel status: ${source.counsel_status}`,
      `Pinpoint: ${PINPOINT_GLOSS[source.verification] || source.verification}`,
    ].join(" | ");

    const note = document.createElement("p");
    note.className = "source-note";
    note.textContent = source.verification_note;

    card.append(heading, link, detail, note);
    container.appendChild(card);
  });
};

const renderQuality = (result) => {
  const quality = result.quality;
  const banner = $("quality-banner");
  const failed = quality.checks.filter((check) => !check.passed);
  if (!quality.publishable_for_review || result.status === "needs_human_review") {
    const reasons = quality.blocking_reasons.join(", ");
    banner.textContent =
      `Needs human review - ${reasons || result.status}.` +
      `${quality.advisory_reasons.length ? ` Advisory: ${quality.advisory_reasons.join(", ")}.` : ""}`;
    banner.classList.add("is-warning");
  } else {
    const passed = quality.checks.length - failed.length;
    banner.textContent =
      `${passed}/${quality.checks.length} content checks passed.` +
      ` Advisory: ${quality.advisory_reasons.join(", ")}.`;
    banner.classList.remove("is-warning");
  }
};

const renderPrimary = (response) => {
  const primary = response.primary;
  $("primary-heading").textContent = primary.primary_label;
  $("primary-text").textContent = primary.primary_text;
  const copyPrimary = document.querySelector('[data-copy="primary"]');
  copyPrimary.textContent = `Copy ${primary.primary_label.toLowerCase()}`;

  const showSecondary = response.channel === "both";
  $("secondary-block").classList.toggle("hidden", !showSecondary);
  if (showSecondary) {
    const secondary = primary.primary_label === "Spoken response" ? "written" : "spoken";
    const secondaryLabel = secondary === "spoken" ? "Spoken response" : "Written follow-up";
    $("secondary-heading").textContent = secondaryLabel;
    $("secondary-text").textContent = response[secondary];
    document.querySelector('[data-copy="secondary"]').textContent =
      `Copy ${secondaryLabel.toLowerCase()}`;
  }
};

const renderResult = (result) => {
  state.runId = result.run_id;
  state.lastResponse = result;
  state.channel = result.response.channel;

  $("empty-result").classList.add("hidden");
  $("no-results").classList.add("hidden");
  $("result").classList.remove("hidden");
  $("result-heading").textContent =
    result.status === "ready_for_ae_review" ? "Draft ready for your review" : "Needs human review";

  const classification = result.classification;
  $("classification").textContent = classification.objection_id
    ? `${classification.objection_id} - ${classification.category}`
    : "Unresolved - no category selected";
  $("match-score").textContent = `Match score ${classification.match_score.toFixed(
    2
  )} (${classification.match_method})`;
  $("score-basis").textContent = `Uncalibrated ranking signal, not a probability. ${classification.score_basis}`;

  renderQuality(result);
  renderPrimary(result.response);
  $("question").textContent = result.response.discovery_question;
  $("next-step-output").textContent = result.response.next_step;
  $("crm-note").textContent = result.response.crm_note;
  $("legal-notice").textContent =
    `${result.legal_notice} Knowledge version: ${result.knowledge_version}.`;
  renderSources(result.sources);

  document.querySelectorAll("[data-check]").forEach((box) => {
    box.checked = false;
  });
  $("feedback-status").textContent = "";
  $("feedback-comment").value = "";
};

const renderCandidates = (options, focusFirst) => {
  const container = $("no-results-options");
  clearNode(container);
  options.forEach((option) => {
    const button = document.createElement("button");
    button.type = "button";
    button.className = "candidate";
    button.textContent = option.label;
    button.addEventListener("click", () => {
      $("class-override").value = option.objection_id;
      $("no-results").classList.add("hidden");
      $("objection").focus();
      prepare();
    });
    container.appendChild(button);
  });
  if (focusFirst && container.firstChild) container.firstChild.focus();
};

const showNoResults = (message) => {
  $("empty-result").classList.add("hidden");
  $("result").classList.add("hidden");
  $("no-results").classList.remove("hidden");
  $("result-heading").textContent = "No approved card matched";
  $("no-results-detail").textContent = message;
  const options = state.catalog.length
    ? state.catalog.map((card) => ({
        objection_id: card.objection_id,
        label: `${card.objection_id} - ${card.category}`,
      }))
    : [];
  renderCandidates(options, true);
};

const loadHistory = async () => {
  try {
    const data = await request("/v1/objections?limit=10");
    const list = $("history");
    clearNode(list);
    if (!data.items.length) {
      $("history").textContent = "No objection runs yet.";
      return;
    }
    data.items.forEach((item) => {
      const row = document.createElement("button");
      row.type = "button";
      row.className = "history-item secondary";
      const label = item.objection_id ? `${item.objection_id} - ` : "Unresolved - ";
      row.textContent = `${label}${item.status}${item.created_at ? ` - ${item.created_at}` : ""}`;
      row.addEventListener("click", async () => {
        try {
          const result = await request(`/v1/objections/${item.run_id}`);
          renderResult(result);
          window.scrollTo({ top: 0, behavior: "smooth" });
        } catch (error) {
          setStatus("request-status", error.message, true);
        }
      });
      list.appendChild(row);
    });
  } catch (error) {
    $("history").textContent = error.message;
  }
};

// The pre-send checklist travels with the run so the pilot review can see
// which step actually gets skipped. Sending it costs nothing; storing nothing
// would make the four checkboxes decoration.
const collectReviewChecks = () => {
  const checks = {};
  document.querySelectorAll("[data-check]").forEach((box) => {
    checks[box.dataset.check] = box.checked;
  });
  return checks;
};

const buildRequestBody = () => {
  const override = $("class-override").value;
  return {
    objection: {
      text: $("objection").value,
      channel: $("channel").value,
      ...(override ? { class_override: override } : {}),
      review_checks: collectReviewChecks(),
    },
    context: {
      market: $("market").value,
      role: $("role").value,
      persona: $("persona").value,
      offering: $("offering").value,
      desired_next_step: $("desired-next-step").value,
    },
  };
};

const prepare = async () => {
  setStatus("request-status", "Preparing response...");
  const headers = { ...jsonHeaders(true), "Idempotency-Key": newIdempotencyKey() };
  try {
    const result = await request("/v1/objections", {
      method: "POST",
      headers,
      body: JSON.stringify(buildRequestBody()),
    });
    renderResult(result);
    setStatus(
      "request-status",
      result.status === "ready_for_ae_review"
        ? "Draft ready. Review the source pinpoint and next step before using it."
        : "No draft released. Choose a category to continue."
    );
  } catch (error) {
    if (error.status === 422 && error.code === "UNSUPPORTED_OBJECTION") {
      showNoResults(error.message);
      setStatus("request-status", "No approved card matched. Pick a category to continue.");
      return;
    }
    setStatus("request-status", error.message, true);
  }
};

$("login-form").addEventListener("submit", async (event) => {
  event.preventDefault();
  setStatus("login-status", "Signing in...");
  try {
    const data = await request("/v1/auth/login", {
      method: "POST",
      headers: jsonHeaders(),
      body: JSON.stringify({ email: $("email").value, access_code: $("access-code").value }),
    });
    state.csrf = data.csrf_token;
    showApp(data.email);
  } catch (error) {
    setStatus("login-status", error.message, true);
  }
});

$("objection-form").addEventListener("submit", async (event) => {
  event.preventDefault();
  await prepare();
});

$("feedback-form").addEventListener("submit", async (event) => {
  event.preventDefault();
  if (!state.runId) return;
  const rating = Number($("rating").value);
  try {
    await request(`/v1/objections/${state.runId}/feedback`, {
      method: "POST",
      headers: jsonHeaders(true),
      body: JSON.stringify({
        rating,
        helpful: rating >= 4,
        used_response: state.channel,
        comment: $("feedback-comment").value,
      }),
    });
    setStatus("feedback-status", "Feedback recorded.");
  } catch (error) {
    setStatus("feedback-status", error.message, true);
  }
});

const COPY_LABELS = { primary: "Copy response", secondary: "Copy other format", crm: "Copy CRM note" };

// A bare state name is not something an account executive can act on.
// "contested" in particular means review found this citation wrong and
// corrected it, and nobody has checked the correction — which is a very
// different thing from "unverified", and must not read like it.
const PINPOINT_GLOSS = {
  verified: "checked against the amending act's text (counsel still to confirm)",
  unverified: "not confirmed against the consolidated text — counsel must check before you rely on it",
  contested:
    "review found this citation inconsistent with the amending act; it has been corrected, and counsel must confirm the correction",
};

document.querySelectorAll("[data-copy]").forEach((button) => {
  button.addEventListener("click", async () => {
    const key = button.dataset.copy;
    const source =
      key === "crm" ? $("crm-note") : key === "primary" ? $("primary-text") : $("secondary-text");
    try {
      await navigator.clipboard.writeText(source.textContent);
    } catch (_) {
      setStatus("request-status", "Clipboard unavailable. Select the text and copy it manually.");
      return;
    }
    // Capture the label as rendered, not the default: renderPrimary() rewrites
    // it to "Copy <artefact>", so restoring COPY_LABELS[key] put a stale
    // "Copy response" back after a successful copy.
    const original = button.textContent;
    button.textContent = "Copied";
    setTimeout(() => {
      button.textContent = original;
    }, 1200);
  });
});

$("refresh-history").addEventListener("click", loadHistory);
$("close-help").addEventListener("click", () => $("help-dialog").close());
$("channel").addEventListener("change", (event) => {
  state.channel = event.target.value;
});

document.addEventListener("keydown", (event) => {
  if (event.key === "Escape" && $("help-dialog").open) {
    $("help-dialog").close();
    return;
  }
  if (event.ctrlKey && event.key === "Enter") {
    if ($("app-panel").classList.contains("hidden")) return;
    event.preventDefault();
    prepare();
    return;
  }
  if (event.key === "?") {
    if (isTextEntry(event.target)) return;
    event.preventDefault();
    // showModal() on an already-open dialog throws InvalidStateError, so
    // pressing "?" twice used to break the page.
    const help = $("help-dialog");
    if (!help.open) help.showModal();
    return;
  }
  if (event.ctrlKey || event.metaKey || event.altKey) return;
  if (isTextEntry(event.target)) return;
  const targetId = SHORTCUT_TARGETS[event.key];
  if (!targetId) return;
  if ($("app-panel").classList.contains("hidden")) return;
  event.preventDefault();
  $(targetId).focus();
});

document.addEventListener("keydown", (event) => {
  if (event.key !== "r") return;
  if (isTextEntry(event.target)) return;
  if (event.ctrlKey || event.metaKey || event.altKey) return;
  if ($("app-panel").classList.contains("hidden")) return;
  event.preventDefault();
  loadHistory();
});

(async () => {
  try {
    const data = await request("/v1/auth/me");
    state.csrf = data.csrf_token;
    showApp(data.email);
  } catch (_) {
    showLogin();
  }
})();
