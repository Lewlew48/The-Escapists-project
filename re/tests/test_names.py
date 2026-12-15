"""Noms natifs MMF2 : table Anaconda utilisee pour nommer les identifiants."""
import unittest

from escapists import names


class NamesTest(unittest.TestCase):
    def test_system_conditions(self):
        self.assertEqual(names.condition_name("System", -12), "GroupActivated")
        self.assertEqual(names.condition_name("System", -23), "OnGroupActivation")

    def test_active_uses_extension_table(self):
        self.assertEqual(names.condition_name("Active", -28), "ObjectInvisible")
        self.assertEqual(names.action_name("Active", 31), "SetAlterableValue")

    def test_unknown_extension_stays_unnamed(self):
        self.assertIsNone(names.action_name("KcBoxA.mfx", 2))
        self.assertIsNone(names.condition_name("Unknown", 1))


if __name__ == "__main__":
    unittest.main()
