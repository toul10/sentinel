#!/usr/bin/env python3
"""
Διαύγεια — αποφάσεις υγειονομικών μέτρων για δίθυρα μαλάκια στον Θερμαϊκό.

ΓΙΑΤΙ ΥΠΑΡΧΕΙ. Ο Θερμαϊκός **δεν έχει** δημόσιο δίκτυο παρακολούθησης τοξικού φυτοπλαγκτού —
εκτός από ένα που κανείς δεν διάβασε ποτέ ως τέτοιο. Κάθε φορά που η Εργαστηριακή Μονάδα
Θαλάσσιων Τοξικών Μικροφυκών του ΑΠΘ βρίσκει *Dinophysis*, *Alexandrium* ή *Pseudo-nitzschia*
πάνω από τα όρια, ο Αντιπεριφερειάρχης εκδίδει απόφαση που **γράφει μέσα της τον αριθμό
κυττάρων ανά λίτρο, το είδος και το σημείο δειγματοληψίας**. Οι αποφάσεις αναρτώνται στη Διαύγεια.

Δηλαδή: **εβδομαδιαία, ποσοτική, γεωαναφερμένη σειρά τοξικού φυτοπλαγκτού με βάθος δεκαετίας,
δωρεάν και μηχανικά αναγνώσιμη.** Είναι το κοντινότερο σε ground truth για HAB που θα αποκτήσει
ποτέ αυτό το έργο χωρίς δικό του fluorometer.

Η ΠΑΓΙΔΑ, ΚΩΔΙΚΟΠΟΙΗΜΕΝΗ. Μια απαγόρευση **δεν σημαίνει άνθιση**. Δεκάδες οφείλονται σε
έλλειψη δείγματος ή **βλάβη οργάνου** — στις 26/09/2025 έκλεισαν πέντε ζώνες ταυτόχρονα επειδή
χάλασε ένας χρωματογράφος στην Αθήνα. Γι' αυτό κάθε γραμμή φέρει `reason_class`, και όποιος
μετρήσει «απαγορεύσεις» αντί για `reason_class == "toxic_phytoplankton"` θα βγάλει λάθος
συμπέρασμα. Το ίδιο ισχύει και αντίστροφα: το `cells_per_l` υπάρχει **μόνο** στις γραμμές
τοξικού φυτοπλαγκτού.

ΟΡΙΑ ΤΟΥ PARSER, ΡΗΤΑ:
  • Δουλεύει μόνο σε αποφάσεις που έχουν κείμενο. Όσες είναι σαρωμένες εικόνες βγαίνουν με
    `parse_status = "no_text"` και **μένουν στο CSV** — δεν εξαφανίζονται σιωπηλά.
  • Το `reason_class` προκύπτει από λέξεις-κλειδιά. Όπου καμία δεν ταιριάξει, γράφεται
    `unclassified` και το `subject_raw` μένει για ανθρώπινο μάτι. Ποτέ μαντεψιά.
  • Οι ημερομηνίες είναι **της απόφασης** (`issueDate` της Διαύγειας), όχι της δειγματοληψίας.
    Η δειγματοληψία προηγείται συνήθως 1–7 ημέρες. Δεν το εφευρίσκουμε.

ΤΙ ΣΗΜΑΙΝΕΙ Η ΑΙΤΙΑ (κανόνας 2026-09-13). Η αιτία είναι η **ενεργή αιτία ΑΥΤΟΥ του κλεισίματος**
όπως τη γράφει το διατακτικό. Πρόταση που μόνο αναφέρει προηγούμενο ή εν ισχύ κλείσιμο («Η ζώνη
είναι κλειστή λόγω ανεύρεσης … από τις …») **δεν δίνει ποτέ αιτία**. Αν το έγγραφο δίνει αριθμό
κυττάρων τοξικού γένους ή υπέρβαση ως αφορμή, η αιτία είναι `toxic_phytoplankton` — **και όταν
αναφέρει παράλληλα** εργαστηριακή ή δειγματοληπτική δυσκολία. `administrative_or_lab_failure` μόνο
όταν κανένα εύρημα οργανισμού, τοξίνης ή μικροβίου δεν προκαλεί την απόφαση. Salmonella / E. coli /
άλλα βακτήρια → `microbiological`. Τοξίνη μετρημένη στη σάρκα → `biotoxin_flesh`. Λήξη της παραγωγικής
περιόδου → `production_period_end`, μόνο όταν το ίδιο το διατακτικό τη δίνει ως αιτία και δεν υπάρχει ούτε
εύρημα ούτε έλλειψη δείγματος. Έξι παλιότερες αποφάσεις τη γράφουν στο «έχοντας υπόψη» και κλείνουν λόγω
«έλλειψης δειγμάτων»· μένουν `administrative_or_lab_failure`.

`reason_basis` — ΚΛΕΙΣΤΟ ΛΕΞΙΛΟΓΙΟ, μία τιμή ανά γραμμή (`REASON_BASIS`):
  exceedance                 toxic · γένος + υπέρβαση ορίου («άνω/πάνω από τα όρια λήψης μέτρων»,
                             «άνω των ορίων»)
  count_stated               toxic · γένος + αριθμός κυττάρων ως αφορμή, χωρίς διατύπωση ορίου
  alert_limit_precautionary  toxic · γένος με αριθμό στα/πάνω από τα όρια ΕΠΑΓΡΥΠΝΗΣΗΣ, και
                             προληπτικό μέτρο (αδυναμία εντατικοποίησης / μη επαναληπτική δειγματοληψία)
  flesh_toxin_detected       biotoxin_flesh · τιμή μg/kg ή «ύπαρξη βιοτοξινών» στη σάρκα
  pathogen_detected          microbiological · E. coli, Salmonella, άλλο βακτήριο/ιός
  no_sample_or_result        administrative_or_lab_failure · κανένα εύρημα· δείγμα, εργαστήριο, καιρός
  alert_limit_no_count       toxic · ονομασμένο τοξικό γένος «στα όρια επαγρύπνησης», ΧΩΡΙΣ αριθμό
  presence_no_count          toxic · «παρουσία» ονομασμένου τοξικού γένους, χωρίς αριθμό ή όριο
                             (τα δύο αυτά: κρίση owner 2026-09-13 — ονομασμένο τοξικό γένος ως αφορμή
                             είναι βιολογικό εύρημα· ως `unclassified` θα υποκαταμετρούσαν. Αφορούν
                             77ΑΡ7ΛΛ-3ΡΜ, ΩΖΠΚ7ΛΛ-ΛΗΟ, 61ΕΔ7ΛΛ-7ΥΡ. Δεν φέρουν `cells_per_l`.)
  production_period_end      production_period_end · «λόγω λήξης της παραγωγικής περιόδου» στο διατακτικό
                             (πρώτη φορά: Ψ0Κ97ΛΛ-Ο3Γ, 2026-12-17). Καμία άνθιση, κανένα εργαστηριακό θέμα.
  reference_only             unclassified · το διατακτικό μόνο αναφέρει προηγούμενο κλείσιμο
  no_rule_matched            unclassified · καμία υπογραφή στο ενεργό τμήμα
  no_text                    unclassified · σαρωμένο PDF χωρίς κείμενο
  n_a                        άρση — δεν έχει αιτία

Τι δείχνουν οι αποφάσεις και ποιες παγίδες έχουν: `docs/70` §13.
"""
from __future__ import annotations

import argparse
import csv
import json
import re
import subprocess
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
RAW = ROOT / "data" / "raw" / "diavgeia"
OUT = ROOT / "data" / "curated" / "shellfish_closures.csv"

API = "https://diavgeia.gov.gr/luminapi/api/search"
DOC = "https://diavgeia.gov.gr/doc/"
ORG = "5009"          # Περιφέρεια Κεντρικής Μακεδονίας
UA = "open-data-platform/1.0"

FIELDS = ["ada", "issue_date", "zone", "act_type", "reason_class", "reason_basis", "species",
          "cells_per_l", "toxin_value", "toxin_unit", "station_codes",
          "subject_raw", "parse_status", "url"]

# Οι ζώνες που ανήκουν στον Θερμαϊκό. Γράφονται στη ΓΕΝΙΚΗ όπως εμφανίζονται στα θέματα των
# αποφάσεων («ΓΙΑ ΤΗ ΖΩΝΗ ΤΗΣ ΧΑΛΑΣΤΡΑΣ»), γιατί εκεί γίνεται το ταίριασμα.
ZONES = {
    "ΧΑΛΑΣΤΡΑΣ": "Χαλάστρα",
    "ΠΕΡΑΙΑΣ": "Περαία",
    "ΚΥΜΙΝΩΝ": "Κύμινα",
    "ΑΓΓΕΛΟΧΩΡΙΟΥ": "Αγγελοχώρι",
    "ΕΠΑΝΟΜΗΣ": "Επανομή",
    "ΑΓΙΑΣ ΤΡΙΑΔΑΣ": "Αγία Τριάδα",
    "ΚΛΕΙΔΙΟΥ": "Κλειδί Ημαθίας",
    # ⚠ ΠΡΟΣΤΕΘΗΚΕ 2026-09-12 (`24` §2.91). Έλειπε επί δεκαετία, και είναι η **κοντινότερη ζώνη
    # στο σημείο του σταθμού μετά τις τρεις πρώτες**: Θ11 ΠΑΛΙΟΜΑΝΑ, **6,344 km**. Μετρημένο με
    # το ίδιο `list_decisions`: **67 αποφάσεις**. Καμία τους δεν υπάρχει στο curated CSV.
    "ΠΑΛΙΟΜΑΝΑΣ": "Παλιομάνα",
}

# ΖΩΝΕΣ ΖΔΜ ΠΟΥ ΥΠΑΡΧΟΥΝ ΣΤΟ ΜΗΤΡΩΟ ΚΑΙ ΔΕΝ ΕΧΟΥΝ ΚΑΜΙΑ ΑΠΟΦΑΣΗ — γραμμένες, όχι ξεχασμένες.
#
# ΓΙΑΤΙ ΔΕΝ ΜΠΑΙΝΟΥΝ ΣΤΟ `ZONES`: το `list_decisions` θεωρεί — σωστά — ότι **μηδέν αποτελέσματα σε
# ζώνη με ιστορικό δεν είναι έγκυρη απάντηση** και σηκώνει εξαίρεση. Αν έμπαιναν εδώ, κάθε
# εκτέλεση του importer θα **απέτυχε**. Άρα καταγράφονται χωριστά, με τον λόγο.
#
# ΚΑΙ Η ΠΑΓΙΔΑ ΤΗΣ ΕΡΜΗΝΕΙΑΣ, ΡΗΤΑ: **μηδέν αποφάσεις ΔΕΝ σημαίνει καθαρό νερό.** Σημαίνει ότι δεν
# εκδόθηκε πράξη — ίσως γιατί η ζώνη δεν είναι σε παραγωγή, ίσως γιατί δεν δειγματολήφθηκε ποτέ.
# Η απουσία απόφασης δεν είναι μέτρηση.
ZONES_NO_DECISIONS = {
    "ΚΑΡΑΜΠΟΥΡΝΑΚΙ": "Θ9 — 3,605 km· 0 αποτελέσματα στη Διαύγεια (ελέγχθηκε 2026-09-12)",
    "ΧΗΝΑΡΟΥ": "Θ10 — 4,004 km· 0 αποτελέσματα στη Διαύγεια (ελέγχθηκε 2026-09-12)",
}

# ⚠ PSEUDO-NITZSCHIA: Η ΠΚΜ ΤΟ ΓΡΑΦΕΙ ΟΠΩΣ ΤΗΣ ΕΡΘΕΙ (διορθώθηκε 2026-09-13).
# Το παλιό `pseudo\s*-?\s*nitzschia` δεν έπιανε το «Pseudo- nitzchia.spp.» του `Ψ6Λ37ΛΛ-ΥΘ7`
# (Παλιομάνα 2022-03-30, **1.897.248 κυτ/L**): κενό γένος ⇒ η απόφαση συγχωνεύτηκε με το
# επεισόδιο *Alexandrium* της ίδιας εβδομάδας, που έδειχνε δημόσια *Alexandrium* με το μέγιστο
# κυττάρων του *Pseudo-nitzschia*. Δεκτές πια: nitzschia / nitzchia / nitschia / nitzhia, με ή
# χωρίς παύλα (και τυπογραφική παύλα), με ή χωρίς κενό γύρω της. Ένα constant, δύο χρήσεις
# (`SPECIES` και `_toxic_basis`), ώστε να μην ξαναχωρίσουν.
PSEUDO_NITZSCHIA = r"pseudo\s*[-‐‑–]?\s*nit[zs]{0,2}c?hia"

# Τα είδη που κλείνουν ζώνες. Το κλειδί είναι πεζό-ανεξάρτητο prefix· η τιμή είναι το κανονικό
# όνομα και ο τύπος τοξίνωσης — DSP/PSP/ASP/YTX — που είναι το μόνο που ενδιαφέρει τον χρήστη.
#
# ⚠ ΚΑΘΕ ΕΤΙΚΕΤΑ ΕΔΩ ΠΡΕΠΕΙ ΝΑ ΑΝΤΙΣΤΟΙΧΕΙ ΣΕ ΓΕΝΟΣ ΤΟΥ `tools/hab/consolidate_events.py::GENERA`.
# Αλλιώς η απόφαση βγαίνει με **κενό γένος**, που στην επιτρεπτική πολιτική είναι συμβατό με
# ΟΛΑ — και συγχωνεύεται σιωπηλά σε όποιο επεισόδιο είναι κοντά. Φύλακας:
# `import_diavgeia_shellfish_test.py`.
SPECIES = [
    (r"dinophysis", "Dinophysis spp. (DSP)"),
    (r"alexandrium", "Alexandrium sp. (PSP)"),
    (PSEUDO_NITZSCHIA, "Pseudo-nitzschia spp. (ASP)"),
    (r"lingulodinium", "Lingulodinium polyedrum"),
    (r"gonyaulax", "Gonyaulax spp."),
    (r"prorocentrum", "Prorocentrum spp."),
    (r"karenia", "Karenia spp."),
    # ΠΡΟΣΤΕΘΗΚΕ 2026-09-13. Έλειπε, και **τέσσερις** αποφάσεις λήψης μέτρων έβγαιναν με κενό
    # γένος: `ΨΘΩΟ7ΛΛ-6ΤΖ` (Παλιομάνα 2017-05-05, 1870 κυτ/L), `618Σ7ΛΛ-ΡΙΣ` (Αγγελοχώρι
    # 2023-04-20), `61ΦΛ7ΛΛ-ΤΞ2` (Περαία 2024-08-28), `9ΡΖ07ΛΛ-4Ω0` (Χαλάστρα 2024-08-28).
    # Παράγει γεσοτοξίνες (YTX). Ταξινομικά συνώνυμο του *Gonyaulax grindleyi* — αλλά οι αποφάσεις
    # το γράφουν *Protoceratium*, και ο πίνακας συμβατότητας γενών (`GENERA`) το κρατά **χωριστό
    # γένος**. Η συνωνυμία ΔΕΝ εφαρμόζεται: μετρημένο, αλλάζει μηδέν επεισόδια σε κάθε gap.
    (r"protoceratium", "Protoceratium reticulatum (YTX)"),
]

# ── ΤΑΞΙΝΟΜΗΣΗ ΑΙΤΙΑΣ: ΕΝΕΡΓΟ ΤΜΗΜΑ + ΠΡΟΤΕΡΑΙΟΤΗΤΑ (αντικατέστησε τη «σειρά REASONS», 2026-09-13) ──
#
# ΚΡΙΣΙΜΟ, ΑΜΕΤΑΒΛΗΤΟ: εφαρμόζεται ΜΟΝΟ στο διατακτικό, ΠΟΤΕ σε ολόκληρο το PDF. Κάθε απόφαση
# κουβαλά boilerplate που αναφέρει βιοτοξίνες, όρια και εργαστήρια ανεξάρτητα από την πραγματική
# αιτία· ταξινόμηση πάνω στο πλήρες κείμενο έβγαζε 11/12 «biotoxin_flesh».
#
# ΓΙΑΤΙ ΑΛΛΑΞΕ. Η παλιά λογική ήταν «το πρώτο regex του REASONS που ταιριάζει ΟΠΟΥΔΗΠΟΤΕ στο
# διατακτικό κερδίζει». Ο έλεγχος και των 419 αποφάσεων βρήκε τρία σχήματα αποτυχίας με την ίδια
# ρίζα — **το ότι μια λέξη υπάρχει δεν λέει ότι είναι η αιτία ΑΥΤΗΣ της απόφασης**:
#   • ΑΝΑΦΟΡΑ σε προηγούμενο κλείσιμο («Οι ζώνες της Χαλάστρας είναι κλειστές λόγω ανεύρεσης …
#     Dinophysis από τις 18/12/2019») έδινε toxic σε αποφάσεις για οκαδαϊκό οξύ ή Salmonella·
#   • το admin, πρώτο στη σειρά, ΕΚΡΥΒΕ μετρημένα κύτταρα πάνω από τα όρια όταν το ίδιο κείμενο
#     ανέφερε και βλάβη εργαστηρίου·
#   • ΑΡΝΗΣΗ: «δεν επέτρεψαν την δειγματοληψία … για τον έλεγχο του τοξικού φυτοπλαγκτού» → toxic.
#
# Ο ΚΑΝΟΝΑΣ (βλ. και το λεξιλόγιο `REASON_BASIS` στο docstring):
#   1. ΕΝΕΡΓΟ ΤΜΗΜΑ = διατακτικό ΜΕΙΟΝ (α) προτάσεις που μόνο αναφέρουν προηγούμενο/εν ισχύ
#      κλείσιμο («Η ζώνη … είναι/παραμένει κλειστή …») και (β) απόσυρση παρτίδων / υπογραφή.
#   2. ΕΥΡΗΜΑΤΑ στο ενεργό τμήμα:
#        toxic — γένος (ή «ανεύρεση τοξικού φυτοπλαγκτού») με αριθμό κυττάρων ή διατύπωση ορίου
#                ΣΤΗ ΣΥΝΕΧΕΙΑ του (≤ `_TOX_WINDOW` χαρακτήρες)· η σκέτη λέξη «φυτοπλαγκτόν» δεν αρκεί
#        flesh — τιμή μg/kg ή «ύπαρξη … βιοτοξινών» (ΟΧΙ «έλλειψη δειγμάτων για τον έλεγχο των βιοτοξινών»)
#        micro — E. coli, Salmonella, άλλο βακτήριο/ιός
#        admin — έλλειψη/ακαταλληλότητα δείγματος, βλάβη, καιρός, μη λειτουργία εργαστηρίου
#   3. ΠΡΟΤΕΡΑΙΟΤΗΤΑ: toxic (με αριθμό ή υπέρβαση) > flesh > micro > toxic με γένος ΧΩΡΙΣ αριθμό
#      (όρια επαγρύπνησης ή «παρουσία» — κρίση owner 2026-09-13) > admin > λήξη περιόδου > unclassified.
#      Γι' αυτό το ΨΥΣΟ7ΛΛ-Η3Β (PSP μετρημένη στη σάρκα + Alexandrium ostenfeldii χωρίς αριθμό) είναι flesh.
#      Το admin ισχύει ΜΟΝΟ όταν κανένα εύρημα οργανισμού, τοξίνης ή μικροβίου δεν προκαλεί την απόφαση.
#      Ένα admin κείμενο ΔΙΠΛΑ σε μετρημένο εύρημα δεν ακυρώνει το εύρημα.
_REF_CLOSURE = re.compile(
    r"(?<![^\W\d_])(?:Η|Οι)\s+ζ[ώω]ν(?:η|ες)\s+(?:τ(?:ης|ων|ου)\s+)?\S+\s+"
    r"(?:είναι|παραμένει|παραμένουν)\s+(?:ήδη\s+)?κλειστ.*?(?=Επιβάλ|Επιπλέον|Επίσης|Με εντολή|$)",
    re.S)
_NON_REASON = re.compile(r"(?:Επιβάλ|Επιπλέον\s+ανακαλ|Με εντολή|Κοινοποίηση).*?(?=Επίσης|$)", re.S)

_TOX_WINDOW = 320
_TOX_PHRASE = r"ανε[υύ]ρ\w*\s+τοξικ\w*\s+φυτοπλαγκ\w*"
_COUNT = re.compile(r"κ[υύ]τ\.?\s*/\s*l|κυττάρ\w*\s*/\s*l|cells\s*/\s*l"
                    r"|(?<![^\W\d_])[θηπh]\s?\d{1,2}\s*=\s*\d")
_LIMIT = re.compile(r"[όο]ρ[ιί](?:α|ων|ου)(?![^\W\d_])")
_ALERT = re.compile(r"επαγρ[ύυ]πν")
_ACTION = re.compile(r"λήψης\s+μέτρων|λήψη\s+υγειονομικών\s+μέτρων|άνω\s+των\s+ορίων")
_PRECAUTION = re.compile(r"αδυναμ\w*\s+παρακολούθησ|μη\s+επαναλ\w*\s+δειγματοληψ|εντατικοποί")
_FLESH = re.compile(r"\d\s*(?:μg|µg|mg)\s*/\s*kg|(?<!μη\s)ύπαρξ\w*\s+(?:\S+\s+){0,2}(?:βιοτοξ|τοξίν)"
                    r"|οκαδαϊκ|okadaic|psp\s*,?\s*equiv")
_MICRO = re.compile(r"e\.?\s*coli|escherichia|salmonell|σαλμονέλ|listeri|vibrio|norovir|νοροϊ"
                    r"|μικροβιολογ|κολοβακτηρ|(?<![^\W\d_])mpn(?![^\W\d_])")
# ⚠ «δεν επέτρεψαν την δειγματοληψία» (`ΨΟΖΙ7ΛΛ-Τ68`, `ΩΥΟ37ΛΛ-Λ4Τ`, 2022-02-03): καιρική
# απαγόρευση. Παραμένει επίσημο μέτρο για το καθεστώς ζώνης (το `build_zone_status.py` διαβάζει
# `act_type`)· απλώς δεν είναι εύρημα φυτοπλαγκτού.
_ADMIN = re.compile(r"βλάβη|βλάβης|αδυναμ|μη λειτουργ|έλλειψη|ελλειψη|μη αποστολ|ακαταλληλ|ακατάλληλ"
                    r"|δεν (?:έχουν )?απεστάλ|εκκρεμ|μη διενέργει|μη αποδεκτ|μη ολοκληρ|μη προσκόμισ"
                    r"|δεν\s+επ[έε]τρεψ\w*\s+(?:τη[νς]?\s+)?δειγματοληψ|δεν\s+πραγματοποι[ήη]θηκε"
                    r"|(?:δυσμεν|[έε]ντον)\w*\s+καιρικ")
_SEASON_END = re.compile(r"λ[ήη]ξη\w*\s+(?:της\s+)?παραγωγικ\w*\s+περι[όο]δ")

REASON_BASIS = {
    "toxic_phytoplankton": ("exceedance", "count_stated", "alert_limit_precautionary",
                            "alert_limit_no_count", "presence_no_count"),
    "biotoxin_flesh": ("flesh_toxin_detected",),
    "microbiological": ("pathogen_detected",),
    "administrative_or_lab_failure": ("no_sample_or_result",),
    "production_period_end": ("production_period_end",),
    "unclassified": ("reference_only", "no_rule_matched", "no_text"),
    "n_a": ("n_a",),
}
_TOXIC_BASES = ("exceedance", "alert_limit_precautionary", "count_stated")
_BASIS_ORDER = _TOXIC_BASES + ("alert_limit_no_count", "presence_no_count")


def operative(body: str) -> tuple[str, list[str]]:
    """Το ΕΝΕΡΓΟ τμήμα του διατακτικού και τα αποσπάσματα που αφαιρέθηκαν ως αναφορές."""
    refs = [m.group(0).strip() for m in _REF_CLOSURE.finditer(body)]
    op = _REF_CLOSURE.sub(" ", body)
    op = _NON_REASON.sub(" ", op)
    return norm(op), refs


def _toxic_basis(low: str) -> str | None:
    hits = [m for pat, _ in SPECIES for m in re.finditer(pat, low)]
    if not hits:
        hits = list(re.finditer(_TOX_PHRASE, low))
    best = None
    for m in hits:
        w = low[m.start(): m.end() + _TOX_WINDOW]
        cnt, lim = bool(_COUNT.search(w)), bool(_LIMIT.search(w))
        if _ALERT.search(w) and (_PRECAUTION.search(w) or not _ACTION.search(w)):
            b = "alert_limit_precautionary" if cnt else "alert_limit_no_count"
        elif lim:
            b = "exceedance"
        elif cnt:
            b = "count_stated"
        else:
            b = "presence_no_count"
        if best is None or _BASIS_ORDER.index(b) < _BASIS_ORDER.index(best):
            best = b
    return best


def classify(body: str) -> dict:
    """(reason_class, reason_basis, rule) από το διατακτικό — με ΕΝΕΡΓΟ τμήμα και προτεραιότητα."""
    op, refs = operative(body)
    low = op.lower()
    tox = _toxic_basis(low)
    ref_note = " · αναφορά σε προηγούμενο κλείσιμο εξαιρέθηκε" if refs else ""
    if tox in _TOXIC_BASES:
        extra = []
        if _FLESH.search(low):
            extra.append("και τοξίνη σάρκας")
        if _ADMIN.search(low):
            extra.append("και εργαστηριακό/δειγματοληπτικό πρόβλημα")
        rule = "toxic: γένος + " + {"exceedance": "υπέρβαση ορίου", "count_stated": "αριθμός κυττάρων",
                                    "alert_limit_precautionary": "όρια επαγρύπνησης + προληπτικό μέτρο"}[tox]
        rule += (" (" + ", ".join(extra) + " — το εύρημα υπερισχύει)" if extra else "")
        return dict(reason_class="toxic_phytoplankton", reason_basis=tox, operative=op, refs=refs,
                    rule=rule + ref_note)
    if _FLESH.search(low):
        return dict(reason_class="biotoxin_flesh", reason_basis="flesh_toxin_detected", operative=op,
                    refs=refs, rule="flesh: τοξίνη μετρημένη στη σάρκα" + ref_note)
    if _MICRO.search(low):
        return dict(reason_class="microbiological", reason_basis="pathogen_detected", operative=op,
                    refs=refs, rule="micro: βακτήριο/δείκτης στη σάρκα" + ref_note)
    if tox:
        # Κρίση owner 2026-09-13: ονομασμένο τοξικό γένος ως αφορμή = βιολογικό εύρημα, όχι «δεν ξέρω».
        return dict(reason_class="toxic_phytoplankton", reason_basis=tox, operative=op, refs=refs,
                    rule="toxic: γένος " + {"alert_limit_no_count": "στα όρια επαγρύπνησης χωρίς αριθμό",
                                            "presence_no_count": "παρόν χωρίς αριθμό ή όριο"}[tox]
                    + " (κρίση owner 2026-09-13)" + ref_note)
    if _ADMIN.search(low):
        return dict(reason_class="administrative_or_lab_failure", reason_basis="no_sample_or_result",
                    operative=op, refs=refs, rule="admin: κανένα εύρημα· δείγμα/εργαστήριο/καιρός" + ref_note)
    if _SEASON_END.search(low):
        return dict(reason_class="production_period_end", reason_basis="production_period_end",
                    operative=op, refs=refs, rule="λήξη παραγωγικής περιόδου στο διατακτικό" + ref_note)
    return dict(reason_class="unclassified", reason_basis="reference_only" if refs else "no_rule_matched",
                operative=op, refs=refs, rule="καμία υπογραφή στο ενεργό τμήμα" + ref_note)


# Πού τελειώνει η αιτιολογία και αρχίζει το boilerplate. Ό,τι ακολουθεί δεν ταξινομείται.
TAIL = re.compile(r"Υπενθυμ[ίι]ζ|Την εφαρμογ|Η παρούσα|Κατά της παρούσ|ΑΚΡΙΒΕΣ ΑΝΤΙΓΡΑΦΟ", re.I)


def fetch_json(q: str, size: int, page: int) -> dict:
    url = f"{API}?{urllib.parse.urlencode({'q': q, 'size': size, 'page': page, 'wt': 'json'})}"
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "application/json"})
    with urllib.request.urlopen(req, timeout=60) as fh:
        return json.load(fh)


def list_decisions(zone_key: str) -> list[dict]:
    """Όλες οι αποφάσεις «μέτρων» της ζώνης, με paging. Το `subject:"ΜΕΤΡΩΝ"` κρατά έξω τις
    άσχετες πράξεις (αδειοδοτήσεις, μισθώσεις) που αναφέρουν κι αυτές το τοπωνύμιο."""
    # ΜΟΝΟ η ζώνη στο ερώτημα. Το `AND subject:"ΜΕΤΡΩΝ"` έκοβε έγκυρες αποφάσεις επειδή το
    # «ΛΗΨΗ ΥΓ.ΜΕΤΡΩΝ» τεμαχίζεται αλλιώς από τον indexer — έχαναν 2 στις 5 του δείγματος
    # ελέγχου. Η συνάφεια κρίνεται τοπικά με το `RELEVANT`, που βλέπει ολόκληρο το θέμα.
    q = f'organizationUid:"{ORG}" AND subject:"{zone_key}"'
    out, page = [], 0
    while True:
        d = fetch_json(q, 100, page)
        got = d.get("decisions", [])
        out.extend(got)
        total = d.get("info", {}).get("total", 0)
        # ΜΗΔΕΝ ΑΠΟΤΕΛΕΣΜΑΤΑ ΣΤΗΝ ΠΡΩΤΗ ΣΕΛΙΔΑ ΔΕΝ ΕΙΝΑΙ ΕΓΚΥΡΗ ΑΠΑΝΤΗΣΗ (`24` §2.41).
        # Αν η Διαύγεια απαντήσει 200 με error body ή αλλάξει schema, το `got` είναι [] και το
        # `total` 0 — οπότε ο έλεγχος `len(out) >= total` γίνεται `0 >= 0` και η συνάρτηση
        # επιστρέφει **άδεια λίστα χωρίς exception**. Κάθε ζώνη εδώ έχει ιστορικό δεκαετίας.
        if page == 0 and total == 0 and not got:
            raise RuntimeError(
                f"{q}: 0 αποτελέσματα στην πρώτη σελίδα — πιθανή αλλαγή API ή αποτυχία "
                f"δικτύου. Μηδέν αποφάσεις σε ζώνη με ιστορικό ΔΕΝ είναι έγκυρη απάντηση.")
        if len(out) >= total or not got:
            return out
        page += 1
        time.sleep(0.3)


def pdf_text(ada: str) -> str | None:
    """Κατέβασμα με **τοπική cache**: η Διαύγεια δεν πρέπει να ξαναχτυπηθεί σε κάθε τρέξιμο, και
    το script πρέπει να είναι idempotent και offline-επαναλήψιμο."""
    RAW.mkdir(parents=True, exist_ok=True)
    pdf = RAW / f"{ada}.pdf"
    if not pdf.exists() or pdf.stat().st_size == 0:
        req = urllib.request.Request(DOC + urllib.parse.quote(ada), headers={"User-Agent": UA})
        try:
            with urllib.request.urlopen(req, timeout=90) as fh:
                data = fh.read()
        except Exception as exc:                       # noqa: BLE001
            print(f"    ! {ada}: {exc}")
            return None
        if not data.startswith(b"%PDF"):
            return None
        pdf.write_bytes(data)
        time.sleep(0.3)
    try:
        r = subprocess.run(["pdftotext", "-layout", str(pdf), "-"],
                           capture_output=True, timeout=120)
    except (OSError, subprocess.TimeoutExpired):
        return None
    return r.stdout.decode("utf-8", "replace") if r.returncode == 0 else None


def norm(s: str) -> str:
    return re.sub(r"\s+", " ", s or "").strip()


# Ο τονισμός στα ελληνικά κεφαλαία είναι πραγματική παγίδα: «Άρση».upper() δίνει «ΆΡΣΗ», που δεν
# ταιριάζει με «ΑΡΣΗ». Ξεγέλασε 58 αποφάσεις — όλες όσες είχαν θέμα σε πεζά. Αποτονίζουμε πάντα.
_ACC = str.maketrans("ΆΈΉΊΌΎΏΪΫάέήίόύώϊϋΐΰ", "ΑΕΗΙΟΥΩΙΥαεηιουωιυιυ")


def unaccent(s: str) -> str:
    return (s or "").translate(_ACC)


# Φίλτρο συνάφειας. Το `subject:"ΜΕΤΡΩΝ"` της αναζήτησης ΔΕΝ αρκεί: πέρασαν «περιοριστικά μέτρα
# κυκλοφορίας» για οδικό έργο και «μέτρα σε μολυσμένη από οζώδη δερματίτιδα εκμετάλλευση
# βοοειδών». Και τα δύο περιέχουν το τοπωνύμιο και τη λέξη «μέτρων». Απαιτούμε ρητά συμφραζόμενα
# οστρακοειδών ή υγειονομικών μέτρων ζωνών.
# Δύο συνθήκες, όχι μία λίστα λέξεων:
#   (α) είναι ΠΡΑΞΗ μέτρων — λήψη / άρση / απαγόρευση, ΚΑΙ
#   (β) αφορά υγειονομικά μέτρα ή ρητά οστρακοειδή.
# Το χαλαρό «ΖΩΝΗ» μόνο του έμπαζε περιβαλλοντικές γνωμοδοτήσεις, εγκρίσεις όρων — και μια
# «ΠΡΟΜΗΘΕΙΑ (6) ΚΛΕΙΔΙΩΝ», γιατί η ζώνη «ΚΛΕΙΔΙ» συγκρούεται με το κλειδί-αντικείμενο.
_ACT = re.compile(r"\bΛΗΨΗ|\bΑΡΣΗ|ΑΠΑΓΟΡ", re.I)
# Το «ΥΓ.ΜΕΤΡΩΝ» είναι συχνή συντομογραφία στα θέματα και έκοβε έγκυρες αποφάσεις.
_TOPIC = re.compile(r"ΥΓΕΙΟΝΟΜΙΚ|ΥΓ\.\s*ΜΕΤΡ|ΟΣΤΡΑΚ|ΔΙΘΥΡ|ΜΑΛΑΚΙ|Ζ\.?Δ\.?Μ"
                    r"|ΒΙΟΤΟΞΙΝ|ΦΥΤΟΠΛΑΓΚ|ΜΥΔ", re.I)
# Ρητοί αποκλεισμοί: πράξεις «λήψης μέτρων» που δεν αφορούν θάλασσα.
_NOT_SHELLFISH = re.compile(r"ΔΕΡΜΑΤΙΤΙΔ|ΒΟΟΕΙΔ|ΑΙΓΟΠΡΟΒ|ΠΤΗΝ|ΚΥΚΛΟΦΟΡΙΑΣ|ΓΡΙΠΗ", re.I)

# ΟΙ ΔΥΟ ΥΠΟΓΡΑΦΕΣ ΜΕΣΑ ΣΤΟ PDF. Χρησιμοποιούνται ΜΟΝΟ για τα «maybe» του `relevance()`.
# Η σειρά είναι δεσμευτική: **πρώτα ο αποκλεισμός**. Οι αδειοδοτήσεις αναφέρουν κι αυτές
# «δίθυρα» και «μύδια» — 141 από τα 156 ορφανά PDF είναι ακριβώς αυτό.
# ⚠ ΤΟ `ΜΕΤΕΓΚΑΤΑΣΤΑΣ` ΑΦΑΙΡΕΘΗΚΕ 2026-09-12 — ΗΤΑΝ ΟΛΙΚΟΣ ΑΠΟΡΡΙΠΤΗΣ.
# Εμφανίζεται στην **τυπική παραπομπή κάθε** απόφασης δίθυρων: «περιοχών παραγωγής
# **/μετεγκατάστασης** ζώντων δίθυρων μαλακίων». Μετρημένο στα 440 PDF του δίσκου:
#   • 391 είναι γνήσια υγειονομικά μέτρα σε δίθυρα
#   • και τα **391** πυροδοτούσαν το `_PERMIT_TEXT` ⇒ `confirmed_by_text()` επέστρεφε False
#   • το `ΜΕΤΕΓΚΑΤΑΣΤΑΣ` υπάρχει σε **39 από 40** τυχαία αποκλεισμένα
# Όσα μπήκαν στο CSV επιβίωσαν μόνο επειδή το θέμα του API τα έκανε «yes» και **παρέκαμψαν**
# αυτό το μονοπάτι. Το «maybe» δεν ήταν διαρροή· ήταν **σφραγισμένη πόρτα**.
# Αποτέλεσμα: 112 γνήσιες αποφάσεις έλειπαν — ground truth **28,6 % ελλιπές**.
_PERMIT_TEXT = re.compile(r"ΠΕΡΙΒΑΛΛΟΝΤΙΚ\w* ΟΡ|ΓΝΩΜΟΔΟΤΗΣ|ΑΔΕΙΑ ΛΕΙΤΟΥΡΓ|ΑΠΟΚΕΛΥΦΩΣ"
                          r"|Μ\.Π\.Ε", re.I)
_MEASURE_TEXT = re.compile(r"ΑΠΑΓΟΡΕΥ|ΑΡΣΗ ΤΗΣ ΑΠΑΓΟΡΕΥΣ|ΥΓΕΙΟΝΟΜΙΚ\w* ΜΕΤΡ", re.I)
_SHELLFISH_TEXT = re.compile(r"ΔΙΘΥΡ|ΟΣΤΡΑΚ|ΜΑΛΑΚΙ|ΜΥΔ", re.I)


def confirmed_by_text(text: str) -> bool:
    """Ένα «maybe» γίνεται γραμμή ΜΟΝΟ αν το κείμενο λέει «υγειονομικό μέτρο σε δίθυρα» και
    ΔΕΝ φέρει υπογραφή αδειοδότησης."""
    u = unaccent(norm(text))
    if _PERMIT_TEXT.search(u):
        return False
    return bool(_MEASURE_TEXT.search(u) and _SHELLFISH_TEXT.search(u))


def relevance(subject: str) -> str:
    """«yes» / «maybe» / «no» — ΟΧΙ bool, και ο λόγος αξίζει να γραφτεί.

    ΤΙ ΕΣΠΑΣΕ (2026-09-10). Η πρώτη γραφή απαιτούσε **και** πράξη **και** θεματική λέξη στο
    **θέμα** της απόφασης. Αλλά η ΠΚΜ γράφει τα θέματα όπως της έρθει:

        «ΛΗΨΗ ΥΓΕΙΟΝΟΜΙΚΩΝ ΜΕΤΡΩΝ ΓΙΑ ΤΗΝ ΖΩΝΗ ΤΗΣ ΧΑΛΑΣΤΡΑΣ»   ← περνούσε
        «ΛΗΨΗ ΜΕΤΡΩΝ ΓΙΑ ΒΙΟΤΟΞΙΝΕΣ ,ΧΑΛΑΣΤΡΑ»                    ← ΚΟΒΟΤΑΝ
        «ΛΗΨΗ ΜΕΤΡΩΝ ΧΑΛΑΣΤΡΑ»                                    ← ΚΟΒΟΤΑΝ

    ΠΟΣΟ ΜΕΓΑΛΟ ΕΙΝΑΙ ΤΟ ΠΡΟΒΛΗΜΑ — ΚΑΙ ΜΙΑ ΠΡΩΤΗ ΜΕΤΡΗΣΗ ΠΟΥ ΗΤΑΝ ΛΑΘΟΣ. Σάρωση **2.731**
    αποφάσεων της ΠΚΜ στις 7 ζώνες: 280 δεκτές, 2.451 απορριφθείσες, από τις οποίες **71**
    αναφέρουν οστρακοειδή. Η πρώτη ανάγνωση ήταν «άρα χάνουμε 71» — **λάθος**: σχεδόν όλες
    είναι **αδειοδοτήσεις** (Έγκριση Περιβαλλοντικών Όρων, γνωμοδοτήσεις για μυδοκαλλιέργεια,
    εργαστήρια αποκελύφωσης), **όχι** υγειονομικά μέτρα. Έλεγχος στα 156 ήδη κατεβασμένα PDF
    που δεν είχαν γραμμή: **141 αδειοδοτήσεις, 15 άλλο, ΜΗΔΕΝ υγειονομικά μέτρα.**

    Το φίλτρο δηλαδή **δεν έχανε μαζικά**. Έχανε **στοχευμένα**, εκεί που το θέμα είναι φτωχό:
    το «ΛΗΨΗ ΜΕΤΡΩΝ ΓΙΑ ΒΙΟΤΟΞΙΝΕΣ ,ΧΑΛΑΣΤΡΑ» και το «ΛΗΨΗ ΜΕΤΡΩΝ ΧΑΛΑΣΤΡΑ» είναι γνήσιες
    αποφάσεις που έμεναν έξω. Το κέρδος είναι **λίγες αποφάσεις**, όχι δεκάδες — και λέγεται
    έτσι.

    Ο ΚΑΝΟΝΑΣ ΠΟΥ ΜΠΗΚΕ: το **θέμα** δεν αποφασίζει μόνο του όταν είναι φτωχό. Πράξη χωρίς
    θεματική λέξη γίνεται **«maybe»** και κρίνεται από το **κείμενο του PDF**. Και επειδή
    ακριβώς εκεί ζουν οι 141 αδειοδοτήσεις, η επιβεβαίωση **απορρίπτει ρητά** ό,τι φέρει
    υπογραφή αδειοδότησης (`_PERMIT_TEXT`) πριν κοιτάξει οτιδήποτε άλλο. Χωρίς αυτό, το
    «άνοιγμα» του φίλτρου θα έμπαζε 141 άδειες μυδοκαλλιέργειας ως «απαγορεύσεις».
    """
    s = unaccent(norm(subject))
    if _NOT_SHELLFISH.search(s):
        return "no"
    if not _ACT.search(s):
        return "no"
    return "yes" if _TOPIC.search(s) else "maybe"


def dispositive(text: str) -> str:
    """Το **διατακτικό** — από το «ΑΠΟΦΑΣΙΖΟΥΜΕ» ως το boilerplate. Εκεί και μόνο εκεί ζει η
    αιτία. Αν δεν βρεθεί, γυρνά κενό: προτιμότερο `unclassified` από λάθος ταξινόμηση."""
    flat = norm(text)
    m = re.search(r"ΑΠΟΦΑΣΙΖ\w*", flat)
    if not m:
        return ""
    body = flat[m.end():]
    t = TAIL.search(body)
    return body[:t.start()] if t else body[:1200]


_STATION_PAIR = re.compile(r"(?<![^\W\d_])([ΘΗΠθH])\s?(\d{1,2})\s*=\s*([\d.]+)")
_ST_NORM = str.maketrans({"θ": "Θ", "H": "Η"})


def cells_of(op: str) -> list[str]:
    """κύτταρα/L από το ΕΝΕΡΓΟ τμήμα. Δύο μορφές στην πράξη:
      «(Θ13=1.696, Θ14=3870, Θ16=783 κυτ./L)»  → ζεύγη σημείο=τιμή, ΟΛΑ σημαντικά
      «(1.957, 1565 κυτ/L)»                    → σκέτοι αριθμοί
    Η αρχική υλοποίηση κρατούσε μόνο την τελευταία τιμή (783 αντί 1696/3870/783).
    ⚠ ΔΙΟΡΘΩΣΕΙΣ 2026-09-13: (α) πεζό «θ13=304» και λατινικό «H10=5.261» (Κλειδί) δεν
    αναγνωρίζονταν ως σταθμοί — το `6ΠΚΧ7ΛΛ-0Γ5` έβγαινε χωρίς κύτταρα· (β) στο «298.909 κυτ/L
    στη Θ13 , 219.421 κυτ/L» ο αριθμός ΣΤΑΘΜΟΥ «13» διαβαζόταν ως κύτταρα (`6Τ9Ξ7ΛΛ-ΑΞΜ`)."""
    pairs = _STATION_PAIR.findall(op)
    if pairs:
        return [f"{l.translate(_ST_NORM)}{n}={v.replace('.', '')}" for l, n, v in pairs
                if v.replace(".", "").isdigit()]
    low, out = op.lower(), []
    for m in re.finditer(r"κ[υύ]τ\.?\s*/\s*l", low):
        j = m.start()
        while j > 0 and low[j - 1] in "0123456789., \t":
            j -= 1
        seg = low[j:m.start()]
        toks = re.findall(r"\d[\d.]*", seg[-60:])
        if toks and len(seg) <= 60 and j > 0 and low[j - 1] in "θηπh" \
                and re.match(r"\s?\d{1,2}(?!\d)", seg):
            toks = toks[1:]                       # «Θ13 , 219.421 κυτ/L»: το 13 είναι σταθμός
        for tok in toks:
            v = tok.replace(".", "")
            if v.isdigit() and int(v) > 0:
                out.append(v)
    return out


def parse(text: str, act: str) -> dict:
    """Ό,τι μπορεί να βγει με βεβαιότητα από το διατακτικό. Ό,τι δεν βγαίνει, μένει κενό."""
    body = dispositive(text)

    # ΟΙ ΑΡΣΕΙΣ ΔΕΝ ΕΧΟΥΝ ΑΙΤΙΑ. Λένε «διότι εξέλειπαν οι λόγοι» και τίποτε άλλο — κάθε
    # ταξινόμησή τους θα ήταν κατασκευή. Το `n_a` είναι τιμή, όχι κενό: ξεχωρίζει το
    # «δεν εφαρμόζεται» από το «δεν κατάφερα να το βρω» (`unclassified`).
    if act == "άρση":
        return {"reason_class": "n_a", "reason_basis": "n_a", "species": "", "cells_per_l": "",
                "toxin_value": "", "toxin_unit": "", "station_codes": ""}

    c = classify(body)
    op = c["operative"]
    low = op.lower()
    species = [label for pat, label in SPECIES if re.search(pat, low)]
    # Τα κύτταρα/L υπάρχουν ΜΟΝΟ στις γραμμές τοξικού φυτοπλαγκτού (docstring).
    cells = cells_of(op) if c["reason_class"] == "toxic_phytoplankton" else []

    # τοξίνες στη σάρκα — «ΟΑ 310,47 μg/kg», «10,13 mg/kg»
    tox_v = tox_u = ""
    m = re.search(r"(\d+[.,]?\d*)\s*(μg\s*/\s*kg|µg\s*/\s*kg|mg\s*/\s*kg)", op, re.I)
    if m:
        tox_v = m.group(1).replace(",", ".")
        tox_u = re.sub(r"\s+", "", m.group(2))

    # σημεία δειγματοληψίας: Θ07, Θ13, Η10, Π48 … (και πεζό θ / λατινικό H, κανονικοποιημένα)
    stations = sorted({f"{l.translate(_ST_NORM)}{n}" for l, n in
                       re.findall(r"(?<![^\W\d_])([ΘΗΠθH])\s?(\d{1,2})(?!\d)(?![^\W\d_])", op)})

    return {
        "reason_class": c["reason_class"],
        "reason_basis": c["reason_basis"],
        "species": " · ".join(species),
        "cells_per_l": " · ".join(cells),
        "toxin_value": tox_v,
        "toxin_unit": tox_u,
        "station_codes": " ".join(stations),
    }


# ⚠ ΤΟ ΔΙΑΤΑΚΤΙΚΟ ΕΙΝΑΙ Η ΑΥΘΕΝΤΙΑ, ΟΧΙ ΤΟ ΘΕΜΑ (προστέθηκε 2026-09-12).
# Το `act_type` τροφοδοτεί την **τρέχουσα κατάσταση ζώνης** στην αρχική σελίδα — μια λάθος
# τιμή λέει «δεν υπάρχει ενεργό μέτρο» ενώ ισχύει απαγόρευση. Μετρημένο σε 359 έγγραφα:
#   161/161 άρσεις γράφουν «**επιτρέπουμε**» · 197/198 λήψεις γράφουν «**απαγορεύουμε**»
# Η ΜΙΑ εξαίρεση (`9ΔΛΥ7ΛΛ-1ΣΥ`, Περαία 2026-02-27) είχε θέμα που έμοιαζε λήψη, ενώ το
# διατακτικό έλεγε «Αίρουμε τα υγειονομικά μέτρα … και επιτρέπουμε». Ήταν άρση.
# Γι' αυτό το θέμα δίνει πλέον **υπόθεση** και το διατακτικό **αποφασίζει**.
_DISP_LIFT = re.compile(r"ΕΠΙΤΡΕΠ", re.I)
_DISP_BAN = re.compile(r"ΑΠΑΓΟΡΕΥ", re.I)


def act_type_from_text(text: str, fallback: str) -> str:
    """Διαβάζει ΜΟΝΟ το διατακτικό. Επιστρέφει το `fallback` αν δεν αποφαίνεται."""
    d = unaccent(norm(dispositive(text))).upper()
    lift, ban = bool(_DISP_LIFT.search(d)), bool(_DISP_BAN.search(d))
    if lift and not ban:
        return "άρση"
    if ban and not lift:
        return "λήψη"
    return fallback


def act_type_of(subject: str) -> str:
    s = unaccent(norm(subject)).upper().replace(" ", "")
    if s.startswith("ΑΡΣΗ") or "ΑΡΣΗΥΓΕΙΟΝΟΜΙΚ" in s or "ΑΡΣΗΜΕΤΡΩΝ" in s:
        return "άρση"
    if "ΑΡΣΗ" in s and "ΛΗΨΗ" not in s:
        return "άρση"
    if "ΛΗΨΗ" in s or "ΑΠΑΓΟΡ" in s:
        return "λήψη"
    return ""


def main(check: bool, limit: int) -> int:
    rows: list[dict] = []
    seen: set[str] = set()
    failed_zones: list[str] = []
    n_maybe_kept = n_maybe_rejected = n_maybe_unresolved = 0
    n_act_corrected = 0
    for key, label in ZONES.items():
        print(f"\n{label} ({key})")
        try:
            decisions = list_decisions(key)
        except Exception as exc:                        # noqa: BLE001
            # ΔΕΝ αρκεί ένα `continue`: μια χαμένη ζώνη ακρωτηριάζει σιωπηλά το ground truth
            # (η Χαλάστρα μόνη της είναι 82/279 αποφάσεις και 21/57 τοξικά επεισόδια) και το
            # script τερμάτιζε με **exit 0**. Καταγράφεται, και το γράψιμο μπλοκάρεται στο τέλος.
            print(f"  ! αποτυχία αναζήτησης: {exc}")
            failed_zones.append(f"{label}: {exc}")
            continue
        print(f"  {len(decisions)} αποφάσεις")
        for i, d in enumerate(decisions):
            ada = d.get("ada", "")
            if not ada or ada in seen:
                continue
            seen.add(ada)
            if limit and len(rows) >= limit:
                break
            subject = d.get("subject", "")
            # Άσχετες πράξεις που κουβαλούν το τοπωνύμιο και τη λέξη «μέτρων» φεύγουν εδώ,
            # ΠΡΙΝ κατέβει PDF — δεν είναι δεδομένα οστρακοειδών.
            rel = relevance(subject)
            if rel == "no":
                continue
            maybe_text = None
            if rel == "maybe":
                # Φτωχό θέμα («ΛΗΨΗ ΜΕΤΡΩΝ ΧΑΛΑΣΤΡΑ»): κρίνει το PDF, όχι η διατύπωση.
                if check:
                    n_maybe_unresolved += 1
                    continue
                maybe_text = pdf_text(ada)
                if not maybe_text or not confirmed_by_text(maybe_text):
                    n_maybe_rejected += 1
                    continue
                n_maybe_kept += 1
            # Η ημερομηνία της Διαύγειας έρχεται «10/03/2017 02:00:00» — κρατάμε ISO.
            raw_date = norm(d.get("issueDate", ""))
            m = re.match(r"(\d{2})/(\d{2})/(\d{4})", raw_date)
            iso = f"{m.group(3)}-{m.group(2)}-{m.group(1)}" if m else raw_date[:10]
            row = {f: "" for f in FIELDS}
            row.update(ada=ada, issue_date=iso, zone=label,
                       act_type=act_type_of(subject), subject_raw=norm(subject),
                       url=DOC + ada, parse_status="ok")
            if check:
                row["parse_status"] = "not_fetched"
            else:
                text = maybe_text if maybe_text is not None else pdf_text(ada)
                if not text or len(norm(text)) < 80:
                    row["parse_status"] = "no_text"
                    row["reason_class"] = "unclassified"
                    row["reason_basis"] = "no_text"
                else:
                    # ΤΟ ΔΙΑΤΑΚΤΙΚΟ ΑΠΟΦΑΣΙΖΕΙ. Το θέμα ήταν μόνο υπόθεση.
                    corrected = act_type_from_text(text, row["act_type"])
                    if corrected != row["act_type"]:
                        n_act_corrected += 1
                        print(f"    ⚠ {ada}: θέμα έλεγε «{row['act_type']}», "
                              f"διατακτικό λέει «{corrected}» — διορθώθηκε")
                        row["act_type"] = corrected
                    row.update(parse(text, row["act_type"]))
                    if rel == "maybe":
                        # Ορατό στο CSV: η γραμμή μπήκε από το ΚΕΙΜΕΝΟ, όχι από το θέμα.
                        row["parse_status"] = "ok_by_text"
            rows.append(row)
            if (i + 1) % 25 == 0:
                print(f"    … {i + 1}/{len(decisions)}")

    rows.sort(key=lambda r: (r["issue_date"], r["zone"], r["ada"]))
    print(f"\nσύνολο {len(rows)} αποφάσεις σε {len(ZONES)} ζώνες")
    print(f"  act_type διορθωμένα από το διατακτικό: {n_act_corrected}")
    if n_maybe_kept or n_maybe_rejected or n_maybe_unresolved:
        print(f"  θέματα ΧΩΡΙΣ θεματική λέξη («maybe»): κρατήθηκαν από το κείμενο "
              f"{n_maybe_kept} · απορρίφθηκαν {n_maybe_rejected}"
              + (f" · άλυτα σε --check {n_maybe_unresolved}" if n_maybe_unresolved else ""))
    from collections import Counter
    print("  ανά τύπο πράξης:", dict(Counter(r["act_type"] or "—" for r in rows)))
    print("  ανά αιτία:", dict(Counter(r["reason_class"] or "—" for r in rows)))
    print("  με αριθμό κυττάρων:", sum(1 for r in rows if r["cells_per_l"]))
    print("  με τιμή τοξίνης:", sum(1 for r in rows if r["toxin_value"]))
    bad = [r for r in rows if r["parse_status"] == "no_text"]
    if bad:
        print(f"  ⚠ ΧΩΡΙΣ ΚΕΙΜΕΝΟ (σαρωμένες): {len(bad)} — μένουν στο CSV με parse_status=no_text")

    if check:
        return 0

    # ── ΔΥΟ ΦΡΑΓΜΟΙ ΠΡΙΝ ΤΟ ΓΡΑΨΙΜΟ (`24` §2.41) ─────────────────────────────────────
    # Το ground truth των τοξικών επεισοδίων είναι η σκληρότερη απόδειξη του έργου: τα AUC και
    # οι πίνακες συνάφειας των §2.30–§2.33 υπολογίζονται πάνω σε αυτό. Ένα timeout σε ΜΙΑ ζώνη
    # το ακρωτηρίαζε σιωπηλά, με exit 0, και καμία ανάλυση δεν θα το προσέξει.
    if failed_zones:
        sys.exit("ΑΡΝΗΣΗ ΕΓΓΡΑΦΗΣ — απέτυχε η αναζήτηση σε "
                 f"{len(failed_zones)} ζώνη/ζώνες:\n  " + "\n  ".join(failed_zones) +
                 "\nΤο υπάρχον CSV μένει ΑΘΙΚΤΟ. Ξανατρέξε όταν φτιάξει το δίκτυο.")
    if OUT.exists():
        with OUT.open(newline="", encoding="utf-8") as fh:
            n_old = sum(1 for _ in csv.reader(fh)) - 1
        if n_old > 0 and len(rows) < 0.95 * n_old:
            sys.exit(f"ΑΡΝΗΣΗ ΕΓΓΡΑΦΗΣ — {len(rows)} γραμμές έναντι {n_old} που υπάρχουν "
                     f"({100 * len(rows) / n_old:.1f} %). Πτώση > 5 % είναι σχεδόν πάντα "
                     f"αποτυχία δικτύου, όχι νέα πραγματικότητα. Αν είναι σκόπιμο, σβήσε το "
                     f"CSV με το χέρι και ξανατρέξε.")

    OUT.parent.mkdir(parents=True, exist_ok=True)
    with OUT.open("w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=FIELDS)
        w.writeheader()
        w.writerows(rows)
    print(f"→ {OUT}")
    return 0


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true", help="χωρίς κατέβασμα PDF")
    ap.add_argument("--limit", type=int, default=0)
    sys.exit(main(ap.parse_args().check, ap.parse_args().limit))
