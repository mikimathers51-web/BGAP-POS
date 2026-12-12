import unittest
from src.security import hash_password, verify_password, needs_rehash

class SecurityTests(unittest.TestCase):
    def test_hash_roundtrip(self):
        encoded = hash_password("rahasia123")
        self.assertNotEqual(encoded, "rahasia123")
        self.assertTrue(verify_password("rahasia123", encoded))
        self.assertFalse(verify_password("salah", encoded))
        self.assertFalse(needs_rehash(encoded))

    def test_legacy_password(self):
        self.assertTrue(verify_password("admin", "admin"))
        self.assertTrue(needs_rehash("admin"))

    def test_minimum_length(self):
        with self.assertRaises(ValueError):
            hash_password("123")

if __name__ == "__main__":
    unittest.main()
