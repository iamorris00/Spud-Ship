"""ddr: page/line index, rule-based events, and verify_events rejecting what is not in the source.

The fixture is an excerpt of the pypdf text of the Utah FORGE 16A(78)-32 daily drilling report of
10 Nov 2020 (lines 1-2 and 53-89 of the page, kept at their real line numbers by blank padding).
Source: McLennan, J., et al. (2021). Utah FORGE: Well 16A(78)-32 Drilling Data. Geothermal Data
Repository. https://doi.org/10.15121/1776602. Licensed CC BY 4.0.
"""
import pytest

from spudship_assistant.ddr import build_index, depths, extract_events, score, verify_events

FILE = "ddr_2020-11-10.pdf"
HEAD = "DAILY DRILLING REPORT\nRPT DATE: 11/10/2020\n"
BREAKDOWN = """TIME BREAKDOWN
FROM TO HRS PHASE CODE NPT OPERATIONS
06:00 10:00 4.0
Intermediate Drilling Trips
PJSM (pre job safety meeting) with FORGE DSM's and Frontier Drilling.
Complete pickup BHA #6
Trip in hole to  bottom 4,964' no issues, no fill
Start circulation the mud pump number one went down
Pick up off bottom, investigate the problem, the  bolt for main bearing  broke
The number 3 pump the only pump operating
The repair time for the pump number 2 and number 1 estimated 12 hrs.
Pull bit back into the surface casing shoe at 1,629'
Frontier Rig on NPT
10:00 18:00 8.0
Intermediate Drilling Repair Rig Equipment Failure
Replace module on Pump 2.
Work on pump 1 repairing bolt for main bearing
18:00 20:00 2.0
Intermediate Drilling Repair Rig Equipment Failure
PJSM (pre job safety meeting) with FORGE DSM's and Frontier Drilling
Pump 2 ready for duty
20:00 22:30 2.5
Intermediate Drilling Trips
Trip in hole to 4,885'
Establish circulation
Perform precautionary wash to  bottom to flush possible cutter off bottom
No indication of any cutters on bottom
22:30 06:00 7.5
Intermediate Drilling Drilling
Drill ahead with BHA #6  from 4,964- 5,042',  78',  at 10.4 FPH
WOB:  45 to 50K, ROT 40 rpm, 800 gpm, TQ  3,850 - 4,200 ft lbs,  SPP  3,200  - 3,400 psi, DIFF 90 -150 psi
TOTAL HRS 24.0
"""
PAGE = HEAD + "\n" * 50 + BREAKDOWN       # TIME BREAKDOWN lands on line 53, as in the PDF


@pytest.fixture
def index():
    return build_index({FILE: [PAGE]})


def event(**kw):
    ev = {"report": FILE, "date": "2020-11-10", "start": "20:00", "end": "22:30", "hours": 2.5,
          "phase": "Intermediate Drilling", "code": "Trips", "npt": None,
          "description": "Trip in to 4,885 ft", "depth_md": 4885, "depth_unit": "ft",
          "source": {"file": FILE, "page": 1, "line": 76}, "quote": "Trip in hole to 4,885'"}
    ev.update(kw)
    return ev


def test_index_keeps_pdf_line_numbers(index):
    lines = index[FILE][0]
    assert lines[52].strip() == "TIME BREAKDOWN"
    assert lines[75] == "Trip in hole to 4,885'"


def test_depths_need_a_unit():
    assert depths("Drill ahead with BHA #6  from 4,964- 5,042',  78',  at 10.4 FPH") == [
        (5042, "ft"), (78, "ft")]                       # 4,964 has no unit next to it
    assert depths("tag bottom at 1.629' no fill") == [(1629, "ft")]   # dot typo for a comma
    assert depths("TQ  3,850 - 4,200 ft lbs, 10.4 ft/h") == []         # torque and ROP
    assert depths("TD 3349 m, 2,190 metres") == [(3349, "m"), (2190, "m")]


def test_baseline_one_event_per_row(index):
    evs = extract_events(FILE, index)
    assert [(e["start"], e["end"], e["code"], e["npt"], e["depth_md"]) for e in evs] == [
        ("06:00", "10:00", "Trips", None, 4964),
        ("10:00", "18:00", "Repair Rig", "Equipment Failure", None),
        ("18:00", "20:00", "Repair Rig", "Equipment Failure", None),
        ("20:00", "22:30", "Trips", None, 4885),
        ("22:30", "06:00", "Drilling", None, 5042),
    ]
    assert evs[0]["source"] == {"file": FILE, "page": 1, "line": 59}
    assert evs[1]["source"]["line"] == 68 and evs[1]["quote"] == "Replace module on Pump 2."
    assert sum(e["hours"] for e in evs) == 24.0
    assert all(e["date"] == "2020-11-10" and e["depth_unit"] in ("ft", None) for e in evs)


def test_verify_accepts_the_baseline_and_a_good_event(index):
    ok, bad = verify_events(extract_events(FILE, index) + [event()], index)
    assert len(ok) == 6 and bad == []


def test_verify_rejects_invented_event_and_depth(index):
    fish = event(start="22:00", code="Fishing", depth_md=4920, line=78,
                 description="Fish lost PDC cutter from bottom at 4,920 ft",
                 source={"file": FILE, "page": 1, "line": 78},
                 quote="Perform precautionary wash to bottom to flush possible cutter off bottom")
    _, bad = verify_events([fish], index)
    assert bad[0]["reasons"] == [
        "time 22:00-22:30 is not the row at l.74 (20:00-22:30)",
        "depth 4920 ft is not on p.1 l.78",
        "description depth 4920 ft is not in the row at l.74",
    ]


def test_verify_rejects_feet_read_as_metres(index):
    _, bad = verify_events([event(depth_unit="m")], index)
    assert bad[0]["reasons"] == ["depth 4885 m is written in ft on l.76"]


def test_verify_rejects_bad_citations(index):
    _, bad = verify_events([
        event(quote="Trip in hole to 4,900'"),                                 # not on the line
        event(source={"file": FILE, "page": 2, "line": 76}),                    # no such page
        event(source={"file": FILE, "page": 1, "line": 2}, quote="RPT DATE"),  # header, not a row
        event(depth_md=4964, depth_unit="ft"),                                  # wrong line for it
    ], index)
    assert [b["reasons"][0] for b in bad] == [
        "quote not on p.1 l.76",
        f"no such source line: {FILE} p.2 l.76",
        "p.1 l.2 is not inside a time breakdown row",
        "depth 4964 ft is not on p.1 l.76",
    ]


def test_score(index):
    gold = extract_events(FILE, index)
    pred = gold[:3] + [dict(gold[3], depth_md=4900), dict(gold[4], start="22:00")]
    s = score(pred, gold)
    assert (s["matched"], s["precision"], s["recall"]) == (4, 0.8, 0.8)
    assert s["depth_md_agree"] == 3
