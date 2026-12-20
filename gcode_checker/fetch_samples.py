"""Download the public sample G-code used to test the checker.

Usage: python gcode_checker/fetch_samples.py
Files go to gcode_checker/samples/public/ (not committed). Commits are pinned so results reproduce.
Both source projects are GPL-licensed open-source software; the files are used here only as test input.
"""
import pathlib, urllib.request

CAMOTICS = "https://raw.githubusercontent.com/CauldronDevelopmentLLC/CAMotics/e84665f2fa9d1151f03282ac7e01320bc65e015b/examples/"
LINUXCNC = "https://raw.githubusercontent.com/LinuxCNC/linuxcnc/19dafec5045673de957ddcf9ce6ed9e17cf5a885/nc_files/"
SAMPLES = {
    "camotics_botomata_bottom.nc": CAMOTICS + "botomata_bottom/botomata_bottom.nc",
    "camotics_locket_outside.ngc": CAMOTICS + "locket/locket_outside.ngc",
    "camotics_buildbotics.gcode": CAMOTICS + "buildbotics/buildbotics.gcode",
    "camotics_cds.gcode": CAMOTICS + "cds/cds.gcode",
    "camotics_scorpion.nc": CAMOTICS + "scorpion/scorpion.nc",
    "camotics_wave.gcode": CAMOTICS + "wave/wave.gcode",
    "camotics_bear.nc": CAMOTICS + "bear/bear.nc",
    "linuxcnc_gmoccapy_2_tools.ngc": LINUXCNC + "gmoccapy_2_tools_with_cutter_radius_compensation.ngc",
    "linuxcnc_comp-g1.ngc": LINUXCNC + "comp-g1.ngc",
    "linuxcnc_hole-circle.ngc": LINUXCNC + "hole-circle.ngc",
}

def main():
    dst = pathlib.Path(__file__).resolve().parent / "samples" / "public"
    dst.mkdir(parents=True, exist_ok=True)
    for name, url in SAMPLES.items():
        p = dst / name
        if not p.exists():
            with urllib.request.urlopen(url, timeout=60) as r:
                p.write_bytes(r.read())
        print(f"{name:34s} {p.stat().st_size:>9d} bytes  {url}")

if __name__ == "__main__":
    main()
