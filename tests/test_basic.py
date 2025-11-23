import unittest
from game import Player

class TestPlayer(unittest.TestCase):
    def test_initial_state(self):
        p = Player('Tavern')
        self.assertEqual(p.health, 100)
        self.assertEqual(p.current_room_name, 'Tavern')
        self.assertIsInstance(p.inventory, list)
        self.assertFalse(p.achievements['explorer']['earned'])

if __name__ == '__main__':
    unittest.main()
