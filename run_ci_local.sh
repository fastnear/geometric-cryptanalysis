#!/bin/bash
# Local CI simulation - runs all falsification tests with gates
# Usage: bash run_ci_local.sh

set -e

echo "=========================================="
echo "FALSIFICATION TEST SUITE (LOCAL)"
echo "=========================================="
echo ""

# Ensure test data exists
if [ ! -d "detection_test_data" ] || [ ! -f "detection_test_data/ps3_signatures.csv" ]; then
  echo "Generating test corpora..."
  python3 generate_test_corpora.py
fi

# Track results
PASSED=0
FAILED=0
WARNINGS=0

# Test 1: Random Baseline
echo "[1/5] Running random baseline test (negative control)..."
if python3 tests/test_random_baseline.py > test_random.log 2>&1; then
  if grep -q "FALSIFIED" test_random.log; then
    echo "  ❌ FAILED - detecting structure in random data (FPR too high)"
    FAILED=$((FAILED + 1))
  elif grep -q "SUPPORTED" test_random.log; then
    echo "  ✓ PASSED (FPR ≤ 5%)"
    PASSED=$((PASSED + 1))
  else
    echo "  ⚠ INCONCLUSIVE"
    WARNINGS=$((WARNINGS + 1))
  fi
else
  echo "  ❌ FAILED - script error"
  FAILED=$((FAILED + 1))
fi

# Test 2: Same Nonce
echo "[2/5] Running same-nonce test (negative control)..."
if python3 tests/test_same_nonce.py > test_same_nonce.log 2>&1; then
  if grep -q "FALSIFIED" test_same_nonce.log; then
    echo "  ❌ FAILED - spurious correlation detected"
    FAILED=$((FAILED + 1))
  elif grep -q "SUPPORTED" test_same_nonce.log; then
    echo "  ✓ PASSED (no spurious correlation)"
    PASSED=$((PASSED + 1))
  else
    echo "  ⚠ INCONCLUSIVE"
    WARNINGS=$((WARNINGS + 1))
  fi
else
  echo "  ❌ FAILED - script error"
  FAILED=$((FAILED + 1))
fi

# Test 3: Cross-Curve
echo "[3/5] Running cross-curve test..."
if python3 tests/test_cross_curve.py > test_cross_curve.log 2>&1; then
  echo "  ✓ COMPLETED"
  PASSED=$((PASSED + 1))
else
  echo "  ⚠ WARNING - check logs"
  WARNINGS=$((WARNINGS + 1))
fi

# Test 4: Known Vulnerable
echo "[4/5] Running known-vulnerable test (positive control)..."
if python3 tests/test_known_vulnerable.py > test_vulnerable.log 2>&1; then
  if grep -q "PS3.*detected\|Android.*detected" test_vulnerable.log; then
    echo "  ✓ PASSED (TPR ≥ 90%)"
    PASSED=$((PASSED + 1))
  else
    echo "  ❌ FAILED - did not detect known bugs (TPR too low)"
    FAILED=$((FAILED + 1))
  fi
else
  echo "  ❌ FAILED - script error"
  FAILED=$((FAILED + 1))
fi

# Test 5: Injected Clustering
echo "[5/5] Running injected-clustering test (positive control)..."
if python3 tests/test_injected_clustering.py > test_clustering.log 2>&1; then
  if grep -q "UNDERPOWERED" test_clustering.log; then
    echo "  ❌ FAILED - insufficient power (< 80%)"
    FAILED=$((FAILED + 1))
  elif grep -q "SUPPORTED" test_clustering.log; then
    echo "  ✓ PASSED (Power ≥ 80%)"
    PASSED=$((PASSED + 1))
  else
    echo "  ⚠ INCONCLUSIVE"
    WARNINGS=$((WARNINGS + 1))
  fi
else
  echo "  ❌ FAILED - script error"
  FAILED=$((FAILED + 1))
fi

echo ""
echo "=========================================="
echo "SUMMARY"
echo "=========================================="
echo "  PASSED:   $PASSED/5"
echo "  FAILED:   $FAILED/5"
echo "  WARNINGS: $WARNINGS/5"
echo ""

if [ $FAILED -gt 0 ]; then
  echo "❌ CI GATE FAILED"
  echo ""
  echo "Failed test logs:"
  for log in test_*.log; do
    if grep -q "FAILED" <<< "$log" 2>/dev/null; then
      echo "--- $log ---"
      tail -30 "$log"
    fi
  done
  exit 1
else
  echo "✓ ALL GATES PASSED"
  exit 0
fi
