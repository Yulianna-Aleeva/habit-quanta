from datetime import date, timedelta

from django.test import SimpleTestCase

from coach.phrases import (
    COACH_PHRASES,
    SITUATION_CALM_PRAISE,
    SITUATION_CORE_RETURN,
    SITUATION_FLUCTUATION_SUPPORT,
    SITUATION_NO_HABITS,
    SITUATION_THRESHOLD_PULSE,
    pick_daily_phrase,
)


class CoachPhrasesTests(SimpleTestCase):
    def test_all_situations_exist_and_have_non_empty_phrases(self) -> None:
        expected_codes = {
            SITUATION_CORE_RETURN,
            SITUATION_FLUCTUATION_SUPPORT,
            SITUATION_THRESHOLD_PULSE,
            SITUATION_CALM_PRAISE,
            SITUATION_NO_HABITS,
        }
        self.assertEqual(set(COACH_PHRASES.keys()), expected_codes)

        for code, variants in COACH_PHRASES.items():
            self.assertGreater(len(variants), 0, f"Пустой список фраз для {code}")
            for text in variants:
                self.assertTrue(text.strip(), f"Пустая строка фразы в {code}")

    def test_pick_daily_phrase_is_deterministic_and_reaches_all_variants(self) -> None:
        base_date = date(2026, 5, 10)
        first_call = pick_daily_phrase(SITUATION_CORE_RETURN, user_id=8, target_date=base_date)
        second_call = pick_daily_phrase(SITUATION_CORE_RETURN, user_id=8, target_date=base_date)
        self.assertEqual(first_call, second_call)

        for code, variants in COACH_PHRASES.items():
            seen = {
                pick_daily_phrase(code, user_id=1, target_date=base_date + timedelta(days=offset))
                for offset in range(len(variants))
            }
            self.assertEqual(seen, set(variants))
