# ALYANTE MES INTELLIGENCE 2.0 - Server-SQL / SAGE (FR / IT / EN)

Piattaforma Manufacturing Intelligence configurata per l'istanza SQL Server **SERVER-SQL** / database **SAGE** (`GammeEnterprise.Configuration = 1`, lingua predefinita **Français** con file localizzati `locales/fr.json`, `locales/it.json`, `locales/en.json`).

## Aggiornamento e Avvio:
1. Estrai e sovrascrivi i file in `C:\alyante_mes_bi`.
2. Esegui `sql\01_create_bi_views.sql` su SQL Server Management Studio nel database **SAGE** (`SERVER-SQL`).
3. Avvia o riavvia il server tramite `02_avvia_server.bat` e apri `http://localhost:8080`.

## Déploiement avec Docker Compose

Depuis le dossier du projet, sur un hôte Docker en mode conteneurs Linux, conservez
le fichier `config.json` avec les paramètres de la base **SAGE**. Compose le monte
en lecture seule et le build l'exclut de l'image. Le serveur SQL configuré doit être
accessible depuis le conteneur. Pour une première installation, appliquez
`sql/01_create_bi_views.sql` à **SAGE** si les vues BI doivent être créées ou mises à jour.

```sh
docker compose up -d --build --wait
docker compose ps
docker compose logs --tail 50 web
```

Ouvrez `http://localhost:8084`. Compose redirige le port 8084 vers le port 8080 du conteneur. Pour changer le port
publié, définissez `ALYANTE_PORT` dans l'environnement ou
dans un fichier `.env` placé à côté de `compose.yaml`. Définissez
`ALYANTE_BIND_ADDRESS=127.0.0.1` pour limiter l'accès à l'hôte Docker.

Sur Docker Desktop sous Windows, si le projet se trouve sur un lecteur réseau,
copiez le projet sur un disque local avant le déploiement ou définissez
`ALYANTE_CONFIG_PATH` vers une copie locale de `config.json` accessible par
Docker. Pour le déploiement de test depuis `Z:`, la configuration montée se
trouve dans `%LOCALAPPDATA%\AlyanteMesBi\config.json`. Depuis PowerShell, relancez
ce déploiement avec les commandes suivantes.

```powershell
$env:ALYANTE_CONFIG_PATH = Join-Path $env:LOCALAPPDATA 'AlyanteMesBi\config.json'
docker compose up -d --build --wait
```

Si le nom de SQL Server ne se résout pas dans le conteneur, renseignez dans la
configuration montée le FQDN ou l'adresse IP joignable du serveur. Sur l'hôte
de test, `SERVER-SQL.sage.local` est joignable depuis le conteneur.

Le contrôle d'état vérifie HTTP. Pour vérifier aussi l'accès aux données, ouvrez
`http://localhost:8084/api/filters` (adaptez le port publié si nécessaire).

### Déploiement depuis Git sur une VM Linux

Clonez le dépôt sur la VM. Transférez le fichier de configuration de
l'application via votre canal sécurisé, puis placez-le à côté de
`compose.yaml` sous le nom `config.json`. Vous pouvez aussi définir
`ALYANTE_CONFIG_PATH` avec le chemin absolu vers ce fichier. Git ignore
`config.json` et Compose le monte en lecture seule.

Depuis le dossier cloné, lancez `docker compose up -d --build --wait`,
puis ouvrez le port 8084 de la VM. Pour déployer les mises à jour suivantes,
récupérez les changements avec `git pull` et relancez la même commande Compose.
