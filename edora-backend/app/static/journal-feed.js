(function () {
  "use strict";
  var config = window.JOURNALSETU_JOURNAL;
  function el(tag, text, className) {
    var node = document.createElement(tag);
    if (text != null) node.textContent = String(text);
    if (className) node.className = className;
    return node;
  }
  function safeLink(value) {
    try { var url = new URL(value); return /^https?:$/.test(url.protocol) && !url.username && !url.password ? url.href : null; }
    catch (_) { return null; }
  }
  function external(label, value) {
    var url = safeLink(value);
    if (!url) return null;
    var link = el("a", label, "journal-pdf-link");
    link.href = url; link.target = "_blank"; link.rel = "noopener noreferrer";
    link.setAttribute("aria-label", label + " (opens in a new tab)");
    return link;
  }
  function issueLabel(issue) { return "Volume " + issue.volume + " Issue " + issue.number; }
  function articlesList(issue) {
    var list = el("div", null, "journal-article-list");
    var articles = Array.isArray(issue.articles) ? issue.articles : [];
    if (!articles.length) list.appendChild(el("p", "No published articles in this issue yet."));
    articles.forEach(function (article) {
      var row = el("article", null, "journal-feed-article journal-article-row");
      var info = el("div");
      var heading = el("h3");
      var link = el("a", article.title);
      link.href = config.article_page + "?article_id=" + encodeURIComponent(article.id);
      heading.appendChild(link); info.appendChild(heading);
      info.appendChild(el("p", (article.authors || []).join(", "), "journal-article-authors"));
      row.appendChild(info);
      row.appendChild(el("span", article.pages ? "Pages " + article.pages : "Pages not provided", "journal-article-pages"));
      var group=el("div");group.appendChild(row);
      var details=el("details",null,"article-citation");details.appendChild(el("summary","How to Cite"));
      if(window.JournalSetuCitations)details.appendChild(window.JournalSetuCitations.createSelector(article.citation_metadata));
      group.appendChild(details);list.appendChild(group);
    });
    return list;
  }
  function renderCurrent(data) {
    var result = el("div"); var header = el("div", null, "journal-page-heading");
    header.appendChild(el("h1", "Current"));
    if (data.issue) header.appendChild(el("strong", issueLabel(data.issue), "journal-volume-inline"));
    result.appendChild(header);
    if (!data.issue) result.appendChild(el("p", "No current issue has been published yet."));
    else {
      result.appendChild(el("h2", data.issue.title, "journal-current-issue-title"));
      result.appendChild(articlesList(data.issue));
    }
    return result;
  }
  function renderArchives(data) {
    if (!Array.isArray(data.volumes)) throw new Error("Invalid archive hierarchy");
    var result = el("div"); result.appendChild(el("h1", "Archives"));
    if (!data.volumes.length) result.appendChild(el("p", "No archived issues have been published yet."));
    data.volumes.forEach(function (volume) {
      var group = el("details", null, "journal-archive-volume");
      var summary = el("summary"); summary.appendChild(el("strong", "Volume " + volume.volume));
      summary.appendChild(el("span", volume.title));
      summary.appendChild(el("small", volume.issues.length + " issues")); group.appendChild(summary);
      volume.issues.forEach(function (issue) {
        var child = el("details", null, "journal-archive-issue");
        var title = el("summary"); title.appendChild(el("strong", "Issue " + issue.number));
        title.appendChild(el("span", issue.title));
        title.appendChild(el("small", issue.articles.length + " articles")); child.appendChild(title);
        child.appendChild(articlesList(issue)); group.appendChild(child);
      });
      result.appendChild(group);
    });
    return result;
  }
  function renderArticle(data) {
    var article = data.article; var result = el("div", null, "journal-article-detail");
    if (!article || !data.issue) throw new Error("Invalid article data");
    document.title = article.title + " | " + config.journal_slug;
    result.appendChild(el("p", issueLabel(data.issue) + " - " + data.issue.title, "journal-article-context"));
    result.appendChild(el("h1", article.title));
    result.appendChild(el("p", (article.authors || []).join(", "), "journal-detail-authors"));
    if (article.pages) result.appendChild(el("p", "Pages: " + article.pages));
    var actions = el("div", null, "journal-article-actions");
    var pdf = external("View PDF", article.article_url); if (pdf) actions.appendChild(pdf);
    var doi = typeof article.doi_url === "string" && article.doi_url.indexOf("https://doi.org/") === 0 ? external("DOI", article.doi_url) : null;
    if (doi) actions.appendChild(doi); result.appendChild(actions);
    [["Abstract", article.abstract]].forEach(function (pair) {
      var section = el("section"); section.appendChild(el("h2", pair[0]));
      section.appendChild(el("p", pair[1] || "Not provided.", "journal-article-text")); result.appendChild(section);
    });
    var citation = el("section"); citation.appendChild(el("h2", "How to Cite"));
    if (window.JournalSetuCitations) citation.appendChild(window.JournalSetuCitations.createSelector(article.citation_metadata));
    result.appendChild(citation);
    return result;
  }
  Array.prototype.forEach.call(document.querySelectorAll("[data-journal-feed]"), function (root) {
    var kind = root.getAttribute("data-journal-feed");
    var status = el("p", "Loading journal data..."); status.setAttribute("role", "status");
    var results = el("div"); var retry = el("button", "Retry"); retry.type = "button"; retry.hidden = true;
    root.appendChild(status); root.appendChild(results); root.appendChild(retry);
    async function load() {
      retry.hidden = true; status.hidden = false; status.textContent = "Loading journal data..."; status.setAttribute("role", "status"); results.replaceChildren();
      try {
        if (!config || !config.api_origin || !config.editor_code || !config.journal_slug || !config.article_page) throw new Error("Missing journal configuration");
        var origin = safeLink(config.api_origin); if (!origin) throw new Error("Invalid API origin");
        var url = new URL("/api/journal/" + (kind === "archives" ? "archive-tree" : kind), origin);
        url.searchParams.set("editor_code", config.editor_code); url.searchParams.set("journal_slug", config.journal_slug);
        if (kind === "article") {
          var id = new URLSearchParams(window.location.search).get("article_id") || "";
          if (!/^[1-9]\d*$/.test(id)) throw new Error("Invalid article link");
          url.searchParams.set("article_id", id);
        }
        var response = await fetch(url.href, {credentials:"omit",cache:"no-store",headers:{Accept:"application/json"},signal:AbortSignal.timeout(20000)});
        var data = await response.json();
        if (!response.ok) throw new Error(typeof data.detail === "string" ? data.detail : "Journal data unavailable");
        if (data.editor_code !== config.editor_code || data.journal_slug !== config.journal_slug) throw new Error("The API returned another journal");
        results.appendChild(kind === "article" ? renderArticle(data) : kind === "archives" ? renderArchives(data) : renderCurrent(data));
        status.hidden = true;
      } catch (error) { status.setAttribute("role", "alert"); status.textContent = "Could not load journal data. " + error.message; retry.hidden = false; }
    }
    retry.addEventListener("click", load); load();
  });
}());
