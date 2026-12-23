/** Κεντρικές ρυθμίσεις του site. */

/** Το όνομα του site (D-66, owner 2026-12-23: σκέτο «Sentinel»). Οι σελίδες το παίρνουν από εδώ· το `mark.svg` το γράφει μόνο του. */
export const NAME = 'Sentinel';

/**
 * Ο ΔΙΑΚΟΠΤΗΣ ΤΩΝ ΜΗΧΑΝΩΝ ΑΝΑΖΗΤΗΣΗΣ (D-60, κανόνας 5). Τον γυρίζει ΜΟΝΟ ο owner.
 *   false → κάθε σελίδα φέρει meta robots `noindex` και το nginx στέλνει `X-Robots-Tag: noindex`.
 *   true  → κανένα από τα δύο.
 * Το meta βγαίνει από εδώ (`Base.astro`). Η κεφαλίδα ζει στο `tools/deploy/site/nginx.conf` και αλλάζει ΜΑΖΙ:
 * το `publish_preflight.py --site` μπλοκάρει και τις δύο ασυμφωνίες.
 */
export const INDEXABLE: boolean = false;

/**
 * Το σημείο αναφοράς: μπροστά στη Νέα Παραλία, στον μυχό του κόλπου. Γι' αυτό ζητάμε καιρό και κύμα, και από αυτό
 * μετριέται πόσο μακριά βρίσκεται κάθε πηγή. ΔΕΝ είναι θέση οργάνου: το site δεν έχει δικά του όργανα (D-60).
 */
export const REF_POINT = { label: 'Νέα Παραλία', lat: 40.616, lon: 22.936 } as const;

export const TZ_DISPLAY = 'Europe/Athens';

/** Το ανοιχτό repository (D-65). Το δείχνουν το υποσέλιδο κάθε σελίδας και οι «Άδειες» του /data. */
export const REPO = 'https://github.com/toul10/sentinel';
