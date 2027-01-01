# Lab rançongiciel : détecter, isoler, restaurer

[![Lab](https://github.com/Aiyeesha/lab-rancongiciel/actions/workflows/ci.yml/badge.svg)](https://github.com/Aiyeesha/lab-rancongiciel/actions/workflows/ci.yml)

Un serveur de fichiers subit une attaque **simulée**. Le lab la détecte, coupe le partage, puis restaure la dernière sauvegarde saine et vérifie chaque fichier. Tout s'installe avec Ansible.

> **Projet personnel, données fictives.** Aucun rançongiciel ici : la simulation ne chiffre rien et ne se propage pas. Elle remplace par des octets aléatoires les seuls fichiers que le lab a lui-même créés.

## Où en est le lab

| Étape | État |
| --- | --- |
| Scénario complet sur une machine jetable de GitHub, les deux rôles sur la même machine | Automatisé, à chaque changement |
| Installation sur deux machines virtuelles Ubuntu sous VMware | À faire |
| Hébergement des machines sous Proxmox | À faire |

Les durées mesurées sont dans le résumé de [chaque exécution](https://github.com/Aiyeesha/lab-rancongiciel/actions/workflows/ci.yml). Elles portent sur 121 petits fichiers : elles prouvent que l'enchaînement fonctionne, pas la durée d'une vraie restauration.

## Fonctionnement

```text
srv-fichiers                               srv-sauvegarde
┌──────────────────────────────┐           ┌─────────────────────────┐
│ Samba (SMB3 chiffré)         │  restic   │ rest-server             │
│ détection (service systemd)  │ ────────► │ ajout seul : impossible │
│ sauvegarde toutes les 15 min │           │ d'effacer l'historique  │
└──────────────────────────────┘           └─────────────────────────┘
```

| Étape | Fichier | Ce qui se passe |
| --- | --- | --- |
| Installer | `installer.yml` | Partage, sauvegarde, détection et 120 documents fictifs |
| Attaquer | `outils/simulation.py` | Les documents deviennent illisibles et sont renommés |
| Détecter | `outils/detecteur.py` | Alerte si le fichier témoin change, ou si 10 fichiers deviennent quasi aléatoires en 30 secondes |
| Isoler | `isoler.yml` | SMB coupé dans les deux sens, SSH gardé pour l'administration |
| Restaurer | `restaurer.yml` | Dernière sauvegarde antérieure à l'attaque, contrôle SHA-256, quarantaine, réouverture |

## Ce que le test vérifie

- Une seconde installation ne change rien.
- Le serveur de fichiers ne peut pas effacer ses sauvegardes : le serveur de sauvegarde refuse.
- Aucune alerte avant l'attaque, ni après la restauration.
- Le partage est vraiment coupé pendant l'isolement.
- Une sauvegarde faite après l'attaque est écartée.
- Les 121 fichiers restaurés ont leur empreinte d'origine.

## Choix

| Décision | Pourquoi |
| --- | --- |
| Sauvegardes en ajout seul | Un rançongiciel cherche d'abord à détruire les sauvegardes |
| Isolement lancé par une personne | Une fausse alerte ne doit pas couper le partage de toute une équipe |
| Restauration à côté, puis contrôle | Les fichiers abîmés ne sont remplacés que si tout est conforme |
| Quarantaine au lieu de suppression | Les fichiers abîmés servent à l'analyse |

## Limites

- La détection repose sur des règles simples. Une attaque très lente, ou limitée à des formats déjà compressés (`.docx`, `.jpg`…), ne serait vue que par le fichier témoin.
- Entre les deux serveurs, la sauvegarde passe en HTTP : son contenu est chiffré par restic, mais pas le mot de passe de connexion. C'est réservé au réseau privé du lab. En production, il faudrait TLS.
- Les sauvegardes anciennes ne sont jamais purgées : la purge doit se faire depuis le serveur de sauvegarde.

## Installer sur deux machines virtuelles

Deux Ubuntu Server 24.04, chacune avec une carte NAT (téléchargements) et une carte *host-only* (réseau du lab). **Ne jamais utiliser ces fichiers sur un serveur réel** : `smb.conf` est remplacé.

```bash
pipx install ansible-core
# adapter les adresses et l'utilisateur dans inventaire/lab.ini
ansible-playbook installer.yml --ask-become-pass
```

Sur `srv-fichiers` :

```bash
sudo systemctl start sauvegarde-lab.service
sudo python3 /opt/lab/simulation.py --dossier /srv/partage/documents --manifeste /var/lib/lab/manifeste.json
sudo journalctl -u detection-lab -f
```

Puis, depuis le poste d'administration :

```bash
ansible-playbook isoler.yml --ask-become-pass
ansible-playbook restaurer.yml --ask-become-pass
```

Les mots de passe sont créés au premier lancement dans `secrets/`, un dossier ignoré par Git.

## In English

A personal lab with fictitious data: a simulated ransomware attack on a file server is detected, the share is isolated, and the last clean backup is restored and verified. Ansible installs everything, backups are append-only, and the whole scenario runs on GitHub Actions. Running it on two VMware virtual machines is the next step.
