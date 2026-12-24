/* Φρεσκάδα ΤΗ ΣΤΙΓΜΗ ΤΗΣ ΑΝΑΓΝΩΣΗΣ (owner 2026-09-14, D-62): ό,τι έχει [data-valid-until] κρύβεται μόλις περάσει η ώρα του. Χωρίς JS
   ισχύει ό,τι κρίθηκε στο build, και η ώρα λήξης γράφεται δίπλα στην πρόταση. */
(function () {
  function look() {
    var now = Date.now();
    [].forEach.call(document.querySelectorAll('[data-valid-until]'), function (el) {
      var t = Date.parse(el.getAttribute('data-valid-until')), s = el.querySelector('.cn-s');
      if (!t || now < t) return;
      if (s) s.textContent = el.getAttribute('data-expired');
      el.classList.add('is-old');
    });
  }
  look();
  /* Ανοιχτή σελίδα: ξανά κάθε μισό λεπτό, και μόλις γυρίσει κανείς σε αυτήν. */
  setInterval(look, 3e4);
  document.addEventListener('visibilitychange', look);
})();
