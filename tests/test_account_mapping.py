from pathlib import Path
import tempfile
import unittest

from xlstognc.AccountMapping import AccountMapping

class LoadAccountMappingTest(unittest.TestCase):
    def test_load_account_mapping(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            config_file = Path(temp_dir) / "accountMapping.properties"
            config_file.write_text(
                "# account mappings\n"
                "CIBC=Liability:CIBC\n"
                "\n"
                "! another mapping\n"
                "RBC Checking=Asset:RBC Checking\n",
                encoding="utf-8",
            )

            self.assertEqual(
                AccountMapping(config_file).get_mapping(),
                {
                    "CIBC": "Liability:CIBC",
                    "RBC Checking": "Asset:RBC Checking",
                },
            )

if __name__ == "__main__":
    unittest.main()
