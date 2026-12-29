# GeoLab QFieldCloud

Run a private desktop synchronisation lab on Ubuntu 24.04 x86-64. QGIS with QFieldSync and QField Desktop use **https://localhost**. The PC needs Internet access for the initial downloads and builds. Ordinary sync stays on the host for self-contained projects.

## Already running the December GeoLab installation?

Clone this repository **beside** the runtime directory. The previous installation uses the same paths and five services. Inspect it first.

```bash
git clone https://github.com/niflheim-geolab/geolab-qfieldcloud.git ~/geolab-qfieldcloud
cd ~/geolab-qfieldcloud
./geolab status
# If stopped
./geolab start
./geolab check
```

Expect five running services and both database and storage reporting ok. Continue with the sync test below. Keep your existing credentials, certificates and volumes. Skip new-postgis.sh and deploy on that host. The installer refuses to adopt a previous unmanaged qfc launcher.

## Fresh installation

Use a regular Linux account with Docker Engine access, Compose v2.24.4 or newer (including support for !override), and free loopback ports 80, 443, 8009 and 8010. Docker access grants powerful host privileges. Use trusted projects on a single-user machine. This is a development stack with a Docker socket mounted into the worker, local HTTP storage and an unencrypted internal database connection. Never expose it to the LAN or Internet.

```bash
sudo apt update
sudo apt install git curl python3 openssl mkcert libnss3-tools util-linux
docker info
docker compose version
git clone https://github.com/niflheim-geolab/geolab-qfieldcloud.git ~/geolab-qfieldcloud
cd ~/geolab-qfieldcloud
getent hosts qfc-storage.test || echo '127.0.0.1 qfc-storage.test' | sudo tee -a /etc/hosts
getent ahostsv4 qfc-storage.test
```

The alias must resolve only to 127.0.0.1. Correct conflicting entries with `sudo nano /etc/hosts`. RustFS uses the same name and port inside Docker so signed object URLs work on both sides.

Choose one database path.

* **Existing GeoLab** — use geolab_postgis on geolab_default with PostgreSQL 17/PostGIS, persistent storage and local socket admin access as gis to database gis. Run `./geolab audit` and `./geolab-preflight.sh`. Review the mounts and back up the server before provisioning. The installer creates qfc_app and qfieldcloud_db with its own extensions. It does not import observation layers.
* **Empty machine** — run `./new-postgis.sh` once to create a separate PostGIS container with the same names, no published database port and persistent volume geolab_qfc_pg17. Keep ~/geolab-qfield/pg-admin.env private.

Then run these commands in the repository.

```bash
./geolab deploy
./geolab admin
./geolab check
```

Deploy performs prepare, build and init. Prepare pins [QFieldCloud and its submodules](https://github.com/opengisch/QFieldCloud/tree/2539535c9d3a73b76d41eea3594dc277f9ea360b), validates Compose, provisions the database, generates credentials and invokes mkcert -install. This installs a trusted local CA and can prompt for sudo. DH parameter creation can take several minutes. Build compiles six images including QGIS 3 and 4. Init creates buckets, migrates Django, collects static files and starts the services. Admin prompts for a superuser. Use the admin interface at https://localhost/admin/ to create a regular test user. The five-service setup omits outbound email and the cron scheduler.

## Desktop round trip

1. Install QFieldSync in QGIS. Optionally run `./geolab client` to download the Linux QField AppImage and verify its published digest. Ubuntu may require libfuse2t64.
2. Restart both applications after CA installation. If QGIS needs explicit trust, import the public rootCA.pem from `mkcert -CAROOT` under Authentication → Manage certificates → Authorities. For the original container-generated CA check ~/geolab-qfield/QFieldCloud/conf/nginx/certs/rootCA.pem. Never share rootCA-key.pem.
3. Double-click the QFieldCloud logo on each login screen to select the custom server https://localhost and sign in. A phone's localhost points to the phone. LAN access requires different bindings, DNS and TLS.
4. Copy kit/source to a writable folder outside Git. Follow [the sync exercise](kit/README.txt) using distinct QGIS source, linked desktop and QField download folders. Wait for packaging and sync jobs. Run [check.py](kit/check.py) in the QGIS Python console editor on the returned project. Open the attachment manually.
5. Restart the stack and confirm the point and photo persist. Only then try a copy of mgk_qfield_v1.qgz and its GeoPackage. Direct PostGIS editing needs separate worker networking and database grants.

## Operation and recovery

* Run `./geolab status`, `start`, `stop`, `restart`, `toggle`, `logs` or `check` with the same ./geolab prefix. Stop leaves shared PostgreSQL running. Wait for active jobs to finish first. Docker restart policies remain unchanged. Optional `./geolab install` installs the KDE launcher, preserving an existing different script.
* Runtime files live under ~/geolab-qfield. Use its **qfc** wrapper for Compose operations. Plain docker compose up may start unwanted services. Avoid publishing config output, credentials, TLS keys and logs.
* After a failed build on a managed installation, correct the cause and run `./geolab build && ./geolab init`. For entrypoint permission errors inspect Git file modes and rebuild from a clean checkout with umask 022. Never recursively loosen permissions on the runtime directory. The source revision is pinned, external package repositories and image tags can change.
* For a partial database setup, inspect role ownership, qfc-db.env and deployment.md. Do not delete or rotate credentials to bypass a mismatch. For failed jobs inspect `~/geolab-qfield/qfc logs --tail=100 worker_wrapper app nginx` and confirm both QGIS images exist. Check the storage alias and `curl -f http://qfc-storage.test:8009/health` if attachments fail.
* Before migration or replacement, stop the five services. Save a custom-format pg_dump of qfieldcloud_db, role definitions, the RustFS data volume, media volume and private runtime configuration together in encrypted storage. Identify volumes with `~/geolab-qfield/qfc config --volumes` and docker inspect. Restore to an isolated host with matching roles, keys, volume names and revision. Run check and the round trip before switching. Never use down -v for routine maintenance.

## Verification scope

Run `QT_QPA_PLATFORM=offscreen /usr/bin/python3 test.py` with PyQGIS 3 installed. It tests a temporary copy, including rejection of incomplete data. The bundled synthetic project can be regenerated with make.py in a clean directory with an empty kit/source. The previous host reached verified HTTPS and client login. This packaged installer still needs a fresh Docker run and real sync acceptance test.
