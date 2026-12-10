import os
import tempfile
import unittest

from main import DataStore, parse_float, parse_date, valid_phone, valid_email


class ValidationTests(unittest.TestCase):
    def test_phone_validation(self):
        self.assertTrue(valid_phone("+7 (999) 123-45-67"))
        self.assertFalse(valid_phone("123"))

    def test_email_validation(self):
        self.assertTrue(valid_email("client@example.com"))
        self.assertFalse(valid_email("client.example"))

    def test_number_validation(self):
        self.assertEqual(parse_float("12,5", "Цена"), 12.5)
        with self.assertRaises(ValueError):
            parse_float("-1", "Цена")
        with self.assertRaises(ValueError):
            parse_float("не число", "Цена")

    def test_date_validation(self):
        self.assertEqual(str(parse_date("2026-12-11")), "2026-12-11")
        with self.assertRaises(ValueError):
            parse_date("11.12.2026")


class DataStoreTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.store = DataStore(self.temp_dir.name)

    def tearDown(self):
        self.temp_dir.cleanup()

    def test_empty_store_loads_default_services(self):
        self.assertGreater(len(self.store.services), 0)

    def test_save_and_reload_clients(self):
        self.store.clients.append({
            "id": "1", "full_name": "Иван Иванов", "phone": "79991234567",
            "email": "ivan@example.com", "address": "Москва", "notes": ""
        })
        self.store.save_clients()
        reloaded = DataStore(self.temp_dir.name)
        self.assertEqual(reloaded.clients[0]["full_name"], "Иван Иванов")


if __name__ == "__main__":
    unittest.main()
