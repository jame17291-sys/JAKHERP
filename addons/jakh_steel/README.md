# JAKH Steelwork

Structural steel from the drawing office to the site, on top of the fabrication workshop (`jakh_manufacturing`) and the tender studies (`jakh_estimate`).

## What it does

1. **Parts list** (`models/parts_list.py`): reads Excel, CSV or IFC. Every assembly, part and piece comes from the file. Whoever reads it does not issue it. A
   new revision keeps the progress of unchanged pieces and holds the ones that changed after work began.
2. **Drawing on the workshop screen**: lives in `jakh_manufacturing/drawing.py`, for every trade. Operators get the files of the released revision only.
3. **Mill certificates** (`models/certificate.py`): one record for each certificate, tied to lots. Certificates follow the stock history into finished lots. A
   product marked "Needs a mill certificate" stops the quality pass of a finished lot until Quality accepted one.
4. **Truck loading lists** (`models/load.py`): scanned out of the workshop and in at the site. They move no stock: the site issue stays the stock record.
5. **Machine files** (`models/machine_file.py`): DSTV `.nc`/`.nc1` files, compared with the list, handed out unchanged and only from the newest issued list.
6. **Steel estimating** (`models/price.py`): a takeoff becomes weight, surface, hours and the resources of one BOQ line.
7. **3D progress** (`static/src/viewer.js`): a small WebGL view without any library. Shapes come from the IFC file and are for looking, not for making.

## Readers (`lib/`, no Odoo inside)

- `table.py`: both usual shapes of a list, with English and Arabic headings in any order.
- `ifc.py`: assemblies, marks, grades, sections and light shapes from IFC2x3 and IFC4 text files up to 30 MB. Bolts, concrete and timber are left out. A part with
  very many faces is shown as its box.
- `nc.py`: the head and the hole count of a DSTV file. The file itself is never changed.
- `sections.py`: IPE, HEA, HEB, UB, UC and UPN from a table, checked in the tests against their own sizes; plates, hollow sections, angles and bars from their
  name; American and other families from the weight in their name. Anything else has no weight until the company enters one.

Not read: KISS files, zipped IFC and Tekla's own model folder. The IFC reader was tried on public exports of Tekla Structures 19, 20, 2016, 2017, 2024 and 2026 and of
other programs. Marks with (?) are refused: Tekla writes them when the model changed after its last numbering. The Excel, CSV and DSTV readers were tried on
public samples and made-up files, none of them known to come from Tekla. Try each on a real export of the company before relying on it.

## Who does what

Office (technical, manager, production) reads lists and adds machine files. Manager or technical, another person, issues. Operators record workshop steps and take
machine files. Quality passes pieces and accepts certificates. Stores, production and manager load trucks. Project managers, stores and managers receive at the site.
Estimators price. Everybody sees only the projects they may read.
