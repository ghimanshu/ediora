(function () {
  "use strict";
  var config = window.JOURNALSETU_JOURNAL;
  var root = document.querySelector("[data-journal-page]");
  if (!root || !config) return;
  var pageId = Number(root.getAttribute("data-journal-page"));
  var slug = root.getAttribute("data-page-slug");
  var query = new URLSearchParams({ editor_id: config.editor_id, journal_id: config.journal_id, page_id: pageId });
  function valid(data) { return data && data.editor_id === config.editor_id && data.journal_id === config.journal_id && data.page_id === pageId && typeof data.content_html === "string"; }
  function render(data) {
      root.innerHTML = data.content_html;
      if (slug === "current" || slug === "archives") {
        var heading = root.firstElementChild;
        if (heading && heading.tagName === "H1") heading.remove();
      }
      root.querySelectorAll("a[href]").forEach(function (link) {
        var href = link.getAttribute("href");
        if (!href || /^(?:[a-z][a-z0-9+.-]*:|\/\/|#)/i.test(href)) return;
        var parsed = new URL(href, "https://journal.invalid/");
        var prefix = "/" + config.editor_code + "/" + config.journal_slug + "/";
        var path = parsed.pathname.indexOf(prefix) === 0 ? parsed.pathname.slice(prefix.length) : parsed.pathname.replace(/^\//, "");
        path = path.replace(/\.html$/, "").replace(/\/$/, "");
        if (Object.prototype.hasOwnProperty.call(config.page_files, path)) link.setAttribute("href", config.page_files[path] + parsed.search + parsed.hash);
      });
  }
  try {
    var origin = new URL(config.api_origin);
    if (origin.protocol !== "https:" && origin.protocol !== "http:") throw new Error("Invalid API origin");
    var key = "journalsetu:journal-page:v1:" + origin.origin + ":" + config.editor_id + ":" + config.journal_id + ":" + pageId;
    try {
      var cached = JSON.parse(localStorage.getItem(key));
      if (cached && valid(cached.data) && Number.isFinite(cached.saved_at) && cached.saved_at <= Date.now() && Date.now() - cached.saved_at < 3600000) { render(cached.data); return; }
    } catch (_) { /* Browser storage is optional. */ }
    fetch(origin.origin + "/api/journal/page?" + query, { headers: { Accept: "application/json" }, cache: "no-store" })
      .then(function (response) { if (!response.ok) throw new Error("Page unavailable"); return response.json(); })
      .then(function (data) {
        if (!valid(data)) throw new Error("Invalid page response");
        render(data);
        try { localStorage.setItem(key, JSON.stringify({ saved_at: Date.now(), data: data })); } catch (_) { /* Browser storage is optional. */ }
      })
      .catch(unavailable);
  } catch (_) { unavailable(); }
  function unavailable() { root.textContent = "Page content is temporarily unavailable. Please try again later."; root.setAttribute("role", "alert"); }
}());
