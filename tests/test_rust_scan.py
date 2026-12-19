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


TRICKY = """#[should_panic(expected = r#"bad "]"#)]
#[test]
#[ignore]
fn raw_with_bracket() {}

#[should_panic(expected = r#"\\"#)]
#[test]
#[ignore]
fn raw_with_backslash() {}

#[tokio::test(
    // a comment with ] and "
    flavor = "multi_thread",
)]
#[ignore]
async fn comment_in_attribute() {}

#[test]
fn c_strings() {
    let a = cr#"a " { " b"#;
    let b = c"{";
    let c = b"{";
    let d = b'{';
    let e = br#"}"#;
}

#[sqlx::test]
async fn fn_pointer_parameter(pool: u8, cb: fn()) {}

#[test]
fn fn_pointer_result() -> Result<(), fn()> {
    Ok(())
}

#[test]
fn macro_with_mod() {
    if stringify!(mod x) == "mod x" {}
}

#[test]
pub(in crate::foo) fn restricted() {}

#[test::other]
fn not_a_test_path() {}

macro_rules! template {
    () => {
        #[test]
        fn from_macro() {}
    };
}

#[test]
fn last() {}
"""


def test_scanner_survives_tricky_lexemes() -> None:
    """Defect: raw/C strings, comments in attributes or `fn`/`mod` inside types and macros derail the scanner."""
    found = {test.name: (test.modules, test.ignored) for test in scan_tests(TRICKY)}
    assert found == {
        "raw_with_bracket": ((), True),
        "raw_with_backslash": ((), True),
        "comment_in_attribute": ((), True),
        "c_strings": ((), False),
        "fn_pointer_parameter": ((), False),
        "fn_pointer_result": ((), False),
        "macro_with_mod": ((), False),
        "restricted": ((), False),
        "last": ((), False),
    }


def test_span_does_not_reach_back_past_code_on_the_attribute_line() -> None:
    """Defect: a comment above `fn helper() {} #[test] fn y()` joins test y although it describes helper."""
    text = f"// {MARK} X-1.1\nfn helper() {{}} #[test] fn y() {{}}\n"
    (test,) = scan_tests(text)
    assert test.start > text.index(MARK)


FN_TYPES = """struct Hooks {
    on_event: fn(),
}

#[test]
fn after_struct() {}

enum E {
    V { cb: fn() },
}

#[cfg(test)]
mod sub {
    #[test]
    fn ok() {}
}

fn pick() -> fn() {
    noop as fn()
}

#[test]
fn after_cast() {}
"""


def test_fn_pointer_types_do_not_swallow_the_next_test() -> None:
    """Defect: a `fn()` type in a struct, enum or cast hides the next test or `mod` (review round 3, P2)."""
    found = {test.name: test.modules for test in scan_tests(FN_TYPES)}
    assert found == {"after_struct": (), "ok": ("sub",), "after_cast": ()}


MACROS = """macro_rules! parens (
    () => { #[test] fn in_parens_a() {} };
    (x) => { #[test] fn in_parens_b() {} };
);

macro_rules! brackets [
    () => { #[test] fn in_brackets() {} };
];

#[test]
fn real() {}
"""


def test_tests_in_parenthesized_macro_bodies_are_no_definitions() -> None:
    """Defect: the second arm of `macro_rules! m ( ... );` counts its template test as a real one (round 3, P3)."""
    assert [test.name for test in scan_tests(MACROS)] == ["real"]
