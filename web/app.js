const state = { csrf: "", runId: "", lastResponse: null };
const $ = (id) => document.getElementById(id);
const jsonHeaders = (write = false) => {
  const headers = { "Content-Type": "application/json" };
  if (write && state.csrf) headers["X-CSRF-Token"] = state.csrf;
  return headers;
};
const request = async (url, options = {}) => {
  const response = await fetch(url, { credentials: "same-origin", ...options });
  const data = await response.json().catch(() => ({}));
  if (!response.ok) throw new Error(data.message || "Request failed");
  return data;
};
const setStatus = (id, message, error = false) => {
  const element = $(id);
  element.textContent = message;
  element.style.color = error ? "#a33b2e" : "";
};
const showApp = (email) => {
  $("login-panel").classList.add("hidden");
  $("app-panel").classList.remove("hidden");
  $("account").textContent = `Signed in as ${email}`;
  $("objection").focus();
  loadHistory();
};
const showLogin = () => {
  $("app-panel").classList.add("hidden");
  $("login-panel").classList.remove("hidden");
  $("account").textContent = "";
};
const newIdempotencyKey = () => {
  if (crypto.randomUUID) return crypto.randomUUID();
  return `${Date.now()}-${Math.random().toString(16).slice(2)}`;
};
const renderResult = (result) => {
  state.runId = result.run_id;
  state.lastResponse = result;
  $("empty-result").classList.add("hidden");
  $("result").classList.remove("hidden");
  $("classification").textContent = `${result.classification.objection_id} · ${result.classification.category}`;
  $("confidence").textContent = `${Math.round(result.classification.confidence * 100)}% card match`;
  $("spoken").textContent = result.response.spoken;
  $("written").textContent = result.response.written;
  $("question").textContent = result.response.discovery_question;
  $("next-step-output").textContent = result.response.next_step;
  $("crm-note").textContent = result.response.crm_note;
  $("legal-notice").textContent = `${result.legal_notice} Knowledge version: ${result.knowledge_version}.`;
  $("sources").replaceChildren();
  result.sources.forEach((source) => {
    const card = document.createElement("div");
    card.className = "source";
    const link = document.createElement("a");
    link.href = source.url;
    link.target = "_blank";
    link.rel = "noreferrer";
    link.textContent = source.title;
    const detail = document.createElement("p");
    detail.textContent = `Source ID: ${source.source_id} · As of: ${source.as_of} · Counsel status: ${source.counsel_status}`;
    card.append(link, detail);
    $("sources").append(card);
  });
};
const loadHistory = async () => {
  try {
    const data = await request("/v1/objections?limit=10");
    $("history").replaceChildren();
    if (!data.items.length) {
      $("history").textContent = "No objection runs yet.";
      return;
    }
    data.items.forEach((item) => {
      const row = document.createElement("button");
      row.type = "button";
      row.className = "history-item secondary";
      row.textContent = `${item.objection_id} · ${item.status} · ${item.created_at || ""}`;
      row.addEventListener("click", async () => {
        try {
          const result = await request(`/v1/objections/${item.run_id}`);
          renderResult(result);
          window.scrollTo({ top: 0, behavior: "smooth" });
        } catch (error) {
          setStatus("request-status", error.message, true);
        }
      });
      $("history").append(row);
    });
  } catch (error) {
    $("history").textContent = error.message;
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
  setStatus("request-status", "Preparing response...");
  const body = {
    objection: { text: $("objection").value, channel: $("channel").value },
    context: {
      market: $("market").value,
      role: $("role").value,
      persona: $("persona").value,
      offering: $("offering").value,
      desired_next_step: $("next-step").value,
    },
  };
  const headers = { ...jsonHeaders(true), "Idempotency-Key": newIdempotencyKey() };
  try {
    const result = await request("/v1/objections", { method: "POST", headers, body: JSON.stringify(body) });
    renderResult(result);
    setStatus("request-status", "Draft ready. Review the source and next step before using it.");
  } catch (error) {
    setStatus("request-status", error.message, true);
  }
});

$("feedback-form").addEventListener("submit", async (event) => {
  event.preventDefault();
  if (!state.runId) return;
  try {
    await request(`/v1/objections/${state.runId}/feedback`, {
      method: "POST",
      headers: jsonHeaders(true),
      body: JSON.stringify({ rating: Number($("rating").value), helpful: Number($("rating").value) >= 4, used_response: "both", comment: $("feedback-comment").value }),
    });
    setStatus("feedback-status", "Feedback recorded.");
  } catch (error) {
    setStatus("feedback-status", error.message, true);
  }
});

document.querySelectorAll("[data-copy]").forEach((button) => {
  button.addEventListener("click", async () => {
    const key = button.dataset.copy;
    const value = key === "spoken" ? $("spoken").textContent : key === "written" ? $("written").textContent : $("crm-note").textContent;
    await navigator.clipboard.writeText(value);
    button.textContent = "Copied";
    setTimeout(() => { button.textContent = key === "crm" ? "Copy CRM note" : key === "spoken" ? "Copy spoken response" : "Copy written follow-up"; }, 1200);
  });
});

$("refresh-history").addEventListener("click", loadHistory);
$("close-help").addEventListener("click", () => $("help-dialog").close());
document.addEventListener("keydown", (event) => {
  if (event.key === "/" && document.activeElement.tagName !== "TEXTAREA") {
    event.preventDefault();
    $("objection").focus();
  }
  if (event.key === "?" && document.activeElement.tagName !== "TEXTAREA") {
    event.preventDefault();
    $("help-dialog").showModal();
  }
  if (event.key === "Escape" && $("help-dialog").open) $("help-dialog").close();
});

(async () => {
  try {
    const data = await request("/v1/auth/me");
    showApp(data.email);
  } catch (_) {
    showLogin();
  }
})();
