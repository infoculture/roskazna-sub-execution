#!/bin/bash
# Упаковка данных для релиза на GitHub (лимит — 2 ГиБ на файл).
#
#   scripts/pack_release.sh OUT_DIR
#
# OUT_DIR должен быть пустым (иначе старые части базы или архивы попадут в SHA256SUMS.txt
# и в релиз, а `cat …part-*` соберёт испорченную базу).
#
# В OUT_DIR появятся:
#   raw-annual-<годы>.tar, raw-monthly-<годы>.tar    — исходные пакеты (data/raw/zip/…)
#   export-parquet.tar                               — Parquet-выгрузка (data/export/…)
#   roskazna_kbs.duckdb.zst.part-NN                  — база DuckDB, zstd, части по 1900 МиБ
#   catalog.csv, files.csv, members.csv.gz           — реестры
#   SHA256SUMS.txt
# Пути внутри tar — относительно data/: распаковка `tar -xf … -C data` восстанавливает
# структуру каталогов. Годы ежемесячных пакетов делятся на группы так, чтобы каждый tar
# был меньше 1,9 ГиБ; каждый выходной файл проверяется на лимит 2 ГиБ.
set -euo pipefail
OUT=$(cd "${1:?usage: $0 OUT_DIR}" && pwd)
if [ -n "$(ls -A "$OUT")" ]; then
  echo "OUT_DIR не пуст: $OUT" >&2
  exit 1
fi
cd "$(dirname "$0")/../data"
export COPYFILE_DISABLE=1
# Флаги — только те, что понимает установленный tar: bsdtar (macOS) пишет без метаданных
# Finder, GNU tar (Linux, Git Bash в Windows) не знает --no-mac-metadata. --numeric-owner —
# чтобы в заголовки не попадало имя локального пользователя.
T="tar"
for opt in --no-mac-metadata --no-xattrs --no-acls --numeric-owner; do
  if tar $opt -cf /dev/null --files-from /dev/null 2>/dev/null; then
    T="$T $opt"
  fi
done
LIMIT=$((2 * 1024 * 1024 * 1024))
GROUP_MAX=$((1900 * 1024 * 1024))

size_of() { du -sk "$@" | awk '{s += $1 * 1024} END {print s + 0}'; }

# Годовые пакеты — одним архивом (≈ 1,4 ГиБ), имя по фактическим годам.
annual=$(ls -d raw/zip/annual/[0-9][0-9][0-9][0-9] | sort)
first=$(basename "$(echo "$annual" | head -1)")
last=$(basename "$(echo "$annual" | tail -1)")
$T -cf "$OUT/raw-annual-$first-$last.tar" $annual

# Ежемесячные — группами лет подряд, пока группа меньше GROUP_MAX; так в релиз попадают все
# годы, сколько бы их ни было.
group=()
group_size=0
flush() {
  [ ${#group[@]} -eq 0 ] && return
  local a b
  a=$(basename "${group[0]}")
  b=$(basename "${group[${#group[@]}-1]}")
  $T -cf "$OUT/raw-monthly-$a-$b.tar" "${group[@]}"
  group=()
  group_size=0
}
for d in $(ls -d raw/zip/monthly/[0-9][0-9][0-9][0-9] | sort); do
  s=$(size_of "$d")
  if [ ${#group[@]} -gt 0 ] && [ $((group_size + s)) -gt $GROUP_MAX ]; then
    flush
  fi
  group+=("$d")
  group_size=$((group_size + s))
done
flush

$T -cf "$OUT/export-parquet.tar" export
gzip -9 -c catalog/members.csv > "$OUT/members.csv.gz"
cp catalog/catalog.csv catalog/files.csv "$OUT/"
zstd -q -T0 -10 --long=27 -c db/roskazna_kbs.duckdb > "$OUT/roskazna_kbs.duckdb.zst"
cd "$OUT"
split -b 1900m -d -a 2 roskazna_kbs.duckdb.zst roskazna_kbs.duckdb.zst.part-
rm roskazna_kbs.duckdb.zst

for f in *; do
  if [ "$(wc -c < "$f")" -ge "$LIMIT" ]; then
    echo "файл больше 2 ГиБ, GitHub его не примет: $f" >&2
    exit 1
  fi
done
shasum -a 256 -- * | grep -v '[ *]SHA256SUMS.txt$' > SHA256SUMS.txt  # в Git Bash имя идёт после «*»
ls -la
