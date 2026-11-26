
from textwrap import dedent


BAIT_FILES = {
    "/root/passwords.txt": dedent("""\
        # Temporary credentials - migrate to vault
        postgres_admin : Winter2026!Db
        backup_service : Backup@2026
        deploy         : Deploy#Nov26
        TODO: rotate before production audit
    """),

    "/root/deployment-notes.txt": dedent("""\
        Northstar Logistics - Deployment Notes

        Host: ubuntu-server
        Application: northstar-api
        Environment: production

        Deployment account: deploy
        Configuration: /home/deploy/app/.env
        Backups: /root/backup/

        Reminder: remove temporary credentials.
    """),

    "/root/.bash_history": dedent("""\
        cd /opt/northstar
        cat config.yaml
        systemctl status postgresql
        ls /root/backup
        cat /root/deployment-notes.txt
    """),

    "/home/deploy/app/.env": dedent("""\
        APP_ENV=production
        DB_HOST=192.0.2.15
        DB_NAME=northstar_prod
        DB_USER=app_backend
        DB_PASSWORD=NorthstarDemo2026!
        REDIS_HOST=192.0.2.16
        JWT_SECRET=houdini-synthetic-demo-secret
    """),

    "/opt/northstar/internal-services.txt": dedent("""\
        Northstar Internal Services

        PostgreSQL: 192.0.2.15:5432
        Redis:      192.0.2.16:6379
        Backup:     192.0.2.17:22

        Internal access only.
    """),

    "/root/backup/db-backup.sql": dedent("""\
        -- Northstar Logistics demonstration backup
        CREATE TABLE users (
            id INTEGER PRIMARY KEY,
            username TEXT,
            email TEXT
        );

        INSERT INTO users VALUES
        (1, 'admin', 'admin@example.invalid'),
        (2, 'deploy', 'deploy@example.invalid');
    """)
}


def seed_bait(fs):
    """Populate a virtual filesystem with synthetic bait."""

    directories = [
        "/root/backup",
        "/root/.ssh",
        "/home/admin",
        "/home/deploy",
        "/home/deploy/app",
        "/opt",
        "/opt/northstar",
    ]

    for directory in directories:
        if not fs.exists(directory):
            fs.mkdir(directory)

    for path, content in BAIT_FILES.items():
        fs.write(path, content)
