import argparse
import logging

# ============================================================
# Main Workflow
# ============================================================
def parse_args(argv=None):
    parser = argparse.ArgumentParser(
        description="Import transactions from an Excel workbook into GnuCash."
    )
    parser.add_argument(
        "-f", "--filename",
        required=True,
        help="Excel workbook to import",
    )
    parser.add_argument(
        "-s", "--sheet",
        default="Sheet1",
        help="Worksheet name (default: Sheet1)",
    )
    parser.add_argument(
        "-m", "--mapping-file",
        required=True,
        help="Column mapping YAML file",
    )
    parser.add_argument(
        "-a", "--account-mapping-file",
        required=True,
        help="Account mapping properties file",
    )
    parser.add_argument(
        "-g", "--gnucash-file",
        required=True,
        help="GnuCash file to update"
    )
    parser.add_argument(
        "--force",
        action="store_true",
        help="force import even if transactions already exist in the date range",
    )
    parser.add_argument(
        "-d", "--debug",
        action="store_true",
        help="Enable debug logging",
    )
    return parser.parse_args(argv)


def main(argv=None):
    args = parse_args(argv)
    log_level = logging.DEBUG if args.debug else logging.INFO
    logging.basicConfig(level=log_level, format="%(asctime)s - %(levelname)s - %(message)s")
    logging.getLogger().setLevel(log_level)

    if __package__:
        from .ExcelReader import ExcelReader
        from .GnucashWriter import GnuCashWriter
        from .ParseColumnMapping import ParseColumnMapping
        from .AccountMapping import AccountMapping
    else:
        from ExcelReader import ExcelReader
        from GnucashWriter import GnuCashWriter
        from ParseColumnMapping import ParseColumnMapping
        from AccountMapping import AccountMapping

    mapping = ParseColumnMapping(args.mapping_file).get_mapping(args.filename, args.sheet)
    acct_mapping = AccountMapping(args.account_mapping_file)
    excel = ExcelReader(mapping, args.filename, sheet=args.sheet)
    df = excel.load()

    writer = None
    try:
        import_records = []
        for _, row in df.iterrows():
            data = excel.normalize_row(row)
            if data is None:
                continue  # Skip rows that don't meet the import criteria
            import_records.append(data)

        writer = GnuCashWriter(
            args.gnucash_file,
            mapping,
            acct_mapping,
            (data["date"] for data in import_records),
            force=args.force,
        )
        for data in import_records:
            logging.info(f"Importing transaction: {data}")
            writer.add_transaction(
                date=data["date"],
                description=data["description"],
                amount=data["amount"],
                xfer_name=data["transfer"],
            )
        writer.save()
    except Exception as e:
        logging.error(f"An error occurred: {e}")
    finally:
        if writer is not None:
            writer.close()
    print("Import complete.")


if __name__ == "__main__":
    main()