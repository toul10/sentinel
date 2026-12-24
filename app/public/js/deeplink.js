/* Deep link /data#TOX-20 ή #src-sst: ανοίγει την καρτέλα, κάθε γονέα της (έτος, φίλτρο, σελίδα), και τη γραμμή που κρατά μέσα της. */
(function () {
  function go() {
    var t = location.hash.length > 1 && document.getElementById(location.hash.slice(1));
    if (!t) return;
    for (var p = t; p; p = p.parentElement) {
      if (p.hidden) p.hidden = false;
      if (p.tagName === 'DETAILS') p.open = true;
    }
    var d = t.tagName === 'LI' && t.querySelector('details');
    if (d) d.open = true;
    if (d || t.tagName === 'DETAILS') t.scrollIntoView({ block: 'center' });
  }
  go();
  addEventListener('hashchange', go);
})();
