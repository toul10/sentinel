import { defineConfig } from 'astro/config';
import { REDIRECTS, to } from './src/lib/routes.mjs';

export default defineConfig({
  // Το `dist` είναι ό,τι βγαίνει στο δημόσιο site: μόνο δημοσιευμένες περιοχές. Με REGIONS=all χτίζονται και οι δοκιμαστικές, αλλού.
  outDir: process.env.REGIONS === 'all' ? './dist-regions' : './dist',
  // Καμία integration: δεν υπάρχει ούτε ένα island (src/components είναι άδειο). Το @astrojs/svelte
  // έγραφε ένα client.svelte.*.js στο dist που κανείς δεν φόρτωνε — «zero client JS» πρέπει να
  // ισχύει και στα αρχεία του dist, όχι μόνο στα <script> tags (audit «stranger» 2026-09-07, S-07).
  integrations: [],
  // ΟΧΙ συμπίεση HTML: ο compressor έσβηνε το κενό ανάμεσα σε κείμενο και inline στοιχείο σε νέα
  // γραμμή («με μέσο PM10⏎<b>90,2» → «PM1090,2 µg/m³»), δηλαδή κολλούσε ~50 headline αριθμούς πάνω
  // σε λέξεις (audit «reader» 2026-09-07, R-03). Το glue.test.ts φυλάει το dist από την επιστροφή του.
  compressHTML: false,
  // Οι παλιές διευθύνσεις (`routes.json`). Στην παραγωγή απαντά το nginx με πραγματικό 301/302 ΠΡΙΝ από αυτά τα
  // αρχεία· εδώ υπάρχουν για το `astro dev`, το `astro preview` και όποιον σερβίρει το dist χωρίς το δικό μας nginx.
  redirects: Object.fromEntries(REDIRECTS.map((r) => [r.from, { status: r.status, destination: to(r.to) }])),
  server: { port: 4330 },
});
