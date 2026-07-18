#!/bin/bash
# Build script for FraudSense ZM Browser Extension
# Run from the frontend/ directory or provide path

set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_DIR="$(dirname "$SCRIPT_DIR")"
OUTPUT_DIR="$PROJECT_DIR/public"
EXTENSION_DIR="$SCRIPT_DIR"
ZIP_NAME="extension.zip"

echo "Building FraudSense ZM Browser Extension..."
echo "  Source: $EXTENSION_DIR"
echo "  Output: $OUTPUT_DIR/$ZIP_NAME"

# Create output directory if not exists
mkdir -p "$OUTPUT_DIR"

# Remove existing zip
rm -f "$OUTPUT_DIR/$ZIP_NAME"

# Create the zip
cd "$PROJECT_DIR"
zip -r "$OUTPUT_DIR/$ZIP_NAME" extension/ \
  -x "extension/README.md" \
  -x "extension/.DS_Store" \
  -x "extension/build.sh" \
  -x "extension/.*"

echo "Done! Extension packaged at: $OUTPUT_DIR/$ZIP_NAME"
echo "Size: $(du -h "$OUTPUT_DIR/$ZIP_NAME" | cut -f1)"
