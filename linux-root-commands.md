# Linux commands for folders under `/root`

> These examples treat “root folder” as `/root` (the root user's home directory), not the filesystem root `/`. Review paths and permissions before running commands. Use `sudo` if your current account does not have access.

## 1. List all folders under `/root`

```bash
sudo find /root -type d -print
```

This lists `/root` itself and all subdirectories recursively.

## 2. Find files with a `.conf` extension

```bash
sudo find /root -type f -regextype posix-extended -regex '.*/[^/]*\.conf' -print
```

The regular expression is `'.*/[^/]*\.conf'`: it matches any file path whose filename can start with anything and ends in `.conf`.

## 3. Add read/write permissions to directories under `/root`

```bash
sudo find /root -type d -exec chmod u+rwX {} +
```

This adds read and write permissions for the owning user to `/root` and its directories, while retaining existing permissions. `X` adds execute/search permission to directories so they remain accessible; it does not add execute permission to regular files. This command does not change permissions for regular files or other users/groups.

**Caution:** Permission changes under `/root` can affect access and system administration. Confirm the target path and intended owner before running it.

## 4. Set owner-only permissions in a repository

These commands target only the repository directory you set in `REPO`. They add read/write access for each file's owner, full access to directories so the owner can list and traverse them, and remove all group/other permissions. They do not change file ownership. Run them only if you intend to make the repository inaccessible to other local users.

```bash
REPO=/path/to/dcokerandkubernetes
test -e "$REPO/.git" || { printf 'Not a Git checkout: %s\n' "$REPO" >&2; exit 1; }
cd "$REPO" || exit 1

# Give the owner read/write/traverse access to directories.
find . -type d -exec chmod u+rwx,go-rwx {} +

# Give the owner read/write access to regular files; do not make every file executable.
find . -type f -exec chmod u+rw,go-rwx {} +

# Add execute permission only to shell scripts.
find . -type f -name '*.sh' -exec chmod u+x {} +
```

In `chmod`, `u` means the file's owner, not necessarily the `root` account. Execute permission on regular files should be limited to scripts or programs that need to be run; applying it to every file can cause unintended behavior. To inspect resulting modes before or after changing them:

```bash
find "$REPO" -printf '%M %u:%g %p\n'
```
