# title: LibreOffice saves in Word and Excel format
# section: 5. Firefox and LibreOffice
# default: manual
# when: [ -e "$HOME/.config/libreoffice/4/user/registrymodifications.xcu" ]
# manual: In LibreOffice Writer: Tools > Options > Load/Save > General. Always save as Word 2007-365 for Text document, then Excel 2007-365 for Spreadsheet, and untick Warn when not saving in ODF or default format.
. "$(dirname "${BASH_SOURCE[0]}")/_lib.sh"

check() {
  local f="$HOME/.config/libreoffice/4/user/registrymodifications.xcu"
  grep -q 'MS Word 2007 XML' "$f" || { echo "Writer still saves in its own format (.odt)"; return 1; }
  grep -q 'Calc MS Excel 2007 XML' "$f" || { echo "Calc still saves in its own format (.ods)"; return 1; }
}
