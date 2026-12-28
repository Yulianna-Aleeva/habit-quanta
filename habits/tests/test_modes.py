from django.test import SimpleTestCase

from habits.models import Habit
from habits.modes import calculate_cycle_progress
from habits.modes.boiling_point import should_unlock_boiling_point
from habits.modes.fluctuation import can_apply_fluctuation, evaluate_fluctuation_streak
from habits.modes.half_life import get_half_life_status
from habits.modes.inertia import should_activate_inertia
from habits.modes.quantum_leap import should_unlock_quantum_leap


class CycleProgressTests(SimpleTestCase):
    def test_calculate_cycle_progress_normal_and_overachievement(self) -> None:
        self.assertEqual(calculate_cycle_progress(0, 10), 0.0)
        self.assertAlmostEqual(calculate_cycle_progress(7, 10), 0.70)
        self.assertAlmostEqual(calculate_cycle_progress(12, 10), 1.20)

    def test_calculate_cycle_progress_invalid_period_raises(self) -> None:
        with self.assertRaises(ValueError):
            calculate_cycle_progress(3, None)
        with self.assertRaises(ValueError):
            calculate_cycle_progress(3, 0)
        with self.assertRaises(ValueError):
            calculate_cycle_progress(3, -5)


class FluctuationAndInertiaTests(SimpleTestCase):
    def test_can_apply_fluctuation_respects_mode_and_flag(self) -> None:
        boiling = Habit(mode=Habit.Mode.BOILING, is_fluctuation=True)
        precession = Habit(mode=Habit.Mode.PRECESSION, is_fluctuation=True)
        reactor_off = Habit(mode=Habit.Mode.NONE, is_fluctuation=False)

        self.assertFalse(can_apply_fluctuation(boiling))
        self.assertTrue(can_apply_fluctuation(precession))
        self.assertFalse(can_apply_fluctuation(reactor_off))

    def test_evaluate_fluctuation_streak_for_future_missed_handling(self) -> None:
        self.assertEqual(evaluate_fluctuation_streak(5, allowed=True), 5)
        self.assertEqual(evaluate_fluctuation_streak(5, allowed=False), 0)

    def test_should_activate_inertia_boundaries(self) -> None:
        self.assertFalse(should_activate_inertia(5, None))
        self.assertFalse(should_activate_inertia(0, 10))
        self.assertFalse(should_activate_inertia(9, 10))
        self.assertTrue(should_activate_inertia(10, 10))
        self.assertTrue(should_activate_inertia(15, 10))


class ThresholdAndHalfLifeTests(SimpleTestCase):
    def test_quantum_leap_threshold_and_idempotency(self) -> None:
        self.assertFalse(should_unlock_quantum_leap(0, 10, is_already_unlocked=False))
        self.assertFalse(should_unlock_quantum_leap(69, 100, is_already_unlocked=False))
        self.assertTrue(should_unlock_quantum_leap(7, 10, is_already_unlocked=False))
        self.assertFalse(should_unlock_quantum_leap(7, 10, is_already_unlocked=True))

    def test_boiling_point_threshold_and_idempotency(self) -> None:
        self.assertFalse(should_unlock_boiling_point(0, 10, is_already_unlocked=False))
        self.assertFalse(should_unlock_boiling_point(9, 10, is_already_unlocked=False))
        self.assertTrue(should_unlock_boiling_point(10, 10, is_already_unlocked=False))
        self.assertFalse(should_unlock_boiling_point(10, 10, is_already_unlocked=True))

    def test_get_half_life_status_normal_and_overachievement(self) -> None:
        midway = get_half_life_status(4, 10)
        self.assertEqual(midway["remaining_days"], 6)
        self.assertAlmostEqual(midway["decay_progress"], 0.40)

        exceeded = get_half_life_status(12, 10)
        self.assertEqual(exceeded["remaining_days"], 0)
        self.assertGreater(exceeded["decay_progress"], 1.0)
