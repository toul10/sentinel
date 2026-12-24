/* Η ΤΙΜΗ ΚΑΤΩ ΑΠΟ ΤΟ ΔΑΧΤΥΛΟ Ή ΤΟ ΠΟΝΤΙΚΙ (D-68). Κάθε σημάδι γραφήματος κουβαλά το κείμενό του σε <title>, που ο browser δείχνει μόνο
   με ποντίκι και με καθυστέρηση. Εδώ γράφεται αμέσως, και με αφή. Χωρίς JS μένουν τα <title>· για όλους υπάρχει ο πίνακας. */
(function () {
  [].forEach.call(document.querySelectorAll('.ch-box'), function (box) {
    var svg = box.querySelector('.ch-svg'), marks = [], tip = document.createElement('div'), line = document.createElement('i');
    [].forEach.call(svg.querySelectorAll('title'), function (t) {
      var el = t.parentNode;
      if (el === svg) return;
      marks.push([el, t.textContent]);
      el.removeChild(t);
    });
    if (!marks.length) return;
    tip.className = 'tip'; line.className = 'tip-at';
    tip.hidden = line.hidden = true;
    tip.setAttribute('aria-hidden', 'true');
    box.appendChild(line); box.appendChild(tip);
    var map = svg.classList.contains('ch-map');
    function hide() { tip.hidden = line.hidden = true; }
    function show(e) {
      var min = 1 / 0, at, say, b = box.getBoundingClientRect(), s = svg.getBoundingClientRect(), x;
      marks.forEach(function (m) {
        var r = m[0].getBoundingClientRect(), dx = Math.max(r.left - e.clientX, e.clientX - r.right, 0), dy = Math.max(r.top - e.clientY, e.clientY - r.bottom, 0),
          d = map ? dx + dy : 4 * dx + dy;
        /* Κρυμμένο σημάδι (στενή οθόνη, σβηστή σειρά) δεν έχει μέγεθος. */
        if (d < min && r.width + r.height) { min = d; at = r; say = m[1]; }
      });
      if (!at || (map && min > 40)) return hide();
      x = (at.left + at.right) / 2 - b.left;
      tip.textContent = say;
      tip.hidden = false; line.hidden = map;
      line.style.left = x + 'px'; line.style.top = s.top - b.top + 'px'; line.style.height = s.height + 'px';
      tip.style.left = Math.max(0, Math.min(x - tip.offsetWidth / 2, b.width - tip.offsetWidth)) + 'px';
      tip.style.top = (map ? at.top - b.top : s.top - b.top) - tip.offsetHeight - 6 + 'px';
    }
    box.addEventListener('pointermove', show);
    box.addEventListener('pointerdown', show);
    box.addEventListener('pointerleave', function (e) { if (e.pointerType === 'mouse') hide(); });
    document.addEventListener('pointerdown', function (e) { if (!box.contains(e.target)) hide(); });
  });
})();
