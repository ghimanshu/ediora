(() => {
  const config = window.JOURNALSETU_JOURNAL, root = document.querySelector('[data-author-matrix]');
  if (!config || !root) return;
  const metrics = [['published','Articles published'],['submitted','Articles submitted'],['authors','Authors on board'],['reviewers','Reviewers on board'],['institutions','Institutions'],['countries','Countries'],['states','States / provinces']];
  const node = (tag, text) => { const item = document.createElement(tag); item.textContent = text; return item; };
  root.setAttribute('aria-label', 'Author Matrix');
  root.append(node('p','Loading journal statistics…'));
  fetch(config.api_origin + '/api/journal/info?' + new URLSearchParams({editor_code:config.editor_code,journal_slug:config.journal_slug}), {credentials:'omit',cache:'no-store'}).then(async response => {
    if (!response.ok) throw Error('Unavailable');
    const data = await response.json();
    if (!data.show_author_matrix) { root.remove(); return; }
    root.replaceChildren(); root.className = 'author-matrix';
    const header = node('header',''); header.append(node('span','A community of knowledge'), node('h2','Author Matrix'), node('p','The people, institutions and research shaping our journal.'));
    const grid = node('div',''); grid.className = 'author-matrix-grid';
    metrics.forEach(([key,label]) => { const card = node('div',''); card.className = 'author-matrix-stat'; const value = data.author_matrix?.[key]; card.append(node('strong',Number.isSafeInteger(value) && value >= 0 ? value.toLocaleString('en-IN') : '0'),node('span',label)); grid.append(card); });
    root.append(header,grid,node('p','Submissions include all recorded articles. Authors and institutions are counted once; location totals use available author information.'));
  }).catch(() => { root.replaceChildren(node('p','Journal statistics are temporarily unavailable.')); });
})();
