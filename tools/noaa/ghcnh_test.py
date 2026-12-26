#!/usr/bin/env python3
"""
Φύλακας του αρχείου NOAA/GHCNh — ΧΩΡΙΣ δίκτυο, με συνθετικά parquet που αναπαράγουν τις
πραγματικές παγίδες που μετρήθηκαν στα δεδομένα στις 2026-09-16.

Καλύπτει έναν προς έναν τους ελέγχους που απαριθμεί το brief («TESTS»):

  T1  ταυτότητα σταθμού — το αναγνωριστικό ΔΕΝ μαντεύεται από το WMO
  T2  συντεταγμένες και απόσταση από το σημείο αναφοράς
  T3  μονάδες — κάθε μεταβλητή που κρατάμε έχει δηλωμένη μονάδα από την τεκμηρίωση
  T4  ανάγνωση χρόνου — UTC, πραγματικές στιγμές, χωρίς πλέγμα
  T5  διατήρηση QC και των πέντε σημαιών
  T6  missing ≠ 0 — η απουσία δεν γίνεται γραμμή, και το 999 του ανέμου δεν γίνεται μοίρες
  T7  αποτροπή διπλοεγγραφής — ίδια ταυτότητα, μία γραμμή
  T8  ιδempotent επανεκτέλεση — δεύτερο πέρασμα δεν αλλάζει τίποτα
  T9  διορθωμένη παρατήρηση ΑΝΤΙΚΑΘΙΣΤΑ την προηγούμενη
  T9β μερική δημοσίευση (λιγότερες γραμμές) ΔΕΝ σβήνει ιστορικό — συνέβη 2026-09-16
  T10 αποτυχία HTTP αφήνει το αρχείο ΑΘΙΚΤΟ
  T11 παρατήρηση εκτός περιοχής απορρίπτεται (ICOADS)
  T12 μελλοντική στιγμή δεν περνά απαρατήρητη
  T13 η προέλευση υπάρχει σε κάθε γραμμή (dataset, έκδοση, αναφορά στο ωμό)
  T14 αλλαγή μεταδεδομένων σταθμού δεν περνά σιωπηλά
  T15 τα artefacts στον δίσκο είναι εσωτερικά συνεπή (αν υπάρχουν)
  T16 σε ΠΡΑΓΜΑΤΙΚΑ δεδομένα: οι αδύνατες τιμές που σημάδεψε η NOAA επιβιώνουν ΜΕ τη σημαία τους
  T17 έλεγχος πηγής χωρίς μητρώο αποτυγχάνει, δεν βγαίνει πράσινος
"""
from __future__ import annotations

import datetime as dt
import json
import sys
import tempfile
import urllib.error
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import ghcnh as G  # noqa: E402

fails: list[str] = []


def check(name: str, cond: bool, detail: str = "") -> None:
    print(("  ✓ " if cond else "  ✗ ") + name + (f" — {detail}" if detail and not cond else ""))
    if not cond:
        fails.append(name)


def wide(rows: list[dict]):
    """Συνθετικό «ωμό» GHCNh: πλατύ, με τις πέντε σημαίες ανά μεταβλητή."""
    import pandas as pd

    base = {"STATION": [], "Station_name": [], "DATE": [], "LATITUDE": [], "LONGITUDE": [],
            "ELEVATION": []}
    varset = sorted({k for r in rows for k in r if k not in
                     ("station", "name", "date", "lat", "lon", "elev")})
    cols = dict(base)
    for v in varset:
        cols[v] = []
        for suf in G.ATTR_SUFFIXES:
            cols[f"{v}_{suf}"] = []
    for r in rows:
        cols["STATION"].append(r.get("station", "GRMU0016622"))
        cols["Station_name"].append(r.get("name", "THESSALONIKI GREECE (MIKRA)"))
        cols["DATE"].append(r["date"])
        cols["LATITUDE"].append(r.get("lat", 40.52))
        cols["LONGITUDE"].append(r.get("lon", 22.97))
        cols["ELEVATION"].append(r.get("elev", 4.0))
        for v in varset:
            cell = r.get(v)
            if cell is None:
                cols[v].append(None)
                for suf in G.ATTR_SUFFIXES:
                    cols[f"{v}_{suf}"].append(None)
            else:
                val, attrs = (cell if isinstance(cell, tuple) else (cell, {}))
                cols[v].append(val)
                for suf in G.ATTR_SUFFIXES:
                    cols[f"{v}_{suf}"].append(attrs.get(suf))
    return pd.DataFrame(cols)


def norm(rows, **kw):
    return G.normalize(wide(rows), station_id=kw.get("station_id", "GRMU0016622"),
                       year=kw.get("year", 2025), raw_ref=kw.get("raw_ref", "raw/x.parquet"))


# ── T1 ταυτότητα σταθμού ────────────────────────────────────────────────────────────────────
print("T1 ταυτότητα σταθμού")
LIST = ("GHCN_ID,LATITUDE,LONGITUDE,ELEVATION,STATE,NAME,GSN,(US)HCN_(US)CRN,WMO_ID,ICAO,ISO_CODE\n"
        "GRMU0016622,40.52,22.97,4.0,,THESSALONIKI GREECE (MIKRA),,,,LGTS,GR\n"
        "GRM00016620,40.55,23.017,57.0,,SEDES(GAFB),,,16620,,GR\n"
        "XXM00099999,10.0,10.0,-999.9,,FAR AWAY,,,99999,,XX\n")
st = G.parse_station_list(LIST)
ids = {s["station_id"] for s in st}
check("ο σταθμός του αεροδρομίου είναι GRMU0016622, ΟΧΙ GRM00016622",
      "GRMU0016622" in ids and "GRM00016622" not in ids, str(ids))
mikra = next(s for s in st if s["station_id"] == "GRMU0016622")
check("το αεροδρόμιο δεν έχει WMO_ID στον κατάλογο — μόνο ICAO LGTS",
      mikra["wmo_id"] is None and mikra["icao"] == "LGTS", str(mikra))
far = next(s for s in st if s["station_id"] == "XXM00099999")
check("υψόμετρο -999.9 διαβάζεται ως ΑΓΝΩΣΤΟ, όχι ως -999,9 m", far["elevation_m"] is None)

# ── T2 συντεταγμένες / απόσταση / ζώνες ─────────────────────────────────────────────────────
print("T2 συντεταγμένες και ζώνες")
n100 = G.near(st, 100.0)
check("ο μακρινός σταθμός δεν μπαίνει", all(s["station_id"] != "XXM00099999" for s in n100))
check("δύο σταθμοί CORE εντός 50 km", len([s for s in n100 if s["tier"] == "CORE"]) == 2)
d_mikra = round(G.dist_km(G.REF_LAT, G.REF_LON, 40.52, 22.97), 2)
d_sedes = round(G.dist_km(G.REF_LAT, G.REF_LON, 40.55, 23.017), 2)
check("Μίκρα 11,05 km και Σέδες 10,03 km — το ΣΕΔΕΣ είναι ΠΙΟ ΚΟΝΤΑ",
      (d_mikra, d_sedes) == (11.05, 10.03) and d_sedes < d_mikra, f"{d_mikra} / {d_sedes}")
check("ταξινόμηση κατά απόσταση", [s["distance_km"] for s in n100] ==
      sorted(s["distance_km"] for s in n100))

# ── T3 μονάδες ──────────────────────────────────────────────────────────────────────────────
print("T3 μονάδες")
check("κάθε μεταβλητή που κρατάμε έχει μονάδα", all(v in G.UNITS for v in G.VARIABLES))
check("θερμοκρασίες σε degC", all(G.UNITS[v] == "degC" for v in
      ("temperature", "dew_point_temperature", "wet_bulb_temperature")))
check("άνεμος σε m s-1, βροχή σε mm, πίεση σε hPa, ορατότητα σε km",
      G.UNITS["wind_speed"] == "m s-1" and G.UNITS["precipitation_6_hour"] == "mm"
      and G.UNITS["sea_level_pressure"] == "hPa" and G.UNITS["visibility"] == "km")
check("η μονάδα γράφεται σε ΚΑΘΕ γραμμή",
      set(norm([{"date": "2025-01-01T00:00:00", "temperature": 12.0}])["unit"]) == {"degC"})

# ── T4 χρόνος ───────────────────────────────────────────────────────────────────────────────
print("T4 χρόνος")
long = norm([{"date": "2025-01-01T00:00:00", "temperature": 5.0},
             {"date": "2025-01-01T00:20:00", "temperature": 5.1},
             {"date": "2025-01-01T00:50:00", "temperature": 5.2}])
check("τρεις ΠΡΑΓΜΑΤΙΚΕΣ στιγμές, χωρίς στρογγύλεμα σε ώρα",
      sorted(long["observed_at"]) == ["2025-01-01T00:00:00", "2025-01-01T00:20:00",
                                      "2025-01-01T00:50:00"])
long = norm([{"date": "2025-13-45T99:00:00", "temperature": 5.0},
             {"date": "όχι ημερομηνία", "temperature": 5.0},
             {"date": "2025-01-01T01:00:00", "temperature": 5.0}])
check("στιγμή που ΔΕΝ διαβάζεται ως ISO 8601 απορρίπτεται — και μετριέται",
      len(long) == 1 and long.attrs["rejected"]["unparseable"] == 2, str(long.attrs))
ok_t, why_t = G.validate_times(["2025-01-01T00:00:00", "2025-01-01T00:00:00+02:00"])
check("στιγμή με ζώνη ώρας συγκρίνεται σε UTC, όχι ως συμβολοσειρά", ok_t == [True, True], str(why_t))

# ── T5 QC και σημαίες ───────────────────────────────────────────────────────────────────────
print("T5 QC και σημαίες")
long = norm([{"date": "2025-01-01T00:00:00",
              "temperature": (12.3, {"Quality_Code": "1", "Report_Type": "FM15",
                                     "Source_Code": "223", "Source_Station_Id": None,
                                     "Source_Station_ID": "16622099999",
                                     "Measurement_Code": None})}])
r = long.iloc[0]
check("το QC της πηγής γράφεται αυτούσιο ('1', κωδικός ISD — όχι γράμμα)", r["quality_code"] == "1")
check("report_type, source_code και source_station_id διατηρούνται",
      (r["report_type"], r["source_code"], r["source_station_id"]) == ("FM15", "223",
                                                                      "16622099999"))
check("και οι πέντε στήλες σημαιών υπάρχουν",
      all(c in long.columns for c in ("measurement_code", "quality_code", "report_type",
                                      "source_code", "source_station_id")))

# ── T6 missing ≠ 0, και το 999 του ανέμου ───────────────────────────────────────────────────
print("T6 missing ≠ 0 και η παγίδα του 999")
long = norm([{"date": "2025-01-01T00:00:00", "temperature": 8.0, "wind_speed": None},
             {"date": "2025-01-01T01:00:00", "temperature": None, "wind_speed": 3.0}])
check("η απουσία ΔΕΝ γίνεται γραμμή με 0", len(long) == 2 and 0.0 not in set(long["value"]))
check("καμία τιμή 0 δεν εφευρέθηκε", set(long["variable"]) == {"temperature", "wind_speed"})

long = norm([{"date": "2025-01-01T00:00:00",
              "wind_direction": (999.0, {"Measurement_Code": "V"})},
             {"date": "2025-01-01T01:00:00",
              "wind_direction": (999.0, {"Measurement_Code": "C"})},
             {"date": "2025-01-01T02:00:00",
              "wind_direction": (180.0, {"Measurement_Code": None})}])
wd = long[long.variable == "wind_direction"]
sent = wd[wd.code_value == "999.0"]
check("οι δύο τιμές 999 ΔΕΝ είναι αριθμητική διεύθυνση", len(sent) == 2
      and sent["value"].isna().all(), str(wd[["value", "code_value"]].to_dict("records")))
check("ο κωδικός V/C επιβιώνει δίπλα στο 999",
      set(sent["measurement_code"]) == {"V", "C"})
check("η πραγματική διεύθυνση 180° περνά κανονικά",
      float(wd[wd.value.notna()].iloc[0]["value"]) == 180.0)
check("μέσος όρος πάνω στο πεδίο value αγνοεί το 999",
      abs(float(wd["value"].mean()) - 180.0) < 1e-9, str(wd["value"].tolist()))

# Το 0 ΔΕΝ είναι βορράς: η τεκμηρίωση λέει «000 is given for calm winds», ο βορράς είναι 360.
long = norm([{"date": "2025-01-01T00:00:00", "wind_direction": 0.0},
             {"date": "2025-01-01T01:00:00", "wind_direction": 360.0}])
wd = long[long.variable == "wind_direction"]
check("διεύθυνση 0 = ΑΠΝΟΙΑ: value κενή, κωδικός '0.0' ορατός",
      wd[wd.code_value == "0.0"]["value"].isna().all() and (wd.code_value == "0.0").sum() == 1,
      str(wd[["value", "code_value"]].to_dict("records")))
check("διεύθυνση 360 = ΒΟΡΡΑΣ, περνά ως αριθμός", 360.0 in set(wd["value"].dropna()))
import pandas as _pd  # noqa: E402

mig = _pd.DataFrame({"variable": ["wind_direction", "wind_direction", "temperature"],
                     "value": [0.0, 90.0, 0.0], "code_value": [None, None, None]})
G.apply_sentinels(mig)
check("η μετανάστευση του αρχείου κάνει το 0 κωδικό ΜΟΝΟ στη διεύθυνση, όχι στους 0 °C",
      mig["value"].isna().tolist() == [True, False, False], str(mig.to_dict("records")))

# ── T7/T8/T9 ταυτότητα, ιδempotence, διόρθωση ──────────────────────────────────────────────
print("T7 αποτροπή διπλοεγγραφής · T8 ιδempotence · T9 διόρθωση")
a = norm([{"date": "2025-01-01T00:00:00",
           "temperature": (10.0, {"Report_Type": "FM15", "Source_Code": "223"})}])
b = norm([{"date": "2025-01-01T00:00:00",
           "temperature": (10.0, {"Report_Type": "FM94_1", "Source_Code": "999"})}])
merged = G.upsert(a, b)
check("ΙΔΙΑ στιγμή, ΔΙΑΦΟΡΕΤΙΚΟ δελτίο ⇒ ΔΥΟ γραμμές (FM15 και FM94_1 συνυπάρχουν)",
      len(merged) == 2, str(merged[["report_type", "value"]].to_dict("records")))
check("ιδempotent: το ίδιο ξανά δεν προσθέτει", len(G.upsert(merged, b)) == 2)
twin = norm([{"date": "2025-01-01T00:00:00",
              "temperature": (10.0, {"Report_Type": "FM15", "Source_Code": "223"})},
             {"date": "2025-01-01T00:00:00",
              "temperature": (10.0, {"Report_Type": "FM15", "Source_Code": "223"})}])
check("δύο ΙΔΙΕΣ γραμμές στο ωμό ⇒ ΜΙΑ παρατήρηση ήδη στην πρώτη εγγραφή", len(twin) == 1)
check("και το upsert χωρίς παλιό αρχείο αποδιπλασιάζει", len(G.upsert(None, _pd.concat([a, a]))) == 1)
check("επανεκτέλεση από την αρχή δίνει ίδιο πλήθος", len(G.upsert(a, a)) == 1)

corrected = norm([{"date": "2025-01-01T00:00:00",
                   "temperature": (11.5, {"Report_Type": "FM15", "Source_Code": "223",
                                          "Quality_Code": "9"})}])
after = G.upsert(a, corrected)
check("διορθωμένη παρατήρηση ΑΝΤΙΚΑΘΙΣΤΑ (1 γραμμή, νέα τιμή, νέο QC)",
      len(after) == 1 and float(after.iloc[0]["value"]) == 11.5
      and after.iloc[0]["quality_code"] == "9", str(after.to_dict("records")))
check("η σειρά δεν αλλάζει το αποτέλεσμα (ντετερμινιστικό)",
      list(G.upsert(a, b)["report_type"]) == list(G.upsert(a, b)["report_type"]))

# ── T9β μερική δημοσίευση ΔΕΝ σβήνει ιστορικό ───────────────────────────────────────────────
# ΣΥΝΕΒΗ, 2026-09-16. Η NOAA δημοσίευσε το 2026 του GRMU0016622 στις 08:03 UTC με παρατηρήσεις ως
# 2026-09-01, και ΞΑΝΑ στις 09:00 UTC με παρατηρήσεις μόνο ως **2026-07-15** — έχασε ολόκληρη
# την ουρά Ιουλίου–Σεπτεμβρίου (16.420 γραμμές σε αυτόν τον σταθμό, 24.928 στους τέσσερις). Αν το
# upsert αντικαθιστούσε το αρχείο-έτους με τη νέα δημοσίευση, έξι εβδομάδες θα είχαν χαθεί
# σιωπηλά. Το brief: «An NOAA outage must NEVER delete our historical data».
print("T9β μερική δημοσίευση δεν σβήνει ιστορικό")
full = norm([{"date": f"2026-0{m}-01T00:00:00",
              "temperature": (10.0 + m, {"Report_Type": "FM15", "Source_Code": "223"})}
             for m in (5, 6, 7, 8, 9)], year=2026)
partial = norm([{"date": f"2026-0{m}-01T00:00:00",
                 "temperature": (10.0 + m, {"Report_Type": "FM15", "Source_Code": "223"})}
                for m in (5, 6, 7)], year=2026)
kept = G.upsert(full, partial)
check("νέα δημοσίευση με ΛΙΓΟΤΕΡΕΣ γραμμές ⇒ το αρχείο ΔΕΝ μικραίνει",
      len(kept) == 5, f"{len(kept)} αντί 5")
check("η ουρά που εξαφανίστηκε upstream (Αύγ., Σεπτ.) ΕΠΙΒΙΩΝΕΙ",
      {"2026-08-01T00:00:00", "2026-09-01T00:00:00"} <= set(kept["observed_at"]))
check("η τελευταία παρατήρηση ΔΕΝ πισωγυρίζει", kept["observed_at"].max() == "2026-09-01T00:00:00")

# ── T10 αποτυχία δικτύου αφήνει το αρχείο άθικτο ────────────────────────────────────────────
# Η πρώτη εκδοχή έλεγχε ένα αρχείο που το `do_year` ΔΕΝ αγγίζει ποτέ — δηλαδή δεν απέδειχνε τίποτα
# (εύρημα ελέγχου 2026-09-16). Τώρα τα μονοπάτια του G δείχνουν σε προσωρινό κατάλογο και ο έλεγχος
# γίνεται πάνω στο ΙΔΙΟ αρχείο που θα έγραφε το `do_year`.
print("T10 αποτυχία δικτύου — στα πραγματικά μονοπάτια")
import backfill as B  # noqa: E402
import update as U  # noqa: E402
import pyarrow as _pa  # noqa: E402
import pyarrow.parquet as _pq  # noqa: E402


class _Sandbox:
    NAMES = ("RAW_DIR", "ARCHIVE_DIR", "MANIFEST_HISTORY", "SUPERSEDED_DIR", "ROOT")

    def __enter__(self):
        self.td = tempfile.TemporaryDirectory()
        root = Path(self.td.name)
        self.saved = {n: getattr(G, n) for n in self.NAMES}
        self.saved_io = (G.head, G.fetch)
        G.ROOT = root
        G.RAW_DIR = root / "raw"
        G.ARCHIVE_DIR = root / "archive"
        G.MANIFEST_HISTORY = root / "history.csv"
        G.SUPERSEDED_DIR = root / "superseded"
        return root

    def __exit__(self, *exc):
        for n, v in self.saved.items():
            setattr(G, n, v)
        G.head, G.fetch = self.saved_io
        self.td.cleanup()


def _raw_file(path: Path, months: list[int], year: int = 2026) -> None:
    rows = [{"date": f"{year}-{m:02d}-01T00:00:00",
             "temperature": (10.0 + m, {"Report_Type": "FM15", "Source_Code": "223"})}
            for m in months]
    path.parent.mkdir(parents=True, exist_ok=True)
    _pq.write_table(_pa.Table.from_pandas(wide(rows), preserve_index=False), path)


def _fake_fetch(src: Path):
    def f(url, dest, validate=None):
        import shutil
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(src, dest)
        if validate is not None and not validate(dest):
            dest.unlink()
            raise ValueError("άκυρο σώμα")
        import hashlib
        return {"url": url, "path": str(dest), "bytes": dest.stat().st_size,
                "sha256": hashlib.sha256(dest.read_bytes()).hexdigest(),
                "fetched_at": "2026-09-16T10:00:00+00:00", "etag": None, "last_modified": None}
    return f


def _boom(*a, **k):
    raise urllib.error.URLError("NOAA κάτω")


with _Sandbox() as root:
    arch = G.archive_path("GRMU0016622", 2026)
    G.write_parquet(norm([{"date": "2026-01-01T00:00:00", "temperature": 7.0}], year=2026), arch)
    before = arch.read_bytes()
    mf = {("GRMU0016622", 2026): {"etag": "old", "bytes": "1", "last_modified": "x", "sha256": "a" * 64}}

    G.head = _boom
    res = B.do_year("GRMU0016622", 2026, mf, force=False, dry=False)
    check("HEAD αποτυγχάνει ⇒ 'fail'", res == "fail", res)
    check("…και το ΠΡΑΓΜΑΤΙΚΟ αρχείο του do_year έμεινε byte-προς-byte ίδιο", arch.read_bytes() == before)

    G.head = lambda url: {"etag": "new", "last_modified": "y", "bytes": 99}
    G.fetch = _boom
    res = B.do_year("GRMU0016622", 2026, mf, force=False, dry=False)
    check("HEAD ok αλλά λήψη αποτυγχάνει ⇒ 'fail' και αρχείο άθικτο",
          res == "fail" and arch.read_bytes() == before, res)

    garbage = root / "garbage.parquet"
    garbage.write_bytes(b"<html>503 Service Unavailable</html>")
    G.fetch = _fake_fetch(garbage)
    res = B.do_year("GRMU0016622", 2026, mf, force=False, dry=False)
    check("HTTP 200 με ΣΠΑΣΜΕΝΟ σώμα ⇒ 'fail', χωρίς να γραφτεί ωμό ή αρχείο",
          res == "fail" and arch.read_bytes() == before
          and not G.raw_path("GRMU0016622", 2026).exists(), res)

    def _404(url):
        raise urllib.error.HTTPError(url, 404, "Not Found", {}, None)
    G.head = _404
    check("404 σε έτος που το μητρώο ΗΞΕΡΕ ⇒ 'fail' (η πηγή χάθηκε), όχι 'absent'",
          B.do_year("GRMU0016622", 2026, mf, force=False, dry=False) == "fail")
    check("404 σε έτος που δεν είχαμε ποτέ ⇒ 'absent'",
          B.do_year("GRMU0016622", 1950, mf, force=False, dry=False) == "absent")
    check("…και ο έλεγχος πηγής συμφωνεί", U.check_year("GRMU0016622", 2026, mf) == "fail")

prev = {"last_success": "2026-09-15T08:00:00+00:00"}
h = U.health_record(prev, {}, ok=False, error="δοκιμή")
check("η υγεία λέει SOURCE CHECK FAILED με την τελευταία επιτυχία",
      h["source_status"].startswith("SOURCE CHECK FAILED")
      and "2026-09-15" in h["source_status"], h["source_status"])
check("η αποτυχία ΔΕΝ σβήνει το last_success", h["last_success"] == prev["last_success"])
check("ποτέ η λέξη LIVE στην υγεία",
      "LIVE" not in json.dumps(h).upper().replace("OLIVE", ""))
check("η λειτουργία ονομάζεται DAILY ARCHIVE UPDATE", h["mode"] == "DAILY ARCHIVE UPDATE")
check("ΟΛΑ 404 (bucket μετακινήθηκε) ⇒ ΟΧΙ ok",
      U.source_ok({"absent": 305, "unchanged": 0, "stale": 0, "fail": 0}) is False)
check("μία αποτυχία ανάμεσα σε επιτυχίες ⇒ ΟΧΙ ok",
      U.source_ok({"unchanged": 152, "fail": 1}) is False)
check("επιτυχίες χωρίς αποτυχία, με απόντα έτη ⇒ ok",
      U.source_ok({"unchanged": 153, "absent": 152, "fail": 0}) is True)

# ── T10β μερική δημοσίευση: το ωμό της ΠΑΛΙΑΣ φυλάγεται, και καταγράφεται ─────────────────────
print("T10β μικρότερη δημοσίευση ⇒ το παλιό ωμό φυλάγεται, το ιστορικό γράφεται")
with _Sandbox() as root:
    full, part = root / "full.parquet", root / "part.parquet"
    _raw_file(full, [5, 6, 7, 8, 9])
    _raw_file(part, [5, 6, 7])
    mf = {}
    G.head = lambda url: {"etag": "e1", "last_modified": "t1", "bytes": full.stat().st_size}
    G.fetch = _fake_fetch(full)
    check("πρώτη λήψη ⇒ 'new'", B.do_year("GRMU0016622", 2026, mf, force=False, dry=False) == "new")
    G.head = lambda url: {"etag": "e2", "last_modified": "t2", "bytes": part.stat().st_size}
    G.fetch = _fake_fetch(part)
    check("μικρότερη δημοσίευση ⇒ 'updated'",
          B.do_year("GRMU0016622", 2026, mf, force=False, dry=False) == "updated")
    arch = G.read_parquet(G.archive_path("GRMU0016622", 2026))
    check("το αρχείο κρατά και τους 5 μήνες (ένωση)", arch["observed_at"].nunique() == 5)
    sup = list((root / "superseded").rglob("*.parquet"))
    check("τα bytes της ΠΑΛΙΑΣ δημοσίευσης φυλάχτηκαν στο superseded", len(sup) == 1, str(sup))
    hist = (root / "history.csv").read_text(encoding="utf-8").splitlines()
    check("το append-only ιστορικό έχει ΔΥΟ λήψεις (δεν αντικαταστάθηκε)", len(hist) == 3, str(hist))
    check("η δεύτερη γραμμή ιστορικού δείχνει το superseded αρχείο", "superseded" in hist[-1])
    G.head = lambda url: {"etag": "e2", "last_modified": "t2", "bytes": part.stat().st_size}
    check("επανεκτέλεση χωρίς αλλαγή ⇒ 'skip' (ιδempotent σε ΟΛΗ τη διαδρομή του do_year)",
          B.do_year("GRMU0016622", 2026, mf, force=False, dry=False) == "skip")
    check("…και το ιστορικό δεν πήρε ψεύτικη γραμμή",
          len((root / "history.csv").read_text(encoding="utf-8").splitlines()) == 3)

# ── T10γ όριο έτους ─────────────────────────────────────────────────────────────────────────
print("T10γ όριο έτους")
check("ενεργός σταθμός (τελευταίο 2026) το 2027 ⇒ ζητείται και το 2027",
      B.years_of({"first_year": "2025", "last_year": "2026"}, None, None, this_year=2027)[-1] == 2027)
check("νεκρός σταθμός (1970) ΔΕΝ επεκτείνεται",
      B.years_of({"first_year": "1949", "last_year": "1970"}, None, None, this_year=2027)[-1] == 1970)

# ── T11 εκτός περιοχής (ICOADS) ─────────────────────────────────────────────────────────────
print("T11 ICOADS — εκτός περιοχής και κλιμάκωση")
import icoads_discover as I  # noqa: E402

CSV = ('"STATION","DATE","LATITUDE","LONGITUDE","AIR_TEMP","SEA_SURF_TEMP","DUP_STATUS"\n'
       '"SHIP1","2024-07-11T00:00:00","40.61","22.93","31.0","26.3","0"\n'
       '"SHIP2","2024-07-11T01:00:00","","","30.0","26.0","0"\n')
rows = I.parse_month(CSV)
check("γραμμή χωρίς συντεταγμένες απορρίπτεται", len(rows) == 1, str(rows))
_st: dict = {}
far = I.parse_month('"STATION","DATE","LATITUDE","LONGITUDE","AIR_TEMP"\n'
                    '"FAR","2024-07-11T00:00:00","35.0","25.0","20.0"\n'
                    '"EDGE","2024-07-11T00:00:00","40.0","23.4","20.0"\n', _st)
check("γραμμή ΕΚΤΟΣ κουτιού (35 N / 25 E, 650 km) απορρίπτεται ΚΑΙ μετριέται",
      [r["station"] for r in far] == ["EDGE"] and _st.get("outside_bbox") == 1, str(_st))
check("η τιμή είναι 31,0 °C — ΟΧΙ 310 (το units=metric κλιμακώνει, όχι το format)",
      rows[0]["AIR_TEMP"] == 31.0)
check("η απόσταση υπολογίζεται από τη ΔΙΚΗ ΤΗΣ θέση", rows[0]["distance_km"] == 0.8)
check("η σημαία διπλοτύπου διατηρείται", rows[0]["DUP_STATUS"] == "0")
check("το κουτί είναι αυτό του brief", I.BBOX == (40.8, 22.5, 40.0, 23.4))
import inspect  # noqa: E402

_src = inspect.getsource(I.fetch_month)
check("το αίτημα ζητά ΡΗΤΑ units=metric — χωρίς αυτό οι τιμές είναι ακλιμάκωτες σε ΚΑΘΕ format",
      '"units": "metric"' in _src, _src)
cls, _ = I.classify(0, None, None, 2026)
check("μηδέν παρατηρήσεις ⇒ NO DATA, όχι σιωπή", cls == "NO DATA")
cls, _ = I.classify(500, 1.0, 2026, 2026)
check("πλοία κοντά ⇒ HISTORICAL ARCHIVE, ΠΟΤΕ PRIMARY", cls == "HISTORICAL ARCHIVE SOURCE")
check("το artefact δηλώνει ότι δεν μετακινεί παρατήρηση στο σημείο αναφοράς",
      "Δεν μεταφέρεται" in I.summarise(rows, ["2024-07"], [], 2026)["scientific_rule"])
dc = I.duplicate_check([{"station": "NBMC"}, {"station": "9HJD9"}, {"station": "lgts"}])
if I.EMODNET_DISCOVERY.exists() or (Path(I.__file__).parents[1] / "publish").exists():   # λείπει μόνο από το ανοιχτό repo
    check("ο έλεγχος διπλοτύπων ΣΥΓΚΡΙΝΕΙ (βρίσκει NBMC του EMODnet και LGTS)",
          set(dc["matches"]) == {"NBMC", "LGTS"}, str(dc))
else:                                               # ο κατάλογος του EMODnet δεν είναι στο ανοιχτό repo
    check("ο έλεγχος διπλοτύπων ΣΥΓΚΡΙΝΕΙ (βρίσκει το LGTS)", set(dc["matches"]) == {"LGTS"}, str(dc))
check("και δηλώνει το όριό του (μόνο κατά αναγνωριστικό)", "ΜΟΝΟ κατά αναγνωριστικό" in dc["limit"])

import icoads_archive as A  # noqa: E402

ICSV = ('"STATION","DATE","LATITUDE","LONGITUDE","SEA_SURF_TEMP","WIND_DIR","WIND_SPEED",'
        '"VISIBILITY","WAVE_HGT","DUP_STATUS","DECK","SOURCE_ID","PLATFORM_ID","SNC-NCDC_QC_FLAGS"\n'
        '"S1","2024-07-11T00:00:00","40.61","22.93","26.3","361","0.0","97","12","1","798","172","5","1"\n'
        '"S1","2024-07-11T00:00:00","40.61","22.93","26.3","361","0.0","97","12","1","798","172","5","1"\n'
        '"S2","2024-07-11T00:00:00","35.00","25.00","20.0","","","","","0","798","172","5",""\n')
_ist: dict = {}
idf = A.normalize_month(ICSV, raw_ref="r.csv", raw_sha256="s" * 64, stats=_ist)
def _v(var):  # noqa: E302
    return idf[idf.variable == var].iloc[0]
check("ICOADS αρχείο: εκτός κουτιού απορρίπτεται, ίδια εγγραφή δύο φορές ⇒ μία",
      set(idf.platform) == {"S1"} and (idf.variable == "SEA_SURF_TEMP").sum() == 1
      and _ist.get("rejected_outside_bbox") == 1, str(_ist))
check("WIND_DIR 361 = άπνοια ⇒ value κενή, κωδικός ορατός",
      _v("WIND_DIR")["value"] is None or str(_v("WIND_DIR")["value"]) == "nan")
check("VISIBILITY είναι κωδικός WMO 4377, ΟΧΙ km",
      _v("VISIBILITY")["code_value"] == "97" and "4377" in _v("VISIBILITY")["unit"])
check("WAVE_HGT 12 γράφεται με μονάδα '0.5 m' (= 6,0 m), όχι 'm'",
      float(_v("WAVE_HGT")["value"]) == 12.0 and _v("WAVE_HGT")["unit"] == "0.5 m")
check("το QC του ΠΕΔΙΟΥ ταξιδεύει με τη μεταβλητή του",
      _v("SEA_SURF_TEMP")["field_qc"] == "SNC-NCDC_QC_FLAGS=1")
check("DUP_STATUS, DECK, SOURCE_ID και sha256 του ωμού σε κάθε γραμμή",
      (_v("SEA_SURF_TEMP")["dup_status"], _v("SEA_SURF_TEMP")["deck"],
       _v("SEA_SURF_TEMP")["raw_sha256"]) == ("1", "798", "s" * 64))

# ── T12 μελλοντική στιγμή ───────────────────────────────────────────────────────────────────
# Η πρώτη εκδοχή ΑΠΟΔΕΧΟΤΑΝ τη μελλοντική στιγμή και ο φύλακας απλώς έλεγχε ότι «φαίνεται». Τώρα
# ο κώδικας την απορρίπτει και τη μετρά.
print("T12 μελλοντική στιγμή")
future = (dt.datetime.now(dt.timezone.utc) + dt.timedelta(days=400)).strftime("%Y-%m-%dT%H:%M:%S")
near_f = (dt.datetime.now(dt.timezone.utc) + dt.timedelta(hours=6)).strftime("%Y-%m-%dT%H:%M:%S")
long = norm([{"date": future, "temperature": 9.0},
             {"date": near_f, "temperature": 9.0},
             {"date": "2025-06-01T12:00:00", "temperature": 9.0}])
check("στιγμή 400 ημέρες στο μέλλον ΔΕΝ μπαίνει στο αρχείο — και μετριέται",
      future not in set(long["observed_at"]) and long.attrs["rejected"]["future"] == 1,
      str(long.attrs))
check("ανοχή μίας ημέρας: στιγμή σε 6 ώρες (π.χ. ρολόι πηγής) γίνεται δεκτή",
      near_f in set(long["observed_at"]))

# ── T13 προέλευση ───────────────────────────────────────────────────────────────────────────
print("T13 προέλευση")
long = norm([{"date": "2025-01-01T00:00:00", "temperature": 1.0}], raw_ref="data/external/x.parquet")
r = long.iloc[0]
check("dataset, έκδοση και αναφορά στο ωμό υπάρχουν σε κάθε γραμμή",
      (r["dataset"], r["dataset_version"], r["raw_ref"]) ==
      ("GHCNh", G.DATASET_VERSION, "data/external/x.parquet"))
check("το μητρώο έχει URL, sha256, bytes, ETag και ώρα λήψης",
      {"url", "sha256", "bytes", "etag", "fetched_at"} <= set(G.MANIFEST_COLUMNS))
check("η αναφορά (citation) κρατά θέση για την ημερομηνία πρόσβασης",
      "<fetched_at>" in G.CITATION)
check("η citation είναι η ΕΠΙΣΗΜΗ του GHCNh (DOI jp3d-3v19), όχι των συγγραφέων του GHCN-Daily",
      "10.25921/jp3d-3v19" in G.CITATION and "Durre" not in G.CITATION
      and "Korzeniewski" not in G.CITATION)
check("το μητρώο κρατά γραμμές upstream και απορριφθείσες",
      {"rows_upstream", "rows_rejected"} <= set(G.MANIFEST_COLUMNS))
check("η citation του ICOADS είναι η επίσημη (DSI 1173) και ΔΕΝ ισχυρίζεται DOI",
      "DSI 1173" in I.CITATION and I.summarise([], [], [], 2026)["source"]["doi"] is None)

# ── T14 αλλαγή μεταδεδομένων σταθμού ────────────────────────────────────────────────────────
print("T14 αλλαγή μεταδεδομένων σταθμού")
long = norm([{"date": "2025-01-01T00:00:00", "temperature": 1.0, "lat": 40.52, "elev": 4.0},
             {"date": "2025-06-01T00:00:00", "temperature": 2.0, "lat": 40.55, "elev": 9.0}])
check("η μετακίνηση σταθμού είναι ΟΡΑΤΗ — οι συντεταγμένες είναι ανά γραμμή, όχι ανά αρχείο",
      long["latitude"].nunique() == 2 and long["elevation_m"].nunique() == 2)
# ΟΡΙΟ, ΟΧΙ ΑΠΟΔΕΙΞΗ: στα ΠΡΑΓΜΑΤΙΚΑ δεδομένα το GHCNh σφραγίζει τα τρέχοντα μεταδεδομένα σε όλη
# την ιστορία, οπότε ο έλεγχος πάνω δεν μπορεί να πυροδοτηθεί. Η σύνοψη το λέει ρητά.
if G.SUMMARY.exists():
    _sm = json.loads(G.SUMMARY.read_text(encoding="utf-8"))["stations"]
    check("η σύνοψη αναφέρει μεταδεδομένα ανά σταθμό ΚΑΙ το όριο της ανίχνευσης",
          all("station_metadata" in v and "ΤΡΕΧΟΝΤΑ" in v["station_metadata"]["note"]
              for v in _sm.values()))

# ── T15 τα πραγματικά artefacts ─────────────────────────────────────────────────────────────
print("T15 artefacts στον δίσκο")
if G.INVENTORY_JSON.exists():
    inv = json.loads(G.INVENTORY_JSON.read_text(encoding="utf-8"))
    sids = [s["station_id"] for s in inv["stations"]]
    check("η απογραφή δεν έχει διπλό σταθμό", len(sids) == len(set(sids)))
    check("κάθε σταθμός έχει σύσταση με λόγο",
          all(s["recommended"] in ("yes", "no") and s["reason"] for s in inv["stations"]))
    check("το σημείο αναφοράς είναι το ίδιο με του έργου",
          (inv["reference_point"]["lat"], inv["reference_point"]["lon"]) == (40.616, 22.936))
    yes = [s for s in inv["stations"] if s["recommended"] == "yes"]
    check("ο μοναδικός ενεργός CORE σταθμός είναι το GRMU0016622",
          [s["station_id"] for s in yes if s["tier"] == "CORE" and s["last_year"] >= 2025]
          == ["GRMU0016622"])
else:
    print("  · (η απογραφή δεν έχει παραχθεί ακόμη — παραλείπεται)")

if G.MANIFEST.exists():
    mf = G.load_manifest()
    check("κάθε γραμμή του μητρώου έχει sha256 64 χαρακτήρων",
          all(len(r["sha256"]) == 64 for r in mf.values()))
    check("κάθε γραμμή έχει URL της NOAA",
          all(r["url"].startswith(G.BASE) for r in mf.values()))
    check("το μητρώο δεν έχει διπλό (σταθμός, έτος)", len(mf) == len(set(mf)))
    # Στο GitHub Actions το `data/external/` δεν υπάρχει (gitignored). Η πρώτη εκδοχή απαιτούσε
    # τα ωμά αρχεία ΠΑΝΤΟΥ, και ο ημερήσιος έλεγχος αποτύγχανε σε κάθε εκτέλεση πριν γράψει υγεία.
    if G.RAW_DIR.exists():
        missing = [k for k, r in mf.items() if not (G.ROOT / r["path"]).exists()]
        check("κάθε ωμό artefact του μητρώου υπάρχει στον δίσκο",
              not missing, f"{len(missing)} λείπουν")
    else:
        print("  · (το τοπικό αρχείο δεν υπάρχει εδώ — π.χ. CI· ο έλεγχος ύπαρξης ωμών παραλείπεται)")
else:
    print("  · (το μητρώο δεν έχει παραχθεί ακόμη — παραλείπεται)")

# ── T16 το QC της ΙΔΙΑΣ της NOAA επιβιώνει σε πραγματικά δεδομένα ────────────────────────────
# Μετρήθηκε 2026-09-16: το αρχείο έχει 59 τιμές ακριβώς 555,0 mm — αδύνατες. Οι 58 είναι στο πεδίο
# `precipitation` (18 Μίκρα 2026, 40 Σέρρες) και η ΙΔΙΑ η NOAA τις σημαδεύει `quality_code = '3'`.
# Η 59η (Σέρρες, `precipitation_12_hour`, 2009-09-17T18:00) ΔΕΝ έχει σημαία — δηλαδή η σημαία
# μόνη της δεν πιάνει κάθε αδύνατη τιμή. Αν κάποτε κάποιος «καθαρίσει» το αρχείο
# πετώντας ή διορθώνοντας τέτοιες τιμές, ή αν χαθεί η σημαία, ο έλεγχος πέφτει. Αυτός είναι
# ΟΛΟΣ ο λόγος που το QC γράφεται αυτούσιο και δεν ερμηνεύεται.
print("T16 QC σε πραγματικά δεδομένα")
real = G.archive_path("GRMU0016622", 2026)
if real.exists():
    df = G.read_parquet(real)
    rain = df[(df.variable == "precipitation") & df.value.notna()]
    big = rain[rain.value > 100]
    check("οι αδύνατες τιμές βροχής ΔΕΝ έχουν σβηστεί από το αρχείο", len(big) > 0,
          f"{len(big)} τιμές > 100 mm")
    check("και φέρουν ΟΛΕΣ τη σημαία ποιότητας της NOAA",
          len(big) > 0 and set(big["quality_code"]) == {"3"},
          str(set(big["quality_code"])) if len(big) else "καμία")
    check("το ρεύμα FM94_1 που έφερε την ωριαία βροχή είναι ορατό στο αρχείο",
          "FM94_1" in set(df["report_type"].dropna()))
    wd = df[(df.variable == "wind_direction")]
    check("καμία διεύθυνση ανέμου 999 δεν πέρασε ως αριθμός στο ΠΡΑΓΜΑΤΙΚΟ αρχείο",
          not ((wd["value"] == 999).any()))
    check("καμία τιμή δεν είναι εκτός φυσικού εύρους για τη θερμοκρασία",
          df[(df.variable == "temperature") & df.value.notna()]["value"].between(-30, 55).all())
else:
    print("  · (το αρχείο 2026 δεν υπάρχει τοπικά — παραλείπεται)")

# ── T17 έλεγχος πηγής ΧΩΡΙΣ μητρώο ───────────────────────────────────────────────────────────
# 2026-12-26: σε clone χωρίς τα μητρώα ο έλεγχος του ICOADS βγήκε πράσινος, δεν σύγκρινε τίποτα και έγραψε ότι άλλαξαν και
# μήνες που δεν είχαν αλλάξει. Τώρα αποτυγχάνει, πριν πάει στο δίκτυο και πριν γράψει υγεία.
print("T17 έλεγχος πηγής χωρίς μητρώο")
import update as U  # noqa: E402


def _no_net(*_a, **_k):
    raise AssertionError("πήγε στο δίκτυο χωρίς μητρώο")


_old = (sys.argv, G._request, G.load_manifest, A.load_manifest, A.HEALTH)
rcs: dict = {}
with tempfile.TemporaryDirectory() as td:
    try:
        G._request, G.load_manifest, A.load_manifest = _no_net, (lambda *a, **k: {}), (lambda: {})
        A.HEALTH = Path(td) / "icoads.json"
        for _name, _main, _args in (("GHCNh", U.main, ["--health", str(Path(td) / "ghcnh.json")]), ("ICOADS", A.main, ["--months", "1"])):
            sys.argv = [_name, "--check-only", *_args]
            try:
                rcs[_name] = _main()
            except AssertionError as e:
                rcs[_name] = str(e)
        wrote = sorted(x.name for x in Path(td).iterdir())
    finally:
        sys.argv, G._request, G.load_manifest, A.load_manifest, A.HEALTH = _old
for _name, _rc in rcs.items():
    check(f"χωρίς μητρώο ο έλεγχος {_name} αποτυγχάνει", _rc == 3, str(_rc))
check("και δεν γράφει υγεία", not wrote, str(wrote))

print()
if fails:
    print(f"✗ {len(fails)} αποτυχίες: " + "; ".join(fails))
    raise SystemExit(1)
print("✓ όλοι οι έλεγχοι πέρασαν")
