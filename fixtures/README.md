# Fixtures

Small repositories with known problems. `expected.json` lists every finding the
engine must report, and the test fails on missing **and** on extra findings.
They are read, never executed. Secret detection is tested with values generated
at test time, so no credential-shaped string lives in this repository.
