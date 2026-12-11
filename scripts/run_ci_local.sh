#!/bin/bash
# Локальный прогон офлайн-части стенда (тот же список, что в CI).
# Запуск: DISPLAY=:98 SDL_AUDIODRIVER=dummy MP_SETUP=0 bash scripts/run_ci_local.sh batch1|batch2
set -u
cd "$(dirname "$0")/.."

run_suite() {
    local t="$1"
    echo "=== $t ==="
    python3 "scripts/$t" >/tmp/ci_$t.log 2>&1
    local rc=$?
    if [ $rc -eq 0 ]; then
        echo "PASS $t"
    else
        echo "FAIL $t (rc=$rc) — хвост лога:"
        tail -5 "/tmp/ci_$t.log"
    fi
    return $rc
}

if [ "${1:-}" = "batch1" ]; then
    S=(test_player_logic.py test_qol.py test_layouts.py test_sources_units.py test_metadata_units.py test_sc_hls.py test_history.py test_themes_units.py test_lyrics_units.py test_yt_hook.py)
else
    S=(test_lyrics_ui.py test_sync_eq.py test_remix_sources.py test_recommendations.py test_wizard.py test_ui_family.py test_settings_dialog.py test_ui_smoke.py test_themes_ui.py test_startup_subprocess.py test_lowend_memory.py smoke_picker.py smoke_lyrics.py)
fi

fail=0
for t in "${S[@]}"; do
    run_suite "$t" || fail=1
done
if [ $fail -eq 0 ]; then echo "ALL GREEN"; else echo "SOME FAILED"; fi
exit $fail
