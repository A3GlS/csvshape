# Security reporting

[Report a vulnerability privately on GitHub](https://github.com/yossieh/csvshape/security/advisories/new). Include the version, operating system, Python version, a minimal synthetic input, the command and the impact. Do not attach real exports, credentials or customer records.

Use the latest release when checking whether the problem still occurs. Avoid posting sensitive details in public issues or pull requests.

## Handling untrusted CSV files

Run locally under an unprivileged account. Key checks can write key values to a temporary SQLite database. Use trusted temporary storage and limit disk usage for large inputs. A passing report checks structure only. Spreadsheet formulas can still execute when opened in a spreadsheet application.
