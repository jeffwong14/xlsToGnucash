import unittest

from xlstognc.Main import parse_args


class ParseArgsTest(unittest.TestCase):
    def test_debug_flag_defaults_to_false(self) -> None:
        args = parse_args([
            "--filename", "transactions.xlsm",
            "--mapping-file", "config/xlsColumns.yml",
            "--account-mapping-file", "config/accountMapping.properties",
            "--gnucash-file", "transactions.gnucash",
        ])

        self.assertFalse(args.debug)

    def test_debug_flag_can_be_enabled(self) -> None:
        args = parse_args([
            "--filename", "transactions.xlsm",
            "--mapping-file", "config/xlsColumns.yml",
            "--account-mapping-file", "config/accountMapping.properties",
            "--gnucash-file", "transactions.gnucash",
            "--debug",
        ])

        self.assertTrue(args.debug)


if __name__ == "__main__":
    unittest.main()
