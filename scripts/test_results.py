"""Structured method outcomes keep class setup failures/skips out of method totals."""

import json
import unittest


class Results(unittest.TextTestResult):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.methods = {}
        self.fixtures = []

    def startTest(self, test):
        super().startTest(test)
        self.methods[test.id()] = "running"

    def mark(self, test, status):
        if test.id() in self.methods:
            self.methods[test.id()] = status
        else:
            self.fixtures.append({"id": test.id(), "status": status})

    def addSuccess(self, test):
        self.mark(test, "passed")
        super().addSuccess(test)

    def addFailure(self, test, error):
        self.mark(test, "failed")
        super().addFailure(test, error)

    def addError(self, test, error):
        self.mark(test, "errored")
        super().addError(test, error)

    def addSkip(self, test, reason):
        self.mark(test, "skipped")
        super().addSkip(test, reason)

    def addSubTest(self, test, subtest, error):
        if error is not None:
            self.mark(
                test,
                "failed" if issubclass(error[0], test.failureException) else "errored",
            )
        super().addSubTest(test, subtest, error)

    def summary(self):
        return {
            "framework": "unittest",
            "executed": self.testsRun,
            **{
                key: sum(value == key for value in self.methods.values())
                for key in ("passed", "failed", "errored", "skipped")
            },
            "fixtures": self.fixtures,
        }


def main():
    suite = unittest.defaultTestLoader.discover("tests", top_level_dir=".")
    result = unittest.TextTestRunner(verbosity=2, resultclass=Results).run(suite)
    print("VOICECART_TEST_RESULTS=" + json.dumps(result.summary()))
    raise SystemExit(not result.wasSuccessful())


if __name__ == "__main__":
    main()
