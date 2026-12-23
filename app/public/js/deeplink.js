/* Deep link /data#TOX-20: ανοίγει την καρτέλα ΚΑΙ κάθε γονέα της (έτος, φίλτρο, σελίδα). */
(function () {
  function go() {
    var t = location.hash.length > 1 && document.getElementById(location.hash.slice(1));
    if (!t) return;
    for (var p = t; p; p = p.parentElement) {
      if (p.hidden) p.hidden = false;
      if (p.tagName === 'DETAILS') p.open = true;
    }
    if (t.tagName === 'DETAILS') t.scrollIntoView({ block: 'center' });
  }
  go();
  addEventListener('hashchange', go);
})();
