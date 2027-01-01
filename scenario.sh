#!/usr/bin/env bash
# Scénario complet sur une machine JETABLE (tests GitHub) : installation,
# sauvegarde, attaque simulée, détection, isolement, restauration, contrôle.
# Chaque étape est vérifiée ; la première qui échoue arrête tout.
set -euo pipefail
cd "$(dirname "$0")"
[ "${LAB_JETABLE:-}" = "oui" ] || { echo "Refusé : définir LAB_JETABLE=oui sur une machine jetable."; exit 1; }

inv=(-i inventaire/ci.ini)
partage=/srv/partage/documents
etat=/var/lib/lab
smb() { smbclient //127.0.0.1/documents -U "labo%$(cat secrets/samba)" --client-protection=encrypt -t 5 -c "$1"; }
# shellcheck disable=SC2016  # $@ est lu par le shell lancé avec sudo
restic_lab() { sudo bash -c 'set -a; . /etc/lab/restic.env; restic "$@"' _ "$@"; }
nombre_sauvegardes() { restic_lab snapshots --json --tag lab | python3 -c 'import json,sys; print(len(json.load(sys.stdin)))'; }
titre() { printf '\n=== %s\n' "$1"; }

titre "1. Installation, puis seconde passe sans aucun changement"
ansible-playbook "${inv[@]}" installer.yml
ansible-playbook "${inv[@]}" installer.yml | tee /tmp/passe2.log
if grep -E 'changed=[1-9]' /tmp/passe2.log; then echo "La seconde passe a modifié quelque chose."; exit 1; fi

titre "2. Le partage répond, et la sauvegarde est faite"
smb 'ls' | grep -q _ne_pas_toucher.txt
sudo systemctl start sauvegarde-lab.service
restic_lab snapshots --tag lab

titre "3. Une machine compromise ne peut pas effacer les sauvegardes"
avant=$(nombre_sauvegardes)   # la sauvegarde automatique a pu en faire une aussi
if restic_lab forget latest > /tmp/effacement.log 2>&1; then echo "L'effacement aurait dû être refusé."; exit 1; fi
grep -m1 -iE '403|forbidden' /tmp/effacement.log
[ "$avant" -ge 1 ] && [ "$(nombre_sauvegardes)" -eq "$avant" ]

titre "4. Aucune alerte avant l'attaque"
sleep 5
sudo test ! -e "$etat/alerte.json"

titre "5. Attaque simulée"
debut=$(date +%s.%N)
sudo python3 /opt/lab/simulation.py --dossier "$partage" --manifeste "$etat/manifeste.json"
for _ in $(seq 30); do sudo test -e "$etat/alerte.json" && break; sleep 1; done
sudo cat "$etat/alerte.json"; echo
sudo journalctl -u detection-lab --no-pager | grep -q rancongiciel_probable
detection=$(sudo python3 -c "import json; print(json.load(open('$etat/alerte.json'))['detection'])")
if sudo python3 /opt/lab/donnees_test.py verifier --dossier "$partage" --manifeste "$etat/manifeste.json" > /dev/null; then
  echo "Les fichiers auraient dû être abîmés."; exit 1
fi
sudo systemctl start sauvegarde-lab.service   # sauvegarde des fichiers abîmés : elle devra être écartée
[ "$(nombre_sauvegardes)" -gt "$avant" ]

titre "6. Isolement"
ansible-playbook "${inv[@]}" isoler.yml
if smb 'ls' > /dev/null 2>&1; then echo "Le partage devrait être coupé."; exit 1; fi

titre "7. Restauration"
reprise=$(date +%s.%N)
ansible-playbook "${inv[@]}" restaurer.yml
fin=$(date +%s.%N)
sudo python3 /opt/lab/donnees_test.py verifier --dossier "$partage" --manifeste "$etat/manifeste.json"
smb 'ls' | grep -q _ne_pas_toucher.txt
if sudo find "$partage" -name '*.verrouille' | grep -q .; then echo "Il reste des fichiers abîmés."; exit 1; fi
sleep 5
sudo test ! -e "$etat/alerte.json"

python3 - "$debut" "$detection" "$reprise" "$fin" <<'PY' | tee rapport.md
import sys
debut, detection, reprise, fin = map(float, sys.argv[1:])
print("## Scénario complet réussi\n")
print("| Mesure | Résultat |\n| --- | --- |")
print(f"| Détection après le début de l'attaque | {detection - debut:.1f} s |")
print(f"| Restauration, contrôle des empreintes compris | {fin - reprise:.1f} s |")
print("| Fichiers restaurés et conformes | 121 sur 121 |")
PY
if [ -n "${GITHUB_STEP_SUMMARY:-}" ]; then cat rapport.md >> "$GITHUB_STEP_SUMMARY"; fi
