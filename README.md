sa-tomcat
=========

Apache Tomcat servlet container + java, distro-tracked on Ubuntu/Debian/EL
and from the checksum-verified official tarball (with an OpenRC unit) on
Alpine. Templated `server.xml` (HTTP port, control port, optional
Ghostcat-hardened AJP), `tomcat-users.xml` with manager/gui roles, systemd
service (OpenRC on Alpine).

see box-example for deployment demo

Platform / version map (verified live 2026-12-30)
--------------------------------------------------

| platform            | tomcat package            | version observed        | java floor |
|---------------------|---------------------------|-------------------------|------------|
| ubuntu 24.04        | `tomcat10` (universe)     | 10.1.16                 | 11         |
| debian 13 (trixie)  | `tomcat10` (or `tomcat11`)| 10.1.60 (11.0.22)       | 11 (17)    |
| rocky 9 (appstream) | `tomcat`                  | 9.0.123                 | 8          |
| alpine 3.19         | official tarball          | 10.1.63 (pinned+sha512) | 11         |

The legacy `tomcat_version: "{{ java_version }}"` coupling is gone: the
tomcat major and the java package now resolve from explicit per-platform
maps (`tomcat_version_map`, `java_packages` in `defaults/main.yml`). An
explicit `tomcat_version` override still wins — e.g. `tomcat_version: 11`
on Debian 13, where trixie ships both 10.1.60 and 11.0.22. Distros are
tracked, so the version is whatever the distro currently ships; the role
asserts the resolved major is what got installed.

Usage example
-------------

```

---
- hosts: www

  vars:
    - root_dir: ..
    - my_tomcat_users:
      - {
         name: admin,
         password: admin,
         roles: "manager-gui,admin-gui"
        }

  pre_tasks:
    - debug: msg="Pre tasks section"

  roles:
     - {
         role: "sa-tomcat",
         option_install_java: true,
         tomcat_users: "{{my_tomcat_users}}"
       }


  tasks:
    - debug: msg="Tasks section"


```

(the legacy `java_version: 8` / `tomcat_version: 7` example parameters are
obsolete — see the migration notes below)

Role variables
--------------

| var | default | meaning |
|-----|---------|---------|
| `option_install_java` | `false` | install the mapped JDK/JRE (`java_packages` map; java 21 family) |
| `tomcat_version` | `""` | explicit tomcat major override; empty = `tomcat_version_map` |
| `tomcat_version_map` | `default: 10, Debian: 10, Ubuntu: 10, RedHat: 9` | per-platform tomcat major |
| `tomcat_tarball_version` | `10.1.63` | alpine official tarball pin (sha512 sidecar verified) |
| `tomcat_users` | `[]` | list of `{name, password, roles}` rendered into `tomcat-users.xml` (roles use the tomcat comma-separated string format, e.g. `"manager-gui,admin-gui"`) |
| `tomcat_port` | `8080` | HTTP connector port |
| `tomcat_control_port` | `8005` | shutdown port |
| `tomcat_ajp_enabled` | `false` | enable the AJP 1.3 connector |
| `tomcat_ajp_port` | `8009` | AJP port when enabled |
| `tomcat_ajp_secret` | `""` | **mandatory** when AJP is enabled (`secretRequired="true"`) |
| `tomcat_ajp_allowed_request_attributes` | `".*"` | Ghostcat `allowedRequestAttributesPattern` when AJP is enabled |
| `tomcat_java_opts` | `-Djava.awt.headless=true -Xmx2048m -XX:+UseG1GC` | written to the platform env file (`/etc/default/tomcatX` / `tomcat.conf` / `bin/setenv.sh`) |
| `tomcat_catalina_opts` | (empty) | optional extra CATALINA_OPTS |
| `tomcat_global_naming_resources` | (empty) | extra raw `<GlobalNamingResources>` XML injected into server.xml |
| `tomcat_jvm_route` | (empty) | `jvmRoute` attribute for load-balancer setups |
| `option_tomcat_admin_install` | `true` | install the admin/manager webapp package (`tomcatX-admin` / `tomcat-admin-webapps`; bundled in the alpine tarball) |
| `option_tomcat_user_install` | `true` | install `tomcatX-user` (Debian family only — no EL equivalent) |
| `option_tomcat_native_install` | `false` | install `libtcnative-1` (Debian family) + compatibility symlink; see migration notes |
| `option_tomcat_mysql_jbdc_install` | `false` | MySQL JDBC via `libmariadb-java` (Debian family only; EL/alpine have no distro JDBC driver package) |
| `option_tomcat_postgresql_jbdc_install` | `false` | PostgreSQL JDBC via `libpostgresql-jdbc-java` / `postgresql-jdbc`, symlinked into the tomcat lib dir |

AJP security (Ghostcat, CVE-2020-1938)
---------------------------------------

The legacy template kept AJP commented out. AJP is still opt-in, but when
enabled it is now hardened per the modern AJP requirements:

- `secretRequired="true"` with `secret="{{ tomcat_ajp_secret }}"` (the role
  refuses to render AJP without a secret configured at the template level —
  set both `tomcat_ajp_enabled: true` and `tomcat_ajp_secret`)
- `address="127.0.0.1"` (loopback-bound, fronting reverse proxy only)
- `allowedRequestAttributesPattern` (default `.*`)

Migration notes (boilerplate upgrade, 2026-12-30)
-------------------------------------------------

Upgrades and fixes, all legacy logic analyzed (nothing silently dropped):

- `java_version`-driven distro probing (openjdk-7/8/11 maps for
  trusty/xenial/bionic-era distros) → explicit `java_packages` map, java 21
  family. The oracle-java/webupd8-era leftovers never present in this role
  were not applicable; the java-7/EL-6-era branches died with those distros.
- `tomcat_version: "{{ java_version }}"` coupling removed (see the map
  table above).
- Legacy default `-XX:+UseConcMarkSweepGC` replaced with `-XX:+UseG1GC`:
  CMS was removed from the JVM in java 14 and the old flag **crashes**
  java 21 at startup.
- server.xml templating applied on every tomcat line (legacy only wrote it
  for tomcat 8 — tomcat 9 hosts silently kept the stock config).
- tomcat-users.xml rendering is `no_log: true` (passwords no longer leak
  into play output).
- `libssl1.0.0` / `libecj-java` explicit installs dropped: EOL SSL lib /
  modern `tomcatX` packages pull their own deps (`libecj-java` is no
  longer needed by tomcat 9+).
- option `option_tomcat_native_install` default flipped to `false`: modern
  NIO does not need APR, and the legacy Ubuntu packaging-bug symlink
  (launchpad 1326255) is an 8.x-era workaround. The option still installs
  `libtcnative-1` + the compatibility symlink when enabled (Debian family;
  EL9 has no tcnative package in appstream).
- MySQL JDBC option now installs `libmariadb-java` (the distro-maintained
  connector) — legacy `libmysql-java` is gone from modern Ubuntu/Debian.
- PostgreSQL JDBC option now installs the distro driver package
  (`libpostgresql-jdbc-java` / `postgresql-jdbc` 42.x) and symlinks it into
  the tomcat **lib** dir. The legacy flow downloaded a pinned jar
  (9.4.1208) over plain http from search.maven.org and dropped it into
  CATALINA_BASE root — which is *not* on the tomcat classpath, so the
  legacy jar was never actually loaded. Var `tomcat_postgresql_jdbc_version`
  is gone with the maven download.
- tomcat 7 "hakish lns" tasks (`common`/`server`/`shared`/`conf` links
  between `/usr/share/tomcat7` and `/var/lib/tomcat7`) dropped: tomcat 7
  is EOL since 2021 and the tomcat7 package does not exist on any
  supported platform of this port.
- The `jrunscript` java-home probe (JDK-only tool) replaced by
  `readlink -f /usr/bin/java` — works with a plain JRE (alpine installs
  `openjdk21-jre-headless`, no JDK).
- Legacy dead templates `templates/service.j2` (referenced /opt/tomcat
  paths never created by this role) and `templates/init.j2` (renders an
  undefined `user_instance` var, never referenced by any task) dropped.
- `.travis.yml` CI dropped — CI moved to GitHub Actions
  (`.github/workflows/ci.yml`); the travis badge above was retired with it.

Contact
-------

vyacheslav voronenko <support@voronenko.info>
