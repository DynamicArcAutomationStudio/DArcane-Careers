#!/bin/sh
# Removes DArcane Careers that was installed with install.sh. At the end it asks whether to delete ~/DarcaneCareers too.
set -u
case "$(uname -s)" in
    Darwin) APP_ROOT="$HOME/Library/Application Support/DarcaneCareers" ;;
    *)      APP_ROOT="${XDG_DATA_HOME:-$HOME/.local/share}/darcane-careers" ;;
esac
printf 'This removes the DArcane Careers program, its launchers and its daily run.\n'
printf 'Your tracker, sites list and settings in %s are KEPT.\nContinue? (y/n) ' "$HOME/DarcaneCareers"
read -r answer
case "$answer" in y|Y|yes) ;; *) echo "Nothing was removed."; exit 0 ;; esac

if crontab -l >/dev/null 2>&1; then
    crontab -l | grep -v '# darcane-careers$' | crontab -
fi
rm -f "$HOME/.local/bin/darcane"
rm -rf "$HOME/Applications/DArcane Careers"
rm -f "${XDG_DATA_HOME:-$HOME/.local/share}/applications/darcane-careers-setup.desktop" \
      "${XDG_DATA_HOME:-$HOME/.local/share}/applications/darcane-careers-app.desktop" \
      "${XDG_DATA_HOME:-$HOME/.local/share}/applications/darcane-careers-run.desktop" \
      "${XDG_DATA_HOME:-$HOME/.local/share}/applications/darcane-careers-tracker.desktop"
DESKTOP="$(xdg-user-dir DESKTOP 2>/dev/null || echo "$HOME/Desktop")"   # the shortcut Setup can make
rm -f "$DESKTOP/darcane-careers-jobs.desktop" "$HOME/Desktop/DArcane Careers jobs.command" \
      "$DESKTOP/darcane-careers.desktop" "$HOME/Desktop/DArcane Careers.command"
rm -rf "$APP_ROOT"
DATA="$HOME/DarcaneCareers"
if [ -d "$DATA" ] && [ -z "${DARCANE_HOME:-}" ]; then
    printf '\nAlso delete your files in %s? This deletes your settings, company list and job list (jobs.xlsx).\n' "$DATA"
    printf 'It cannot be undone. Type yes to delete them, or press Enter to keep them: '
    read -r wipe
    if [ "$wipe" = yes ]; then rm -rf "$DATA"; echo "DArcane Careers and your files have been removed."; exit 0; fi
fi
echo "DArcane Careers has been removed. Your files are still in $DATA; delete that folder yourself if you no longer need them."
