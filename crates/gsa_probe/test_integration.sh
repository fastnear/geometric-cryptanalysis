#!/bin/bash
# GSA Probe Integration Tests
# Tests CLI functionality with various input scenarios

BINARY="./target/release/gsa_probe"
PASSED=0
FAILED=0

# Colors for output
GREEN='\033[0;32m'
RED='\033[0;31m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

echo "========================================"
echo "GSA Probe Integration Tests"
echo "========================================"
echo ""

# Helper functions
pass() {
    echo -e "${GREEN}✓ PASS${NC}: $1"
    ((PASSED++))
}

fail() {
    echo -e "${RED}✗ FAIL${NC}: $1"
    echo "  Error: $2"
    ((FAILED++))
}

info() {
    echo -e "${YELLOW}ℹ INFO${NC}: $1"
}

# Build if binary doesn't exist
if [ ! -f "$BINARY" ]; then
    info "Binary not found, building..."
    cargo build --release
fi

echo ""
echo "Test 1: Basic JSON parsing"
echo "----------------------------"
TEST_INPUT='{"signatures":[{"r":"0x89abcdef12345678fedcba9876543210abcdef0123456789fedcba9876543210","s":"0x1234567890abcdef1234567890abcdef1234567890abcdef1234567890abcdef","label":0}]}'

if OUTPUT=$(echo "$TEST_INPUT" | $BINARY 2>&1); then
    if echo "$OUTPUT" | jq -e '.complex_invariants' > /dev/null 2>&1; then
        pass "JSON parsing and complex invariants computation"
    else
        fail "JSON parsing" "Missing complex_invariants in output"
    fi
else
    fail "JSON parsing" "Binary failed to execute"
fi

echo ""
echo "Test 2: File input"
echo "----------------------------"
TEST_FILE="test_input.json"

if [ -f "$TEST_FILE" ]; then
    if OUTPUT=$($BINARY "$TEST_FILE" 2>&1); then
        if echo "$OUTPUT" | jq -e '.classification' > /dev/null 2>&1; then
            pass "File input processing"
        else
            fail "File input" "Missing classification in output"
        fi
    else
        fail "File input" "Binary failed with file input"
    fi
else
    info "Test file $TEST_FILE not found, skipping file input test"
fi

echo ""
echo "Test 3: Duplicate R detection (PS3 bug)"
echo "----------------------------"
# Create test case with duplicate R (nonce reuse)
DUP_R_INPUT=$(cat <<'EOF'
{
  "signatures": [
    {"r":"0x1234567890abcdef1234567890abcdef1234567890abcdef1234567890abcdef","s":"0xaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa","label":1},
    {"r":"0x1234567890abcdef1234567890abcdef1234567890abcdef1234567890abcdef","s":"0xbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb","label":1},
    {"r":"0x1234567890abcdef1234567890abcdef1234567890abcdef1234567890abcdef","s":"0xcccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccc","label":1}
  ]
}
EOF
)

if OUTPUT=$(echo "$DUP_R_INPUT" | $BINARY 2>&1); then
    DUP_COUNT=$(echo "$OUTPUT" | jq '.dup_r_clusters | length')
    if [ "$DUP_COUNT" -gt 0 ]; then
        pass "Duplicate R detection (found $DUP_COUNT cluster)"
    else
        fail "Duplicate R detection" "Expected duplicate R cluster, found none"
    fi
else
    fail "Duplicate R detection" "Binary failed"
fi

echo ""
echo "Test 4: Complex-plane invariants bounds"
echo "----------------------------"
# Complex invariants should be within reasonable bounds for random data
RANDOM_INPUT=$(cat <<'EOF'
{
  "signatures": [
    {"r":"0x89abcdef12345678fedcba9876543210abcdef0123456789fedcba9876543210","s":"0x1234567890abcdef1234567890abcdef1234567890abcdef1234567890abcdef"},
    {"r":"0xfedcba9876543210abcdef0123456789fedcba9876543210abcdef0123456789","s":"0xabcdef0123456789fedcba9876543210abcdef0123456789fedcba9876543210"},
    {"r":"0x0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef","s":"0x9876543210fedcba9876543210fedcba9876543210fedcba9876543210fedcba"}
  ]
}
EOF
)

if OUTPUT=$(echo "$RANDOM_INPUT" | $BINARY 2>&1); then
    ARC_R=$(echo "$OUTPUT" | jq -r '.complex_invariants.r_arc_len_mean')
    WIND_R=$(echo "$OUTPUT" | jq -r '.complex_invariants.r_wind_mean')
    CURV_R=$(echo "$OUTPUT" | jq -r '.complex_invariants.r_curv_var')

    # Check bounds (loose bounds for random data)
    if (( $(echo "$ARC_R > 10 && $ARC_R < 25" | bc -l) )); then
        pass "Arc length bounds ($ARC_R ∈ [10, 25])"
    else
        fail "Arc length bounds" "Arc=$ARC_R outside expected range [10, 25]"
    fi

    if (( $(echo "$WIND_R > -5 && $WIND_R < 5" | bc -l) )); then
        pass "Winding number bounds ($WIND_R ∈ [-5, 5])"
    else
        fail "Winding number bounds" "Winding=$WIND_R outside expected range [-5, 5]"
    fi

    if (( $(echo "$CURV_R >= 0 && $CURV_R < 20" | bc -l) )); then
        pass "Curvature variance bounds ($CURV_R ∈ [0, 20])"
    else
        fail "Curvature variance bounds" "Curvature=$CURV_R outside expected range [0, 20]"
    fi
else
    fail "Complex-plane invariants bounds" "Binary failed"
fi

echo ""
echo "Test 5: Output structure completeness"
echo "----------------------------"
REQUIRED_KEYS=("classification" "separability" "dup_r_clusters" "wht_mean_r" "wht_mean_s" "hypercube_r" "hypercube_s" "complex_invariants")

if OUTPUT=$(echo "$TEST_INPUT" | $BINARY 2>&1); then
    ALL_PRESENT=true
    for KEY in "${REQUIRED_KEYS[@]}"; do
        if ! echo "$OUTPUT" | jq -e ".$KEY" > /dev/null 2>&1; then
            fail "Output structure" "Missing key: $KEY"
            ALL_PRESENT=false
            break
        fi
    done

    if [ "$ALL_PRESENT" = true ]; then
        pass "All required output keys present"
    fi
else
    fail "Output structure" "Binary failed"
fi

echo ""
echo "Test 6: WHT spectrum length"
echo "----------------------------"
if OUTPUT=$(echo "$TEST_INPUT" | $BINARY 2>&1); then
    WHT_LEN=$(echo "$OUTPUT" | jq '.wht_mean_r | length')
    if [ "$WHT_LEN" -eq 255 ]; then
        pass "WHT spectrum length (255 DC-less coefficients)"
    else
        fail "WHT spectrum length" "Expected 255, got $WHT_LEN"
    fi
else
    fail "WHT spectrum length" "Binary failed"
fi

echo ""
echo "Test 7: Hypercube histogram structure"
echo "----------------------------"
if OUTPUT=$(echo "$TEST_INPUT" | $BINARY 2>&1); then
    CHUNK_COUNT=$(echo "$OUTPUT" | jq '.hypercube_r.hist | length')
    WEIGHT_COUNT=$(echo "$OUTPUT" | jq '.hypercube_r.hist[0] | length')

    if [ "$CHUNK_COUNT" -eq 32 ] && [ "$WEIGHT_COUNT" -eq 9 ]; then
        pass "Hypercube structure (32 chunks × 9 weights)"
    else
        fail "Hypercube structure" "Expected 32×9, got $CHUNK_COUNT×$WEIGHT_COUNT"
    fi
else
    fail "Hypercube structure" "Binary failed"
fi

echo ""
echo "Test 8: Invalid JSON handling"
echo "----------------------------"
INVALID_JSON='{"signatures": [invalid json'

if OUTPUT=$(echo "$INVALID_JSON" | $BINARY 2>&1); then
    fail "Invalid JSON handling" "Should have returned error for invalid JSON"
else
    pass "Invalid JSON handling (returned error as expected)"
fi

echo ""
echo "Test 9: Missing hex prefix handling"
echo "----------------------------"
NO_PREFIX_INPUT='{"signatures":[{"r":"89abcdef12345678fedcba9876543210abcdef0123456789fedcba9876543210","s":"1234567890abcdef1234567890abcdef1234567890abcdef1234567890abcdef"}]}'

if OUTPUT=$(echo "$NO_PREFIX_INPUT" | $BINARY 2>&1); then
    if echo "$OUTPUT" | jq -e '.complex_invariants' > /dev/null 2>&1; then
        pass "Hex without 0x prefix handling"
    else
        fail "Hex without 0x prefix" "Failed to parse hex without prefix"
    fi
else
    fail "Hex without 0x prefix" "Binary failed"
fi

echo ""
echo "Test 10: Labeled data (effect size)"
echo "----------------------------"
LABELED_INPUT=$(cat <<'EOF'
{
  "signatures": [
    {"r":"0x89abcdef12345678fedcba9876543210abcdef0123456789fedcba9876543210","s":"0x1111111111111111111111111111111111111111111111111111111111111111","label":0},
    {"r":"0xfedcba9876543210abcdef0123456789fedcba9876543210abcdef0123456789","s":"0x2222222222222222222222222222222222222222222222222222222222222222","label":0},
    {"r":"0x0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef","s":"0x3333333333333333333333333333333333333333333333333333333333333333","label":1},
    {"r":"0x3210fedcba9876543210fedcba9876543210fedcba9876543210fedcba987654","s":"0x4444444444444444444444444444444444444444444444444444444444444444","label":1},
    {"r":"0x456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef0123","s":"0x5555555555555555555555555555555555555555555555555555555555555555","label":0},
    {"r":"0x6789abcdef0123456789abcdef0123456789abcdef0123456789abcdef012345","s":"0x6666666666666666666666666666666666666666666666666666666666666666","label":1}
  ]
}
EOF
)

if OUTPUT=$(echo "$LABELED_INPUT" | $BINARY 2>&1); then
    if echo "$OUTPUT" | jq -e '.cliffs_delta.delta' > /dev/null 2>&1; then
        DELTA=$(echo "$OUTPUT" | jq -r '.cliffs_delta.delta')
        pass "Cliff's Delta computation with labeled data (δ=$DELTA)"
    else
        fail "Cliff's Delta" "Missing cliffs_delta in output"
    fi
else
    fail "Cliff's Delta" "Binary failed"
fi

echo ""
echo "========================================"
echo "Test Summary"
echo "========================================"
echo -e "${GREEN}Passed: $PASSED${NC}"
if [ $FAILED -gt 0 ]; then
    echo -e "${RED}Failed: $FAILED${NC}"
    exit 1
else
    echo -e "${GREEN}All tests passed!${NC}"
    exit 0
fi
