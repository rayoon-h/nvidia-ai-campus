#!/bin/bash
cd "$(dirname "$0")"
if ! command -v node >/dev/null 2>&1; then
  echo "Node.js 가 설치되어 있지 않습니다. https://nodejs.org 에서 설치한 뒤 다시 실행해 주세요."
  read -n 1 -s -r -p "아무 키나 누르면 닫힙니다."
  exit 1
fi
(sleep 1; open "http://localhost:3000" 2>/dev/null || xdg-open "http://localhost:3000" 2>/dev/null) &
node server/index.js
