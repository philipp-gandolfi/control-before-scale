"""Desk calendars, business minutes, windows and AP-style time display."""

import unittest
from datetime import date, datetime, timedelta, timezone

from tests.helpers import expand, utc

from who_decides import timefmt
from who_decides.deskclock import CalendarError, DeskCalendar

HOU = DeskCalendar.from_canon("HOU-01")
ORG = DeskCalendar.from_canon("ORG-01")


@expand
class TestNextOpen(unittest.TestCase):
    """The desk's next opening, on its own calendar."""

    CASES = [
        ("hou_open_now_returns_same_moment", HOU, "2027-02-01 15:00", "2027-02-01 15:00"),
        ("hou_before_opening_waits_for_8am", HOU, "2027-02-01 12:00", "2027-02-01 14:00"),
        ("hou_after_closing_moves_to_next_day", HOU, "2027-02-01 23:30", "2027-02-02 14:00"),
        ("hou_friday_evening_moves_to_monday", HOU, "2027-01-29 23:30", "2027-02-01 14:00"),
        ("hou_saturday_moves_to_monday", HOU, "2027-01-16 15:00", "2027-01-18 14:00"),
        ("hou_exactly_at_closing_is_closed", HOU, "2027-02-01 23:00", "2027-02-02 14:00"),
        ("hou_exactly_at_opening_is_open", HOU, "2027-02-01 14:00", "2027-02-01 14:00"),
        ("org_before_opening", ORG, "2027-01-18 06:00", "2027-01-18 07:00"),
        ("org_open_now", ORG, "2027-01-18 12:00", "2027-01-18 12:00"),
        ("org_sunday_moves_to_monday", ORG, "2027-01-17 12:00", "2027-01-18 07:00"),
    ]

    def check(self, calendar, moment, expected):
        self.assertEqual(calendar.next_open(utc(moment)), utc(expected))


@expand
class TestBusinessMinutes(unittest.TestCase):
    """Adding desk-open minutes skips nights, weekends and holidays."""

    CASES = [
        ("zero_minutes_is_next_opening", HOU, "2027-02-01 12:00", 0, "2027-02-01 14:00"),
        ("inside_one_day", HOU, "2027-02-01 14:10", 120, "2027-02-01 16:10"),
        ("exactly_to_closing", HOU, "2027-02-01 21:00", 120, "2027-02-01 23:00"),
        ("spills_to_next_morning", HOU, "2027-02-01 22:30", 60, "2027-02-02 14:30"),
        ("spills_over_weekend", HOU, "2027-01-29 22:00", 120, "2027-02-01 15:00"),
        ("one_business_day", HOU, "2027-01-18 16:30", 540, "2027-01-19 16:30"),
        ("org_two_hours_after_pickup_report", ORG, "2027-01-14 13:10", 120, "2027-01-14 15:10"),
        ("org_three_hours_spill_to_friday", ORG, "2027-01-14 13:10", 180, "2027-01-15 07:10"),
    ]

    def check(self, calendar, start, minutes, expected):
        self.assertEqual(calendar.add_business_minutes(utc(start), minutes), utc(expected))


class TestWindowsAndRefusals(unittest.TestCase):

    def test_clock_window_after_opening(self):
        """E-07: sent at 6 a.m. Houston, the window ends at 10 a.m."""
        self.assertEqual(HOU.window_end(utc("2027-01-18 12:00"), 120), utc("2027-01-18 16:00"))

    def test_window_from_open_desk_runs_two_hours(self):
        self.assertEqual(HOU.window_end(utc("2027-02-01 14:10"), 120), utc("2027-02-01 16:10"))

    def test_named_holiday_moves_the_window(self):
        """If HOU-01 names Jan. 18, 2027, as a holiday, the window moves to Tuesday."""
        holiday = DeskCalendar.from_canon("HOU-01", extra_holidays=("2027-01-18",))
        self.assertEqual(holiday.window_end(utc("2027-01-18 12:00"), 120), utc("2027-01-19 16:00"))
        self.assertFalse(holiday.is_business_day(date(2027, 1, 18)))
        self.assertTrue(HOU.is_business_day(date(2027, 1, 18)))

    def test_desk_is_closed_at_closing_time(self):
        self.assertTrue(HOU.is_open(utc("2027-02-01 22:59")))
        self.assertFalse(HOU.is_open(utc("2027-02-01 23:00")))

    def test_is_open_on_weekday_and_weekend(self):
        self.assertTrue(HOU.is_open(utc("2027-02-01 15:00")))
        self.assertFalse(HOU.is_open(utc("2027-02-01 13:59")))
        self.assertFalse(HOU.is_open(utc("2027-01-16 15:00")))

    def test_clock_refuses_outside_window(self):
        with self.assertRaises(CalendarError):
            HOU.local(utc("2027-04-01 15:00"))
        with self.assertRaises(CalendarError):
            HOU.local(utc("2026-10-15 15:00"))

    def test_clock_refuses_naive_time(self):
        with self.assertRaises(CalendarError):
            HOU.local(datetime(2027, 2, 1, 9, 0))

    def test_negative_minutes_refused(self):
        with self.assertRaises(CalendarError):
            HOU.add_business_minutes(utc("2027-02-01 15:00"), -1)

    def test_no_opening_within_two_weeks_refused(self):
        closed = DeskCalendar(code="X", zone="UTC", zone_label="UTC", offset=timedelta(0),
                              opens=HOU.opens, closes=HOU.closes, business_days=frozenset(),
                              holidays=frozenset(), valid_from=date(2026, 1, 1), valid_through=date(2028, 1, 1))
        with self.assertRaises(CalendarError):
            closed.next_open(utc("2027-02-01 15:00"))

    def test_utc_round_trip(self):
        moment = utc("2027-02-01 14:10")
        self.assertEqual(HOU.utc(HOU.local(moment)), moment)

    def test_offsets_match_time_zone_database(self):
        """The fixed MODEL offsets equal IANA inside the window (skipped without tzdata)."""
        try:
            from zoneinfo import ZoneInfo
            chicago, amsterdam = ZoneInfo("America/Chicago"), ZoneInfo("Europe/Amsterdam")
        except Exception:  # pragma: no cover - depends on the machine
            self.skipTest("no time zone data on this machine")
        for day in ("2026-11-02", "2027-01-14", "2027-02-03", "2027-03-13"):
            moment = utc(f"{day} 18:00")
            self.assertEqual(moment.astimezone(chicago).utcoffset(), HOU.offset)
            self.assertEqual(moment.astimezone(amsterdam).utcoffset(), ORG.offset)


@expand
class TestApTime(unittest.TestCase):
    """AP style: 9 a.m., 8:20 a.m., noon hour as p.m., abbreviated months."""

    CASES = [
        ("nine_am", datetime(2027, 2, 1, 9, 0), "9 a.m."),
        ("eight_twenty", datetime(2027, 2, 1, 8, 20), "8:20 a.m."),
        ("noon_is_pm", datetime(2027, 2, 1, 12, 0), "12 p.m."),
        ("midnight_is_am", datetime(2027, 2, 1, 0, 5), "12:05 a.m."),
        ("four_pm", datetime(2027, 2, 1, 16, 0), "4 p.m."),
    ]

    def check(self, moment, expected):
        self.assertEqual(timefmt.ap_time(moment), expected)


class TestApDatesAndParsing(unittest.TestCase):

    def test_ap_dates(self):
        self.assertEqual(timefmt.ap_date(date(2027, 2, 1)), "Feb. 1, 2027")
        self.assertEqual(timefmt.ap_date(date(2027, 3, 13)), "March 13, 2027")
        self.assertEqual(timefmt.ap_date(date(2026, 9, 2)), "Sept. 2, 2026")

    def test_ap_moment(self):
        self.assertEqual(timefmt.ap_moment(datetime(2027, 2, 1, 8, 20), "CST"), "Feb. 1, 2027, 8:20 a.m. CST")

    def test_timefmt_round_trip(self):
        """E-12: records keep UTC; parse and format round-trip exactly."""
        text = "2027-02-01T14:10:00Z"
        self.assertEqual(timefmt.to_utc_text(timefmt.parse_utc(text)), text)

    def test_parse_refuses_local_time(self):
        with self.assertRaises(ValueError):
            timefmt.parse_utc("2027-02-01T08:10:00")

    def test_format_refuses_naive(self):
        with self.assertRaises(ValueError):
            timefmt.to_utc_text(datetime(2027, 2, 1, 8, 10))

    def test_format_converts_to_utc(self):
        cst = timezone(timedelta(hours=-6))
        self.assertEqual(timefmt.to_utc_text(datetime(2027, 2, 1, 8, 10, tzinfo=cst)), "2027-02-01T14:10:00Z")


if __name__ == "__main__":
    unittest.main()
