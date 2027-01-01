#!/usr/bin/env python3
"""Put the Moon's mineral maps and the suggested mining sites into moon.json (the master copy).

    python scripts/moon_minerals.py FOLDER      # FOLDER holds min_tio2.bin, min_feo.bin, min_plag.bin, min_th.bin, min_ice.bin
    python scripts/split_packs.py               # then rebuild worlds/

Each .bin is 721 x 1440 16-bit numbers in the atlas's layout (90 N first, from 0 E eastward), -32768 where there is no
data. How they were made is in README.md, "The Moon's minerals and mining sites". All but the ice map are stored at
half a degree: they are already averaged over about 23 km or more, so little is lost and moon.json stays loadable.
Running it again replaces what it added before. Pure standard library.
"""
import array, base64, json, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
GREY = " Grey means no data."
LAYERS = [
    dict(id="min_tio2", label="Titanium (TiO2)", unit="wt%", scale=0.01, min=0, max=10, c0=[58, 36, 46], c1=[255, 190, 84],
         note="Titanium oxide in the soil, worked out for this atlas from Clementine's 415 and 750 nm pictures with the formula of Lucey et al. (2000), then scaled by 0.66 to match nine soils brought home by Apollo and Luna. "
              "Checked by predicting each soil from the other eight: 0.1 points too high on average, give or take 1.4. No data past 70° north or south." + GREY),
    dict(id="min_feo", label="Iron (FeO)", unit="wt%", scale=0.01, min=0, max=20, c0=[28, 42, 60], c1=[120, 222, 240],
         note="Iron oxide from Kaguya's Multiband Imager (Lemelin et al. 2016, © JAXA/SELENE), adjusted to the same nine returned soils. "
              "Checked the same way: 0.2 points too low on average, give or take 3.0. The dark maria are iron-rich. No data past 50° north or south." + GREY),
    dict(id="min_plag", label="Aluminum rock (plagioclase)", unit="%", scale=0.01, min=20, max=97, c0=[46, 38, 84], c1=[228, 216, 255],
         note="Plagioclase, the mineral that holds the Moon's aluminum, from Kaguya's Multiband Imager (Lemelin et al. 2016, © JAXA/SELENE). "
              "NOT checked against returned samples. No data past 50° north or south." + GREY),
    dict(id="min_th", label="Thorium", unit="ppm", scale=0.01, min=0, max=12, c0=[54, 38, 22], c1=[255, 224, 92],
         note="Thorium measured by Lunar Prospector from its gamma rays (Lawrence et al.), on a half-degree grid. Rare earths, potassium and phosphorus collect in the same rock. "
              "Reads 1.7 ppm above the nine returned soils on average, give or take 1.3."),
    dict(id="min_ice", label="Polar ice (a model)", unit="index", scale=0.001, min=0, max=0.6, c0=[18, 44, 66], c1=[160, 238, 255],
         note="Where a model expects good ice (Cannon and Britt 2020, Ice Favorability Index), averaged over about 5 km. It is a prediction: NOT a detection of ice, and not an amount. "
              "It covers only the last 10° around each pole, so press South pole to see it." + GREY),
]
CAT = {"label": "Suggested mining site", "shape": "diamond", "color": "#6fd0a0"}
AREA = " This picks an area, not a spot to dig: slopes and boulders are not checked."
SITES = [
    ("Mine: Cabeus", -85.3, -42.1, "Water. The only place where ice in the ground has been measured: 5.6 ± 2.9% water, where NASA's LCROSS struck in 2009, about 25 km from this marker. Up to about 11 million t of ice (Brown et al. 2022). In permanent shadow."),
    ("Mine: Faustini", -87.2, 84.3, "Water. Has the largest unbroken patch of high scores on the ice map, which is a model; nobody has measured ice in the ground here. Up to about 4 million t (Brown et al. 2022). In permanent shadow."),
    ("Mine: near Ross", 10.625, 23.625, "Titanium, iron and oxygen. 9.8 ± 1.4% titanium oxide and 19 ± 3% iron oxide, averaged over about 40 km: the richest fairly level ground on our map. Lunar Prospector agrees: 8.4% against our 8.2% over 150 km."),
    ("Mine: near Luna 13", 17.875, -62.125, "Titanium, iron and oxygen: the backup for the site near Ross. 8.6 ± 1.4% titanium oxide and 19 ± 3% iron oxide. Lunar Prospector agrees: 5.9% against our 6.1% over 150 km."),
    ("Mine: around Cyrillus", -13.375, 23.625, "Aluminum and silicon. About 90% plagioclase, but that map is not checked against returned samples."),
    ("Mine: Fra Mauro", -3.645, -17.47, "Rare earths, potassium and phosphorus, at Apollo 14. Its soil held 6.7 ppm thorium and 70 ppm lanthanum, far poorer than ores on Earth, so a site for later."),
]
SOURCES = [
    ["Lemelin et al. (2016, 2019), Kaguya Multiband Imager mineral maps, USGS Astrogeology. © JAXA/SELENE", "https://astrogeology.usgs.gov/search/map/kaguya_lunar_multiband_imager_mi_derived_plagioclase_weight_percent_50n50s_512ppd_59mpp"],
    ["Clementine UVVIS 5-band mosaic, USGS Astrogeology, with the titanium formula of Lucey et al. (2000)", "https://asc-pds-services.s3.us-west-2.amazonaws.com/mosaic/Lunar_Clementine_UVVIS_WarpMosaic_5Bands_200m.tif"],
    ["Lunar Prospector gamma-ray maps (Lawrence, Prettyman and others), NASA PDS Geosciences Node", "https://pds-geosciences.wustl.edu/missions/lunarp/reduced_special.html"],
    ["Cannon & Britt (2020), A geologic model for lunar ice deposits at mining scales, Icarus 347, 113778", "https://doi.org/10.1016/j.icarus.2020.113778"],
    ["Brown et al. (2022), Resource potential of lunar permanently shadowed regions, Icarus", "https://asu.elsevierpure.com/en/publications/resource-potential-of-lunar-permanently-shadowed-regions/"],
    ["Crawford (2015), Lunar resources: a review", "https://scispace.com/pdf/lunar-resources-a-review-2fvo16x1oc.pdf"],
    ["Lunar Sourcebook, table 7.15: average composition of returned soils", ""],
]


def main():
    folder = Path(sys.argv[1])
    f = ROOT / "moon.json"
    p = json.loads(f.read_text(encoding="utf-8"))
    p["grids"] = [g for g in p["grids"] if g.get("group") != "min"]
    for d in LAYERS:
        a = array.array("h", (folder / (d["id"] + ".bin")).read_bytes())
        rows, cols = 721, 1440
        if sys.byteorder == "big":
            a.byteswap()
        if len(a) != rows * cols:
            sys.exit(f"{d['id']}: expected {rows} x {cols} numbers, found {len(a)}")
        if d["id"] != "min_ice":
            a = array.array("h", [v for r in range(0, rows, 2) for v in a[r * cols:(r + 1) * cols:2]])
            rows, cols = 361, 720
        if sys.byteorder == "big":
            a.byteswap()
        lo, hi = d["min"], d["max"]
        p["grids"].append({**d, "group": "min", "ramp": "pair", "nodata": -32768, "rows": rows, "cols": cols, "elev": False,
                           "ticks": [lo, (lo + hi) / 2, hi], "b64": base64.b64encode(a.tobytes()).decode()})
    p["categories"]["mine"] = CAT
    p["alwaysLabel"] = [k for k in p["alwaysLabel"] if k != "mine"] + ["mine"]
    p["sites"] = [s for s in p["sites"] if s["cat"] != "mine"] + [
        {"name": n, "who": "Our suggestion", "date": "", "cat": "mine", "lat": la, "lon": lo, "note": t + AREA} for n, la, lo, t in SITES]
    names = {s[0] for s in SOURCES}
    p["sources"] = [s for s in p["sources"] if s[0] not in names] + SOURCES
    f.write_text(json.dumps(p, separators=(",", ":")), encoding="utf-8")


if __name__ == "__main__":
    main()
