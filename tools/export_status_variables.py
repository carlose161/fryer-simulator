"""Writes plc/status_variables_m172.csv from the simulator template, in the Machine Expert HVAC
Status Variables import format (all fields quoted, comma separated, CRLF, ASCII, trailing comma).

    python tools/export_status_variables.py [template]

Run it again after changing the template so the PLC table and the simulator never differ.
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from fryersim.i18n import set_language  # noqa: E402
from fryersim.signals import load_template  # noqa: E402

HEADER = ["Address", "Name", "Installer type", "IEC type", "Size", "ReadOnly", "Default value", "Min", "Max",
          "Scale", "Offset", "Unit", "Format", "Installer accessLevel", "Description", "Note"]
INSTALLER = {"INT16": "Signed 16-bit", "UINT16": "Unsigned 16-bit", "BOOL": "Boolean"}
# Explicit Min / Max on every row: with empty fields the M172 can take the range as 0..0 and answer
# a Modbus write with exception 04 (slave device failure). The full range of the type never refuses a value.
RANGE = {"INT16": ("-32768", "32767"), "UINT16": ("0", "65535"), "BOOL": ("0", "1")}
IEC = {"INT16": "INT", "UINT16": "UINT", "BOOL": "BOOL"}
WRITER = {"process": "written by simulator (process)", "hmi": "written by simulator (HMI)", "plc": "written by PLC"}


def unit_text(s):
    unit = s.unit.replace("degC", "C")
    if s.is_bool or not unit:
        return ""
    return f" (x{s.scale:g} {unit})" if s.scale != 1 else f" ({unit})"


def clean(text):
    """Keeps only characters the Machine Expert importer accepts for sure: letters, digits, space and
    ( ) . - _ =. A "/" or a comma inside a field made the import stop at that row."""
    text = text.replace("m3/h", "m3 per h").replace("/", "-").replace(",", " -").replace("%", "pct")
    return "".join(c for c in text if c.isascii() and (c.isalnum() or c in " ().-_=")).strip()


def main(template="fryer_mb502_m172"):
    set_language("en")
    tpl = load_template(template)
    out = os.path.join(os.path.dirname(__file__), "..", "plc", "status_variables_m172.csv")
    lines = [",".join(f'"{h}"' for h in HEADER)]
    for s in tpl.signals:
        default = "0" if s.default is None else str(int(round(s.default / s.scale)))
        note = WRITER[s.owner]
        if s.enum:
            note += " - " + " ".join(f"{k}={v}" for k, v in s.enum.items())
        if s.pulse:
            note += " - pulse - the PLC writes it back to 0"
        iec = "WORD" if s.tag == "ALARM_WORD" else IEC[s.type]
        row = [str(s.address + tpl.address_offset), s.tag, INSTALLER[s.type], iec, "",
               "True" if s.owner == "plc" else "False", default, *RANGE[s.type], "1", "0", "", "", "Always visible",
               clean(s.name + unit_text(s)), clean(note)]
        lines.append(",".join(f'"{c}"' for c in row) + ",")
    data = ("\r\n".join(lines) + "\r\n").encode("ascii")
    with open(out, "wb") as f:
        f.write(data)
    print(f"{len(tpl.signals)} Status Variables -> {os.path.normpath(out)}")
    # Second file with only the rows from 9003 on, to complete a table that was imported only up to 9002
    part = os.path.join(os.path.dirname(out), "status_variables_m172_part2_9003_9026.csv")
    rows = [lines[0]] + [l for l in lines[1:] if int(l.split(",")[0].strip('"')) >= 9003]
    with open(part, "wb") as f:
        f.write(("\r\n".join(rows) + "\r\n").encode("ascii"))
    print(f"{len(rows) - 1} Status Variables -> {os.path.normpath(part)}")


if __name__ == "__main__":
    main(*sys.argv[1:])
