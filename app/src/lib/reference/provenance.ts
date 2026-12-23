/**
 * ΑΠΟ ΠΟΥ ΕΡΧΟΝΤΑΙ ΤΑ ΔΕΔΟΜΕΝΑ — οι πηγές της `/data`, για αναγνώστη χωρίς ειδικές γνώσεις (owner 2026-11-02:
 * «να είναι κατανοητά από τον καθένα … τι έχουμε από data και links από πού τα πήραμε»).
 *
 * ΜΙΑ ΚΑΡΤΑ = ΜΙΑ ΠΗΓΗ ΠΟΥ ΦΑΙΝΕΤΑΙ ΣΤΟ SITE. Το μητρώο (`data/catalog/sources.json`) μένει η αλήθεια για το ΤΙ
 * κρατάμε· εδώ ζει μόνο ό,τι χρειάζεται ο αναγνώστης: μία πρόταση «τι μας δίνει», πού το βλέπει, πόσο συχνά
 * ανανεώνεται και ο σύνδεσμος στο σημείο όπου το πήραμε. Το `provenance.test.ts` απαιτεί ΚΑΘΕ `held` του μητρώου
 * να βρίσκεται εδώ — ως κάρτα ή στο `NOT_SHOWN` με τον λόγο — και κάθε οικογένεια σειρών του καταλόγου να έχει
 * κάρτα. Μια νέα πηγή δεν λείπει σιωπηλά από τη σελίδα.
 *
 * ΦΟΡΕΑΣ ≠ ΠΗΓΗ. Ο `who` λέει ποιος παράγει τα δεδομένα· τα `links` δείχνουν ΑΚΡΙΒΩΣ από πού τα πήραμε. Ο ΟΛΘ και
 * το ΕΚΒΥ ήρθαν μέσω Thessaloniki Data Space, το ERA5 μέσω Open-Meteo, το Sentinel-2 από το Earth Search (AWS
 * Open Data). Ο σύνδεσμος στην αρχική σελίδα του φορέα δεν απαντά στο «από πού».
 *
 * ΕΠΑΛΗΘΕΥΣΗ 2026-11-02: κάθε URL ανοίχτηκε (GET, με redirect)· τα DOI του Copernicus Marine από το
 * `copernicusmarine describe`, όχι από μνήμη. Οι σειρές του Thessaloniki Data Space διαβάστηκαν μία-μία:
 *   • 164 = ΟΛΘ, φυσικοχημικά νερού (datasets 93–104) · 181 = ΕΚΒΥ/Δήμος (15, 50–53, 56) · 163 = ΟΛΘ, PM (82–92).
 *   ⚠ Το `data/raw/MANIFEST.csv` γράφει τον ΟΛΘ στη 181 — είναι η σειρά του ΕΚΒΥ. Εδώ μπαίνει η 164.
 * Τα tests δεν κάνουν network call: ελέγχουν μορφή (https, μοναδικότητα), όχι ότι η σελίδα απαντά.
 *
 * ΡΥΘΜΟΣ: ίδιος με το `.github/workflows/live-refresh.yml` (D-58) — ό,τι δεν τρέχει εκεί δεν λέγεται «κάθε μέρα».
 */
import type { SourceClass } from './catalog';
import type { IconName } from '../icons';

export type Cadence = 'daily' | 'archive';

/** Τι σημαίνει ο ρυθμός για τον αναγνώστη — μία φράση, χωρίς αριθμό. */
export const CADENCE_EL: Record<Cadence, string> = {
  daily: 'Κάθε μέρα, αυτόματα',
  archive: 'Αρχείο',
};

export type Link = { href: string; label: string };

export type SourceCard = {
  /** anchor της κάρτας: `#src-<key>` */
  key: string;
  /** id του `sources.json`· από εκεί έρχονται άδεια και περίοδος, άρα τουλάχιστον ένα. */
  registry: string[];
  kind: SourceClass;
  /** μέτρηση τρίτου (ΟΛΘ, ΕΚΒΥ, πλοία) — ίδιο chip με τον πίνακα */
  thirdParty?: boolean;
  title: string;
  who: string;
  what: string;
  cadence: Cadence;
  /** μία πρόταση όπου ο ρυθμός θέλει επιφύλαξη (π.χ. οι άρσεις της Διαύγειας) */
  cadenceNote?: string;
  /** σελίδες του site — ετικέτα από το `nav.ts` LABEL, εκτός αν δίνεται `label` (anchor της ίδιας σελίδας) */
  where: { href: string; anchor?: string; label?: string }[];
  links: Link[];
  /** οι οικογένειες σειρών του καταλόγου (`catalog.json` `dataset`) που ανοίγουν μέσα στην κάρτα */
  families?: string[];
};

/** Οι ομάδες, με τη σειρά της σελίδας. Το εικονίδιο είναι διακοσμητικό· την πληροφορία τη λέει ο τίτλος. */
export const GROUPS: { kind: SourceClass; title: string; icon: IconName; lede: string }[] = [
  { kind: 'in_situ', title: 'Μετρήσεις', icon: 'instrument',
    lede: 'Όργανα και δειγματοληψίες: κάποιος μέτρησε στο νερό ή στον αέρα.' },
  { kind: 'satellite', title: 'Δορυφόροι', icon: 'satellite',
    lede: 'Τι βλέπουν οι δορυφόροι από ψηλά — μόνο όταν δεν έχει σύννεφα.' },
  { kind: 'model', title: 'Μοντέλα και προγνώσεις', icon: 'model',
    lede: 'Υπολογισμοί σε πλέγμα, όχι μετρήσεις — χρήσιμοι εκεί όπου κανείς δεν μετρά.' },
  { kind: 'meteorology', title: 'Καιρός', icon: 'weather',
    lede: 'Άνεμος, βροχή και θερμοκρασία αέρα από μετεωρολογικά μοντέλα.' },
  { kind: 'official', title: 'Επίσημες αποφάσεις', icon: 'decision',
    lede: 'Τι αποφάσισε η αρχή — όχι μέτρηση, αλλά διοικητική πράξη με ημερομηνία.' },
];

export const SOURCES: SourceCard[] = [
  // ── ΜΕΤΡΗΣΕΙΣ ────────────────────────────────────────────────────────────────
  {
    key: 'olth-water', registry: ['olth-water'], kind: 'in_situ', thirdParty: true,
    title: 'Ποιότητα νερού στο λιμάνι',
    who: 'ΟΛΘ Α.Ε. (Οργανισμός Λιμένος Θεσσαλονίκης)',
    what: 'Θερμοκρασία, pH, οξυγόνο και αιωρούμενα στερεά από δειγματοληψίες μέσα στη λιμενολεκάνη.',
    cadence: 'archive',
    where: [{ href: '/history' }],
    links: [{ href: 'https://tds.okfn.gr/data-series/164', label: 'Thessaloniki Data Space' }],
    families: ['ΟΛΘ Α.Ε. — φυσικοχημικά'],
  },
  {
    key: 'ekby', registry: ['ekby-ctd'], kind: 'in_situ', thirdParty: true,
    title: 'Παρακολούθηση του όρμου Θεσσαλονίκης',
    who: 'ΕΚΒΥ (Μουσείο Γουλανδρή) για τον Δήμο Θεσσαλονίκης',
    what: 'Μηνιαία προφίλ θερμοκρασίας και αλατότητας, οξυγόνο, θρεπτικά και χλωροφύλλη σε σταθμούς του όρμου.',
    cadence: 'archive',
    where: [{ href: '/sea', anchor: 'insitu' }],
    links: [{ href: 'https://tds.okfn.gr/data-series/181', label: 'Thessaloniki Data Space' }],
    families: ['ΕΚΒΥ — παρακολούθηση'],
  },
  {
    key: 'olth-pm', registry: ['olth-pm'], kind: 'in_situ', thirdParty: true,
    title: 'Σωματίδια στον αέρα του λιμανιού',
    who: 'ΟΛΘ Α.Ε.',
    what: 'Ημερήσιες τιμές PM10 και PM2.5 από τον σταθμό του λιμανιού στην Πύλη 10Α.',
    cadence: 'archive',
    where: [{ href: '/weather', anchor: 'years' }],
    links: [{ href: 'https://tds.okfn.gr/data-series/163', label: 'Thessaloniki Data Space' }],
    families: ['ΟΛΘ Α.Ε. — σωματίδια'],
  },
  {
    key: 'icoads', registry: ['noaa-icoads-thermaikos'], kind: 'in_situ', thirdParty: true,
    title: 'Θερμόμετρα πλοίων',
    who: 'NOAA NCEI — αρχείο ICOADS',
    what: 'Θερμοκρασία θάλασσας που κατέγραψαν πλοία μέσα στον κόλπο· τη χρησιμοποιούμε για να ελέγξουμε το μοντέλο.',
    cadence: 'archive',
    where: [{ href: '/climate' }],
    links: [{ href: 'https://www.ncei.noaa.gov/products/international-comprehensive-ocean-atmosphere-data-set', label: 'NOAA NCEI' }],
  },

  // ── ΔΟΡΥΦΟΡΟΙ ────────────────────────────────────────────────────────────────
  {
    key: 's2', registry: ['sentinel2-l2a-tci'], kind: 'satellite',
    title: 'Δορυφορική φωτογραφία του κόλπου',
    who: 'Copernicus Sentinel-2 (ESA / Ευρωπαϊκή Επιτροπή)',
    what: 'Η νεότερη εικόνα φυσικών χρωμάτων χωρίς σύννεφα πάνω από τον κόλπο — στην αρχική και ως βάση του χάρτη.',
    cadence: 'daily',
    where: [{ href: '/', anchor: 's2' }, { href: '/map' }],
    links: [{ href: 'https://registry.opendata.aws/sentinel-2-l2a-cogs/', label: 'Earth Search (AWS Open Data)' }],
  },
  {
    key: 'oc', registry: ['copernicus-hr-oc-latest'], kind: 'satellite',
    title: 'Χρώμα του νερού: θολότητα, αιωρούμενα, χλωροφύλλη',
    who: 'Copernicus Marine — παραγωγοί Brockmann Consult, RBINS, VITO',
    what: 'Χάρτες από εικόνες Sentinel-2, για τις ημέρες που ο κόλπος δεν έχει σύννεφα.',
    cadence: 'daily',
    where: [{ href: '/map', anchor: 'oc-tur' }],
    links: [{ href: 'https://doi.org/10.48670/moi-00109', label: 'Copernicus Marine' }],
  },
  {
    key: 'sst', registry: ['copernicus-sst'], kind: 'satellite',
    title: 'Θερμοκρασία επιφάνειας από δορυφόρο',
    who: 'Copernicus Marine',
    what: 'Η θερμοκρασία της επιφάνειας της θάλασσας όπως τη μετρούν οι δορυφόροι — ημερήσιοι χάρτες και μακρύ αρχείο. Από εδώ βγαίνει η πρόταση για τη θάλασσα.',
    cadence: 'daily',
    where: [{ href: '/' }, { href: '/sea', anchor: 'temperature' }, { href: '/climate' }],
    links: [
      { href: 'https://doi.org/10.48670/moi-00171', label: 'Παρατήρηση' },
      { href: 'https://doi.org/10.48670/moi-00172', label: 'Ανάλυση' },
      { href: 'https://doi.org/10.48670/moi-00173', label: 'Μακρύ αρχείο' },
    ],
  },

  // ── ΜΟΝΤΕΛΑ ΚΑΙ ΠΡΟΓΝΩΣΕΙΣ ───────────────────────────────────────────────────
  {
    key: 'medsea', registry: ['copernicus-medsea-phy', 'copernicus-medsea-bgc'], kind: 'model',
    title: 'Μοντέλο της Μεσογείου',
    who: 'Copernicus Marine — MEDSEA reanalysis',
    what: 'Θερμοκρασία, αλατότητα και pH από μοντέλο ωκεανού — η μακριά σειρά για το κλίμα του κόλπου.',
    cadence: 'archive',
    where: [{ href: '/climate' }, { href: '/method' }],
    links: [
      { href: 'https://doi.org/10.48670/mds-00375', label: 'Φυσική' },
      { href: 'https://doi.org/10.25423/CMCC/MEDSEA_MULTIYEAR_BGC_006_008_MEDBFM3I', label: 'Βιογεωχημεία' },
    ],
    families: ['Copernicus MEDSEA reanalysis'],
  },
  {
    key: 'cams', registry: ['cams-europe-aq-forecast'], kind: 'model',
    title: 'Πρόγνωση ποιότητας αέρα, σκόνης και καπνού',
    who: 'Copernicus Atmosphere Monitoring Service (ECMWF)',
    what: 'Ρύποι, σκόνη ερήμου και καπνός πάνω από τη Θεσσαλονίκη για τις επόμενες μέρες — από εδώ βγαίνει η πρόταση για τον αέρα.',
    cadence: 'daily',
    where: [{ href: '/' }, { href: '/weather', anchor: 'air' }],
    links: [{ href: 'https://doi.org/10.24381/a4005cee', label: 'Atmosphere Data Store' }],
  },
  {
    key: 'waves', registry: ['copernicus-med-waves'], kind: 'model',
    title: 'Πρόγνωση κύματος στον έξω κόλπο',
    who: 'ΕΛΚΕΘΕ, μέσω Copernicus Marine',
    what: 'Πόσο ψηλό κύμα περιμένει το μοντέλο από το Μεγάλο Έμβολο και κάτω. Στον μέσα κόλπο δεν φτάνει, γι’ αυτό εκεί δεν λέμε τίποτα.',
    cadence: 'daily',
    where: [{ href: '/' }, { href: '/sea', anchor: 'wave' }],
    links: [{ href: 'https://doi.org/10.48670/mds-00373', label: 'Copernicus Marine' }],
  },
  {
    key: 'efas', registry: ['efas-historical-forcing'], kind: 'model',
    title: 'Φόρτιση του Αξιού (μοντέλο EFAS)',
    who: 'Copernicus Emergency Management Service — EFAS',
    what: 'Αν ο Αξιός φέρνει στις εκβολές περισσότερο νερό από το συνηθισμένο — από υδρολογικό μοντέλο, όχι από μέτρηση.',
    cadence: 'daily',
    where: [{ href: '/map', anchor: 'efas' }],
    links: [{ href: 'https://doi.org/10.24381/cds.e3458969', label: 'Early Warning Data Store' }],
  },

  // ── ΚΑΙΡΟΣ ───────────────────────────────────────────────────────────────────
  {
    key: 'icon-eu', registry: ['openmeteo-icon-eu'], kind: 'meteorology',
    title: 'Πρόγνωση ανέμου και βροχής',
    who: 'DWD ICON-EU, μέσω Open-Meteo',
    what: 'Από εδώ βγαίνει η πρόταση για τον καιρό των επόμενων ημερών, αφού ο άνεμος διορθωθεί με το όργανο του αεροδρομίου.',
    cadence: 'daily',
    where: [{ href: '/' }, { href: '/weather', anchor: 'wind' }],
    links: [{ href: 'https://open-meteo.com/en/docs/dwd-api', label: 'Open-Meteo' }],
  },
  {
    key: 'era5', registry: ['openmeteo-era5'], kind: 'meteorology',
    title: 'Ιστορικός καιρός (ERA5)',
    who: 'ECMWF ERA5, μέσω Open-Meteo',
    what: 'Ημερήσια θερμοκρασία αέρα, βροχή και άνεμος — για να διαβάζονται οι μετρήσεις του νερού δίπλα στον καιρό.',
    cadence: 'archive',
    where: [{ href: '/data', anchor: 'explorer', label: 'Χρονοσειρές, πιο κάτω' }],
    links: [{ href: 'https://open-meteo.com/en/docs/historical-weather-api', label: 'Open-Meteo' }],
    families: ['ERA5 μέσω Open-Meteo archive'],
  },

  // ── ΕΠΙΣΗΜΕΣ ΑΠΟΦΑΣΕΙΣ ───────────────────────────────────────────────────────
  {
    key: 'diavgeia', registry: ['diavgeia-shellfish'], kind: 'official',
    title: 'Απαγορεύσεις συλλογής οστράκων',
    who: 'ΔΑΟΚ Θεσσαλονίκης — Περιφέρεια Κεντρικής Μακεδονίας',
    what: 'Οι αποφάσεις για κάθε ζώνη οστράκων του κόλπου, όπως αναρτώνται στη Διαύγεια.',
    cadence: 'daily',
    cadenceNote: 'Νέα απαγόρευση φαίνεται αμέσως· μια άρση μόνο αφού διαβαστεί η απόφαση.',
    where: [{ href: '/' }, { href: '/map' }, { href: '/sea', anchor: 'shellfish' }],
    links: [{ href: 'https://diavgeia.gov.gr/', label: 'Διαύγεια' }],
  },
];

/**
 * ΣΤΟ ΑΡΧΕΙΟ ΜΑΣ, ΧΩΡΙΣ ΤΙΜΕΣ ΣΤΟ SITE — γραμμένα, όχι κρυμμένα. Ο λόγος είναι της απόφασης που τα κράτησε έξω,
 * όχι ωραιοποίηση: τα αρχεία NOAA D-55/D-56, η κολύμβηση ο κανόνας N16.
 */
export const NOT_SHOWN: { registry: string[]; title: string; why: string; link: Link }[] = [
  { registry: ['bathing-water'], title: 'Ύδατα κολύμβησης (ΥΠΕΝ)',
    why: 'Δεν κρίνουμε κολύμβηση — η επίσημη πηγή είναι το bathingwaterprofiles.gr.',
    link: { href: 'https://bathingwaterprofiles.gr/', label: 'bathingwaterprofiles.gr' } },
  { registry: ['noaa-ghcnh-lgts', 'noaa-ghcnh-context'], title: 'Μετεωρολογικοί σταθμοί ξηράς (NOAA GHCNh)',
    why: 'Με τον σταθμό του αεροδρομίου ελέγχουμε τις προτάσεις για άνεμο και βροχή. Τιμές καιρού δεν δείχνουμε.',
    link: { href: 'https://doi.org/10.25921/jp3d-3v19', label: 'NOAA NCEI' } },
  { registry: ['copernicus-oc'], title: 'Χρώμα νερού — μακρύ δορυφορικό αρχείο',
    why: 'Το κρατάμε για ελέγχους· στον χάρτη μπαίνει μόνο το νεότερο προϊόν υψηλής ανάλυσης.',
    link: { href: 'https://doi.org/10.48670/moi-00299', label: 'Copernicus Marine' } },
  { registry: ['emodnet-bathymetry-dtm', 'esa-worldcover-2021'], title: 'Ανάγλυφο, βυθός, ακτή και κτίρια (EMODnet, ESA WorldCover)',
    why: 'Από αυτά είναι φτιαγμένη η σκηνή της αρχικής. Μόνο σχέδιο: κανένα βάθος ή υψόμετρο δεν γράφεται.',
    link: { href: 'https://emodnet.ec.europa.eu/en/bathymetry', label: 'EMODnet' } },
  { registry: ['emodnet-insitu'], title: 'Ιστορικές μετρήσεις θάλασσας (EMODnet)',
    why: 'Τις κρατάμε για ελέγχους· δεν δείχνονται ακόμη.',
    link: { href: 'https://emodnet.ec.europa.eu/en/chemistry', label: 'EMODnet' } },
  { registry: ['seadatanet-wfd'], title: 'Μετρήσεις παρακολούθησης υδάτων (SeaDataNet)',
    why: 'Τις κρατάμε για ελέγχους· δεν δείχνονται ακόμη.',
    link: { href: 'https://cdi.seadatanet.org/', label: 'SeaDataNet' } },
  { registry: ['diversity2019-table2'], title: 'Δημοσίευση για τον φυτοπλαγκτό του όρμου (Diversity, 2019)',
    why: 'Αναφέρεται ως τεκμήριο στη Μέθοδο· οι αριθμοί της δεν δημοσιεύονται ακόμη εδώ.',
    link: { href: 'https://doi.org/10.3390/d11080136', label: 'MDPI Diversity' } },
];

/** Το υπόβαθρο του χάρτη — όχι πηγή μετρήσεων, αλλά δεδομένα τρίτου στην οθόνη. */
export const BASEMAP: Link & { licence: string } = {
  href: 'https://www.openstreetmap.org/copyright', label: '© OpenStreetMap contributors', licence: 'ODbL',
};
