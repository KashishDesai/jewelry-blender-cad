#!/usr/bin/env bash
# =============================================================================
# run_pipeline.sh
# Full end-to-end jewelry CAD + 360 render + post-process pipeline
#
# Usage:
#   ./scripts/pipeline/run_pipeline.sh
#   ./scripts/pipeline/run_pipeline.sh --type ring --preset solitaire_diamond
#   ./scripts/pipeline/run_pipeline.sh --batch
# =============================================================================

set -euo pipefail

# ---------------------------------------------------------------------------
# Config
# ---------------------------------------------------------------------------
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(cd "${SCRIPT_DIR}/../.." && pwd)"
OUTPUT_DIR="${PROJECT_ROOT}/output"
BLENDER="${BLENDER_PATH:-blender}"
GENERATOR_SCRIPT="${PROJECT_ROOT}/scripts/blender_scripts/jewelry_generator.py"
POST_PROCESS_SCRIPT="${PROJECT_ROOT}/scripts/pipeline/post_process.py"
BATCH_SCRIPT="${PROJECT_ROOT}/scripts/pipeline/batch_render.py"

# Render settings (override via env vars)
SAMPLES="${RENDER_SAMPLES:-256}"          # Samples per pixel (lower for draft)
RESOLUTION="${RENDER_RESOLUTION:-1920x1080}"   # Override for quick tests
FRAMES="${RENDER_FRAMES:-360}"            # 360 = 1 degree per frame
WATERMARK="${WATERMARK_TEXT:-}"           # Set to brand name for watermark

# ---------------------------------------------------------------------------
# Colors
# ---------------------------------------------------------------------------
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

log_info()    { echo -e "${BLUE}[INFO]${NC} $*"; }
log_success() { echo -e "${GREEN}[OK]${NC} $*"; }
log_warn()    { echo -e "${YELLOW}[WARN]${NC} $*"; }
log_error()   { echo -e "${RED}[ERROR]${NC} $*"; exit 1; }

# ---------------------------------------------------------------------------
# Argument parsing
# ---------------------------------------------------------------------------
TYPE="ring"
PRESET="solitaire_diamond"
METAL="yellow_gold"
BATCH=false

while [[ $# -gt 0 ]]; do
  case $1 in
    --type)      TYPE="$2";   shift 2 ;;
    --preset)    PRESET="$2"; shift 2 ;;
    --metal)     METAL="$2";  shift 2 ;;
    --batch)     BATCH=true;  shift   ;;
    --samples)   SAMPLES="$2"; shift 2 ;;
    --resolution) RESOLUTION="$2"; shift 2 ;;
    --frames)    FRAMES="$2"; shift 2 ;;
    --output)    OUTPUT_DIR="$2"; shift 2 ;;
    *) log_warn "Unknown argument: $1"; shift ;;
  esac
done

# ---------------------------------------------------------------------------
# Pre-flight checks
# ---------------------------------------------------------------------------
log_info "=== Jewelry 360 Render Pipeline ==="
log_info "Project root: ${PROJECT_ROOT}"

# Check Blender
if ! command -v "${BLENDER}" &>/dev/null; then
  # Try common macOS/Linux paths
  for candidate in \
      "/Applications/Blender.app/Contents/MacOS/Blender" \
      "/usr/bin/blender" \
      "/usr/local/bin/blender"; do
    if [[ -f "${candidate}" ]]; then
      BLENDER="${candidate}"
      break
    fi
  done
fi

if ! "${BLENDER}" --version &>/dev/null 2>&1; then
  log_error "Blender not found. Install from https://blender.org or set BLENDER_PATH env var."
fi
BLENDER_VERSION=$("${BLENDER}" --version 2>/dev/null | head -1)
log_success "Blender: ${BLENDER_VERSION}"

# Check FFmpeg
if command -v ffmpeg &>/dev/null; then
  FFMPEG_VER=$(ffmpeg -version 2>&1 | head -1)
  log_success "FFmpeg: ${FFMPEG_VER}"
else
  log_warn "FFmpeg not found — video compilation will be skipped."
fi

# Check Python dependencies
if command -v pip3 &>/dev/null; then
  pip3 install -r "${PROJECT_ROOT}/requirements.txt" --quiet 2>/dev/null || true
fi

# Create output directories
mkdir -p "${OUTPUT_DIR}"/{renders,videos/{variants},stl,exports}
log_success "Output dir: ${OUTPUT_DIR}"

# ---------------------------------------------------------------------------
# Batch mode: render all presets
# ---------------------------------------------------------------------------
if [[ "${BATCH}" == "true" ]]; then
  log_info "=== BATCH MODE: rendering all presets ==="
  python3 "${BATCH_SCRIPT}" \
    --blender "${BLENDER}" \
    --output "${OUTPUT_DIR}" \
    --samples "${SAMPLES}" \
    --resolution "${RESOLUTION}" \
    --frames "${FRAMES}"
  log_success "=== Batch render complete ==="
  exit 0
fi

# ---------------------------------------------------------------------------
# Single piece render
# ---------------------------------------------------------------------------
PIECE_NAME="${TYPE}_${PRESET}_${METAL}"
log_info "=== Rendering: ${PIECE_NAME} ==="
log_info "Samples: ${SAMPLES} | Resolution: ${RESOLUTION} | Frames: ${FRAMES}"

START_TIME=$(date +%s)

"${BLENDER}" \
  --background \
  --python "${GENERATOR_SCRIPT}" \
  -- \
  --type "${TYPE}" \
  --preset "${PRESET}" \
  --metal "${METAL}" \
  --render-360 \
  --export-stl \
  --output "${OUTPUT_DIR}" \
  --samples "${SAMPLES}" \
  --resolution "${RESOLUTION}" \
  --frames "${FRAMES}"

BLENDER_EXIT=$?
END_TIME=$(date +%s)
ELAPSED=$((END_TIME - START_TIME))

if [[ ${BLENDER_EXIT} -ne 0 ]]; then
  log_error "Blender exited with code ${BLENDER_EXIT}"
fi

log_success "Blender render complete (${ELAPSED}s)"

# ---------------------------------------------------------------------------
# Post-processing
# ---------------------------------------------------------------------------
log_info "=== Post-processing: ${PIECE_NAME} ==="

POSTPROCESS_ARGS=(
  --output "${OUTPUT_DIR}"
  --name "${PIECE_NAME}"
  --fps 30
)

if [[ -n "${WATERMARK}" ]]; then
  POSTPROCESS_ARGS+=(--watermark "${WATERMARK}")
fi

python3 "${POST_PROCESS_SCRIPT}" "${POSTPROCESS_ARGS[@]}" || \
  log_warn "Post-processing encountered issues (non-fatal)"

# ---------------------------------------------------------------------------
# Summary
# ---------------------------------------------------------------------------
log_success "=== Pipeline Complete ==="
log_info "Master video:  ${OUTPUT_DIR}/videos/${PIECE_NAME}_360.mp4"
log_info "Thumbnail:     ${OUTPUT_DIR}/videos/${PIECE_NAME}_thumb.jpg"
log_info "Variants:      ${OUTPUT_DIR}/videos/variants/${PIECE_NAME}/"
log_info "STL export:    ${OUTPUT_DIR}/stl/${TYPE}_${PRESET}.stl"
log_info "Total time:    ${ELAPSED}s"
