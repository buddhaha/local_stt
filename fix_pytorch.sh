#!/bin/bash
# Quick fix script to install correct PyTorch version

set -e

echo "========================================="
echo "Fixing PyTorch Version for TTS Service"
echo "========================================="
echo ""

# Check if venv is activated
if [[ "$VIRTUAL_ENV" == "" ]]; then
    echo "Error: Virtual environment not activated"
    echo "Please run: source venv/bin/activate"
    exit 1
fi

# Show current version
echo "Current PyTorch version:"
python -c "import torch; print(f'  PyTorch: {torch.__version__}')" 2>/dev/null || echo "  PyTorch not installed"

echo ""
echo "Uninstalling current PyTorch..."
pip uninstall -y torch torchaudio 2>/dev/null || true

echo ""
echo "Installing PyTorch 2.1.2 (CPU)..."
pip install torch==2.1.2 torchaudio==2.1.2 --index-url https://download.pytorch.org/whl/cpu

echo ""
echo "Verifying installation..."
python -c "import torch; print(f'✓ PyTorch {torch.__version__} installed successfully')"

echo ""
echo "========================================="
echo "Fix Complete!"
echo "========================================="
echo ""
echo "Now you can run:"
echo "  python -m uvicorn src.main:app --reload"
echo ""

