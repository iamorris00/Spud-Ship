# Starter · Lab 0.1

1. Make a working folder with a `data/` subfolder.
2. Copy the sample LAS file into it as `data/well.las`:
   - from this repo: `data/samples/kgs/1032645681.las`
   - or download it: `uv run python data/fetch.py kgs-prouse-l1-35`
3. Open `PROMPTS.md` and climb the ladder.

The sample is a real Kansas well (Prouse 'L' 1-35, 3400–4720 ft). It has 1,702 null values (-999.25: 40 in GR, 1,662 in CD), and its GR curve has **no unit** in the header. Both matter for the acceptance criterion.

Source: Kansas Geological Survey. "The source of this material is the Kansas Geological Survey website at http://www.kgs.ku.edu/. All Rights Reserved." Free use and redistribution with citation (https://www.kgs.ku.edu/General/copyright.html).
