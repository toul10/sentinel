/* Φρεσκάδα ΤΗ ΣΤΙΓΜΗ ΤΗΣ ΑΝΑΓΝΩΣΗΣ (owner 2026-09-14). [data-valid-at] = ώρα ισχύος, [data-max-h] = όριο της πηγής.
   Χωρίς JS μένει το ουδέτερο «ΤΕΛΕΥΤΑΙΑ ΔΙΑΘΕΣΙΜΗ ΤΙΜΗ» — ποτέ «τώρα» για τιμή που κρίθηκε στο build. */
(function () {
  var now = Date.now();
  [].forEach.call(document.querySelectorAll('[data-valid-at]'), function (el) {
    var t = Date.parse(el.getAttribute('data-valid-at')), h = +el.getAttribute('data-max-h');
    if (!t || !h) return;
    var age = (now - t) / 36e5;
    if (age < 0) return;
    var ok = age <= h;
    /* [data-cur]/[data-old]: δική τους λέξη για ό,τι δεν είναι «τιμή» (εικόνα Sentinel-2, live-data Phase 4). */
    el.textContent = ok ? (el.getAttribute('data-cur') || 'ΠΡΟΣΦΑΤΗ ΤΙΜΗ') : (el.getAttribute('data-old') || 'ΤΕΛΕΥΤΑΙΑ ΔΙΑΘΕΣΙΜΗ') + ' — πριν ' +
      (age < 48 ? Math.round(age) + ' ώρες' : Math.round(age / 24) + ' ημέρες');
    el.classList.add(ok ? 'is-cur' : 'is-old');
  });
  /* Συμπεράσματα (D-62): σελίδα που έμεινε ανοιχτή ή σε cache δεν δείχνει πρόταση που έληξε. */
  [].forEach.call(document.querySelectorAll('[data-valid-until]'), function (el) {
    var t = Date.parse(el.getAttribute('data-valid-until')), s = el.querySelector('.cn-s');
    if (!t || now < t) return;
    if (s) s.textContent = el.getAttribute('data-expired');
    el.classList.add('is-old');
  });
})();
