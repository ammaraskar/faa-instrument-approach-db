from plate_analyzer import scrape_faa_dtpp_zip
from plate_analyzer.scrape_faa_dtpp_zip import (
    analyze_dtpp_zips,
    create_approach_to_airport,
    get_approach_type_and_runway_from_title,
    calculate_heading_angle_difference,
    get_failure_rate,
)
from plate_analyzer.text_extraction import SegmentedPlate, Waypoint, PlateComments
from plate_analyzer.schema import AnalysisResult, Airport, Runway, ApproachType

from pathlib import Path
import zipfile

import pytest

TEST_DATA_DIR = Path(__file__).parent / ".." / "test_data"


def test_calculate_heading_angle_difference():
    simple_difference = calculate_heading_angle_difference(10, 0)
    assert simple_difference == 10

    around_the_top = calculate_heading_angle_difference(355, 10)
    assert around_the_top == 15

    large_difference = calculate_heading_angle_difference(0, 180)
    assert large_difference == 180

    almost_large = calculate_heading_angle_difference(179, 360)
    assert almost_large == 179


def test_create_approach_to_airport():
    test_airport = Airport(
        id="KSFO",
        name="San Fransisco International",
        latitude="1N",
        longitude="2W",
        runways=[Runway(name="RW19L", bearing=194.0, threshold_elevation=11)],
        approaches=[],
    )

    UPEND_waypoint = Waypoint()
    UPEND_waypoint.is_initial_approach_fix = True

    plate_info = SegmentedPlate(
        approach_name="ILS or LOC RWY 19L",
        airport_name="SAN FRANCISCO INTL (SFO)",
        approach_course=(None, "APP CRS\n 193°"),
        has_dme_arc=False,
        has_procedure_turn=False,
        has_hold_in_lieu_of_procedure_turn=False,
        waypoints={
            "UPEND": UPEND_waypoint,
            "ROGGE": Waypoint(),
        },
        required_equipment=(None, "RNP APCH - GPS."),
        comments=PlateComments(
            non_standard_takeoff_minimums=True,
            non_standard_alternative_requirements=True,
            comments="Inop table does not apply to S-LOC Rwy 19L or Sidestep Rwy 19R. "
            "Simultaenous approach authorized.",
        ),
        missed_approach_instructions=(
            None,
            "MISSED APPROACH: Climb to 1100 then climbing left turn to 400 "
            "direct to PRTLA and hold. * Missed approach requires minimum climb "
            "of 357 feet per NM to 2000.",
        ),
        approach_minimums=[],
        vda="3.00",
        tch="50",
        vgsi_angle="3.00",
        vgsi_tch="48",
        vgsi_vda_not_coincident=True,
    )

    approach = create_approach_to_airport(
        test_airport, plate_info, "ILS OR LOC RWY 19L", "1.pdf"
    )
    assert approach.name == "ILS OR LOC RWY 19L"
    assert approach.plate_file == "1.pdf"
    assert approach.runway == "RW19L"
    assert approach.approach_course == 193
    assert approach.runway_approach_offset_angle == 1.0

    assert "Simultaenous approach authorized." in approach.comments.text_comments
    assert approach.comments.has_non_standard_takeoff_minimums
    assert approach.comments.has_non_standard_alternative_requirements

    assert approach.missed_instructions == plate_info.missed_approach_instructions[1]

    assert approach.has_dme_arc == False
    assert approach.has_hold_in_lieu_of_procedure_turn == False
    assert approach.has_procedure_turn == False

    assert approach.vertical_profile is not None
    assert approach.vertical_profile.vda == "3.00"
    assert approach.vertical_profile.tch == "50"
    assert approach.vertical_profile.vgsi_angle == "3.00"
    assert approach.vertical_profile.vgsi_tch == "48"
    assert approach.vertical_profile.vgsi_vda_not_coincident is True


def test_approach_types_handles_or_conjuctions():
    types, runway = get_approach_type_and_runway_from_title("ILS OR LOC RWY 19L")
    assert runway == "19L"
    assert types == [ApproachType.ILS, ApproachType.LOCALIZER]


def test_approach_types_handles_non_runway_approach():
    types, runway = get_approach_type_and_runway_from_title("VOR-B")
    assert runway == None
    assert types == [ApproachType.VOR]


def test_approach_types_handles_high_altitude_approaches():
    types, runway = get_approach_type_and_runway_from_title("HI-ILS OR LOC RWY 15")
    assert runway == "15"
    assert types == [ApproachType.HIGH_ILS, ApproachType.HIGH_LOC]


def test_approach_types_handles_vor_suffix():
    types, runway = get_approach_type_and_runway_from_title("VOR-1 RWY 14L")
    assert runway == "14L"
    assert types == [ApproachType.VOR]


def test_failures_are_attributed_to_the_right_plate(tmp_path, monkeypatch):
    # (zip, pdf name, airport, approach name)
    bad_plates = [
        ("DDTPPA_261224.zip", "BAD1.PDF", "KAAA", "ILS RWY 01"),
        ("DDTPPB_261224.zip", "BAD2.PDF", "KBBB", "VOR RWY 02"),
        ("DDTPPC_261224.zip", "BAD3.PDF", "KCCC", "NDB RWY 03"),
    ]
    good_plate = ("DDTPPB_261224.zip", "05035R7.PDF", "KDDD", "RNAV (GPS) RWY 07")

    metadata = "<tpp>"
    for zip_name, pdf, airport, approach in bad_plates + [good_plate]:
        contents = b"not a pdf"
        if pdf == good_plate[1]:
            contents = (TEST_DATA_DIR / "05035R7.pdf").read_bytes()
        with zipfile.ZipFile(tmp_path / zip_name, "a") as z:
            z.writestr(pdf, contents)
        metadata += (
            f'<airport_name icao_ident="{airport}" apt_ident=""><record>'
            f"<chart_code>IAP</chart_code><pdf_name>{pdf}</pdf_name>"
            f"<chart_name>{approach}</chart_name><civil> </civil>"
            "</record></airport_name>"
        )
    with zipfile.ZipFile(tmp_path / "DDTPPA_261224.zip", "a") as z:
        z.writestr("d-TPP_Metafile.xml", metadata + "</tpp>")

    cifp_airport = Airport(
        id="KDDD", name="D", latitude="1N", longitude="2W", runways=[], approaches=[]
    )
    monkeypatch.setattr(
        scrape_faa_dtpp_zip, "analyze_cifp_file", lambda _: {"KDDD": cifp_airport}
    )

    results = analyze_dtpp_zips(tmp_path, cifp_file=None, num_worker_processes=1)

    failures = [
        (f.zip_file, f.file_name, f.approach.airport, f.approach.name)
        for f in results.failures
    ]
    assert sorted(failures) == bad_plates
    assert [a.name for a in results.airports["KDDD"].approaches] == [good_plate[3]]
    assert get_failure_rate(results) == 0.75


def test_failure_rate_is_total_when_nothing_was_analyzed():
    results = AnalysisResult(
        dtpp_cycle_number="261224", airports={}, failures=[], skipped_approaches=[]
    )
    assert get_failure_rate(results) == 1.0


# This test requires a decently sized `d-tpp_Metafile.xml` file, so skip if
# not present.
import xml.etree.ElementTree as ET

METADATA_FILE = TEST_DATA_DIR / "d-tpp_Metafile.xml"


@pytest.mark.skipif(
    not METADATA_FILE.exists(),
    reason="Needs d-tpp_Metafile.xml file in test_data folder",
)
def test_resolve_approach_types():
    with METADATA_FILE.open() as f:
        metadata = ET.fromstring(f.read())

    for record in metadata.iter("record"):
        chart_code = record.find("chart_code").text
        if chart_code != "IAP":
            continue
        chart_name = record.find("chart_name").text
        if ("VISUAL" in chart_name) or ("COPTER" in chart_name):
            continue
        # Ignore continuation pages and "Attention All Users" pages
        if ("AAUP" in chart_name) or ("CONT." in chart_name):
            continue

        # Make sure we can successfully get approach types and runways out of
        # all of these.
        get_approach_type_and_runway_from_title(chart_name)
