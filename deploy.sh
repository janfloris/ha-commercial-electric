
#!/usr/bin/env bash

set -euo pipefail

# Deployment configuration
HA_HOST="192.168.1.241"
HA_USER="hassio"
HA_PORT="22"

DOMAIN="commercial_electric"

PROJECT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

SOURCE_DIR="${PROJECT_DIR}/custom_components/${DOMAIN}"
TARGET_DIR="/config/custom_components/${DOMAIN}"

PYTHON="${PROJECT_DIR}/.venv/bin/python"

SSH_TARGET="${HA_USER}@${HA_HOST}"

RESTART=false
DRY_RUN=false

# Parse command-line options
for arg in "$@"; do
    case "$arg" in
        --restart)
            RESTART=true
            ;;
        --dry-run)
            DRY_RUN=true
            ;;
        *)
            echo "Unknown option: $arg"
            exit 1
            ;;
    esac
done

echo "========================================"
echo "Commercial Electric Deployment"
echo "========================================"

echo "Source:      ${SOURCE_DIR}"
echo "Destination: ${SSH_TARGET}:${TARGET_DIR}"
echo

# Validate local project
echo "[1/4] Validating Python files..."

"${PYTHON}" -m compileall -q "${SOURCE_DIR}"

echo "Python validation passed."

echo
echo "[2/4] Validating JSON files..."

while IFS= read -r -d '' file; do
    "${PYTHON}" -m json.tool "$file" > /dev/null
    echo "Validated: $(basename "$file")"
done < <(find "${SOURCE_DIR}" -name '*.json' -print0)

echo
echo "[3/4] Preparing deployment..."

if [ "$DRY_RUN" = false ]; then
    ssh -p "${HA_PORT}" "${SSH_TARGET}" \
        "mkdir -p '${TARGET_DIR}'"
fi

RSYNC_OPTIONS=(
    -rlvz
    --exclude=__pycache__/
    --exclude='*.pyc'
    --exclude='*.pyo'
    --exclude='.DS_Store'
    --exclude='.env'
    --exclude='*.pem'
    --exclude='*.key'
    --exclude='credentials.json'
    --exclude='tokens.json'
)

if [ "$DRY_RUN" = true ]; then
    RSYNC_OPTIONS+=(--dry-run)
fi

echo
echo "[4/4] Transferring integration files..."

rsync "${RSYNC_OPTIONS[@]}" \
    -e "ssh -p ${HA_PORT}" \
    "${SOURCE_DIR}/" \
    "${SSH_TARGET}:${TARGET_DIR}/"

echo

if [ "$DRY_RUN" = true ]; then
    echo "Dry run completed. No files were changed."
    exit 0
fi

echo "Deployment completed successfully."

if [ "$RESTART" = true ]; then

    echo
    echo "Restarting Home Assistant..."

    ssh -p "${HA_PORT}" "${SSH_TARGET}" \
        "ha core restart"

    echo "Restart command completed."

else

    echo "Home Assistant has not been restarted."

fi

echo
echo "========================================"
echo "Done"
echo "========================================"
