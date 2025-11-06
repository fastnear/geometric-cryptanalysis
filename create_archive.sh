#!/bin/bash
#
# CREATE ARCHIVE - Geometric Cryptanalysis Research
# ==================================================
#
# Creates a clean archive of the entire codebase, excluding temporary files,
# caches, and other items that should typically be in .gitignore.
#
# Usage:
#   ./create_archive.sh [output_filename]
#
# If no filename is provided, generates: geometric-cryptanalysis-YYYYMMDD-HHMMSS.tar.gz

set -e  # Exit on error

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

# Get script directory (where the code lives)
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

echo -e "${BLUE}========================================${NC}"
echo -e "${BLUE}CREATING RESEARCH ARCHIVE${NC}"
echo -e "${BLUE}========================================${NC}"
echo ""

# Generate archive filename if not provided
if [ -z "$1" ]; then
    TIMESTAMP=$(date +"%Y%m%d-%H%M%S")
    ARCHIVE_NAME="geometric-cryptanalysis-${TIMESTAMP}.tar.gz"
else
    ARCHIVE_NAME="$1"
fi

# Ensure .tar.gz extension
if [[ ! "$ARCHIVE_NAME" =~ \.tar\.gz$ ]]; then
    ARCHIVE_NAME="${ARCHIVE_NAME}.tar.gz"
fi

echo -e "${YELLOW}Archive name:${NC} ${ARCHIVE_NAME}"
echo ""

# Create archives directory if it doesn't exist
mkdir -p archives

# Files and directories to EXCLUDE (typical .gitignore patterns)
EXCLUDE_PATTERNS=(
    # Python
    "__pycache__"
    "archives"
    "*.pyc"
    "*.pyo"
    "*.pyd"
    ".Python"
    "*.so"
    "*.egg"
    "*.egg-info"
    "dist"
    "build"
    ".eggs"
    "*.whl"
    ".pytest_cache"
    ".coverage"
    "htmlcov"
    ".tox"
    ".nox"
    "venv"
    "env"
    "ENV"
    ".venv"

    # Rust
    "target"
    "Cargo.lock"

    # IDE
    ".vscode"
    ".idea"
    "*.swp"
    "*.swo"
    "*~"
    ".DS_Store"

    # Git
    ".git"
    ".gitignore"

    # Claude Code
    ".claude"

    # Archives (don't archive archives!)
    "archives"
    "Archive.zip"
    "*.tar.gz"
    "*.zip"

    # Temporary and output files
    "*.tmp"
    "*.log"
    ".cache"
    "tmp"
    "temp"

    # Large data files (if any)
    "*.pkl"
    "*.pickle"
    "*.db"
    "*.sqlite"

    # Regenerable visualization outputs
    "cross_curve_exploration"

    # OS files
    "Thumbs.db"
    "desktop.ini"
)

# Build tar exclude arguments
EXCLUDE_ARGS=()
for pattern in "${EXCLUDE_PATTERNS[@]}"; do
    EXCLUDE_ARGS+=(--exclude="$pattern")
done

echo -e "${YELLOW}Excluding patterns:${NC}"
for pattern in "${EXCLUDE_PATTERNS[@]}"; do
    echo "  - $pattern"
done
echo ""

# Count files before archiving
echo -e "${YELLOW}Analyzing files...${NC}"
TOTAL_FILES=$(find . -type f | wc -l | tr -d ' ')
echo -e "  Total files in directory: ${GREEN}${TOTAL_FILES}${NC}"

# Create the archive
echo ""
echo -e "${YELLOW}Creating archive...${NC}"

tar "${EXCLUDE_ARGS[@]}" \
    -czf "archives/${ARCHIVE_NAME}" \
    --exclude="archives/${ARCHIVE_NAME}" \
    . 2>&1 | grep -v "Removing leading" || true

# Check if archive was created successfully
if [ -f "archives/${ARCHIVE_NAME}" ]; then
    ARCHIVE_SIZE=$(du -h "archives/${ARCHIVE_NAME}" | cut -f1)
    ARCHIVED_FILES=$(tar -tzf "archives/${ARCHIVE_NAME}" | wc -l | tr -d ' ')

    echo ""
    echo -e "${GREEN}========================================${NC}"
    echo -e "${GREEN}✓ ARCHIVE CREATED SUCCESSFULLY${NC}"
    echo -e "${GREEN}========================================${NC}"
    echo ""
    echo -e "${YELLOW}Archive details:${NC}"
    echo -e "  Location: ${BLUE}archives/${ARCHIVE_NAME}${NC}"
    echo -e "  Size: ${GREEN}${ARCHIVE_SIZE}${NC}"
    echo -e "  Files archived: ${GREEN}${ARCHIVED_FILES}${NC}"
    echo -e "  Files excluded: ${YELLOW}$((TOTAL_FILES - ARCHIVED_FILES))${NC}"
    echo ""

    # Show what's included (summary)
    echo -e "${YELLOW}Contents summary:${NC}"
    echo ""

    # Count Python files
    PY_COUNT=$(tar -tzf "archives/${ARCHIVE_NAME}" | grep -c "\.py$" || echo "0")
    echo -e "  Python files (.py): ${GREEN}${PY_COUNT}${NC}"

    # Count Markdown files
    MD_COUNT=$(tar -tzf "archives/${ARCHIVE_NAME}" | grep -c "\.md$" || echo "0")
    echo -e "  Documentation (.md): ${GREEN}${MD_COUNT}${NC}"

    # Count YAML files
    YAML_COUNT=$(tar -tzf "archives/${ARCHIVE_NAME}" | grep -c "\.yaml$\|\.yml$" || echo "0")
    echo -e "  Config files (.yaml/.yml): ${GREEN}${YAML_COUNT}${NC}"

    # Count PNG files
    PNG_COUNT=$(tar -tzf "archives/${ARCHIVE_NAME}" | grep -c "\.png$" || echo "0")
    echo -e "  Visualizations (.png): ${GREEN}${PNG_COUNT}${NC}"

    # Count JSON files
    JSON_COUNT=$(tar -tzf "archives/${ARCHIVE_NAME}" | grep -c "\.json$" || echo "0")
    echo -e "  Data files (.json): ${GREEN}${JSON_COUNT}${NC}"

    echo ""

    # Show top-level structure
    echo -e "${YELLOW}Top-level structure:${NC}"
    tar -tzf "archives/${ARCHIVE_NAME}" | grep -E "^\./[^/]+$" | sed 's|^\./||' | sort | head -20

    echo ""
    echo -e "${YELLOW}Major directories:${NC}"
    tar -tzf "archives/${ARCHIVE_NAME}" | grep -E "^\./[^/]+/" | sed 's|^\./||' | cut -d'/' -f1 | sort -u

    echo ""
    echo -e "${GREEN}========================================${NC}"
    echo -e "${GREEN}Archive ready for distribution!${NC}"
    echo -e "${GREEN}========================================${NC}"

else
    echo ""
    echo -e "${RED}========================================${NC}"
    echo -e "${RED}✗ ARCHIVE CREATION FAILED${NC}"
    echo -e "${RED}========================================${NC}"
    exit 1
fi

# Optional: Create a manifest file
MANIFEST_FILE="archives/${ARCHIVE_NAME%.tar.gz}_manifest.txt"
echo -e ""
echo -e "${YELLOW}Creating manifest file...${NC}"
tar -tzf "archives/${ARCHIVE_NAME}" | sort > "$MANIFEST_FILE"
echo -e "  Manifest: ${BLUE}${MANIFEST_FILE}${NC}"

echo ""
echo -e "${BLUE}========================================${NC}"
echo -e "${BLUE}COMPLETE${NC}"
echo -e "${BLUE}========================================${NC}"
