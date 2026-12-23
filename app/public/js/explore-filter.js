/* Φίλτρα επεισοδίων στη σελίδα δεδομένων: query ?year=&zone=&genus=&band=&cells=, σελίδες 10/20 μόνο με φίλτρο. Πριν το deeplink.js.
   Η σελίδα έχει και διάγραμμα με δικό του query (?var=&loc=…): εδώ αλλάζουν ΜΟΝΟ τα δικά μας κλειδιά. */
(function () {
  var f = document.getElementById('exf');
  if (!f) return;
  var K = ['year', 'zone', 'genus', 'band', 'cells'], D = ['y', 'z', 'g', 'b', 'c'];
  var box = f.closest('.exsec');
  var $ = function (s) { return [].slice.call(box.querySelectorAll(s)); };
  var items = $('.evlist>li'), groups = $('details.yr');
  var out = document.getElementById('exn'), none = document.getElementById('ex0'), more = document.getElementById('exm');
  var PAGE = matchMedia('(max-width:560px)').matches ? 10 : 20;
  var hits = items, shown = items.length, act = false;

  function render() {
    items.forEach(function (li) { var i = hits.indexOf(li); li.hidden = i < 0 || i >= shown; });
    groups.forEach(function (g) { g.hidden = !g.querySelector('li:not([hidden])'); if (act && !g.hidden) g.open = true; });
    var left = hits.length - shown;
    more.hidden = left <= 0;
    more.textContent = 'Άλλα ' + Math.min(PAGE, left) + ' επεισόδια';
    out.textContent = act && hits.length
      ? hits.length + ' από ' + items.length + ' επεισόδια ταιριάζουν' + (left > 0 ? ' — εμφανίζονται ' + shown : '') + '.'
      : '';
    none.hidden = !act || hits.length > 0;
  }

  function apply(write) {
    var q = new URLSearchParams(location.search);
    act = false;
    K.forEach(function (k) { var v = f.elements[k].value; if (v) { q.set(k, v); act = true; } else q.delete(k); });
    hits = items.filter(function (li) {
      return K.every(function (k, i) {
        var v = f.elements[k].value;
        return !v || (li.dataset[D[i]] || '-').split('|').indexOf(v) > -1;
      });
    });
    shown = act ? PAGE : hits.length;
    render();
    if (write) history.replaceState(null, '', location.pathname + (String(q) ? '?' + q : '') + '#all');
  }

  var q = new URLSearchParams(location.search);
  K.forEach(function (k) {
    var v = q.get(k), s = f.elements[k];
    if (v && [].some.call(s.options, function (o) { return o.value === v; })) s.value = v;
  });
  more.addEventListener('click', function () {
    var first = hits[shown];
    shown += PAGE;
    render();
    if (first) first.querySelector('summary').focus();
  });
  f.addEventListener('change', function () { apply(1); });
  f.addEventListener('reset', function () { setTimeout(function () { apply(1); }); });
  f.addEventListener('submit', function (e) { e.preventDefault(); });
  f.hidden = false;
  apply(0);
})();
