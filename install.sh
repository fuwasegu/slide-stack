#!/usr/bin/env bash
set -euo pipefail

REPO_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
TARGET_DIR="${HOME:-$PWD}/.claude/skills"
MODE="symlink"
LIGHTWEIGHT=0

usage() {
  cat <<'EOF'
Usage: ./install.sh [OPTIONS]

Install all skills in this skill-set repository and print a ready-to-paste .mcp.json snippet.

Options:
  --project <DIR>   Install into <DIR>/.claude/skills instead of ~/.claude/skills
  --target <DIR>    Install directly into custom skills directory <DIR>
  --copy            Copy skill folders instead of creating symlinks (default: symlink)
  --lightweight     Print lightweight (.mcp.json with --no-llm-sensor) snippet
  -h, --help        Show this help message
EOF
}

while [[ $# -gt 0 ]]; do
  case "$1" in
    --project)
      TARGET_DIR="$2/.claude/skills"
      shift 2
      ;;
    --target)
      TARGET_DIR="$2"
      shift 2
      ;;
    --copy)
      MODE="copy"
      shift
      ;;
    --lightweight)
      LIGHTWEIGHT=1
      shift
      ;;
    -h|--help)
      usage
      exit 0
      ;;
    *)
      echo "[ERROR] Unknown option: $1" >&2
      usage >&2
      exit 1
      ;;
  esac
done

mkdir -p "${TARGET_DIR}"

echo "==> Installing skills into: ${TARGET_DIR} (mode: ${MODE})"
for skill_path in "${REPO_DIR}"/skills/*; do
  [[ -d "${skill_path}" ]] || continue
  skill_name="$(basename "${skill_path}")"
  dest="${TARGET_DIR}/${skill_name}"
  rm -rf "${dest}"
  if [[ "${MODE}" == "symlink" ]]; then
    ln -s "${skill_path}" "${dest}"
  else
    cp -R "${skill_path}" "${dest}"
  fi
  echo "  [OK] ${skill_name} -> ${dest}"
done

# Warn (without deleting) if legacy pre-v0.8.0 split skills are still installed
LEGACY_SKILLS=(
  slide-ideation
  slide-outline-architect
  slide-evidence-framer
  slide-argument-solver
  slide-gap-research
  slide-logic-linter
  slide-blueprint-designer
  slide-logic-workflow
)
FOUND_LEGACY=()
for leg in "${LEGACY_SKILLS[@]}"; do
  if [[ -e "${TARGET_DIR}/${leg}" || -L "${TARGET_DIR}/${leg}" ]]; then
    FOUND_LEGACY+=("${leg}")
  fi
done
if [[ "${#FOUND_LEGACY[@]}" -gt 0 ]]; then
  echo ""
  echo "[NOTE] Legacy split skills detected in ${TARGET_DIR}:"
  for leg in "${FOUND_LEGACY[@]}"; do
    echo "  - ${leg}"
  done
  echo "  Remove them to avoid trigger collisions with the unified 'slide-stack' skill."
fi

MCP_SCRIPT="${REPO_DIR}/mcp/slide_logic_mcp.py"
echo ""
echo "==> Next step: Add the following block to your .mcp.json and restart your CLI:"
echo ""
if [[ "${LIGHTWEIGHT}" -eq 1 ]]; then
  cat <<EOF
{
  "mcpServers": {
    "slide-stack": {
      "command": "uv",
      "args": [
        "run",
        "${MCP_SCRIPT}",
        "--embed-model",
        "microsoft/harrier-oss-v1-0.6b",
        "--no-llm-sensor"
      ]
    }
  }
}
EOF
else
  cat <<EOF
{
  "mcpServers": {
    "slide-stack": {
      "command": "uv",
      "args": [
        "run",
        "${MCP_SCRIPT}",
        "--embed-model",
        "microsoft/harrier-oss-v1-0.6b",
        "--llm-model",
        "Qwen/Qwen3.5-2B"
      ]
    }
  }
}
EOF
fi
echo ""
echo "==> Optional offline self-test (all 26 tools + 3-layer lazy load, no model download):"
echo "    uv run \"${MCP_SCRIPT}\" --self-test --demo"
echo "    uv run \"${MCP_SCRIPT}\" --self-test --demo --no-llm-sensor"
