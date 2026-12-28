"""Each option that is used often has a short form, and it means the same as the long one."""

import argparse

import pytest

from pipeline_runner.pipeline_cli import add_run_arguments


def options(*arguments):
    parser = argparse.ArgumentParser()
    add_run_arguments(parser)
    return parser.parse_args(arguments)


@pytest.mark.parametrize("short, long", [
    (("-n", "3"), ("--repeat", "3")), (("-t", "5"), ("--minutes", "5")), (("-i", "2"), ("--interval", "2")),
    (("-x",), ("--stop-on-failure",)), (("-w", "60"), ("--wait", "60")),
])  # fmt: skip
def test_short_and_long_are_the_same(short, long):
    assert options(*short) == options(*long) != options()


@pytest.mark.parametrize("wrong", ["nan", "inf", "-1", "soon"])
def test_a_waiting_time_that_never_ends_is_refused(wrong):
    with pytest.raises(SystemExit):
        options("--wait", wrong)


def test_defaults_and_dangerous_options():
    default = options()
    assert (default.repeat, default.minutes, default.interval, default.wait) == (None, None, None, 0)  # None: sec_run_interval of the pipeline
    assert not (default.stop_on_failure or default.approved or default.publish or default.json)
    for short in ("-a", "-p"):  # approval and publishing are never typed by mistake
        with pytest.raises(SystemExit):
            options(short)
