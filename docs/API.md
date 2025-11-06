# API Reference - Geometric Signature Analysis v1.0.0

**Frozen API** - Semantic versioning applies. Breaking changes will increment major version.

## Installation

```bash
# Install from source
git clone https://github.com/yourusername/geometric-cryptanalysis.git
cd geometric-cryptanalysis
pip install -e .

# Install dependencies
pip install -r requirements.txt
```

## Quick Start

```python
from src.diagnostics import SECP256K1Analyzer

# Create analyzer
analyzer = SECP256K1Analyzer()

# Load signatures from CSV
analyzer.load_signatures_from_file('signatures.csv')

# Run analysis
report = analyzer.run_full_analysis()

# Check verdict
print(report['summary']['verdict'])  # PASS, FAIL, or WARN
```

---

## Module: `src.diagnostics`

Core diagnostic framework for ECDSA vulnerability detection.

### Frozen API v1.0.0

```python
from src.diagnostics import (
    SECP256K1Analyzer,
    FalsificationFramework,
    FalsificationTest,
    VerdictType,
    TestResult,
    SignalExplorer,
    IterationEngine,
    __version__
)
```

---

## Class: `SECP256K1Analyzer`

Production ECDSA vulnerability detector for secp256k1 signatures.

### Constructor

```python
SECP256K1Analyzer(output_dir: str = "secp256k1_analysis", config: Optional[Dict] = None)
```

**Parameters**:
- `output_dir` (str): Directory for saving analysis results. Default: `"secp256k1_analysis"`
- `config` (Dict, optional): Configuration dictionary. If None, loads from `analyzer_config.yaml`

**Example**:
```python
analyzer = SECP256K1Analyzer(
    output_dir="my_analysis",
    config={'thresholds': {'uniformity_alpha': 0.01}}
)
```

### Methods

#### `load_signatures_from_file(filepath: str, format: str = 'csv') -> None`

Load signatures from CSV or JSON file.

**Parameters**:
- `filepath` (str): Path to signature file
- `format` (str): File format ('csv' or 'json'). Default: 'csv'

**CSV Format**:
```csv
r,s,tx_hash
0x1234...,0x5678...,txhash1
0xabcd...,0xef01...,txhash2
```

**Example**:
```python
analyzer.load_signatures_from_file('bitcoin_sigs.csv')
```

#### `add_signature(r: int, s: int, tx_hash: str = '') -> None`

Add a single signature for analysis.

**Parameters**:
- `r` (int): R component of ECDSA signature
- `s` (int): S component of ECDSA signature
- `tx_hash` (str, optional): Transaction hash or identifier

**Example**:
```python
analyzer.add_signature(
    r=0x1234567890abcdef...,
    s=0x9876543210fedcba...,
    tx_hash="tx_001"
)
```

#### `run_full_analysis() -> Dict[str, Any]`

Run complete vulnerability analysis suite.

**Returns**: Dictionary with:
```python
{
    'summary': {
        'verdict': 'PASS' | 'FAIL' | 'WARN',
        'vulnerabilities_found': [...],
        'total_signatures': int,
        'timestamp': str
    },
    'test_1_uniformity': {...},
    'test_2_nonce_reuse': {...},
    'test_3_clustering': {...},
    'test_4_lattice_vulnerability': {...},
    'test_5_known_patterns': {...}
}
```

**Example**:
```python
report = analyzer.run_full_analysis()

if report['summary']['verdict'] == 'FAIL':
    print("Vulnerabilities found:")
    for vuln in report['summary']['vulnerabilities_found']:
        print(f"- {vuln}")
```

#### `test_1_distribution_uniformity() -> Dict`

Test if r and s values are uniformly distributed.

**Returns**: Test results with KS test, chi-squared test, visualizations

**Detects**: Biased RNG, predictable patterns

#### `test_2_nonce_reuse_detection() -> Dict`

Detect duplicate r values (catastrophic vulnerability).

**Returns**: List of duplicate r values, affected signatures

**Detects**: PS3 bug, blockchain.info bug, nonce reuse

#### `test_3_geometric_clustering() -> Dict`

Detect clustering in (r,s) space using DBSCAN and PCA.

**Returns**: Cluster analysis, PCA components, exploitability metrics

**Detects**: Predictable nonce generation, weak RNG

#### `test_4_lattice_attack_vulnerability() -> Dict`

Assess vulnerability to lattice reduction attacks.

**Returns**: Low-bit entropy analysis, correlation metrics

**Detects**: Bit bias, sequential correlation

#### `test_5_known_weak_patterns() -> Dict`

Match against known vulnerability patterns.

**Returns**: Pattern match results

**Detects**: Android CVE-2013-4254, high-bit truncation, small nonce space

---

## Class: `FalsificationFramework`

Statistical testing framework with rigorous controls.

### Constructor

```python
FalsificationFramework(config: Dict[str, Any])
```

**Parameters**:
- `config` (Dict): Configuration with:
  - `max_fpr` (float): Maximum false positive rate (default: 0.05)
  - `min_tpr` (float): Minimum true positive rate (default: 0.90)
  - `min_power` (float): Minimum statistical power (default: 0.80)
  - `sample_size` (int): Sample size for tests
  - `iterations` (int): Number of test iterations

**Example**:
```python
framework = FalsificationFramework({
    'max_fpr': 0.05,
    'min_tpr': 0.90,
    'min_power': 0.80,
    'sample_size': 1000,
    'iterations': 50
})
```

### Methods

#### `register_test(test: FalsificationTest) -> None`

Register a falsification test.

**Parameters**:
- `test` (FalsificationTest): Test instance

**Example**:
```python
from tests.test_random_baseline import PureRandomBaselineTest

test = PureRandomBaselineTest(config)
framework.register_test(test)
```

#### `run_all_tests(technique: Callable) -> List[TestResult]`

Run all registered tests on a technique.

**Parameters**:
- `technique` (Callable): Analysis function to test

**Returns**: List of `TestResult` objects

**Example**:
```python
def my_technique(signatures):
    # Your analysis logic
    return detection_score

results = framework.run_all_tests(my_technique)
```

#### `evaluate_technique(results: List[TestResult], technique_name: str) -> Verdict`

Evaluate technique based on test results.

**Parameters**:
- `results` (List[TestResult]): Results from `run_all_tests()`
- `technique_name` (str): Name for reporting

**Returns**: `Verdict` object with:
```python
{
    'verdict_type': VerdictType,  # SUPPORTED, FALSIFIED, UNDERPOWERED, WEAK_EFFECT
    'false_positive_rate': float,
    'true_positive_rate': float,
    'statistical_power': float,
    'reasons': List[str]
}
```

---

## Class: `FalsificationTest` (Abstract Base)

Base class for falsification tests.

### Methods to Implement

```python
class MyTest(FalsificationTest):
    def test_name(self) -> str:
        return "my_test"

    def test_category(self) -> str:
        return "negative_control" | "positive_control"

    def expected_outcome(self) -> bool:
        return True  # Should detect structure
        # or False   # Should NOT detect structure

    def falsifies_claim(self) -> str:
        return "Description of what this test falsifies"

    def generate_test_data(self, sample_size: int) -> Tuple[List, Dict]:
        # Generate test signatures
        signatures = [...]
        metadata = {...}
        return signatures, metadata
```

**Example Test**:
```python
from src.diagnostics import FalsificationTest
import secrets

class MyRandomTest(FalsificationTest):
    def test_name(self) -> str:
        return "my_random_baseline"

    def test_category(self) -> str:
        return "negative_control"

    def expected_outcome(self) -> bool:
        return False  # Should NOT detect structure

    def falsifies_claim(self) -> str:
        return "Technique detects real patterns (not noise)"

    def generate_test_data(self, sample_size):
        n = 0xFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFEBAAEDCE6AF48A03BBFD25E8CD0364141
        signatures = [
            (secrets.randbelow(n-1)+1, secrets.randbelow(n-1)+1)
            for _ in range(sample_size)
        ]
        return signatures, {'source': 'random'}
```

---

## Enum: `VerdictType`

Test verdict types.

```python
from src.diagnostics import VerdictType

VerdictType.SUPPORTED        # Technique passes all tests
VerdictType.FALSIFIED        # Technique fails falsification tests
VerdictType.UNDERPOWERED     # Tests lack statistical power
VerdictType.WEAK_EFFECT      # Effect size too small
```

---

## Class: `SignalExplorer`

Explore signal gradients across parameter space.

### Constructor

```python
SignalExplorer(output_dir: str = "signal_exploration")
```

**Parameters**:
- `output_dir` (str): Directory for saving results

### Methods

#### `explore_clustering_radius(technique: Callable, radius_factors: List[float], sample_size: int, iterations: int) -> SignalGradient`

Explore clustering radius parameter space.

**Parameters**:
- `technique` (Callable): Analysis function
- `radius_factors` (List[float]): Radius values to test
- `sample_size` (int): Sample size per test
- `iterations` (int): Iterations per radius

**Returns**: `SignalGradient` object with:
```python
{
    'parameter_name': str,
    'parameter_values': List[float],
    'detection_rates': List[float],
    'optimal_parameter': float,
    'detection_threshold': float
}
```

**Example**:
```python
explorer = SignalExplorer()

gradient = explorer.explore_clustering_radius(
    technique=my_analyzer,
    radius_factors=[0.001, 0.005, 0.01, 0.02, 0.05],
    sample_size=100,
    iterations=20
)

print(f"Optimal radius: {gradient.optimal_parameter}")
print(f"Detection threshold: {gradient.detection_threshold}")
```

#### `visualize_gradient(gradient: SignalGradient) -> None`

Generate 4-panel visualization of signal gradient.

**Parameters**:
- `gradient` (SignalGradient): Gradient from exploration

**Generates**: `signal_gradient_{parameter_name}.png`

---

## Class: `IterationEngine`

Autonomous technique refinement engine.

### Constructor

```python
IterationEngine(output_dir: str = "iteration_results")
```

**Parameters**:
- `output_dir` (str): Directory for saving results

### Methods

#### `create_variant(parameters: Dict, analyzer: Callable, parent_id: Optional[int] = None) -> TechniqueVariant`

Create a new technique variant.

**Parameters**:
- `parameters` (Dict): Technique parameters
- `analyzer` (Callable): Analysis function
- `parent_id` (int, optional): Parent variant ID

**Returns**: `TechniqueVariant` object

#### `run(initial_variant: TechniqueVariant, max_iterations: int = 10, convergence_threshold: float = 0.01) -> TechniqueVariant`

Run autonomous refinement loop.

**Parameters**:
- `initial_variant` (TechniqueVariant): Starting variant
- `max_iterations` (int): Maximum iterations
- `convergence_threshold` (float): Convergence threshold

**Returns**: Best variant found

**Example**:
```python
from src.diagnostics import IterationEngine

engine = IterationEngine()

# Create initial variant
initial = engine.create_variant(
    parameters={'threshold': 0.1, 'eps': 0.3},
    analyzer=my_analyzer
)

# Run autonomous refinement
best = engine.run(
    initial_variant=initial,
    max_iterations=10,
    convergence_threshold=0.01
)

print(f"Best FPR: {best.false_positive_rate:.1%}")
print(f"Best TPR: {best.true_positive_rate:.1%}")
```

---

## Module: `src.tools`

Command-line tools for signature analysis.

### Script: `analyze.py`

Run falsification analysis on signature datasets.

**Usage**:
```bash
python src/tools/analyze.py --input sigs.csv --output results/
```

### Script: `vulnerability_demo.py`

Compare vulnerable vs. secure signatures.

**Usage**:
```bash
python src/tools/vulnerability_demo.py
```

### Script: `data_converter.py`

Convert between data formats.

**Usage**:
```bash
python src/tools/data_converter.py --input data.csv --output data.json --format json
```

---

## Module: `src.lib`

Supporting libraries.

### Module: `visualization.py`

Comprehensive visualization generation.

**Functions**:
- `generate_distribution_plots(signatures)` - Distribution visualizations
- `generate_clustering_plots(signatures, clusters)` - DBSCAN clustering
- `generate_pca_plots(signatures)` - PCA visualizations
- `generate_comprehensive_report(analyzer)` - Full report

---

## Configuration Files

### `analyzer_config.yaml`

SECP256K1Analyzer configuration.

```yaml
output:
  directory: "secp256k1_analysis"
  dpi: 150
  save_json: true

analysis:
  uniformity_bins: 20
  clustering_eps: 0.05
  clustering_min_samples: 10

thresholds:
  uniformity_alpha: 0.05
  entropy_ratio_min: 0.95
  range_ratio_max: 0.01
```

### `falsification_config.yaml`

FalsificationFramework configuration.

```yaml
framework:
  max_fpr: 0.05
  min_tpr: 0.90
  min_power: 0.80
  confidence: 0.95

output:
  directory: "falsification_results"
  save_plots: true
  save_json: true
```

---

## Error Handling

All API functions raise appropriate exceptions:

```python
from src.diagnostics import SECP256K1Analyzer

try:
    analyzer = SECP256K1Analyzer()
    analyzer.load_signatures_from_file('nonexistent.csv')
except FileNotFoundError as e:
    print(f"File not found: {e}")

try:
    analyzer.add_signature(r=-1, s=0)  # Invalid r value
except ValueError as e:
    print(f"Invalid signature: {e}")
```

**Common Exceptions**:
- `FileNotFoundError` - File not found
- `ValueError` - Invalid parameter or signature value
- `RuntimeError` - Analysis failed
- `KeyError` - Missing configuration key

---

## Type Hints

Full type hint support for Python 3.8+:

```python
from typing import List, Dict, Tuple, Optional, Callable, Any
from src.diagnostics import SECP256K1Analyzer

def analyze_signatures(
    signatures: List[Tuple[int, int]],
    config: Optional[Dict[str, Any]] = None
) -> Dict[str, Any]:
    analyzer = SECP256K1Analyzer(config=config)
    for r, s in signatures:
        analyzer.add_signature(r, s)
    return analyzer.run_full_analysis()
```

---

## Versioning

**Semantic Versioning** (MAJOR.MINOR.PATCH):

```python
from src.diagnostics import __version__
print(__version__)  # "1.0.0"
```

**Version History**:
- `1.0.0` (2025-11-01) - Initial frozen API release

**Compatibility**:
- **MAJOR** version increments for breaking API changes
- **MINOR** version increments for backwards-compatible features
- **PATCH** version increments for backwards-compatible bug fixes

---

## Examples

### Example 1: Basic Analysis

```python
from src.diagnostics import SECP256K1Analyzer

# Create analyzer
analyzer = SECP256K1Analyzer()

# Add signatures
for i in range(100):
    r = secrets.randbelow(0xFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFEBAAEDCE6AF48A03BBFD25E8CD0364141)
    s = secrets.randbelow(0xFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFEBAAEDCE6AF48A03BBFD25E8CD0364141)
    analyzer.add_signature(r, s)

# Run analysis
report = analyzer.run_full_analysis()

# Check results
if report['summary']['verdict'] == 'PASS':
    print("✓ No vulnerabilities detected")
else:
    print("✗ Vulnerabilities found!")
```

### Example 2: Falsification Testing

```python
from src.diagnostics import FalsificationFramework
from tests.test_random_baseline import PureRandomBaselineTest

# Create framework
framework = FalsificationFramework({
    'max_fpr': 0.05,
    'min_tpr': 0.90,
    'sample_size': 1000
})

# Register tests
framework.register_test(PureRandomBaselineTest(config))

# Test your technique
def my_detector(signatures):
    # Your detection logic
    return score

results = framework.run_all_tests(my_detector)
verdict = framework.evaluate_technique(results, "MyDetector")

print(f"Verdict: {verdict.verdict_type.value}")
print(f"FPR: {verdict.false_positive_rate:.1%}")
print(f"TPR: {verdict.true_positive_rate:.1%}")
```

### Example 3: Signal Exploration

```python
from src.diagnostics import SignalExplorer

explorer = SignalExplorer()

gradient = explorer.explore_clustering_radius(
    technique=my_analyzer,
    radius_factors=[0.001, 0.005, 0.01, 0.02, 0.05],
    sample_size=100,
    iterations=20
)

# Visualize
explorer.visualize_gradient(gradient)

print(f"Optimal radius: {gradient.optimal_parameter}")
```

---

## Best Practices

### 1. Always Use Configuration Files

```python
# Good
analyzer = SECP256K1Analyzer()  # Uses analyzer_config.yaml

# Also good
analyzer = SECP256K1Analyzer(config=my_custom_config)

# Avoid
analyzer = SECP256K1Analyzer(config={})  # No defaults
```

### 2. Check Verdicts

```python
# Always check verdict before relying on results
report = analyzer.run_full_analysis()

if report['summary']['verdict'] != 'PASS':
    # Handle vulnerability
    for vuln in report['summary']['vulnerabilities_found']:
        handle_vulnerability(vuln)
```

### 3. Use Type Hints

```python
from typing import List, Tuple

def process_signatures(
    sigs: List[Tuple[int, int]]
) -> Dict[str, Any]:
    # Type-checked code
    pass
```

### 4. Handle Exceptions

```python
try:
    analyzer.load_signatures_from_file('sigs.csv')
except FileNotFoundError:
    logger.error("Signature file not found")
except ValueError as e:
    logger.error(f"Invalid signature data: {e}")
```

---

## Further Reading

- **Main Framework**: [FRAMEWORK.md](FRAMEWORK.md)
- **Falsification Testing**: [FALSIFICATION_FRAMEWORK.md](FALSIFICATION_FRAMEWORK.md)
- **Signal Exploration**: [SIGNAL_EXPLORATION.md](SIGNAL_EXPLORATION.md)
- **Security**: [../SECURITY.md](../SECURITY.md)

---

**API Version**: 1.0.0
**Last Updated**: November 1, 2025
