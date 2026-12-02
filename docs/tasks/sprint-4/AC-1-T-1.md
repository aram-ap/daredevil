---
id: AC-1-T-1
story: AC-1
sprint: 4
assignee: Aram Aprahamian
estimate_hours: 3
---

# Add braille side markers to the wrist module enclosure so the left and right bracelets can be told apart by touch

## Description
Serves AC-1 (distinct bracelets: a wearer can tell the left and right bracelets apart by feel). The two bracelets use the same two-part 3D-printed wrist module enclosure (base and lid, `hardware/models/Wrist Module/`), so today the only way to tell them apart is to look at them or run `check_bracelets.py` (OA-2-T-4). A blind or low-vision wearer needs to find the right wrist without help. This task adds a raised braille letter to the outside of each enclosure: `L` on the left bracelet and `R` on the right one. It also exports a print-ready model for each side.
Out of scope: changes to the PCB (`hardware/wrist_module/`), the firmware side setting and flashing (OA-2-T-4), the band, and any other tactile or audio cue.

## Specs
- The Fusion source `hardware/models/Wrist Module/Wrist_Module_Enclosure.f3z` gets a left and a right version of the lid. They differ only in the braille marker.
  - Left lid: braille `L` (dots 1-2-3).
  - Right lid: braille `R` (dots 1-2-3-5).
- The dots are raised from the outer top face of the lid, in a flat area away from the push button and power LED openings and the four screw heads, so a finger lands on them before anything else.
- The dots follow standard braille sizing so a braille reader recognizes them right away:
  - dot base diameter 1.5 mm, height 0.5 mm, domed top;
  - 2.5 mm center-to-center between dots in a cell.
- The cell is oriented so it reads correctly when the bracelet is worn with the button facing the wearer, on the wrist matching its side.
- Print-ready exports in `hardware/models/Wrist Module/`: one `.3mf` per side (left enclosure, right enclosure), plus the shared base. The existing `Wrist Module Enclosure.3mf` is replaced by these.
- The enclosure section of `README.md` and `hardware/README.md` lists the new files and says which marker goes on which side.

## Requirements
- The braille dots print on a standard FDM printer without supports, in the same orientation and material as the current lid.
- The lid still fits the base, and the PCB, push button, power LED, connectors and screws still line up as before.
- Each enclosure is assembled around a bracelet flashed for the same side (`flash_bracelet.sh left|right`, OA-2-T-4).
- No change to the PCB, firmware or Jetson code, so all existing tests keep passing.

## Acceptance criteria
1. The left lid has a raised braille `L` (dots 1-2-3) and the right lid a raised braille `R` (dots 1-2-3-5), at the dot sizes and spacing above (checked by measuring the Fusion model).
2. Both lids print without supports and every dot comes out whole and distinct to the touch (checked by hand on printed parts).
3. Each printed lid closes on the base with all four screws, and the button, LED and connector openings line up with the PCB (checked by hand).
4. The `.3mf` files in `hardware/models/Wrist Module/` match the Fusion source, and both READMEs list them and which side each marker is for.
5. By touch alone, with eyes closed, a wearer names which bracelet is left and which is right, and the bracelet each one names left vibrates for a left-zone command from `check_bracelets.py` (checked by hand).
