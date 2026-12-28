"""Prevent historical private-host evidence from being promoted to local proof."""

from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def test_adversarial_mt_host_receipt_boundary():
    receipt = (ROOT / "docs/design/features/mt-bundle-parity/validation.md").read_text(encoding="utf-8")
    convergence = (ROOT / "docs/validation/actual-host-mt-2026-10-03.md").read_text(encoding="utf-8")
    assert "Historical independent actual-Linux controls" in receipt
    assert "Those ZIPs are absent from this checkout" in receipt
    assert "do not substitute for those host controls" in receipt
    assert "VPS admission and deployment blocked" in receipt
    assert "disk headroom" in convergence.lower()
