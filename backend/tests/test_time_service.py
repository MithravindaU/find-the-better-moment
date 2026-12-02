import unittest

from services.time_service import generate_time_windows


class TimeWindowTests(unittest.TestCase):
    def test_default_windows_are_thirty_minutes(self):
        self.assertEqual(
            generate_time_windows("16:00", "17:30"),
            [
                {"start": "16:00", "end": "16:30"},
                {"start": "16:30", "end": "17:00"},
                {"start": "17:00", "end": "17:30"},
            ],
        )

    def test_custom_interval_is_respected(self):
        self.assertEqual(
            generate_time_windows("09:00", "10:00", interval_minutes=20),
            [
                {"start": "09:00", "end": "09:20"},
                {"start": "09:20", "end": "09:40"},
                {"start": "09:40", "end": "10:00"},
            ],
        )

    def test_incomplete_final_window_is_omitted(self):
        self.assertEqual(
            generate_time_windows("09:00", "10:10"),
            [
                {"start": "09:00", "end": "09:30"},
                {"start": "09:30", "end": "10:00"},
            ],
        )

    def test_end_must_be_after_start(self):
        self.assertEqual(generate_time_windows("10:00", "10:00"), [])
        self.assertEqual(generate_time_windows("11:00", "10:00"), [])

    def test_invalid_interval_is_rejected(self):
        with self.assertRaises(ValueError):
            generate_time_windows("09:00", "10:00", interval_minutes=0)


if __name__ == "__main__":
    unittest.main()
