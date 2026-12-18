"""Rust source scanner: which functions are tests, their inline modules, `#[ignore]` and the span a marker joins."""

from __future__ import annotations

from conftest import MARK

from maszynownia.trace.rust_scan import scan_tests

SOURCE = """//! crate docs
use std::fmt;

#[test] fn one_line() {}

#[test] // slow
#[ignore]
fn trailing_comment() {}

#[allow(dead_code)] #[test] #[should_panic]
pub(crate) async fn several_on_a_line() { panic!("{"); }

#[tokio::test(
    flavor = "multi_thread",
    worker_threads = 2,
)]
async fn multi_line_attribute() -> Result<[u8; 3], String> {
    let brace = '{';
    let raw = r#"}"}"#;
    /* nested /* } */ comment */
    Ok([0; 3])
}

#[cfg(test)]
mod tests {
    use super::*;

    fn helper() {}

    #[test]
    #[cfg_attr(windows, ignore = "flaky")]
    fn conditional_ignore() {}

    mod inner {
        #[sqlx::test(migrations = "./migrations")]
        fn database() {}

        #[test_case(1)]
        fn not_a_std_test(x: u8) {}
    }
}

// a comment directly above the attributes
// SPEC_LINE
#[test]
fn commented() {}
"""


def scanned() -> dict[str, tuple[tuple[str, ...], bool]]:
    return {test.name: (test.modules, test.ignored) for test in scan_tests(SOURCE)}


def test_scanner_finds_tests_in_every_attribute_layout() -> None:
    """Defect: a test written with trailing comments, several or multi-line attributes is not seen as a test."""
    assert scanned() == {
        "one_line": ((), False),
        "trailing_comment": ((), True),
        "several_on_a_line": ((), False),
        "multi_line_attribute": ((), False),
        "conditional_ignore": (("tests",), True),
        "database": (("tests", "inner"), False),
        "commented": ((), False),
    }


def test_span_covers_comments_above_and_ends_at_body() -> None:
    """Defect: a marker in the comment above a test, or after its body, joins the wrong test."""
    text = SOURCE.replace("SPEC_LINE", f"{MARK} X-1.1")
    commented = next(test for test in scan_tests(text) if test.name == "commented")
    offset = text.index(f"{MARK} X-1.1")
    assert commented.start <= offset <= commented.end
    helper = text.index("fn helper")
    assert not any(test.start <= helper <= test.end for test in scan_tests(text))
