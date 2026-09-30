---
description: Apply the test refactor plan, keeping a backup to check for lost validations
agent: build
---

Apply the refactor plan. First copy $1 to a backup next to it, with `Backup` appended to the class
name (e.g. `FooTest.java` -> `FooTestBackup.java`).

Once finished, check whether any validation present in the backup is missing from the updated $1.
