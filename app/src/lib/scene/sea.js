/**
 * Η ΘΕΡΜΟΚΡΑΣΙΑ ΠΑΝΩ ΣΤΟ ΝΕΡΟ (D-68): ό,τι μοιράζονται το build (`reference/film.ts`), η σελίδα (`film.js`) και η ακίνητη εικόνα (`poster.mjs`).
 */

/** Το «thermal» του cmocean χωρίς τα δύο πιο σκούρα του, που θα έμοιαζαν με νερό χωρίς τιμή. Η φωτεινότητα ανεβαίνει πάντα προς το ζεστό. */
export const RAMP = [[53, 50, 155], [93, 62, 153], [126, 77, 143], [158, 89, 135], [193, 100, 121], [225, 113, 97], [246, 139, 69], [251, 173, 60], [246, 211, 70], [231, 250, 90]];

/** Από πού φαίνεται, και με ποιο φως. Το φως είναι σχέδιο: ίδιο κάθε ημέρα, ώστε το χρώμα να αλλάζει μόνο με τη θερμοκρασία. */
export const VIEW = {
  at: '2026-05-13T08:10:00Z',
  wide: { x: 0.35, z: -0.55, dist: 7.4, az: 196, el: 44, shift: [0, 0] },
  tall: { x: 0.3, z: -0.75, dist: 8.2, az: 196, el: 50, shift: [0, -0.12] },
};

const bytes = (s) => Uint8Array.from(atob(s), (c) => c.charCodeAt(0));
/** Το αρχείο του `tools/scene/sea_film.py`. `cell[i]`: ποιο υγρό κελί είναι το i (από βορρά, από δύση), ή −1. `at(ημέρα, i)`: °C ή null. */
export function read(j) {
  const m = j._meta, bits = bytes(j.mask), q = bytes(j.t), cell = new Int16Array(m.nx * m.ny).fill(-1); let n = 0;
  for (let i = 0; i < cell.length; i++) if (bits[i >> 3] & (128 >> (i & 7))) cell[i] = n++;
  if (n !== m.wet || q.length !== n * m.days) throw new Error('θερμοκρασία: άλλο μέγεθος');
  for (let i = n; i < q.length; i++) q[i] += q[i - n];
  return { ...m, cell, q, at: (day, i) => (cell[i] < 0 ? null : m.base_c + q[day * n + cell[i]] * m.step_c) };
}
