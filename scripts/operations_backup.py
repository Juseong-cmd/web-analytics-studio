"""Create, verify and restore an offline PostgreSQL and upload-volume backup."""

import argparse
import hashlib
import json
import os
import shutil
import stat
import subprocess
from contextlib import closing
from datetime import UTC, datetime
from pathlib import Path
from tempfile import TemporaryDirectory

import psycopg
from psycopg import pq
from psycopg.conninfo import conninfo_to_dict

MANIFEST = "manifest.json"
DATABASE = "documents.dump"
UPLOADS = "uploads"


def fingerprints(directory, *, skip_manifest=False):
    members = {}
    for item in sorted(directory.rglob("*")):
        relative = item.relative_to(directory).as_posix()
        mode = item.lstat().st_mode
        if stat.S_ISDIR(mode):
            continue
        if not stat.S_ISREG(mode):
            raise ValueError("Backup paths must contain only directories and regular files")
        if skip_manifest and relative == MANIFEST:
            continue
        with item.open("rb") as content:
            members[relative] = hashlib.file_digest(content, "sha256").hexdigest()
    return members


def verify(artifact, *, bin_dir=None):
    manifest_path = artifact / MANIFEST
    if manifest_path.is_symlink() or not manifest_path.is_file():
        raise ValueError("Backup manifest is missing")
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    if (not isinstance(manifest, dict) or manifest.get("version") != 1 or not isinstance(manifest.get("files"), dict) or
            DATABASE not in manifest["files"] or not (artifact / UPLOADS).is_dir() or
            fingerprints(artifact, skip_manifest=True) != manifest["files"]):
        raise ValueError("Backup inventory or checksums do not match")
    pg_tool("pg_restore", "--list", str(artifact / DATABASE), bin_dir=bin_dir)
    return manifest


def pg_tool(tool, *arguments, dsn=None, bin_dir=None):
    executable = str(bin_dir.resolve() / (tool + (".exe" if os.name == "nt" else ""))) if bin_dir else tool
    env = {key: value for key, value in os.environ.items() if not key.endswith("_POSTGRES_DSN")}
    if dsn is not None:
        names = {option.keyword.decode(): option.envvar.decode()
                 for option in pq.Conninfo.get_defaults() if option.envvar}
        for key, value in conninfo_to_dict(dsn).items():
            if key not in names:
                raise ValueError("Use connection options supported by the libpq environment")
            env[names[key]] = value
        env.setdefault("PGCONNECT_TIMEOUT", "5")
    result = subprocess.run([executable, *arguments], env=env, capture_output=True, check=False)
    if result.returncode:
        raise RuntimeError(f"{tool} failed with exit status {result.returncode}. Check the database and PostgreSQL tooling.")


def require_new_path(path):
    if path.is_symlink() or path.exists():
        raise ValueError("Destination must be a new path")
    return path.resolve()


def create(artifact, upload_root, dsn, *, bin_dir=None):
    artifact = require_new_path(artifact)
    upload_root = upload_root.resolve(strict=True)
    if not upload_root.is_dir() or artifact.is_relative_to(upload_root):
        raise ValueError("Choose a backup directory outside the upload volume")
    fingerprints(upload_root)
    artifact.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=artifact.parent, prefix=".was-backup-") as temporary:
        staged = Path(temporary) / "backup"
        staged.mkdir(mode=0o700)
        pg_tool("pg_dump", "--format=custom", "--no-password", "--file", str(staged / DATABASE),
                dsn=dsn, bin_dir=bin_dir)
        shutil.copytree(upload_root, staged / UPLOADS, symlinks=True)
        manifest = {"version": 1, "created_at": datetime.now(UTC).isoformat(), "files": fingerprints(staged)}
        (staged / MANIFEST).write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
        verify(staged, bin_dir=bin_dir)
        require_new_path(artifact)
        staged.rename(artifact)
    return manifest


def restore(artifact, upload_root, dsn, *, bin_dir=None):
    upload_root = require_new_path(upload_root)
    artifact = artifact.resolve(strict=True)
    if upload_root.is_relative_to(artifact):
        raise ValueError("Choose a restore directory outside the backup")
    manifest = verify(artifact, bin_dir=bin_dir)
    with closing(psycopg.connect(dsn, connect_timeout=5)) as connection:
        objects = connection.execute("""
            SELECT 1 FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace
            WHERE n.nspname NOT IN ('pg_catalog', 'information_schema')
              AND n.nspname NOT LIKE 'pg_toast%'
              AND c.relkind IN ('r', 'p', 'S', 'v', 'm', 'f')
            LIMIT 1
        """).fetchone()
        if objects:
            raise ValueError("Restore requires an empty database")
    upload_root.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=upload_root.parent, prefix=".was-restore-") as temporary:
        staged = Path(temporary) / UPLOADS
        shutil.copytree(artifact / UPLOADS, staged, symlinks=True)
        staged.chmod(0o700)
        expected_uploads = {path.removeprefix(UPLOADS + "/"): digest
                            for path, digest in manifest["files"].items() if path.startswith(UPLOADS + "/")}
        if fingerprints(staged) != expected_uploads:
            raise ValueError("Staged uploads do not match the backup")
        require_new_path(upload_root)
        staged.rename(upload_root)
        try:
            pg_tool("pg_restore", "--no-password", "--exit-on-error", "--single-transaction", "--no-owner",
                    "--no-privileges", "--dbname=application_name=was_restore", str(artifact / DATABASE),
                    dsn=dsn, bin_dir=bin_dir)
        except (OSError, RuntimeError, ValueError):
            upload_root.rename(staged)
            raise
    return manifest


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=["create", "verify", "restore"])
    parser.add_argument("artifact", type=Path)
    parser.add_argument("--bin-dir", type=Path)
    parser.add_argument("--upload-root", type=Path)
    args = parser.parse_args()
    try:
        if args.command == "verify":
            manifest = verify(args.artifact, bin_dir=args.bin_dir)
        else:
            variable = "WAS_POSTGRES_DSN" if args.command == "create" else "WAS_RESTORE_POSTGRES_DSN"
            if not args.upload_root or variable not in os.environ:
                parser.error(f"--upload-root and {variable} are required")
            action = create if args.command == "create" else restore
            manifest = action(args.artifact, args.upload_root, os.environ[variable], bin_dir=args.bin_dir)
    except psycopg.Error:
        parser.exit(1, "PostgreSQL restore target could not be checked. Check connection configuration.\n")
    except (ValueError, RuntimeError) as error:
        parser.exit(1, f"{error}\n")
    except OSError:
        parser.exit(1, "Backup or restore could not read or write the selected path.\n")
    print(f"{args.command}: {len(manifest['files'])} verified files")


if __name__ == "__main__":
    main()
