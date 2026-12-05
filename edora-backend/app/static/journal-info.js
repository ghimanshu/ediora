(function () {
  "use strict";
  var config = window.JOURNALSETU_JOURNAL;
  var roots = document.querySelectorAll("[data-journal-info]");
  var contacts = document.querySelectorAll("[data-journal-editor-email]");
  var chiefs = document.querySelectorAll("[data-editor-in-chief]");
  var boards = document.querySelectorAll("[data-editor-board]");
  var names=document.querySelectorAll("[data-journal-header-name]");
  var descriptions=document.querySelectorAll("[data-journal-header-description]");
  if (!roots.length && !contacts.length && !chiefs.length && !boards.length && !names.length && !descriptions.length) return;
  var fields = [["journal_level", "Level"], ["editor_in_chief", "EiC"], ["frequency", "Frequency"], ["final_decision", "Final decision"], ["acceptance_rate", "Acceptance rate"], ["plagiarism", "Plagiarism"], ["language", "Language"], ["review_process", "Review process"], ["open_access", "Access"], ["copyright", "Copyright"], ["eissn", "eISSN"]];
  function node(tag, text) { var item = document.createElement(tag); item.textContent = text; return item; }
  function valid(data) { return data && data.editor_code === config.editor_code && data.journal_slug === config.journal_slug && data.journal_info && typeof data.journal_info === "object" && !Array.isArray(data.journal_info) && typeof data.editor_email === "string"; }
  function render(data) {
    if(typeof data.journal_info.journal_name==="string") names.forEach(function(item){item.textContent=data.journal_info.journal_name;});
    if(typeof data.journal_info.description==="string") descriptions.forEach(function(item){item.textContent=data.journal_info.description;});
    boards.forEach(function (root) {
      root.replaceChildren(node("h1", "Editor Board"));
      var members = data.journal_info.editorial_board || [];
      if (!members.length) root.appendChild(node("p", "Editor board information will appear here."));
      var categories = [["Editor-in-Chief", "Editor-in-Chief"], ["Managing Editor", "Managing Editors"], ["Associate Editor", "Associate Editors"], ["Editorial Board Member", "Editorial Board Members"]];
      categories.forEach(function (category) {
        var groupMembers = members.filter(function (member) { return (member.role || "Editorial Board Member") === category[0]; });
        if (!groupMembers.length) return;
        var group = node("section", ""); group.className = "editor-board-category";
        var heading = node("header", ""); heading.className = "editor-board-category-heading";
        heading.appendChild(node("h2", category[1]));
        heading.appendChild(node("span", groupMembers.length + (groupMembers.length === 1 ? " member" : " members")));
        group.appendChild(heading);
        var grid = node("div", ""); grid.className = "editor-board-grid";
        groupMembers.forEach(function (member) {
          var card = node("article", ""); card.className = "editor-board-card";
          card.appendChild(node("h3", ((member.first_name || "") + " " + (member.last_name || "")).trim() || member.name || ""));
          if (member.institution) card.appendChild(node("p", "Institution: " + member.institution));
          if (member.country) {
            var country = member.country;
            try { country = new Intl.DisplayNames(["en"], { type: "region" }).of(country); } catch (_) {}
            card.appendChild(node("p", "Country: " + country));
          }
          var email = member.official_email || member.email;
          if (email) { var contact = node("p", "Official email: "); contact.className = "editor-board-email"; var link = node("a", email); link.href = "mailto:" + encodeURIComponent(email); contact.appendChild(link); card.appendChild(contact); }
          grid.appendChild(card);
        });
        group.appendChild(grid); root.appendChild(group);
      });
    });
    roots.forEach(function (root) {
      var target = root.querySelector("[data-journal-info-fields]"); if (!target) return;
      var list = document.createElement("dl");
      fields.forEach(function (field) {
        var value = data.journal_info[field[0]];
        if (typeof value !== "string" || !value.trim()) return;
        var row = document.createElement("div"); row.appendChild(node("dt", field[1])); row.appendChild(node("dd", value)); list.appendChild(row);
      });
      target.replaceChildren(list.children.length ? list : node("p", "Journal details will appear here."));
    });
    chiefs.forEach(function (root) {
      var name = typeof data.journal_info.editor_in_chief === "string" ? data.journal_info.editor_in_chief.trim() : "";
      var value = root.querySelector("[data-editor-in-chief-value]");
      if (value) value.textContent = name;
      root.hidden = !name;
    });
    contacts.forEach(function (link) { if (/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(data.editor_email)) { link.textContent = data.editor_email; link.href = "mailto:" + encodeURIComponent(data.editor_email); } });
  }
  var cached = null;
  var key;
  try {
    if (!config || !config.editor_code || !config.journal_slug) throw new Error("Missing configuration");
    var origin = new URL(config.api_origin);
    if (origin.protocol !== "https:" && origin.protocol !== "http:") throw new Error("Invalid API origin");
    key = "journalsetu:journal-info:v1:" + origin.origin + ":" + config.editor_code + ":" + config.journal_slug;
    try {
      cached = JSON.parse(localStorage.getItem(key));
      if (!cached || !valid(cached.data) || !Number.isFinite(cached.saved_at) || cached.saved_at > Date.now()) cached = null;
    } catch (_) { cached = null; }
    if (cached && Date.now() - cached.saved_at < 5 * 60 * 1000) { render(cached.data); return; }
    var url = new URL("/api/journal/info", origin);
    url.searchParams.set("editor_code", config.editor_code); url.searchParams.set("journal_slug", config.journal_slug);
    fetch(url.href, { credentials: "omit", cache: "no-store", headers: { Accept: "application/json" }, signal: AbortSignal.timeout(20000) }).then(async function (response) {
      if (response.status === 404 || response.status === 403) {
        cached = null; try { localStorage.removeItem(key); } catch (_) {}
        roots.forEach(function (root) { var target = root.querySelector("[data-journal-info-fields]"); if (target) target.replaceChildren(node("p", "Journal information is currently unavailable.")); });
        boards.forEach(function (root) { root.replaceChildren(node("p", "Editor board information is currently unavailable.")); });
        contacts.forEach(function (link) { link.hidden = true; });
        chiefs.forEach(function (root) { root.hidden = true; });
        return;
      }
      if (!response.ok) throw new Error("Journal info unavailable");
      var data = await response.json(); if (!valid(data)) throw new Error("Unexpected journal data");
      render(data);
      try { localStorage.setItem(key, JSON.stringify({ saved_at: Date.now(), data: data })); } catch (_) {}
    }).catch(function () {
      if (cached) render(cached.data);
      roots.forEach(function (root) { var target = root.querySelector("[data-journal-info-fields]"); if (target) { var note = node("p", "Showing last available details. Connect to the internet to refresh."); note.className = "journal-info-cache-note"; target.appendChild(note); } });
    });
  } catch (_) { /* Keep the exported snapshot if storage or configuration is unavailable. */ }
}());
