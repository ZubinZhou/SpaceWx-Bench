# Calendar verification

## 1. Install one CPU environment and run

From the project root use CPython 3.11 in a clean environment. Choose the platform lock.

~~~sh
python -m pip install --require-hashes --only-binary=:all: -r reproduce/wheels/requirements-c2-linux64.lock
~~~

On Windows use [the Windows lock](wheels/requirements-c2-win64.lock) instead. See [calendar commands](CALENDAR.md) for single-task inputs and the scoring workflow. Provider observation files may need to be supplied separately.

## 2. Verify the records

Run python -IBS replay.py from the root to check the distributed bytes. The calendar input and orbital vectors are bundled. [Independent study checks](../REPRODUCE.md) operate on locked numerical inputs.
