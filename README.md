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

Each sheet mapping specifies one source account. Existing transactions in that
account are indexed before import, using the import date range to detect matching dates and amounts.

The program can also be run directly from the repository root:

```bash
python3 xlstognc/Main.py --help
```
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