(function () {
  "use strict";

  var state = { traces: [], current: null, version: 0, selected: 0 };

  var traceSelect = document.getElementById("trace-select");
  var versionBar = document.getElementById("version-bar");
  var draftEl = document.getElementById("draft");
  var receiptEl = document.getElementById("receipt");
  var injectionEl = document.getElementById("injection");
  var approvalEl = document.getElementById("approval");
  var cardsEl = document.getElementById("cards");
  var cliEl = document.getElementById("cli-output");

  document.getElementById("tab-traces").addEventListener("click", function () {
    showPanel("traces");
  });
  document.getElementById("tab-cards").addEventListener("click", function () {
    showPanel("cards");
  });
  document.getElementById("tab-cli").addEventListener("click", function () {
    showPanel("cli");
  });
  traceSelect.addEventListener("change", function () {
    state.current = state.traces[Number(traceSelect.value)] || null;
    state.version = 0;
    state.selected = 0;
    renderTrace();
  });

  loadJson("traces/manifest.json").then(function (manifest) {
    var jobs = (manifest.traces || []).map(function (entry) {
      return loadJson("traces/" + entry.file).then(function (trace) {
        trace.label = entry.label || trace.run_id;
        return trace;
      });
    });
    return Promise.all(jobs);
  }).then(function (traces) {
    state.traces = traces;
    traces.forEach(function (trace, index) {
      var option = document.createElement("option");
      option.value = String(index);
      option.textContent = trace.label;
      traceSelect.appendChild(option);
    });
    state.current = traces[0] || null;
    renderTrace();
  }).catch(function (error) {
    draftEl.textContent = "Could not load traces. " + error.message;
  });

  loadJson("cards.json").then(renderCards).catch(function (error) {
    cardsEl.textContent = "Could not load cards. " + error.message;
  });

  fetch("cli-output.txt").then(function (response) {
    if (!response.ok) {
      throw new Error("missing");
    }
    return response.text();
  }).then(function (text) {
    cliEl.textContent = text;
  }).catch(function () {
    cliEl.textContent =
      "No captured CLI output in this directory.\n\n" +
      "agentic-gtm agent draft --account harbourline-logistics --writer scripted-naive\n" +
      "agentic-gtm drafts list";
  });

  function showPanel(name) {
    ["traces", "cards", "cli"].forEach(function (id) {
      document.getElementById("panel-" + id).hidden = id !== name;
      document.getElementById("tab-" + id).classList.toggle("is-on", id === name);
    });
  }

  function renderTrace() {
    var trace = state.current;
    clear(versionBar);
    clear(draftEl);
    clear(injectionEl);
    if (!trace) {
      approvalEl.textContent = "approval: none";
      return;
    }
    approvalEl.textContent = "approval: " + (trace.approval_state || "unknown");
    var drafts = trace.drafts || [];
    drafts.forEach(function (draft, index) {
      var button = document.createElement("button");
      button.type = "button";
      button.className = "version" + (index === state.version ? " is-on" : "");
      button.textContent = "v" + draft.version + " " + draft.status;
      button.addEventListener("click", function () {
        state.version = index;
        state.selected = 0;
        renderTrace();
      });
      versionBar.appendChild(button);
    });
    var draft = drafts[state.version] || drafts[0];
    if (!draft) {
      draftEl.textContent = "This trace has no draft.";
    } else {
      renderDraft(draft);
    }
    renderInjections(trace.injection_events || []);
  }

  function renderDraft(draft) {
    var blocks = String(draft.text || "").split(/\n\s*\n/).filter(function (block) {
      return block.trim().length > 0;
    });
    var receipts = draft.receipts || [];
    if (blocks.length === 0) {
      draftEl.textContent = "(empty draft)";
      return;
    }
    blocks.forEach(function (block, index) {
      var text = block.trim();
      var receipt = findReceipt(receipts, text);
      var verdict = receipt ? receipt.verdict : "NON_CLAIM";
      var button = document.createElement("button");
      button.type = "button";
      button.className = "sentence verdict-" + verdict.toLowerCase();
      if (index === state.selected) {
        button.classList.add("is-on");
      }
      var label = document.createElement("span");
      label.className = "verdict-label";
      label.textContent = verdict;
      button.appendChild(label);
      button.appendChild(document.createTextNode(text));
      button.addEventListener("click", function () {
        state.selected = index;
        renderTrace();
      });
      draftEl.appendChild(button);
    });
    var selectedText = blocks[state.selected] ? blocks[state.selected].trim() : "";
    renderReceipt(findReceipt(receipts, selectedText), selectedText);
  }

  function renderReceipt(receipt, sentence) {
    clear(receiptEl);
    if (!receipt) {
      var note = document.createElement("p");
      note.textContent = "No claim receipt. Treated as a non-claim.";
      receiptEl.appendChild(note);
      var said = document.createElement("p");
      said.textContent = sentence;
      receiptEl.appendChild(said);
      return;
    }
    addLine(receiptEl, "Verdict", receipt.verdict);
    addLine(receiptEl, "Reason", receipt.reason);
    addLine(receiptEl, "Source type", receipt.source_type);
    addLine(receiptEl, "Source", receipt.source_id || "(none)");
    addLine(receiptEl, "URL", receipt.url || "(none)");
    addLine(receiptEl, "SHA-256", receipt.source_sha256 || "(none)");
    var quoteLabel = document.createElement("p");
    quoteLabel.textContent = "Quote";
    receiptEl.appendChild(quoteLabel);
    var quote = document.createElement("p");
    quote.appendChild(highlightQuote(receipt.quote, receipt.quote_char_span));
    receiptEl.appendChild(quote);
  }

  function highlightQuote(quote, span) {
    var fragment = document.createDocumentFragment();
    if (!quote) {
      fragment.appendChild(document.createTextNode("(no quote)"));
      return fragment;
    }
    var start = 0;
    var end = quote.length;
    if (span && span.length === 2 && span[0] >= 0 && span[1] <= quote.length && span[0] < span[1]) {
      start = span[0];
      end = span[1];
    }
    fragment.appendChild(document.createTextNode(quote.slice(0, start)));
    var mark = document.createElement("mark");
    mark.textContent = quote.slice(start, end);
    fragment.appendChild(mark);
    fragment.appendChild(document.createTextNode(quote.slice(end)));
    return fragment;
  }

  function renderInjections(events) {
    if (events.length === 0) {
      injectionEl.textContent = "No injection events.";
      return;
    }
    events.forEach(function (event) {
      var block = document.createElement("p");
      block.textContent =
        (event.source || "") +
        " | " + event.start + "-" + event.end +
        " | excluded from evidence | " +
        (event.pattern_id || "") +
        " | " + (event.excerpt || "");
      injectionEl.appendChild(block);
    });
  }

  function renderCards(payload) {
    var notice = payload.legal_notice || "";
    (payload.cards || []).forEach(function (card) {
      var article = document.createElement("article");
      article.className = "card";
      var title = document.createElement("h3");
      title.textContent = card.objection_id + " " + card.title;
      article.appendChild(title);
      addLine(article, "Category", card.category);
      addLine(article, "Counsel", card.counsel_label || "pending counsel");
      addLine(article, "Legal notice", notice);
      addLine(article, "Spoken", card.spoken);
      addLine(article, "Written", card.written);
      (card.sources || []).forEach(function (source) {
        addLine(
          article,
          "Source",
          (source.reference_id || "") + " | " + (source.verification || "") + " | " + (source.url || "")
        );
      });
      cardsEl.appendChild(article);
    });
  }

  function findReceipt(receipts, text) {
    for (var i = 0; i < receipts.length; i += 1) {
      if (receipts[i].claim_text === text) {
        return receipts[i];
      }
    }
    return null;
  }

  function addLine(parent, label, value) {
    var line = document.createElement("p");
    var strong = document.createElement("strong");
    strong.textContent = label + ": ";
    line.appendChild(strong);
    line.appendChild(document.createTextNode(value == null ? "" : String(value)));
    parent.appendChild(line);
  }

  function clear(node) {
    while (node.firstChild) {
      node.removeChild(node.firstChild);
    }
  }

  function loadJson(url) {
    return fetch(url).then(function (response) {
      if (!response.ok) {
        throw new Error(url + " returned " + response.status);
      }
      return response.json();
    });
  }
}());
