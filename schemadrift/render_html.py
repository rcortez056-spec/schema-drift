"""A single self-contained HTML report: no network, no libraries.

The drift tree is embedded as JSON in a <script type="application/json"> tag and
drawn with plain DOM calls that only ever set textContent, so nothing from the
input files is interpreted as markup.
"""

import html
import json

from .render_text import _clean

TEMPLATE = r"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>schema-drift: __TITLE__</title>
<style>
:root{
  --bg:#f6f7f9; --panel:#ffffff; --fg:#16181d; --muted:#6a7080; --line:#dfe2e8;
  --added:#16a34a; --removed:#dc2626; --changed:#d97706; --same:#b6bcc8;
  --accent:#2563eb; --chip:#eef0f4;
}
@media (prefers-color-scheme: dark){
  :root:not([data-theme="light"]){
    --bg:#0f1115; --panel:#171a21; --fg:#e8eaf0; --muted:#8b93a5; --line:#262b36;
    --added:#34d399; --removed:#f87171; --changed:#fbbf24; --same:#4a5262;
    --accent:#60a5fa; --chip:#1f2430; color-scheme:dark;
  }
}
:root[data-theme="dark"]{
  --bg:#0f1115; --panel:#171a21; --fg:#e8eaf0; --muted:#8b93a5; --line:#262b36;
  --added:#34d399; --removed:#f87171; --changed:#fbbf24; --same:#4a5262;
  --accent:#60a5fa; --chip:#1f2430; color-scheme:dark;
}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--fg);
  font:14px/1.45 system-ui,-apple-system,"Segoe UI",Roboto,sans-serif;
  padding-left:max(16px,env(safe-area-inset-left,0px));
  padding-right:max(16px,env(safe-area-inset-right,0px));
  padding-block:20px}
.wrap{max-width:1100px;margin:0 auto}
h1{font-size:20px;margin:0 0 4px;font-weight:650}
.sub{color:var(--muted);font-family:ui-monospace,SFMono-Regular,Menlo,Consolas,monospace;
  font-size:13px;overflow-wrap:anywhere}
.chips{display:flex;flex-wrap:wrap;gap:8px;margin:16px 0}
.chip{border:1px solid var(--line);background:var(--panel);border-radius:999px;
  padding:4px 12px;font-size:13px;display:inline-flex;gap:6px;align-items:center}
.chip b{font-variant-numeric:tabular-nums}
.chip.bad{border-color:var(--removed);color:var(--removed)}
.dot{width:9px;height:9px;border-radius:50%;display:inline-block;background:var(--same);flex:none}
.dot.added{background:var(--added)} .dot.removed{background:var(--removed)}
.dot.changed{background:var(--changed)}
.card{background:var(--panel);border:1px solid var(--line);border-radius:10px;padding:14px}
.ribbon-wrap{margin-bottom:16px}
.ribbon-title{font-size:12px;color:var(--muted);margin-bottom:8px}
.ribbon{display:flex;align-items:flex-end;gap:2px;height:40px;overflow-x:auto;padding-bottom:2px}
.seg{flex:1 0 4px;min-width:4px;max-width:18px;height:16px;border:0;padding:0;border-radius:2px;
  background:var(--same);cursor:pointer;opacity:.55}
.seg.added{background:var(--added);opacity:1} .seg.removed{background:var(--removed);opacity:1}
.seg.changed{background:var(--changed);opacity:1} .seg.breaking{height:38px}
.seg.sel{outline:2px solid var(--accent);outline-offset:1px}
.tools{display:flex;flex-wrap:wrap;gap:8px;margin-bottom:12px;align-items:center}
.tools input{flex:1 1 200px;min-width:0;padding:7px 10px;border-radius:8px;border:1px solid var(--line);
  background:var(--panel);color:var(--fg);font:inherit}
.seg-btns{display:flex;border:1px solid var(--line);border-radius:8px;overflow:hidden}
.seg-btns button{border:0;background:var(--panel);color:var(--fg);padding:7px 12px;font:inherit;cursor:pointer}
.seg-btns button[aria-pressed="true"]{background:var(--accent);color:#fff}
.grid{display:grid;grid-template-columns:minmax(0,1fr) 320px;gap:16px;align-items:start}
@media (max-width:820px){.grid{grid-template-columns:minmax(0,1fr)}}
ul.tree,ul.tree ul{list-style:none;margin:0;padding-left:18px}
ul.tree{padding-left:0}
.row{display:flex;align-items:center;gap:6px;width:100%;text-align:left;border:0;background:none;
  color:inherit;font:inherit;padding:3px 4px;border-radius:6px;cursor:pointer;min-width:0}
.row:hover{background:var(--chip)} .row.sel{background:var(--chip);outline:1px solid var(--accent)}
.caret{width:14px;flex:none;color:var(--muted);font-size:11px;text-align:center}
.key{font-family:ui-monospace,SFMono-Regular,Menlo,Consolas,monospace;font-weight:600;
  overflow-wrap:anywhere}
.key.removed{text-decoration:line-through;text-decoration-color:var(--removed)}
.types{color:var(--muted);font-size:12px;font-family:ui-monospace,SFMono-Regular,Menlo,Consolas,monospace}
.pill{font-size:11px;border-radius:999px;padding:1px 8px;background:var(--chip);color:var(--muted);white-space:nowrap}
.pill.breaking{background:var(--removed);color:#fff}
.pill.added{color:var(--added)} .pill.removed{color:var(--removed)} .pill.changed{color:var(--changed)}
.detail h2{font-size:14px;margin:0 0 8px}
.detail .path{font-family:ui-monospace,SFMono-Regular,Menlo,Consolas,monospace;font-size:12px;
  overflow-wrap:anywhere;color:var(--muted);margin-bottom:10px}
.detail ul{margin:6px 0 0;padding-left:18px}
.detail li{margin:4px 0}
.empty{color:var(--muted);padding:24px 0;text-align:center}
footer{color:var(--muted);font-size:12px;margin-top:18px}
</style>
</head>
<body>
<div class="wrap">
  <h1>Schema drift</h1>
  <div class="sub" id="labels"></div>
  <div class="chips" id="chips"></div>
  <div class="card ribbon-wrap">
    <div class="ribbon-title">Every field in order. Colored = changed, tall = breaking. Click one to jump to it.</div>
    <div class="ribbon" id="ribbon"></div>
  </div>
  <div class="tools">
    <input id="q" type="search" placeholder="Filter by path, e.g. customer.address" aria-label="Filter by path">
    <div class="seg-btns" role="group" aria-label="Show">
      <button type="button" data-f="all" aria-pressed="true">All</button>
      <button type="button" data-f="changes" aria-pressed="false">Changed</button>
      <button type="button" data-f="breaking" aria-pressed="false">Breaking</button>
    </div>
  </div>
  <div class="grid">
    <div class="card"><ul class="tree" id="tree"></ul><div class="empty" id="empty" hidden>Nothing matches.</div></div>
    <div class="card detail" id="detail"><div class="empty">Select a field to see what changed.</div></div>
  </div>
  <footer>Compares structure only (field names, types, which fields are always present). Values are not compared.
  Generated by schema-drift.</footer>
</div>
<script type="application/json" id="data">__DATA__</script>
<script>
(function(){
  var data = JSON.parse(document.getElementById('data').textContent);
  var root = data.tree, S = data.summary;
  var filter = 'all', query = '', selected = null;

  function el(tag, cls, text){
    var n = document.createElement(tag);
    if (cls) n.className = cls;
    if (text !== undefined) n.textContent = text;
    return n;
  }

  var order = [];
  (function prep(n, parent, depth){
    n._parent = parent; n._depth = depth; n._open = depth < 2 || n.status === 'changed';
    n._hasBreaking = n.changes.some(function(c){return c.breaking;});
    order.push(n);
    n.children.forEach(function(c){ prep(c, n, depth + 1); });
    if (n.children.some(function(c){return c._hasBreaking;})) n._hasBreaking = true;
  })(root, null, 0);

  document.getElementById('labels').textContent = data.old + '  →  ' + data.new;

  var chips = document.getElementById('chips');
  function chip(label, n, cls, dot){
    var c = el('span', 'chip' + (cls ? ' ' + cls : ''));
    if (dot) c.appendChild(el('span', 'dot ' + dot));
    c.appendChild(el('b', '', String(n)));
    c.appendChild(document.createTextNode(label));
    chips.appendChild(c);
  }
  chip(' breaking', S.breaking, S.breaking ? 'bad' : '');
  chip(' added', S.added, '', 'added');
  chip(' removed', S.removed, '', 'removed');
  chip(' type changes', S.type_changed + S.widened, '', 'changed');
  chip(' optional/required', S.became_optional + S.became_required, '', 'changed');

  function matches(n){
    if (query && n.path.toLowerCase().indexOf(query) === -1) return false;
    if (filter === 'changes') return n.status !== 'same';
    if (filter === 'breaking') return n.changes.some(function(c){return c.breaking;});
    return true;
  }
  function visible(n){
    if (matches(n)) return true;
    return n.children.some(visible);
  }

  function badge(c){
    var labels = {removed:'removed',added:'added',type_changed:'type',widened:'widened',
                  became_optional:'now optional',became_required:'now required'};
    return el('span', 'pill ' + (c.breaking ? 'breaking' : ''), labels[c.kind] || c.kind);
  }

  function drawNode(n){
    var li = el('li');
    var row = el('button', 'row' + (n === selected ? ' sel' : ''));
    row.type = 'button';
    var hasKids = n.children.length > 0;
    row.appendChild(el('span', 'caret', hasKids ? (n._open ? '▾' : '▸') : ''));
    row.appendChild(el('span', 'dot ' + n.status));
    row.appendChild(el('span', 'key ' + n.status, n.key));
    if (n.types && n.types.length) row.appendChild(el('span', 'types', n.types.join(' | ')));
    if (n.optional) row.appendChild(el('span', 'pill', 'optional'));
    n.changes.forEach(function(c){ row.appendChild(badge(c)); });
    if (hasKids) row.setAttribute('aria-expanded', n._open ? 'true' : 'false');
    row.addEventListener('click', function(){
      if (hasKids && selected === n) n._open = !n._open;
      else if (hasKids && !n._open) n._open = true;
      select(n, false);
    });
    li.appendChild(row);
    if (hasKids && n._open){
      var ul = el('ul');
      var any = false;
      n.children.forEach(function(c){
        if (visible(c)){ ul.appendChild(drawNode(c)); any = true; }
      });
      if (any) li.appendChild(ul);
    }
    return li;
  }

  function drawTree(){
    var tree = document.getElementById('tree');
    tree.textContent = '';
    var empty = document.getElementById('empty');
    if (visible(root)){ tree.appendChild(drawNode(root)); empty.hidden = true; }
    else { empty.hidden = false; }
  }

  function drawDetail(){
    var box = document.getElementById('detail');
    box.textContent = '';
    if (!selected){ box.appendChild(el('div', 'empty', 'Select a field to see what changed.')); return; }
    box.appendChild(el('h2', '', selected.key === '$' ? 'Root' : selected.key));
    box.appendChild(el('div', 'path', selected.path));
    var st = el('div');
    st.appendChild(el('span', 'dot ' + selected.status));
    st.appendChild(document.createTextNode(' ' + selected.status));
    box.appendChild(st);
    if (selected.types && selected.types.length){
      box.appendChild(el('div', 'types', 'types: ' + selected.types.join(' | ')));
    }
    if (selected.changes.length){
      var ul = el('ul');
      selected.changes.forEach(function(c){
        ul.appendChild(el('li', '', (c.breaking ? 'BREAKING: ' : '') + c.message));
      });
      box.appendChild(ul);
    } else {
      box.appendChild(el('div', 'types', selected.status === 'same'
        ? 'No change at this field.' : 'Changes are in the fields below it.'));
    }
  }

  function drawRibbon(){
    var rb = document.getElementById('ribbon');
    rb.textContent = '';
    order.forEach(function(n){
      var b = el('button', 'seg ' + n.status + (n.changes.some(function(c){return c.breaking;}) ? ' breaking' : '')
        + (n === selected ? ' sel' : ''));
      b.type = 'button';
      b.title = n.path;
      b.setAttribute('aria-label', n.path + ' ' + n.status);
      b.addEventListener('click', function(){ select(n, true); });
      rb.appendChild(b);
    });
  }

  function select(n, reveal){
    selected = n;
    if (reveal){
      for (var p = n._parent; p; p = p._parent) p._open = true;
      query = ''; document.getElementById('q').value = '';
      if (filter !== 'all') setFilter('all', true);
    }
    drawTree(); drawDetail(); drawRibbon();
    if (reveal){
      var s = document.querySelector('.row.sel');
      if (s && s.scrollIntoView) s.scrollIntoView({block:'nearest'});
    }
  }

  function setFilter(f, quiet){
    filter = f;
    document.querySelectorAll('.seg-btns button').forEach(function(b){
      b.setAttribute('aria-pressed', b.getAttribute('data-f') === f ? 'true' : 'false');
    });
    if (!quiet) drawTree();
  }

  document.querySelectorAll('.seg-btns button').forEach(function(b){
    b.addEventListener('click', function(){ setFilter(b.getAttribute('data-f')); });
  });
  document.getElementById('q').addEventListener('input', function(e){
    query = e.target.value.trim().toLowerCase();
    drawTree();
  });

  if (S.total === 0){
    document.getElementById('ribbon').parentNode.hidden = true;
    var t = document.getElementById('tree');
    t.appendChild(el('li', 'empty', 'No structural drift found.'));
    document.getElementById('detail').hidden = true;
  } else {
    var first = order.filter(function(n){return n.changes.length;})[0];
    selected = first || null;
    drawTree(); drawDetail(); drawRibbon();
  }
})();
</script>
</body>
</html>
"""


def _data_json(root, old_label, new_label):
    payload = {
        "old": old_label,
        "new": new_label,
        "summary": root["summary"],
        "tree": _clean(root),
    }
    text = json.dumps(payload, sort_keys=True)
    # Write every "<" as \u003c: still valid JSON that decodes to the same text,
    # but the data can never close its own script tag or open an HTML comment.
    return text.replace("<", "\\u003c")


def to_html(root, old_label, new_label):
    title = html.escape("%s -> %s" % (old_label, new_label))
    return (
        TEMPLATE.replace("__TITLE__", title)
        .replace("__DATA__", _data_json(root, old_label, new_label))
    )
