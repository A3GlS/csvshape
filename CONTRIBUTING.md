# Contributing to csvshape

Start with [open starter issues](https://github.com/yossieh/csvshape/issues?q=is%3Aopen+label%3A%22good+first+issue%22) or bring a CSV edge case. Use made-up data in every example. For a suspected vulnerability, follow [SECURITY.md](SECURITY.md).

## Reproduce a problem

Fork the repository, clone your fork and run these commands from the project root with Python 3.10 or newer. No install is needed. On Windows you can substitute `py -3` for `python3`.

```sh
python3 csvshape.py examples/clean.csv --key store --key id --require item
python3 -m unittest discover -s tests -v
```

The first command should report two valid records. For a failing example, replace clean.csv with orders.csv. The item in the first record spans two lines, so the duplicate points back to line 2 and appears on line 5.

## Propose a change

1. Create a branch on your fork. For a bug, add a regression case in [tests/test_cli.py](tests/test_cli.py) and confirm it reproduces the problem.
2. Keep the patch focused. Check diagnostics for leaked values, including malformed input. Document changes to exit codes or JSON fields with a migration example.
3. Run the tests again and open a pull request against main. Include the command you ran, the expected behavior and any tradeoffs. CI runs on Linux, macOS and Windows.
