from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from tests.test_suite import TEST_CASES, run_full_pipeline


def _escape_md(text: str) -> str:
    return text.replace("|", "\\|").replace("\n", "; ")


def generate_report() -> int:
    rows: list[str] = []
    passed_count = 0

    for spec in TEST_CASES:
        snippet = _escape_md(spec.source)
        if len(snippet) > 65:
            snippet = snippet[:62] + "..."

        actual_str = ""
        ok = False
        try:
            out = run_full_pipeline(spec.source)
            if spec.expected_error is not None:
                actual_str = "Sikeres futás (nem dobott hibát)"
                ok = False
            else:
                if spec.validator is not None:
                    spec.validator(out)
                st = out.sim_result.state
                actual_str = (
                    f"Sikeres futás (út: {st.total_distance:.1f}m, "
                    f"akku: {st.battery:.1f}%, WPL: {len(out.wpl_text.splitlines())} sor)"
                )
                ok = True
        except Exception as exc:
            if spec.expected_error is not None and isinstance(exc, spec.expected_error):
                actual_str = f"{type(exc).__name__}: {_escape_md(str(getattr(exc, 'message', exc)))}"
                ok = True
            else:
                actual_str = f"Váratlan {type(exc).__name__}: {_escape_md(str(exc))}"
                ok = False

        if ok:
            passed_count += 1
        status = "PASS" if ok else "FAIL"
        rows.append(
            f"| {spec.case_id} | {spec.category} | `{snippet}` | {spec.expected} | {actual_str} | **{status}** |"
        )

    md_lines = [
        "# SkyLang Automatizált Tesztjegyzőkönyv",
        "",
        f"Összesített eredmény: **{passed_count} / {len(TEST_CASES)} teszteset sikeres (PASS)**.",
        "",
        "| ID | Kategória | Bemenet | Elvárt eredmény | Tényleges eredmény | Státusz |",
        "|---|---|---|---|---|---|",
        *rows,
        "",
    ]

    out_path = ROOT / "TESZTEK.md"
    out_path.write_text("\n".join(md_lines), encoding="utf-8")
    print(f"TESZTEK.md legenerálva: {passed_count}/{len(TEST_CASES)} PASS -> {out_path}")
    return 0 if passed_count == len(TEST_CASES) else 1


if __name__ == "__main__":
    sys.exit(generate_report())
