(function () {
  "use strict";

  const state = { operatorToken: "" };
  const byId = function (id) { return document.getElementById(id); };
  const featureLabels = {
    wheelchair_accessible: "Wheelchair accessible",
    accessible_toilet: "Accessible toilet",
    step_free_access: "Step-free access",
    hearing_support: "Hearing support",
    visual_support: "Visual support"
  };
  const categoryLabels = {
    water: "Drinking water", public_toilet: "Public toilet", pharmacy: "Pharmacy",
    healthcare: "Healthcare", repair: "Repair service", grocery: "Grocery",
    shelter: "Shelter", other: "Other"
  };

  function node(tag, className, text) {
    const element = document.createElement(tag);
    if (className) element.className = className;
    if (text !== undefined && text !== null) element.textContent = String(text);
    return element;
  }

  function setStatus(target, message, isError) {
    target.textContent = message;
    target.classList.toggle("error-text", Boolean(isError));
  }

  async function api(path, options) {
    const config = options || {};
    const headers = Object.assign({ "Accept": "application/json" }, config.headers || {});
    if (state.operatorToken) headers.Authorization = "Bearer " + state.operatorToken;
    if (config.body !== undefined) headers["Content-Type"] = "application/json";
    const response = await fetch(path, Object.assign({}, config, { headers: headers }));
    let payload;
    try { payload = await response.json(); }
    catch (_error) { throw new Error("The server returned an unreadable response."); }
    if (!response.ok) throw new Error(payload.message || "Request failed with status " + response.status);
    return payload;
  }

  function selectedFeatures(container) {
    const result = {};
    Object.keys(featureLabels).forEach(function (key) {
      const input = container.querySelector('input[name="' + key + '"]');
      if (input && input.checked) result[key] = true;
    });
    return result;
  }

  function renderServiceCard(record, distance) {
    const service = record.service || record;
    const card = node("article", "service-card");
    card.appendChild(node("h3", "", service.name));
    card.appendChild(node("p", "card-meta",
      (categoryLabels[service.category] || service.category) + " · Verified"));
    card.appendChild(node("p", "card-address", service.address));
    if (service.description) card.appendChild(node("p", "card-description", service.description));
    if (Number.isFinite(distance)) {
      card.appendChild(node("p", "card-meta", distance.toFixed(2) + " km away"));
    }
    const features = node("ul", "feature-list");
    Object.keys(featureLabels).forEach(function (key) {
      if (service.accessibility && service.accessibility[key]) {
        features.appendChild(node("li", "", featureLabels[key]));
      }
    });
    if (features.childElementCount) card.appendChild(features);
    const links = node("div", "card-links");
    const mapLink = node("a", "", "Open in OpenStreetMap");
    mapLink.href = "https://www.openstreetmap.org/?mlat=" +
      encodeURIComponent(service.latitude) + "&mlon=" + encodeURIComponent(service.longitude) +
      "#map=17/" + encodeURIComponent(service.latitude) + "/" + encodeURIComponent(service.longitude);
    mapLink.target = "_blank";
    mapLink.rel = "noopener noreferrer";
    links.appendChild(mapLink);
    card.appendChild(links);

    const details = node("details", "report-details");
    details.appendChild(node("summary", "", "Report incorrect or outdated information"));
    const form = node("form", "report-form");
    const reasonLabel = node("label", "", "What needs attention?");
    const reason = node("select");
    reason.name = "reason";
    [
      ["incorrect_location", "Incorrect location"],
      ["incorrect_hours", "Incorrect opening hours"],
      ["closed", "Permanently or temporarily closed"],
      ["duplicate", "Duplicate listing"],
      ["other", "Other correction"]
    ].forEach(function (option) {
      const item = node("option", "", option[1]);
      item.value = option[0];
      reason.appendChild(item);
    });
    reasonLabel.appendChild(reason);
    form.appendChild(reasonLabel);
    const detailsLabel = node("label", "", "Details (optional)");
    const detailsInput = node("textarea");
    detailsInput.name = "details";
    detailsInput.rows = 2;
    detailsInput.maxLength = 2000;
    detailsLabel.appendChild(detailsInput);
    form.appendChild(detailsLabel);
    const submit = node("button", "button button-secondary", "Send report");
    submit.type = "submit";
    form.appendChild(submit);
    form.addEventListener("submit", async function (event) {
      event.preventDefault();
      submit.disabled = true;
      try {
        await api("/api/v1/services/" + service.id + "/reports", {
          method: "POST",
          body: JSON.stringify({ reason: reason.value, details: detailsInput.value })
        });
        setStatus(byId("search-status"), "Your report was submitted for operator review.", false);
        details.open = false;
        form.reset();
      } catch (error) {
        setStatus(byId("search-status"), error.message, true);
      } finally {
        submit.disabled = false;
      }
    });
    details.appendChild(form);
    card.appendChild(details);
    return card;
  }

  async function searchServices(event) {
    if (event) event.preventDefault();
    const status = byId("search-status");
    const results = byId("service-results");
    setStatus(status, "Searching verified listings…", false);
    results.replaceChildren();
    const params = new URLSearchParams();
    if (byId("category").value) params.set("category", byId("category").value);
    const latitude = byId("latitude").value.trim();
    const longitude = byId("longitude").value.trim();
    if (Boolean(latitude) !== Boolean(longitude)) {
      setStatus(status, "Enter both latitude and longitude, or leave both blank.", true);
      return;
    }
    if (latitude && longitude) {
      params.set("latitude", latitude);
      params.set("longitude", longitude);
      params.set("radius_km", byId("radius").value || "5");
    }
    const features = selectedFeatures(byId("search-form"));
    Object.keys(features).forEach(function (key) { params.set(key, "true"); });
    try {
      const data = await api("/api/v1/services?" + params.toString());
      if (!data.items.length) {
        results.appendChild(node("p", "empty-state", "No verified services match these filters. Try a wider radius or fewer access requirements."));
      } else {
        data.items.forEach(function (item) {
          results.appendChild(renderServiceCard(item, item.distance_km));
        });
      }
      setStatus(status, data.pagination.total + " verified listing(s) found.", false);
    } catch (error) {
      setStatus(status, error.message, true);
    }
  }

  function requireOperator() {
    if (!state.operatorToken) throw new Error("Enter your operator token and select “Use for this tab” first.");
  }

  function renderQueueCard(title, subtitle) {
    const card = node("article", "queue-card");
    card.appendChild(node("strong", "", title));
    card.appendChild(node("p", "", subtitle));
    return card;
  }

  async function loadPending() {
    requireOperator();
    const target = byId("pending-results");
    target.replaceChildren();
    const data = await api("/api/v1/services?status=pending&page_size=100");
    if (!data.items.length) target.appendChild(node("p", "helper-text", "No pending listings."));
    data.items.forEach(function (service) {
      const card = renderQueueCard(service.name, service.address + " · " + service.category);
      const actions = node("div", "queue-actions");
      const verify = node("button", "button button-primary", "Verify listing");
      verify.type = "button";
      verify.addEventListener("click", async function () {
        verify.disabled = true;
        try {
          await api("/api/v1/services/" + service.id + "/verify", { method: "POST", body: "{}" });
          await loadPending();
          await loadCoverage();
          setStatus(byId("operator-status"), "Listing verified.", false);
        } catch (error) {
          setStatus(byId("operator-status"), error.message, true);
          verify.disabled = false;
        }
      });
      actions.appendChild(verify);
      card.appendChild(actions);
      target.appendChild(card);
    });
  }

  async function loadReports() {
    requireOperator();
    const target = byId("report-results");
    target.replaceChildren();
    const data = await api("/api/v1/reports?status=open");
    if (!data.items.length) target.appendChild(node("p", "helper-text", "No open reports."));
    data.items.forEach(function (report) {
      const card = renderQueueCard(
        "Report #" + report.id + " · Service #" + report.service_id,
        report.reason + (report.details ? " — " + report.details : "")
      );
      const actions = node("div", "queue-actions");
      ["resolved", "dismissed"].forEach(function (decision) {
        const button = node("button", "button button-secondary", decision === "resolved" ? "Resolve" : "Dismiss");
        button.type = "button";
        button.addEventListener("click", async function () {
          button.disabled = true;
          try {
            await api("/api/v1/reports/" + report.id + "/review", {
              method: "POST", body: JSON.stringify({ status: decision })
            });
            await loadReports();
            await loadCoverage();
            setStatus(byId("operator-status"), "Report " + decision + ".", false);
          } catch (error) {
            setStatus(byId("operator-status"), error.message, true);
            button.disabled = false;
          }
        });
        actions.appendChild(button);
      });
      card.appendChild(actions);
      target.appendChild(card);
    });
  }

  async function loadStale() {
    requireOperator();
    const target = byId("stale-results");
    target.replaceChildren();
    const data = await api("/api/v1/quality/stale");
    if (!data.items.length) {
      target.appendChild(node("p", "helper-text", "No listings exceed the stale-record threshold."));
    }
    data.items.forEach(function (service) {
      target.appendChild(renderQueueCard(
        service.name,
        service.address + " · Last updated " + service.updated_at
      ));
    });
  }

  async function loadAuditEvents() {
    requireOperator();
    const target = byId("audit-results");
    target.replaceChildren();
    const data = await api("/api/v1/audit-events?page=1&page_size=25");
    if (!data.items.length) {
      target.appendChild(node("p", "helper-text", "No audit events have been recorded."));
      return;
    }
    data.items.forEach(function (event) {
      const card = renderQueueCard(
        event.action + " · " + event.entity_type + " #" + event.entity_id,
        event.actor + " · " + event.created_at
      );
      if (event.metadata && Object.keys(event.metadata).length) {
        card.appendChild(node("p", "card-meta", JSON.stringify(event.metadata)));
      }
      target.appendChild(card);
    });
    target.appendChild(node(
      "p", "helper-text",
      "Showing " + data.items.length + " of " + data.pagination.total + " audit event(s)."
    ));
  }

  async function loadCoverage() {
    const data = await api("/api/v1/analytics/coverage");
    const target = byId("coverage-results");
    target.replaceChildren();
    const metrics = [
      ["Services", data.total_services],
      ["Verified", data.verified_services],
      ["Pending", data.pending_services],
      ["Verification rate", data.verification_rate_pct + "%"],
      ["Open reports", data.reports.open]
    ];
    metrics.forEach(function (metric) {
      const card = node("div", "metric-card");
      card.appendChild(node("small", "", metric[0]));
      card.appendChild(node("strong", "", metric[1]));
      target.appendChild(card);
    });
    Object.keys(data.category_counts).forEach(function (category) {
      const card = node("div", "metric-card");
      card.appendChild(node("small", "", categoryLabels[category] || category));
      card.appendChild(node("strong", "", data.category_counts[category]));
      target.appendChild(card);
    });
  }

  function submitNewService(event) {
    event.preventDefault();
    requireOperator();
    const form = event.currentTarget;
    const values = new FormData(form);
    const payload = {
      name: values.get("name"),
      category: values.get("category"),
      address: values.get("address"),
      latitude: Number(values.get("latitude")),
      longitude: Number(values.get("longitude")),
      description: values.get("description") || "",
      accessibility: selectedFeatures(form)
    };
    api("/api/v1/services", { method: "POST", body: JSON.stringify(payload) })
      .then(function (created) {
        setStatus(byId("operator-status"), "Listing #" + created.id + " submitted as pending verification.", false);
        form.reset();
        loadPending().catch(function () {});
      })
      .catch(function (error) { setStatus(byId("operator-status"), error.message, true); });
  }

  byId("search-form").addEventListener("submit", searchServices);
  byId("use-location").addEventListener("click", function () {
    if (!navigator.geolocation) {
      setStatus(byId("search-status"), "This browser does not provide geolocation.", true);
      return;
    }
    setStatus(byId("search-status"), "Requesting your location…", false);
    navigator.geolocation.getCurrentPosition(function (position) {
      byId("latitude").value = position.coords.latitude.toFixed(6);
      byId("longitude").value = position.coords.longitude.toFixed(6);
      searchServices();
    }, function () {
      setStatus(byId("search-status"), "Location access was unavailable. Enter coordinates manually.", true);
    }, { enableHighAccuracy: false, timeout: 10000, maximumAge: 60000 });
  });
  byId("activate-token").addEventListener("click", function () {
    const token = byId("operator-token").value.trim();
    if (token.length < 32) {
      state.operatorToken = "";
      setStatus(byId("operator-status"), "The token must contain at least 32 characters.", true);
      return;
    }
    state.operatorToken = token;
    setStatus(byId("operator-status"), "Operator token is active for this page session only.", false);
  });
  byId("load-pending").addEventListener("click", function () {
    loadPending().then(function () { setStatus(byId("operator-status"), "Pending queue loaded.", false); })
      .catch(function (error) { setStatus(byId("operator-status"), error.message, true); });
  });
  byId("load-reports").addEventListener("click", function () {
    loadReports().then(function () { setStatus(byId("operator-status"), "Open report queue loaded.", false); })
      .catch(function (error) { setStatus(byId("operator-status"), error.message, true); });
  });
  byId("load-coverage").addEventListener("click", function () {
    loadCoverage().then(function () { setStatus(byId("operator-status"), "Coverage metrics refreshed.", false); })
      .catch(function (error) { setStatus(byId("operator-status"), error.message, true); });
  });
  byId("load-stale").addEventListener("click", function () {
    loadStale().then(function () { setStatus(byId("operator-status"), "Stale listings loaded for review.", false); })
      .catch(function (error) { setStatus(byId("operator-status"), error.message, true); });
  });
  byId("load-audit").addEventListener("click", function () {
    loadAuditEvents().then(function () {
      setStatus(byId("operator-status"), "Audit history loaded.", false);
    }).catch(function (error) {
      setStatus(byId("operator-status"), error.message, true);
    });
  });
  byId("new-service-form").addEventListener("submit", submitNewService);

  searchServices();
  loadCoverage().catch(function () {});
  if ("serviceWorker" in navigator) {
    window.addEventListener("load", function () {
      navigator.serviceWorker.register("/service-worker.js").catch(function () {});
    });
  }
}());
