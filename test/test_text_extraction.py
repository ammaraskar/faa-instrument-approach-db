from plate_analyzer.text_extraction import (
    find_word_to_right,
    is_waypoint_text_close_to_approach_type,
)

# Word positions taken from the MEMPHIS INTL (MEM) RNAV (GPS) RWY 9 plate.
FAF = (172.3, 214.2, 190.3, 220.4, "(FAF)")
FALIX = (171.7, 221.4, 188.8, 227.6, "FALIX")
# From the slanted "2100 to BUDEE" course label.
SLANTED_BUDEE = (214.7, 221.5, 236.6, 233.1, "BUDEE")


def test_waypoint_label_is_matched_to_approach_fix():
    assert is_waypoint_text_close_to_approach_type(FALIX, [FAF])


def test_slanted_course_label_is_not_matched_to_approach_fix():
    assert not is_waypoint_text_close_to_approach_type(SLANTED_BUDEE, [FAF])


def test_find_word_to_right_does_not_depend_on_word_order():
    gp = (340, 453.4, 349, 459.6, "GP")
    tch = (342, 460.5, 355, 466.8, "TCH")
    angle = (351, 453.4, 366, 459.6, "3.00°")
    tch_value = (357, 460.5, 363, 466.8, "53")

    words = [gp, tch, angle, tch_value]
    assert find_word_to_right(words, tch, max_gap=5) is tch_value
    assert find_word_to_right(words[::-1], tch, max_gap=5) is tch_value
    assert find_word_to_right(words, tch_value, max_gap=5) is None
