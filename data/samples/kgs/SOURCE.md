# 1032645681.las

Real LAS 2.0 file from the Kansas Geological Survey LAS archive, kept byte-for-byte as published
(sha256 `940b31346a219bd37b7e3d03ecfa10d5868ca50f714137db206829ef6a385737`).

- Well: Prouse 'L' 1-35, McCoy Petroleum Corp., Harper County, Kansas (T33S R8W sec. 35), API 15-077-21395
- Logged 21 Apr 2001 by Log-Tech; 3400-4720 ft, 0.5 ft step; curves GR (no unit in header), CN and CD (porosity units)
- Nulls: `-999.25` in CD from 3400 to 4230.5 ft and in GR from 4700.5 to 4720 ft
- Depth reference: not stated in the file (PDAT UNK); the KGS index gives elevation 1405 ft KB
- Source: `2001_2005.zip` from https://www.kgs.ku.edu/PRS/Scans/Log_Summary/ (`python data/fetch.py kgs-prouse-l1-35`)

Terms: https://www.kgs.ku.edu/General/copyright.html (free use and redistribution with citation).
Required citation: "The source of this material is the Kansas Geological Survey website at http://www.kgs.ku.edu/. All Rights Reserved."
