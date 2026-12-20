# Import Excel To Gnucash
Read Excel file and store the entries to GNU Cash

## Usage

```bash
python -m xlstognc.Main \
  --filename /path/to/excel/transactions.xlsm \
  --sheet Sheet1 \
  --mapping-file config/xlsColumns.yml \
  --account-mapping-file config/accountMapping.properties \
  --gnucash-file /path/to/book/yourfile.gnucash \
  --debug
```

Run `python -m xlstognc.Main --help` to see all options.

## Test

Test cases in tests folder

Running with 
```
python3 -m unittest discover -s tests
```

## In Docker

### Build

```bash
docker build -f Dockerfile -t financial:xlstognc
```

### Run

Sample with mounting source Excel, config, and account book separately
```bash
docker run \
  --rm -it \
  --mount "type=bind,src=/path/to/excel,dst=/data/excel,readonly" \
  --mount "type=bind,src=/path/to/config,dst=/data/config,readonly" \
  --mount "type=bind,src=/path/to/book,dst=/data/book" \
  financial:xlstognc \
    --filename /data/excel/transactions.xlsm \
    --sheet "Sheet1" \
    --mapping-file /data/config/xlsColumns.yml \
    --account-mapping-file /data/config/accountMapping.properties\
    --gnucash-file /data/book/yourfile.gnucash \
    --debug
```

## Feature

### De-duplication

Each sheet mapping specifies one source account. Existing transactions in that
account (and within the import date range) are indexed before import

When there is transaction with the same date and amount in the source account, the row will be skipped.

Force mode (```--force```) is supported to ignore the de-duplication above.
