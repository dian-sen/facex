#!/usr/bin/env bash
# 一条命令推到新仓库。用法：
#   GH_TOKEN=ghp_xxx OWNER=你的用户名 REPO=facex ./push.sh
# 或先手动在 GitHub 建好空仓库，然后：
#   git remote add origin git@github.com:OWNER/facex.git && git push -u origin main
set -euo pipefail

: "${GH_TOKEN:?需要 GH_TOKEN（Personal Access Token，repo 权限）}"
: "${OWNER:?需要 OWNER（GitHub 用户名或组织）}"
REPO="${REPO:-facex}"
DESC="${DESC:-Extract install-ready watch face .bin files from Xiaomi wearable firmware}"

# 1. 建仓库（已存在会返回 422，忽略）
curl -sS -X POST -H "Authorization: Bearer $GH_TOKEN" \
  -H 'Accept: application/vnd.github+json' \
  https://api.github.com/user/repos \
  -d "{\"name\":\"$REPO\",\"description\":\"$DESC\",\"private\":false,\"has_issues\":true,\"has_wiki\":false}" \
  | grep -o '"full_name":[^,]*' || true

echo "仓库: https://github.com/$OWNER/$REPO"

# README 里的克隆地址换成真实仓库（只改本地，会一起提交）
sed -i "s|github.com/YOUR_NAME/facex|github.com/$OWNER/$REPO|g" README.md README_EN.md 2>/dev/null || true
git add -A && git -c commit.gpgsign=false commit -q -m "docs: 填入真实仓库地址" 2>/dev/null || true

# 2. 推送代码
git remote remove origin 2>/dev/null || true
git remote add origin "https://x-access-token:$GH_TOKEN@github.com/$OWNER/$REPO.git"
git push -u origin main
git remote set-url origin "https://github.com/$OWNER/$REPO.git"

# 3. 打 tag 触发 release workflow（需要先在仓库里启用 Actions）
git tag -a v1.0.0 -m 'facex v1.0.0' 2>/dev/null || true
git push origin v1.0.0

echo '完成。Release 由 .github/workflows/release.yml 自动构建并上传。'
